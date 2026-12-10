"""Run with manage.py shell as the site service account."""
import json
import secrets
from datetime import timedelta
from pathlib import Path
from zipfile import ZipFile

import yaml

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from judge.models import (Contest, ContestProblem, Judge, Language, Problem, ProblemData,
                          ProblemGroup, ProblemTestCase, ProblemType, Profile)
from judge.utils.problem_data import ProblemDataCompiler

state = Path('/var/lib/gdg-oj')
accounts = state / 'accounts.json'
if not accounts.exists():
    with accounts.open('x') as out:
        json.dump({u: secrets.token_urlsafe(18) for u in ('giaovien', 'hocsinh')}, out)
creds = json.loads(accounts.read_text())

with transaction.atomic():
    for name, password in creds.items():
        teacher = name == 'giaovien'
        user, created = get_user_model().objects.get_or_create(
            username=name, defaults={'is_staff': teacher, 'is_superuser': teacher})
        if created:
            user.set_password(password)
            user.save()
        Profile.objects.get_or_create(user=user)
    teacher = Profile.objects.get(user__username='giaovien')
    group, _ = ProblemGroup.objects.get_or_create(name='gdg', defaults={'full_name': 'GDG Hackathon'})
    kind, _ = ProblemType.objects.get_or_create(name='loop', defaults={'full_name': 'Cấu trúc lặp'})
    problem, _ = Problem.objects.update_or_create(code='gdgden', defaults={
        'name': 'Nhịp đèn sân khấu', 'group': group, 'time_limit': 1, 'memory_limit': 262144,
        'points': 100, 'partial': True, 'is_public': True, 'is_manually_managed': False,
        'description': Path('/opt/gdg-oj/project/data/problems/gdgden/statement.md').read_text(),
    })
    problem.allowed_languages.set(Language.objects.filter(key__in=['PY3', 'CPP17']))
    problem.types.add(kind)
    problem.authors.add(teacher)
    dataset, fresh = ProblemData.objects.get_or_create(problem=problem, defaults={'zipfile': 'gdgden/tests.zip'})
    if fresh:
        plan = Path('/opt/gdg-oj/project/data/problems/gdgden/init.yml')
        rows = []
        for group in yaml.safe_load(plan.read_text())['test_cases']:
            if 'batched' in group:
                rows.append({'type': 'S', 'points': group['points']})
            for case in group.get('batched', [group]):
                rows.append({'type': 'C', 'points': case.get('points'),
                             'input_file': case['in'], 'output_file': case['out']})
            if 'batched' in group:
                rows.append({'type': 'E'})
        ProblemTestCase.objects.bulk_create([
            ProblemTestCase(dataset=problem, order=i, is_pretest=False, **row) for i, row in enumerate(rows)
        ])
        with ZipFile(dataset.zipfile.path) as archive:
            ProblemDataCompiler.generate(problem, dataset, problem.cases.order_by('order'), archive.namelist())
        if dataset.feedback:
            raise ValueError(dataset.feedback)
    now = timezone.now()
    contest, _ = Contest.objects.get_or_create(key='gdgkhoidong', defaults={
        'name': 'GDG – Khởi động', 'is_visible': True, 'start_time': now - timedelta(minutes=5),
        'end_time': now + timedelta(days=30), 'description': 'Nộp bài Nhịp đèn sân khấu. Điểm tối đa là 100.',
    })
    contest.authors.add(teacher)
    ContestProblem.objects.update_or_create(contest=contest, problem=problem,
                                           defaults={'points': 100, 'order': 0, 'partial': True})
    Judge.objects.update_or_create(name='gdgjudge', defaults={
        'auth_key': Path('/etc/gdg-oj/judge.key').read_text().strip()})
