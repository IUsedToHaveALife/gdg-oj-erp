"""Verify the GDG problem bank through the public pages and optionally the local judge."""
import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from verify import BASE, ROOT, api, get, post


def list_page(params):
    response = requests.get(BASE + '/problems/', params=params, timeout=20)
    response.raise_for_status()
    html = BeautifulSoup(response.content, 'html.parser')
    total = int(html.select_one('.gdg-result-count').get_text(strip=True).split()[0])
    codes = {node.get_text(strip=True) for node in html.select('#problem-table .gdg-problem-code')}
    return total, codes


def check_site(rows):
    total, _ = list_page({})
    assert total >= len(rows) + 1, total
    sample = rows[-1]
    tag = sample['tags'][0]['code']
    matching = {r['code'] for r in rows if r['level'] == sample['level'] and
                any(t['code'] == tag for t in r['tags'])}
    query = {'level': sample['level'], 'tag': tag, 'difficulty': sample['difficulty'],
             'point_start': sample['points'], 'point_end': sample['points']}
    assert list_page(query) == (len(matching), matching)
    assert list_page({'search': sample['code']}) == (1, {sample['code']})
    assert list_page({'search': 'khong-co-bai-706441'}) == (0, set())
    random = requests.get(BASE + '/problems/random/', params=query, allow_redirects=False, timeout=20)
    assert random.status_code == 302 and random.headers['Location'].split('/')[-1] in matching, random

    def check_problem(row):
        response = requests.get(BASE + '/problem/' + row['code'], timeout=20)
        response.raise_for_status()
        html = BeautifulSoup(response.content, 'html.parser')
        source = html.select_one('.gdg-problem-source a')
        assert source and source['href'] == row['source']['url'], row['code']
        links = {a['href'] for a in html.select('.gdg-problem-labels a')}
        expected = {f"/problems/?level={row['level']}", f"/problems/?difficulty={row['difficulty']}",
                    *(f"/problems/?tag={tag['code']}" for tag in row['tags'])}
        assert expected == links, (row['code'], links)
        assert html.select_one(f"a[href='/problem/{row['code']}/submit']"), row['code']
        return row['code']

    with ThreadPoolExecutor(max_workers=4) as pool:
        checked = sorted(pool.map(check_problem, rows))
    print(f'Public pages and combined filters verified for {len(checked)} samples', flush=True)
    return checked


def check_judge(rows, solutions, output):
    accounts = json.loads((ROOT / '.local/accounts.json').read_text(encoding='utf-8-sig'))
    get('/accounts/login/')
    post('/accounts/login/', username='giaovien', password=accounts['giaovien'])
    results = {}
    if output.is_file():
        results.update(json.loads(output.read_text(encoding='utf-8')).get('judge', {}))
    for row in rows:
        code = row['code']
        prior = results.get(code, {})
        if (prior.get('result'), prior.get('points')) == ('AC', row['points']):
            continue
        path = f'/problem/{code}/submit'
        form = BeautifulSoup(get(path).content, 'html.parser')
        cpp = form.select_one('#id_language option[data-name="C++17"]')
        assert cpp is not None and form.select_one('#id_language option[data-name="Python 3"]'), code
        destination = post(path, language=cpp['value'], source=(solutions / (code + '.cpp')).read_text(encoding='utf-8-sig'))
        submission = int(re.fullmatch(r'/submission/(\d+)/?', destination)[1])
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            data = api(f'submission/{submission}')
            if data['status'] in ('D', 'CE', 'IE', 'AB'):
                break
            time.sleep(0.75)
        else:
            raise TimeoutError(f'{code} submission {submission} is still {data["status"]}')
        assert data['problem'] == code and data['user'] == 'giaovien'
        results[code] = {'id': submission, 'result': data['result'], 'points': data['points']}
        output.write_text(json.dumps({'judge': results}, indent=2) + '\n', encoding='utf-8')
        print(f"{code} #{submission} {data['result']} {data['points']}/{row['points']}", flush=True)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solutions', type=Path, help='Submit reference C++ from this private directory')
    args = parser.parse_args()
    sample = ROOT / 'data/csatoj-sample/problems.jsonl'
    rows = [json.loads(line) for line in sample.read_text(encoding='utf-8').splitlines()]
    checked = check_site(rows)
    artifact = ROOT / '.local/catalog-verification.json'
    if args.solutions:
        judge = check_judge(rows, args.solutions, artifact)
        artifact.write_text(json.dumps({'public_pages': checked, 'judge': judge}, indent=2) + '\n', encoding='utf-8')
        failed = [r['code'] for r in rows if (judge[r['code']]['result'], judge[r['code']]['points']) !=
                  ('AC', r['points'])]
        assert not failed, failed
