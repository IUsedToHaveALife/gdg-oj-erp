import os
import re
import tempfile
from getpass import getpass
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from center.models import Classroom


class Command(BaseCommand):
    help = "Lưu API token của tài khoản đọc bảng điểm riêng của lớp."

    def add_arguments(self, parser):
        parser.add_argument("classroom_id", type=int)

    def handle(self, classroom_id, **options):
        if not Classroom.objects.filter(pk=classroom_id).exists():
            raise CommandError("Không tìm thấy lớp trong ERP.")
        token = getpass(f"API token OJ của erpclass{classroom_id}: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{48}", token):
            raise CommandError("API token DMOJ không đúng định dạng.")
        folder = settings.STATE / "oj-classes"
        folder.mkdir(exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=folder, delete=False) as stream:
            stream.write(token)
        path = Path(stream.name)
        try:
            os.replace(path, folder / f"{classroom_id}.token")
        finally:
            path.unlink(missing_ok=True)
        self.stdout.write("Đã lưu khóa đọc bảng điểm của lớp.")
