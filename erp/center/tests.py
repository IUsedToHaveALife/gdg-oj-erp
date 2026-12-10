from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.utils import timezone
from PIL import Image

from .models import (Attendance, BillingAdjustment, BillingMonth, Classroom, Enrollment, Lesson, Payment, Person,
                     TutorPayout, PARENT, STUDENT, TUTOR)
from .views import ledger


class CenterWorkflow(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin-test", password="admin-test-secret")
        self.client.force_login(self.admin)
        self.today = timezone.localdate()
        self.month = self.today.replace(day=1)
        self.period = self.today.strftime("%Y-%m")
        self.people = []
        for section, name, kind in [("parents", "Gia đình A", PARENT), ("tutors", "Gia sư A", TUTOR),
                                     ("students", "Học sinh A", STUDENT), ("students", "Học sinh B", STUDENT),
                                     ("tutors", "Gia sư B", TUTOR)]:
            data = {"name":name}
            if name == "Học sinh A":
                data["parents"] = [self.people[0].pk]
            self.assertEqual(self.client.post(f"/{section}/new/", data).status_code, 302)
            self.people.append(Person.objects.get(name=name, kind=kind))
        self.parent, self.tutor, self.a, self.b, self.other_tutor = self.people
        self.class_data = {"name":"Nhập môn", "rate":100000, "tutor":self.tutor.pk, "students":[self.a.pk,self.b.pk]}
        self.assertEqual(self.client.post("/classes/new/", self.class_data).status_code, 302)
        self.c = Classroom.objects.get()
        self.lesson_data = {"classroom":self.c.pk, "date":self.today, "start":"09:00", "end":"10:00"}
        self.assertEqual(self.client.post("/lessons/new/", self.lesson_data).status_code, 302)
        self.l = Lesson.objects.get()
        self.att_url = f"/attendance/{self.l.pk}/"
        self.mark_a, self.mark_b = list(self.l.marks.order_by("student_id"))

    def save_marks(self, first, second, version):
        return self.client.post(self.att_url, {"version":version, f"mark_{self.mark_a.pk}":first,
                                               f"mark_{self.mark_b.pk}":second})

    def login_as(self, p):
        account = User.objects.create_user("profile"+str(p.pk))
        p.user = account
        p.save()
        self.client.force_login(account)
        return account

    def test_student_contact_and_school_profile(self):
        student_url = f"/students/{self.a.pk}/"
        profile = {"name": "Nguyễn Gia Bảo", "phone": "000 681 2401", "email": "giabao14@gmail.example",
                   "birth_date": "2014-05-18", "school": "THCS Minh Tâm", "grade": 7, "parents": [self.parent.pk]}
        response = self.client.post(student_url, profile, follow=True)
        for value in (profile["name"], profile["phone"], profile["email"], "THCS Minh Tâm · Lớp 7"):
            self.assertContains(response, value)
        self.assertContains(self.client.get(student_url), profile["birth_date"])
        self.assertContains(self.client.post(student_url, {**profile, "birth_date": self.today + timedelta(days=1)}),
                            "Ngày sinh không thể sau ngày hôm nay.")
        self.assertNotContains(self.client.get(f"/parents/{self.parent.pk}/"), "Trường đang học")
        self.assertEqual(set(self.c.students.all()), {self.a, self.b})
        self.assertEqual(list(self.a.parents.all()), [self.parent])

    def test_tutor_and_class_details(self):
        tutor_url = f"/tutors/{self.tutor.pk}/"
        tutor = {"name": self.tutor.name, "school": "THPT Minh Tâm", "university": "Khoa học máy tính",
                 "achievements": "Huy chương lập trình"}
        self.assertContains(self.client.post(tutor_url, tutor, follow=True), tutor["university"])
        self.assertContains(self.client.get(tutor_url), tutor["achievements"])
        self.assertNotContains(self.client.get(f"/students/{self.a.pk}/"), "Đại học và ngành học")

        class_url = f"/classes/{self.c.pk}/"
        details = {"program": "A1", "teaching_format": "Nhóm", "description": "Thực hành C++ qua bài tập mảng."}
        page = self.client.post(f"{class_url}edit/", {**self.class_data, **details}, follow=True)
        self.assertContains(page, details["description"])
        listing = self.client.get("/classes/")
        self.assertContains(listing, '<span class="badge outline">A1</span>', html=True)
        self.assertContains(listing, "<small>Nhóm</small>", html=True)
        self.assertContains(self.client.get(f"{class_url}edit/"), details["description"])
        self.assertEqual(set(self.c.students.all()), {self.a, self.b})

    def test_portal_dashboard_announcements_and_calendar_follow_roles(self):
        self.assertContains(self.client.get("/"), "Lịch tất cả")
        self.assertContains(self.client.get("/?day=" + self.today.isoformat()), self.c.name)
        self.assertEqual(self.client.post("/announcements/new/", {"title": "Lịch họp nội bộ", "content": "Trao đổi kế hoạch."}).status_code, 302)
        self.assertContains(self.client.get("/"), "Lịch họp nội bộ")
        self.login_as(self.tutor)
        self.assertContains(self.client.get("/"), "Lịch họp nội bộ")
        self.assertEqual(self.client.post("/announcements/new/", {"title": "Không được tạo"}).status_code, 403)
        self.login_as(self.parent)
        self.assertNotContains(self.client.get("/"), "Lịch họp nội bộ")

    def test_inline_tutor_account_creation(self):
        data = {"name": "Gia sư mới", "email": "new-tutor@example.com", "password": "safe-test-password"}
        self.assertEqual(self.client.post("/tutors/provision/", data).status_code, 302)
        self.assertEqual(self.client.post("/tutors/provision/", data).status_code, 400)
        account = User.objects.get(username=data["email"])
        self.assertTrue(account.check_password(data["password"]))
        self.assertEqual(account.person.kind, TUTOR)

    def test_recurring_lessons_are_atomic_and_keep_their_tutor(self):
        tomorrow = self.today + timedelta(days=1)
        conflict = tomorrow + timedelta(weeks=1)
        data = {**self.lesson_data, "date": tomorrow, "repeat_weeks": 3}
        self.client.post("/lessons/new/", {**self.lesson_data, "date": conflict})
        self.assertContains(self.client.post("/lessons/new/", data), conflict.strftime("%d/%m/%Y"))
        self.assertFalse(Lesson.objects.filter(date=tomorrow).exists())
        self.assertEqual(self.client.post("/lessons/new/", {**data, "start": "10:00", "end": "11:00"}).status_code, 302)
        self.assertEqual(Lesson.objects.filter(start="10:00").count(), 3)
        self.save_marks("present", "absent", 0)
        self.client.post(f"/classes/{self.c.pk}/edit/", {**self.class_data, "tutor": self.other_tutor.pk, "tutor_fee": 65000})
        self.l.refresh_from_db()
        self.assertEqual(self.l.tutor, self.tutor)
        self.assertEqual(set(Lesson.objects.filter(date__gte=tomorrow).values_list("tutor_id", "tutor_fee")),
                         {(self.other_tutor.pk, 65000)})
        self.login_as(self.tutor)
        self.assertContains(self.client.get(self.att_url), self.tutor.name)
        self.assertNotContains(self.client.get("/lessons/"), self.other_tutor.name)

    def test_bulk_lessons_accept_multiple_weekly_slots_and_save_atomically(self):
        first = self.today + timedelta(days=1)
        second = first + timedelta(days=1)
        url = f"/lessons/bulk/?classroom={self.c.pk}"
        data = {
            "date_from": first, "date_to": second + timedelta(weeks=1), "slots-TOTAL_FORMS": 2, "slots-INITIAL_FORMS": 0,
            "slots-0-weekday": first.weekday(), "slots-0-start": "14:00", "slots-0-end": "15:00",
            "slots-1-weekday": second.weekday(), "slots-1-start": "09:00", "slots-1-end": "10:00",
        }
        self.assertEqual(self.client.post("/lessons/new/", {**self.lesson_data, "date": second}).status_code, 302)
        self.assertContains(self.client.post(url, data), "đã có buổi học")
        self.assertEqual(Lesson.objects.count(), 2)

        data.update({"slots-1-start": "16:00", "slots-1-end": "17:00"})
        response = self.client.post(url, data)
        self.assertRedirects(response, f"/classes/{self.c.pk}/?tab=sessions")
        sessions = list(Lesson.objects.filter(date__gte=first).exclude(start="09:00").order_by("date"))
        self.assertEqual([item.date for item in sessions], [first, second, first + timedelta(weeks=1), second + timedelta(weeks=1)])
        self.assertEqual([item.marks.count() for item in sessions], [2, 2, 2, 2])

    def test_tutor_avatars_can_be_uploaded_replaced_and_removed_by_authorized_users(self):
        def portrait(color):
            data = BytesIO()
            Image.new("RGB", (96, 64), color=color).save(data, "PNG")
            return SimpleUploadedFile("portrait.png", data.getvalue(), content_type="image/png")

        editor = f"/tutors/{self.tutor.pk}/"
        avatar_url = f"{editor}avatar/"
        self.assertContains(self.client.get(editor), 'enctype="multipart/form-data"')
        self.assertEqual(self.client.get(avatar_url).status_code, 404)
        self.assertEqual(self.client.post(editor, {"name": self.tutor.name, "avatar_upload": portrait("blue")}).status_code, 302)
        image = self.client.get(avatar_url)
        self.assertEqual(image["Content-Type"], "image/webp")
        self.assertEqual(Image.open(BytesIO(image.content)).size, (512, 512))
        invalid = SimpleUploadedFile("portrait.png", b"invalid", content_type="image/png")
        self.assertContains(self.client.post(editor, {"name": self.tutor.name, "avatar_upload": invalid}), "ảnh JPEG")
        self.assertEqual(self.client.get(avatar_url).content, image.content)

        self.login_as(self.other_tutor)
        self.assertEqual(self.client.get(avatar_url).status_code, 404)
        self.login_as(Person.objects.get(pk=self.tutor.pk))
        self.assertEqual(self.client.post("/profile/edit/", {"avatar_upload": portrait("red")}).status_code, 302)
        self.assertNotEqual(self.client.get(avatar_url).content, image.content)
        self.assertEqual(self.client.post("/profile/edit/", {"remove_avatar": "on"}).status_code, 302)
        self.assertEqual(self.client.get(avatar_url).status_code, 404)

    def test_closing_and_adjustment_preserve_the_original_roll(self):
        last_month = self.month - timedelta(days=1)
        period = last_month.strftime("%Y-%m")
        self.client.post("/lessons/new/", {**self.lesson_data, "date": last_month})
        lesson = Lesson.objects.get(date=last_month)
        url = f"/attendance/{lesson.pk}/"
        marks = list(lesson.marks.order_by("student_id"))
        data = {"version": 0, f"mark_{marks[0].pk}": "present", f"mark_{marks[1].pk}": "excused"}
        self.client.post(url, data)
        fees = f"/fees/?month={period}"
        self.assertContains(self.client.get(fees), "chưa xác nhận thù lao")
        self.client.post(f"/lessons/{lesson.pk}/edit/", {**self.lesson_data, "date": last_month, "tutor_fee": 60000})
        preview = self.client.get(fees).context["preview"]
        self.assertTrue(preview)
        lesson.refresh_from_db()
        self.client.post(url, {**data, "version": lesson.version})
        self.client.post("/fees/close/", {"month": period, "preview": preview, "confirm": "yes"})
        self.assertFalse(BillingMonth.objects.exists())
        preview = self.client.get(fees).context["preview"]
        self.client.post("/fees/close/", {"month": period, "preview": preview, "confirm": "yes"})
        self.assertEqual(BillingMonth.objects.get().closed_by, self.admin)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.assertEqual(self.client.post(f"/lessons/{lesson.pk}/edit/", {}).status_code, 403)
        correction = {"month": period, "sid": self.a.pk, "cid": self.c.pk, "amount": -30000,
                      "reason": "Miễn một phần học phí", "ref": str(uuid4())}
        self.client.post("/fees/adjust/", correction)
        self.client.post("/fees/adjust/", correction)
        self.assertEqual(BillingAdjustment.objects.count(), 1)
        self.assertContains(self.client.get(fees), "70.000 đ")
        self.assertEqual(lesson.marks.get(student=self.a).status, Attendance.PRESENT)
        self.assertContains(self.client.get(f"/salary/?month={period}"), "60.000 đ")
        payment = {"month": period, "sid": self.a.pk, "cid": self.c.pk, "amount": 50000,
                   "note": "Đã thu", "date": self.today, "ref": str(uuid4())}
        self.client.post("/fees/receive/", payment)
        refund = {**payment, "amount": 15000, "note": "Hoàn theo đối soát", "ref": str(uuid4())}
        self.client.post("/fees/refund/", refund)
        self.client.post("/fees/refund/", refund)
        self.client.post("/fees/refund/", {**refund, "amount": 36000, "ref": str(uuid4())})
        self.assertEqual(Payment.objects.filter(kind=Payment.REFUND).count(), 1)
        self.assertEqual(ledger(self.admin, last_month.replace(day=1))[0][self.a.pk, self.c.pk][4], 35000)
        payout = {"month": period, "tutor": self.tutor.pk, "amount": 45000,
                  "note": "Chi đợt một", "date": self.today, "ref": str(uuid4())}
        self.client.post("/salary/payout/", payout)
        self.client.post("/salary/payout/", payout)
        self.client.post("/salary/payout/", {**payout, "amount": 16000, "ref": str(uuid4())})
        self.assertEqual(TutorPayout.objects.count(), 1)
        self.assertContains(self.client.get(f"/accounting/?month={period}"), "-10.000 đ")
        self.assertContains(self.client.get(f"{fees}&export=csv"), "35000")

    def test_enrollment_fee_and_withdrawal_keep_history(self):
        enrollment = self.c.enrollments.get(student=self.a, left_on__isnull=True)
        url = f"/classes/{self.c.pk}/enroll/{enrollment.pk}/"
        self.assertEqual(self.client.post(url, {"rate": 55000}).status_code, 302)
        self.mark_a.refresh_from_db()
        self.l.refresh_from_db()
        self.assertEqual(self.mark_a.rate, 55000)
        self.save_marks("present", "present", self.l.version)
        tomorrow = self.today + timedelta(days=1)
        self.client.post("/lessons/new/", {**self.lesson_data, "date": tomorrow})
        self.assertEqual(self.client.post(url, {"action": "leave"}).status_code, 302)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.left_on, self.today)
        self.assertFalse(self.c.students.filter(pk=self.a.pk).exists())
        self.assertFalse(Lesson.objects.get(date=tomorrow).marks.filter(student=self.a).exists())
        self.assertEqual(ledger(self.admin, self.month)[0][self.a.pk, self.c.pk][3], 55000)
        self.assertContains(self.client.get(f"/classes/{self.c.pk}/?tab=history"), "Kết thúc ghi danh")
        self.assertContains(self.client.get(f"/classes/{self.c.pk}/?tab=students&state=left"), self.a.name)
        self.client.post(f"/classes/{self.c.pk}/enroll/", {"student": self.a.pk, "rate": 0})
        self.assertEqual(Enrollment.objects.filter(classroom=self.c, student=self.a).count(), 2)
        self.assertEqual(Lesson.objects.get(date=tomorrow).marks.get(student=self.a).rate, 0)

    def test_cancellation_releases_slot_but_keeps_session_history(self):
        response = self.client.post(f"{self.att_url}cancel/", {"reason": "Đổi lịch"}, follow=True)
        self.assertContains(response, "Đã hủy buổi học. Đổi lịch")
        self.assertEqual(self.l.marks.count(), 2)
        self.assertEqual(self.save_marks("present", "present", 1).status_code, 403)
        self.assertEqual(self.client.post("/lessons/new/", self.lesson_data).status_code, 302)
        self.assertEqual(Lesson.objects.count(), 2)
        self.assertContains(self.client.get("/lessons/?status=cancelled"), "Đã hủy")

    def test_profiles_and_parent_links_follow_role_scope(self):
        self.assertEqual(self.client.post(f"/parents/{self.parent.pk}/links/", {"children": [self.a.pk]}).status_code, 302)
        self.login_as(self.parent)
        self.assertContains(self.client.get(f"/students/{self.a.pk}/profile/"), "Lịch sử ghi danh")
        self.assertEqual(self.client.get(f"/students/{self.b.pk}/profile/").status_code, 404)
        self.assertEqual(self.client.get("/fees/?export=csv").status_code, 403)
        self.login_as(self.tutor)
        self.assertContains(self.client.get("/profile/", follow=True), self.tutor.name)
        self.assertEqual(self.client.post("/profile/edit/", {"email": "tutor@example.com"}).status_code, 302)
        self.assertEqual(self.client.get(f"/tutors/{self.other_tutor.pk}/profile/").status_code, 404)
        self.assertNotContains(self.client.get(f"/students/{self.a.pk}/profile/"), "Giao dịch học phí")

    def test_charge_payment_and_credit(self):
        self.assertEqual(self.save_marks("present", "absent", 0).status_code, 302)
        self.assertEqual(self.save_marks("excused", "", 0).status_code, 409)
        kwargs = {"sid":self.a.pk, "cid":self.c.pk, "amount":70000, "month":self.period,
                  "date":self.today, "ref":str(uuid4())}
        for _ in range(2):
            self.assertEqual(self.client.post("/fees/receive/", kwargs).status_code, 302)
        self.client.post("/fees/receive/", {**kwargs, "ref":str(uuid4())})
        self.assertEqual(Payment.objects.count(), 1)
        self.assertContains(self.client.get("/fees/"), "30.000 đ")
        self.assertEqual(self.client.post(f"/classes/{self.c.pk}/edit/", {**self.class_data, "rate":200000}).status_code, 302)
        self.l.refresh_from_db()
        self.assertEqual(self.l.rate, 100000)
        self.assertEqual(self.save_marks("excused", "absent", 1).status_code, 302)
        self.assertContains(self.client.get("/fees/"), "Dư 70.000 đ")
        charges, _ = ledger(self.admin, self.month)
        self.assertEqual(charges[self.b.pk,self.c.pk][2:], [1,100000,0])
        self.client.post("/lessons/new/", {**self.lesson_data, "start":"10:00", "end":"11:00"})
        second = Lesson.objects.exclude(pk=self.l.pk).get()
        self.assertEqual(second.rate, 200000)
        second.marks.update(status="present")
        charges, _ = ledger(self.admin, self.month)
        self.assertEqual(charges[self.b.pk,self.c.pk][2:], [2,300000,0])

    def test_schedule_collision_and_roster(self):
        self.assertContains(self.client.post("/lessons/new/", {**self.lesson_data, "start":"09:30"}), "đã có buổi học")
        self.assertEqual(Lesson.objects.count(), 1)
        tomorrow = self.today+timedelta(days=1)
        self.client.post("/lessons/new/", {**self.lesson_data, "date":tomorrow})
        future = Lesson.objects.get(date=tomorrow)
        self.assertEqual(self.client.post(f"/attendance/{future.pk}/", {}).status_code, 403)
        self.save_marks("present","",0)
        self.client.post(f"/classes/{self.c.pk}/edit/", {**self.class_data, "students":[self.b.pk], "rate":120000})
        self.assertEqual(list(future.marks.values_list("student_id",flat=True)), [self.b.pk])
        self.assertEqual(self.l.marks.count(), 2)
        future.refresh_from_db()
        self.assertEqual(future.rate, 120000)

    def test_parent_student_and_tutor_scopes(self):
        self.save_marks("present","absent",0)
        for person in (self.parent, self.a):
            self.login_as(person)
            for url in (self.att_url, "/fees/", "/students/", f"/classes/{self.c.pk}/"):
                response = self.client.get(url)
                self.assertContains(response, self.a.name)
                self.assertNotContains(response, self.b.name)
            for url in (self.att_url, "/fees/receive/", "/classes/new/", "/accounts/new/"):
                self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.login_as(self.other_tutor)
        self.assertEqual(self.client.get(self.att_url).status_code, 404)
        self.assertEqual(self.client.post(self.att_url, {}).status_code, 404)
        self.login_as(self.tutor)
        self.assertEqual(self.client.get("/fees/").status_code, 403)
        self.assertEqual(self.save_marks("excused","present",1).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.get("/fees/").status_code, 302)

    def test_account_creation_change_and_lock(self):
        data = {"username":"parent-user", "role":PARENT, "person":self.parent.pk, "active":"on",
                "password":"long-test-password"}
        self.assertContains(self.client.post("/accounts/new/", {**data, "person":self.a.pk}), "đúng với vai trò")
        self.assertEqual(self.client.post("/accounts/new/", data).status_code, 302)
        u = User.objects.get(username="parent-user")
        browser = Client()
        self.assertTrue(browser.login(username=u.username, password=data["password"]))
        self.assertEqual(browser.get("/fees/").status_code, 200)
        self.client.post(f"/accounts/{u.pk}/", {**data, "active":"", "password":""})
        self.assertEqual(browser.get("/fees/").status_code, 302)
        self.assertFalse(browser.login(username=u.username, password=data["password"]))
        self.assertContains(self.client.post(f"/accounts/{self.admin.pk}/",
            {"username":"admin-test", "role":"admin"}), "giữ quyền quản trị")
