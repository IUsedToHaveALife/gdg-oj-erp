"""Run with manage.py shell as gdgsite after applying the catalog migrations."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from django.conf import settings
from django.core.files.base import File
from django.db import transaction
from gdg_catalog.models import ProblemMetadata, Tag
from judge.models import Language, Problem, ProblemData, ProblemGroup, ProblemTestCase, ProblemType
from judge.utils.problem_data import ProblemDataCompiler

sample = Path('/opt/gdg-oj/project/data/csatoj-sample')
rows = [json.loads(line) for line in (sample / 'problems.jsonl').read_text(encoding='utf-8').splitlines()]
languages = list(Language.objects.filter(key__in=('CPP17', 'PY3')))
assert {language.key for language in languages} == {'CPP17', 'PY3'}

for row in rows:
    archive_path = sample / 'tests' / (row['code'] + '.zip')
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == row['test_data']['sha256'], row['code']
    assert hashlib.sha256(row['statement'].encode()).hexdigest() == row['statement_sha256'], row['code']

with transaction.atomic():
    group, _ = ProblemGroup.objects.get_or_create(name='csatsample', defaults={'full_name': 'Kho mẫu CSATOJ'})
    batch, _ = ProblemType.objects.get_or_create(name='batch', defaults={'full_name': 'Batch'})
    tags = {}
    for tag in json.loads((sample / 'coverage.json').read_text(encoding='utf-8'))['tag_counts'].items():
        code, meta = tag
        tags[code], _ = Tag.objects.get_or_create(code=code, defaults={'label': meta['label']})

    opening = Problem.objects.get(code='gdgden')
    opening_info, created = ProblemMetadata.objects.get_or_create(problem=opening,
                                                                  defaults={'level': 'B', 'difficulty': 1})
    if created:
        opening_info.tags.set([tags['A04'], tags['A05']])
    opening.types.set([batch])

    added = 0
    for row in rows:
        code = row['code']
        origin = row['source']
        problem, created = Problem.objects.get_or_create(code=code, defaults={
            'name': row['name'], 'group': group, 'time_limit': row['time_limit_seconds'],
            'memory_limit': row['memory_limit_kb'], 'points': row['points'], 'partial': row['partial'],
            'is_public': True, 'is_full_markup': False, 'description': row['statement'],
        })
        if not created:
            if problem.group_id != group.id or not ProblemMetadata.objects.filter(
                problem=problem, source_url=origin['url'],
            ).exists():
                raise ValueError(f'Mã bài đã được sử dụng: {code}')
            if not hasattr(problem, 'data_files') or not problem.data_files.has_yml():
                raise ValueError(f'Thiếu dữ liệu chấm: {code}')
            continue

        info = ProblemMetadata.objects.create(problem=problem, level=row['level'], difficulty=row['difficulty'],
                                              source_url=origin['url'], source_note=origin['note'][:255])
        info.tags.set(tags[tag['code']] for tag in row['tags'])
        problem.types.set([batch])
        problem.allowed_languages.set(languages)
        tests = row['test_data']
        dataset = ProblemData(problem=problem, checker=tests['checker'],
                              checker_args=json.dumps(tests['checker_args']) if tests['checker_args'] else '')
        with (sample / 'tests' / (code + '.zip')).open('rb') as archive:
            dataset.zipfile.save('tests.zip', File(archive))
        ProblemTestCase.objects.bulk_create([
            ProblemTestCase(dataset=problem, order=index, **case) for index, case in enumerate(tests['cases'])
        ])
        with ZipFile(dataset.zipfile.path) as archive:
            ProblemDataCompiler.generate(problem, dataset, problem.cases.order_by('order'), archive.namelist())
        if dataset.feedback or not dataset.has_yml():
            raise ValueError(f'{code}: {dataset.feedback}')
        added += 1

print(f'{added} imported, {len(rows) - added} already present')
