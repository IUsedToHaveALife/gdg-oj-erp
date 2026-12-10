"""Exercise the local DMOJ student forms. Requires requests and beautifulsoup4."""
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:18765'
CONTEST = 'gdgkhoidong'
CODE = 'gdgden'
USERNAME = 'hocsinh'
session = requests.Session()


def get(path):
    response = session.get(BASE + path, timeout=30)
    response.raise_for_status()
    return response


def post(path, **fields):
    fields['csrfmiddlewaretoken'] = session.cookies['csrftoken']
    response = session.post(BASE + path, data=fields, timeout=30, allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 302:
        raise RuntimeError(f'Form {path} did not redirect ({response.status_code})')
    return response.headers['Location']


def api(path):
    return get('/api/v2/' + path).json()['data']['object']


def main():
    accounts = json.loads((ROOT / '.local/accounts.json').read_text(encoding='utf-8-sig'))
    login = '/accounts/login/'
    get(login)
    post(login, username=USERNAME, password=accounts[USERNAME])
    get('/contest/' + CONTEST)
    post('/contest/' + CONTEST + '/join')
    path = f'/problem/{CODE}/submit'
    form = BeautifulSoup(get(path).content, 'html.parser')
    display = {'Python 3': 'PY3', 'C++17': 'CPP17'}
    langs = {display[opt['data-name']]: opt['value'] for opt in form.select('#id_language option')
             if opt.get('data-name') in display}
    assert set(langs) == {'CPP17', 'PY3'}, langs
    partial = 'n=int(input())\na=list(map(int,input().split()))\nprint(sum(x!=y for x,y in zip(a,a[1:])) if n<=1000 else -1)'
    source = (ROOT / 'data/problems' / CODE / 'sol.cpp').read_text()
    trials = [('PY3', 'print(-1)', 'WA', 0), ('CPP17', 'int main( {', 'CE', 0),
              ('PY3', partial, 'WA', 50), ('CPP17', source, 'AC', 100)]
    results = []
    for language, program, verdict, points in trials:
        url = post(path, language=langs[language], source=program)
        match = re.fullmatch(r'/submission/(\d+)/?', url)
        if not match:
            raise RuntimeError(f'Unexpected redirect {url}')
        number = int(match[1])
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            data = api(f'submission/{number}')
            if data['status'] in ('D', 'CE', 'IE', 'AB'):
                break
            time.sleep(1)
        else:
            raise TimeoutError(f'Submission {number} is still {data["status"]}')
        assert (data['user'], data['problem'], data['language']) == (USERNAME, CODE, language), data
        assert data['result'] == verdict and (data['points'] or 0) == points, data
        if verdict == 'AC':
            cases = [case for group in data['cases'] for case in group.get('cases', [group])]
            assert len(cases) == 10 and all(case['status'] == 'AC' for case in cases), cases
        results.append({'id': number, 'language': language, 'result': data['result'],
                        'points': data['points'], 'submitted_at': data['date']})
        print(f'#{number} {language}: {verdict}, {points}/100', flush=True)
    # The bridge saves the verdict just before it recomputes the contest score.
    for _ in range(20):
        ranking = next(row for row in api('contest/' + CONTEST)['rankings'] if row['user'] == USERNAME)
        if ranking['score'] == 100:
            break
        time.sleep(0.5)
    assert ranking['score'] == 100, ranking
    output = {'contest': CONTEST, 'student': USERNAME, 'submissions': results, 'ranking': ranking}
    (ROOT / 'verification.json').write_text(json.dumps(output, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
