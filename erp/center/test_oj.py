from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Attendance, Classroom, Lesson, LessonContest, OJAccount, Person, STUDENT, TUTOR
from .oj import OJError, OJNotVisible, sync_linked_contests


class ContestWorkflow(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin")
        self.tutor = Person.objects.create(kind=TUTOR, name="Gia sư", user=User.objects.create_user("tutor"))
        room = Classroom.objects.create(name="Lớp A", tutor=self.tutor, rate=0)
        self.lesson = Lesson.objects.create(classroom=room, tutor=self.tutor, date=date.today(),
                                           start="09:00", end="10:00", rate=0)
        self.student = Person.objects.create(kind=STUDENT, name="Học sinh A")
        self.second = Person.objects.create(kind=STUDENT, name="Học sinh B")
        for person in (self.student, self.second):
            Attendance.objects.create(lesson=self.lesson, student=person)
        self.url = f"/lessons/{self.lesson.pk}/oj/"
        self.client.force_login(self.admin)
        self.account_url = f"/students/{self.student.pk}/oj/"
        self.result = {"id": 8, "key": "demo", "name": "Contest A", "visible": True,
                       "problems": ["Bài 1", "Bài 2"],
                       "results": [{"user_id": 17, "score": 100, "is_disqualified": False,
                                    "problems": [{"attempts": 3, "points": 100}, {"attempts": 0, "points": None}]}]}

    @patch("center.oj.read_object")
    def test_accounts_and_permissions(self, read):
        read.return_value = {"username": "demo", "id": 17}
        post = {"username": "demo", "previous": ""}
        self.assertEqual(self.client.post(self.account_url, post).status_code, 302)
        self.assertContains(self.client.post(f"/students/{self.second.pk}/oj/", post), "đã liên kết với học sinh khác")
        self.assertContains(self.client.post(self.account_url, {"previous": ""}), "đã thay đổi")
        self.client.force_login(self.tutor.user)
        self.assertEqual(self.client.post(self.account_url, post).status_code, 403)
        self.assertContains(self.client.get(self.url), "Gắn contest")
        other = User.objects.create_user("other")
        Person.objects.create(kind=TUTOR, user=other, name="Gia sư B")
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url, {"action": "attach", "key": "demo"}).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.account_url, {"previous": "17", "username": ""}).status_code, 302)
        self.assertFalse(OJAccount.objects.exists())

    @patch("center.oj.read_object")
    def test_multiple_contests_by_category(self, read):
        ids = {"demo": 8, "next": 9}

        def contest_data(path, classroom_id):
            key = path.rsplit("/", 1)[1]
            return {**self.result, "id": ids[key], "key": key, "name": f"Contest {key}"}

        read.side_effect = contest_data
        self.client.force_login(self.tutor.user)
        for category, key in [("classwork", "demo"), ("classwork", "next"),
                              ("homework", "demo"), ("other", "next")]:
            self.assertEqual(self.client.post(self.url, {"action": "attach", "category": category,
                                                        "key": key}).status_code, 302)
        links = self.lesson.oj_contests
        self.assertEqual(links.count(), 4)
        duplicate = self.client.post(self.url, {"action": "attach", "category": "homework", "key": "demo"})
        self.assertContains(duplicate, "đã có trong mục")
        self.assertContains(duplicate, "Bài tập về nhà")
        self.assertContains(duplicate, "Gỡ contest", count=4)
        self.assertEqual([len(group["contests"]) for group in duplicate.context["groups"]], [2, 1, 1])
        target = links.get(category="homework")
        original_times = list(links.exclude(pk=target.pk).order_by("pk").values_list("synced_at", flat=True))
        self.client.post(self.url, {"action": "sync", "previous": target.pk})
        self.assertGreater(links.get(pk=target.pk).synced_at, target.synced_at)
        self.assertEqual(list(links.exclude(pk=target.pk).order_by("pk").values_list("synced_at", flat=True)), original_times)
        self.client.post(self.url, {"action": "remove", "previous": target.pk})
        self.assertEqual(links.count(), 3)
        self.assertTrue(links.filter(category="classwork", key="demo").exists())
        self.assertFalse(links.filter(pk=target.pk).exists())

    @patch("center.oj.read_object")
    def test_rejudge_roster_and_retry(self, read):
        OJAccount.objects.create(student=self.student, username="demo", profile_id=17)
        OJAccount.objects.create(student=self.second, username="other", profile_id=21)
        read.return_value = self.result
        self.client.force_login(self.tutor.user)
        self.assertEqual(self.client.post(self.url, {"action": "attach", "previous": "", "key": "demo"}).status_code, 302)
        link = LessonContest.objects.get()
        self.assertEqual(link.scores["17"]["total"], 100)
        self.assertEqual(link.scores["21"], None)
        self.assertContains(self.client.get(self.url), "Chưa tham gia")
        self.assertContains(self.client.get(self.url), "Chưa nộp")
        self.assertContains(self.client.get(self.url), "3 lượt nộp")
        self.result["results"][0]["score"] = 0
        self.result["results"][0]["problems"][0]["points"] = 0
        sync_linked_contests()
        link.refresh_from_db()
        self.assertEqual(link.scores["17"]["total"], 0)
        self.assertContains(self.client.get(self.url), "0 điểm · 3 lượt nộp")
        stamp = link.synced_at
        post = {"action": "sync", "previous": str(link.pk)}
        read.side_effect = OJError("Mất kết nối")
        self.assertContains(self.client.post(self.url, post), "Mất kết nối")
        link.refresh_from_db()
        self.assertEqual(link.synced_at, stamp)
        read.side_effect = None
        self.result["results"][0]["score"] = 75
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, post).status_code, 302)
        link.refresh_from_db()
        self.assertEqual(link.scores["17"]["total"], 75)
        self.assertEqual(LessonContest.objects.count(), 1)
        read.side_effect = OJNotVisible("Contest riêng tư")
        sync_linked_contests()
        link.refresh_from_db()
        self.assertFalse(link.visible)
        self.assertEqual(link.scores, {})
        self.assertContains(self.client.get(self.url), "chưa công bố")
        self.client.post(self.url, {"action": "remove", "previous": str(link.pk)})
        self.assertFalse(LessonContest.objects.exists())
