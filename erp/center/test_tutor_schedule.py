from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from .models import Attendance, Classroom, Lesson, Person


class TutorScheduleTests(TestCase):
    def setUp(self):
        self.tutor = Person.objects.create(kind="tutor", name="Tutor", user=User.objects.create_user("tutor"))
        self.room = Classroom.objects.create(name="My class", tutor=self.tutor, rate=100000, tutor_fee=60000)
        self.child = Person.objects.create(kind="student", name="Child")
        self.room.students.add(self.child)
        self.other = Classroom.objects.create(name="Other class", tutor=Person.objects.create(kind="tutor"), rate=0)
        self.day = timezone.localdate() + timedelta(days=3)
        self.client.force_login(self.tutor.user)

    def test_create_edit_and_permission_boundaries(self):
        data = {"classroom": self.room.pk, "date": self.day.isoformat(), "start": "09:00", "end": "10:00", "topic": "Loops"}
        self.assertEqual(self.client.post("/lessons/new/", data).status_code, 302)
        lesson = self.room.lessons.get()
        self.assertEqual(lesson.marks.get().student, self.child)
        self.assertEqual((lesson.rate, lesson.tutor_fee), (100000, 60000))
        data.update(topic="Conditions", tutor_fee=1, rate=1)
        self.assertEqual(self.client.post(f"/lessons/{lesson.pk}/edit/", data).status_code, 302)
        lesson.refresh_from_db()
        self.assertEqual((lesson.topic, lesson.tutor_fee, lesson.rate), ("Conditions", 60000, 100000))
        self.client.post("/lessons/new/", {**data, "classroom": self.other.pk})
        self.assertFalse(self.other.lessons.exists())
        self.assertEqual(self.client.post(f"/classes/{self.room.pk}/enroll/", {}).status_code, 403)
        self.assertEqual(self.client.get("/students/new/").status_code, 403)
        self.assertEqual(self.client.get(f"/classes/{self.other.pk}/schedule/edit/").status_code, 404)
        self.assertContains(self.client.get(f"/classes/{self.room.pk}/"), "Quản lý lịch học")

    def test_weekly_schedule_batch_conflict_and_cancel(self):
        payload = {"classroom":self.room.pk, "date_from":self.day.isoformat(),
                   "date_to":(self.day+timedelta(days=7)).isoformat(), "topic":"Practice",
                   "slots-TOTAL_FORMS":1, "slots-INITIAL_FORMS":0,
                   "slots-0-weekday":self.day.weekday(), "slots-0-start":"09:00", "slots-0-end":"10:00"}
        self.assertEqual(self.client.post("/lessons/bulk/",payload).status_code,302)
        lessons = list(self.room.lessons.all())
        self.assertEqual(len(lessons),2)
        url=f"/classes/{self.room.pk}/schedule/edit/"
        edit={"lessons":[s.pk for s in lessons],"action":"edit","start":"11:00","end":"12:00","topic":"New content"}
        self.assertEqual(self.client.post(url,edit).status_code,302)
        self.assertEqual(self.room.lessons.filter(topic="New content").count(),2)
        blocker=Lesson.objects.create(classroom=self.other,tutor=self.tutor,date=self.day,start="13:00",end="14:00",rate=0)
        self.assertContains(self.client.post(url,{**edit,"start":"13:00","end":"14:00"}),"đã có buổi học")
        self.assertEqual(self.room.lessons.filter(start="11:00").count(),2)
        Attendance.objects.filter(lesson=lessons[0]).update(status="present")
        self.client.post(url,{"lessons":[s.pk for s in lessons],"action":"cancel","reason":"Holiday"})
        self.assertFalse(self.room.lessons.filter(cancelled_at__isnull=False).exists())
        self.assertEqual(self.client.post(f"/attendance/{lessons[1].pk}/cancel/",{"reason":"Holiday"}).status_code,302)
        self.assertTrue(self.room.lessons.get(pk=lessons[1].pk).cancelled_at)
