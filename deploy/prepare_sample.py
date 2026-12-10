"""Select a reproducible GDG sample from a CSATOJ snapshot and local problem packages."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from shutil import copyfile
from zipfile import BadZipFile, ZipFile

import yaml

POINT_BANDS = {800: 1, 1000: 2, 1200: 3, 1500: 4, 1800: 5, 2000: 6}
CHECKERS = {'standard', 'floats', 'floatsabs', 'floatsrel', 'rstripped', 'sorted', 'identical', 'linecount'}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha256(contents):
    return hashlib.sha256(contents).hexdigest()


def local_code(code):
    clean = re.sub(r'[^a-z0-9]', '', code.lower())
    suffix = '' if len(clean) <= 18 else sha256(code.encode())[:7]
    return 'cs' + clean[:18 - len(suffix)] + suffix


def package_data(folder, config):
    archive = folder / 'tests.zip'
    with ZipFile(archive) as tests:
        files = tests.namelist()
    if not files or len(files) != len(set(files)) or not all(re.fullmatch(r'\d+\.(in|out)', f) for f in files):
        return None
    numbers = sorted((f[:-3] for f in files if f.endswith('.in')), key=int)
    if not numbers or set(files) != {f'{n}.{ext}' for n in numbers for ext in ('in', 'out')}:
        return None

    plan = folder / 'init.yml'
    if plan.is_file():
        raw = yaml.safe_load(plan.read_text(encoding='utf-8-sig'))
    else:
        cases = [
            {'in': n + '.in', 'out': n + '.out',
             'points': config.get('case_points', {}).get(n, config['default_case_points'])}
            for n in numbers
        ]
        raw = {'test_cases': cases}
    if set(raw) - {'archive', 'test_cases', 'pretest_test_cases', 'checker', 'time_limit', 'memory_limit'}:
        return None
    checker = raw.get('checker', config['checker']) or 'standard'
    if isinstance(checker, dict):
        checker, checker_args = checker['name'], checker.get('args', {})
    else:
        checker_args = config.get('checker_args', {})
    if checker not in CHECKERS:
        return None

    cases = []
    used = set()
    scored_points = 0
    for section in ('test_cases', 'pretest_test_cases'):
        pretest = section == 'pretest_test_cases'
        for case in raw.get(section, []):
            batched = case.get('batched')
            if batched is not None:
                if set(case) - {'points', 'batched', 'dependencies'} or not batched:
                    return None
                cases.append({'type': 'S', 'points': case['points'], 'is_pretest': pretest,
                              'batch_dependencies': ','.join(map(str, case.get('dependencies', [])))})
            for test in batched if batched is not None else (case,):
                if set(test) - {'in', 'out', 'points'} or test['in'] not in files or test['out'] not in files:
                    return None
                used.update((test['in'], test['out']))
                cases.append({'type': 'C', 'input_file': test['in'], 'output_file': test['out'],
                              'points': test.get('points'), 'is_pretest': pretest})
            if batched is not None:
                cases.append({'type': 'E', 'is_pretest': pretest})
            if not pretest:
                scored_points += case['points']
    if not scored_points or used != set(files):
        return None
    return {'checker': checker, 'checker_args': checker_args, 'cases': cases,
            'scored_test_points': scored_points, 'case_count': sum(row['type'] == 'C' for row in cases)}


def candidate(source, package, folder):
    config = package.get('test_data', {})
    if (config.get('grader') != 'standard' or config.get('io_method') != 'standard'
            or config.get('checker') not in CHECKERS or not source['tag_codes']
            or source['statement_format'] != 'markdown' or not source['statement']
            or len(source['name']) > 100 or source['points'] not in POINT_BANDS
            or [kind['label'] for kind in source['types']] != ['Batch']
            or re.search(r'!\[|<img\b|\]\(/|<iframe\b', source['statement'], flags=re.I)):
        return None
    archive = folder / 'tests.zip'
    statement = folder / 'statement.md'
    if not all(p.is_file() for p in (archive, statement, folder / 'sol.cpp')):
        return None
    if source['statement'].strip() != statement.read_text(encoding='utf-8-sig').strip():
        return None
    try:
        tests = package_data(folder, config)
    except (BadZipFile, KeyError, TypeError, ValueError, yaml.YAMLError):
        return None
    if tests is None or tests['case_count'] < 5:
        return None
    return {'source': source, 'folder': folder, 'partial': package['partial'], 'tests': tests,
            'size': archive.stat().st_size}


def select_sample(candidates, pinned):
    tag_counts = Counter(tag for item in candidates for tag in item['source']['tag_codes'])
    level_counts = Counter(item['source']['level'] for item in candidates)
    tag_levels = defaultdict(set)
    goals = {('level_points', item['source']['level'], item['source']['points']): 1 for item in candidates}
    for item in candidates:
        for tag in item['source']['tag_codes']:
            tag_levels[tag].add(item['source']['level'])
        if len(item['source']['tag_codes']) == 1:
            goals['single', item['source']['tag_codes'][0]] = 1
    goals.update({('tag', tag): min(count, 3) for tag, count in tag_counts.items()})
    goals.update({('level', level): min(count, 8) for level, count in level_counts.items()})
    seen = Counter()
    seen_levels = defaultdict(set)
    selected = []
    seen_statements = set()
    remaining = list(candidates)
    while remaining:
        def rank(item):
            row = item['source']
            level, tags, points = row['level'], row['tag_codes'], row['points']
            keys = [('level', level), ('level_points', level, points), *(('tag', tag) for tag in tags)]
            if len(tags) == 1:
                keys.append(('single', tags[0]))
            gain = sum(seen[key] < goals.get(key, 0) for key in keys)
            diversity = [tag for tag in tags
                         if len(seen_levels[tag]) < min(len(tag_levels[tag]), 2) and level not in seen_levels[tag]]
            return (gain + len(diversity), -item['size'], -int(row['id'])), keys, diversity

        best = max(remaining, key=lambda item: (item['source']['code'] in pinned, rank(item)[0]))
        score, keys, diversity = rank(best)
        if not score[0] and best['source']['code'] not in pinned:
            break
        remaining.remove(best)
        digest = best['source']['statement_sha256']
        if digest in seen_statements:
            continue
        selected.append(best)
        seen_statements.add(digest)
        seen.update(keys)
        for tag in diversity:
            seen_levels[tag].add(best['source']['level'])
    missing = {key: target for key, target in goals.items() if seen[key] < target}
    assert not missing, missing
    return sorted(selected, key=lambda item: (item['source']['level'], int(item['source']['id'])))


def build(snapshot, package_root, out, solutions, pinned):
    manifest = read_json(snapshot / 'manifest.json')
    assert manifest['scan_complete'], 'Snapshot is incomplete'
    sources = [row for path in sorted(snapshot.glob('problems-*.json')) for row in read_json(path)['problems']]
    public = {row['code']: row for row in sources
              if row['visibility']['is_public'] and not row['visibility']['is_organization_private']}
    candidates = {}
    for config_file in sorted(package_root.glob('*/problem.json')):
        package = read_json(config_file)
        code = package['code']
        if code in public and code not in candidates:
            item = candidate(public[code], package, config_file.parent)
            if item:
                candidates[code] = item
    assert pinned <= candidates.keys(), pinned - candidates.keys()
    selected = select_sample(candidates.values(), pinned)
    assert len({local_code(item['source']['code']) for item in selected}) == len(selected)
    tags = {tag['code']: tag for row in public.values() for tag in row['tags']}
    tag_counts = Counter(tag for item in selected for tag in item['source']['tag_codes'])
    assert set(tag_counts) == tags.keys()
    assert {item['source']['level'] for item in selected} == set('ABCDEF')
    assert {item['source']['points'] for item in selected} == set(POINT_BANDS)

    out.mkdir(parents=True, exist_ok=True)
    solutions.mkdir(parents=True, exist_ok=True)
    (out / 'tests').mkdir(exist_ok=True)
    rows = []
    for item in selected:
        source, folder, tests = item['source'], item['folder'], item['tests']
        code = local_code(source['code'])
        target = out / 'tests' / (code + '.zip')
        copyfile(folder / 'tests.zip', target)
        with ZipFile(target) as archive:
            assert archive.testzip() is None, target
        copyfile(folder / 'sol.cpp', solutions / (code + '.cpp'))
        rows.append({
            'schema_version': 1,
            'code': code,
            'name': source['name'],
            'level': source['level'],
            'source_category': source['category'],
            'difficulty': POINT_BANDS[source['points']],
            'difficulty_basis': 'gdg_mapping_from_csatoj_points',
            'points': source['points'],
            'tags': source['tags'],
            'types': source['types'],
            'statement': source['statement'],
            'statement_sha256': source['statement_sha256'],
            'time_limit_seconds': source['time_limit_seconds'],
            'memory_limit_kb': source['memory_limit_kb'],
            'partial': item['partial'],
            'source': {'id': int(source['id']), 'code': source['code'], 'url': source['url'],
                       'note': source['source'], 'fetched_at': source['fetched_at']},
            'test_data': {'sha256': sha256(target.read_bytes()), **tests},
        })

    (out / 'problems.jsonl').write_text('\n'.join(json.dumps(row, ensure_ascii=False) for row in rows) + '\n',
                                        encoding='utf-8')
    (out / 'coverage.json').write_text(json.dumps({
        'snapshot': snapshot.name, 'snapshot_finished_at': manifest['finished_at'],
        'public_pool': len(public), 'matching_judge_packages': len(candidates), 'problems': len(rows),
        'level_counts': Counter(row['level'] for row in rows),
        'point_counts': Counter(row['points'] for row in rows),
        'type_counts': Counter(kind['label'] for row in rows for kind in row['types']),
        'tag_counts': {tag: {'label': tags[tag]['label'], 'count': tag_counts[tag]} for tag in sorted(tags)},
        'case_count': sum(row['test_data']['case_count'] for row in rows),
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{len(rows)} problems, {len(tag_counts)} tags, {len(candidates)} eligible packages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('packages', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('solutions', type=Path, help='Private work directory for submission verification')
    parser.add_argument('--keep', type=Path, help='Keep the CSATOJ codes in an existing sample JSONL')
    args = parser.parse_args()
    pinned = {json.loads(line)['source']['code'] for line in args.keep.read_text(encoding='utf-8').splitlines()} if args.keep else set()
    build(args.snapshot, args.packages, args.output, args.solutions, pinned)
