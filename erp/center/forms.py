from datetime import timedelta

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.validators import URLValidator
from django.db.models import Q
from django.utils import timezone

from .access import ROLES
from .avatar import TutorAvatarForm
from .classroom_ops import schedule_issue
from .models import Announcement, Classroom, Enrollment, Lesson, Person, PARENT, STUDENT, TUTOR


class PersonForm(TutorAvatarForm):
    class Meta:
        model = Person
        fields = ["name", "phone", "email", "birth_date", "school", "grade", "parents", "university", "achievements",
                  "avatar_upload", "remove_avatar"]
        widgets = {"birth_date": forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}),
                   "parents": forms.CheckboxSelectMultiple, "achievements": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.kind = kind
        if kind == STUDENT:
            self.fields["parents"].queryset = Person.objects.filter(kind=PARENT)
        else:
            for field in ("birth_date", "grade", "parents"):
                del self.fields[field]
        if kind == TUTOR:
            self.fields["school"].label = "Trường THPT"
        else:
            del self.fields["university"]
            del self.fields["achievements"]
            self.fields.pop("avatar_upload", None)
            self.fields.pop("remove_avatar", None)
        if kind == PARENT:
            del self.fields["school"]

    def clean_birth_date(self):
        birth_date = self.cleaned_data["birth_date"]
        if birth_date and birth_date > timezone.localdate():
            raise forms.ValidationError("Ngày sinh không thể sau ngày hôm nay.")
        return birth_date


class TutorContactForm(TutorAvatarForm):
    class Meta:
        model = Person
        fields = ["phone", "email", "avatar_upload", "remove_avatar"]


class TutorProvisionForm(forms.Form):
    name = forms.CharField(label="Họ và tên", max_length=120, widget=forms.TextInput(attrs={"placeholder": "Họ & Tên..."}))
    email = forms.EmailField(label="Email", max_length=150, widget=forms.EmailInput(attrs={"placeholder": "Email..."}))
    password = forms.CharField(label="Mật khẩu tạm", strip=False, widget=forms.PasswordInput(
        attrs={"placeholder": "Mật khẩu tạm...", "autocomplete": "new-password"}))

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Email này đã được dùng để đăng nhập.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password


class ParentLinksForm(forms.Form):
    children = forms.ModelMultipleChoiceField(label="Học sinh liên kết", queryset=Person.objects.filter(kind=STUDENT),
                                              required=False, widget=forms.CheckboxSelectMultiple)


class ClassroomForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ["name", "program", "teaching_format", "description", "tutor", "rate", "tutor_fee", "end_date", "students"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4}), "students": forms.CheckboxSelectMultiple,
                   "end_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def clean(self):
        data = super().clean()
        tutor = data.get("tutor")
        if self.instance.pk and tutor and tutor.pk != self.instance.tutor_id:
            other = Lesson.objects.filter(tutor=tutor, cancelled_at__isnull=True).exclude(classroom=self.instance)
            for lesson in self.instance.lessons.filter(date__gte=timezone.localdate(), roll_started=False, cancelled_at__isnull=True):
                if other.filter(date=lesson.date, start__lt=lesson.end, end__gt=lesson.start).exists():
                    self.add_error("tutor", "Gia sư đã có lịch trùng với một buổi của lớp.")
                    break
        if self.instance.pk and self.instance.state != Classroom.ACTIVE and "students" in self.changed_data and "students" in data:
            added = data["students"].exclude(pk__in=self.instance.students.all())
            if added.exists():
                self.add_error("students", "Chỉ ghi danh thêm cho lớp đang hoạt động.")
        return data


class AnnouncementForm(forms.ModelForm):
    link = forms.URLField(label="Đường dẫn", required=False, validators=[URLValidator(schemes=["http", "https"])])

    class Meta:
        model = Announcement
        fields = ["title", "content", "link"]
        widgets = {"content": forms.Textarea(attrs={"rows": 4})}


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ["student", "rate"]
        labels = {"student": "Học sinh"}
        help_texts = {"rate": "Để trống để dùng học phí mặc định của lớp. Nhập 0 để miễn học phí."}

    def __init__(self, *args, classroom, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Person.objects.filter(kind=STUDENT)
        if self.instance.pk:
            self.fields["student"].disabled = True
        else:
            self.fields["student"].queryset = self.fields["student"].queryset.exclude(pk__in=classroom.students.all())


class LessonForm(forms.ModelForm):
    repeat_weeks = forms.IntegerField(label="Số tuần", initial=1, min_value=1, max_value=16, required=False,
                                      help_text="Mỗi tuần tạo một buổi cùng thứ và khung giờ, tính từ ngày đã chọn.")

    class Meta:
        model = Lesson
        fields = ["classroom", "date", "start", "end", "topic", "tutor_fee", "repeat_weeks"]
        labels = {"tutor_fee": "Thù lao gia sư của buổi (đồng)"}
        widgets = {"topic": forms.Textarea(attrs={"rows": 3}), "date": forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}),
                   "start": forms.TimeInput(format="%H:%M", attrs={"type":"time"}),
                   "end": forms.TimeInput(format="%H:%M", attrs={"type":"time"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            del self.fields["repeat_weeks"]
            self.fields["classroom"].disabled = True
            if self.instance.roll_started or self.instance.marks.exclude(status="").exists():
                for field in ("date", "start", "end"):
                    self.fields[field].disabled = True
        else:
            del self.fields["tutor_fee"]
            self.fields["classroom"].queryset = Classroom.objects.filter(state=Classroom.ACTIVE)
            self.fields["repeat_weeks"].widget = forms.HiddenInput()

    def clean(self):
        data = super().clean()
        classroom, day, start, end = (data.get(k) for k in ("classroom", "date", "start", "end"))
        if not all((classroom, day, start, end)):
            return data
        if start >= end:
            self.add_error("end", "Giờ kết thúc phải sau giờ bắt đầu.")
            return data
        try:
            self.dates = [day + timedelta(weeks=i) for i in range(data.get("repeat_weeks") or 1)]
        except OverflowError:
            self.add_error("date", "Ngày lặp vượt quá phạm vi hợp lệ.")
            return data
        self.slots = [(day, start, end) for day in self.dates]
        issue = schedule_issue(classroom, self.slots, self.instance if self.instance.pk else None)
        if issue:
            self.add_error(*issue)
        return data


class BulkLessonsForm(forms.Form):
    classroom = forms.ModelChoiceField(label="Lớp", queryset=Classroom.objects.filter(state=Classroom.ACTIVE))
    date_from = forms.DateField(label="Từ ngày", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    date_to = forms.DateField(label="Đến ngày", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    topic = forms.CharField(label="Nội dung buổi học", required=False, max_length=180)

    def clean(self):
        data = super().clean()
        if "date_from" in data and "date_to" in data and data["date_to"] < data["date_from"]:
            self.add_error("date_to", "Ngày kết thúc phải từ ngày bắt đầu trở đi.")
        return data

    def scheduled_slots(self, weekly_slots):
        start_date = self.cleaned_data["date_from"]
        days = (self.cleaned_data["date_to"] - start_date).days + 1
        slots = []
        for slot in weekly_slots:
            first = (slot["weekday"] - start_date.weekday()) % 7
            for offset in range(first, days, 7):
                slots.append((start_date + timedelta(days=offset), slot["start"], slot["end"]))
                if len(slots) > 1000:
                    raise forms.ValidationError("Tối đa 1.000 buổi mỗi lần tạo lịch.")
        if not slots:
            raise forms.ValidationError("Không có ngày nào khớp với lịch tuần trong khoảng đã chọn.")
        issue = schedule_issue(self.cleaned_data["classroom"], slots)
        if issue:
            raise forms.ValidationError(issue[1])
        return sorted(slots)


class ScheduledLessonChoice(forms.ModelMultipleChoiceField):
    def label_from_instance(self, lesson):
        return f"{lesson.date:%d/%m/%Y} · {lesson.start:%H:%M}–{lesson.end:%H:%M}"


class ChangeLessonsForm(forms.Form):
    lessons = ScheduledLessonChoice(label="Chọn các buổi sắp học", queryset=Lesson.objects.none(),
                                    widget=forms.CheckboxSelectMultiple)
    action = forms.ChoiceField(label="Thao tác", choices=[("edit", "Cập nhật lịch / nội dung"), ("cancel", "Hủy các buổi đã chọn")])
    start = forms.TimeField(label="Giờ bắt đầu mới", required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    end = forms.TimeField(label="Giờ kết thúc mới", required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    topic = forms.CharField(label="Nội dung mới", required=False, max_length=180,
                            widget=forms.Textarea(attrs={"rows": 3}))
    reason = forms.CharField(label="Lý do hủy", required=False, max_length=160)

    def clean(self):
        data = super().clean()
        if data.get("action") == "cancel":
            if not data.get("reason"):
                self.add_error("reason", "Nhập lý do hủy.")
        elif bool(data.get("start")) != bool(data.get("end")):
            self.add_error("end", "Nhập đủ giờ bắt đầu và kết thúc.")
        elif data.get("start") and data["start"] >= data["end"]:
            self.add_error("end", "Giờ kết thúc phải sau giờ bắt đầu.")
        elif not data.get("start") and not data.get("topic"):
            self.add_error(None, "Nhập giờ học mới hoặc nội dung mới.")
        return data


class WeeklySlotForm(forms.Form):
    weekday = forms.TypedChoiceField(label="Thứ", coerce=int, choices=tuple(enumerate(
        ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"))))
    start = forms.TimeField(label="Bắt đầu", widget=forms.TimeInput(attrs={"type": "time"}))
    end = forms.TimeField(label="Kết thúc", widget=forms.TimeInput(attrs={"type": "time"}))

    def clean(self):
        data = super().clean()
        if "start" in data and "end" in data and data["start"] >= data["end"]:
            self.add_error("end", "Giờ kết thúc phải sau giờ bắt đầu.")
        return data


WeeklySlots = forms.formset_factory(WeeklySlotForm, extra=0, min_num=1, validate_min=True, can_delete=True)


class AccountForm(forms.Form):
    username = forms.CharField(label="Tên đăng nhập", max_length=150, validators=User._meta.get_field("username").validators)
    role = forms.ChoiceField(label="Vai trò", choices=ROLES.items())
    person = forms.ModelChoiceField(label="Hồ sơ liên kết", queryset=Person.objects.none(), required=False,
                                    help_text="Chọn hồ sơ đúng vai trò. Quản trị viên để trống mục này.")
    password = forms.CharField(label="Mật khẩu", strip=False, widget=forms.PasswordInput, required=False,
                               help_text="Ít nhất 10 ký tự. Khi sửa, để trống để giữ mật khẩu hiện tại.")
    active = forms.BooleanField(label="Cho phép đăng nhập", required=False, initial=True)

    def __init__(self, *args, account, actor, **kwargs):
        self.account, self.actor = account, actor
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = Person.objects.filter(Q(user=None) | Q(user_id=account.pk))

    def clean(self):
        data = super().clean()
        name, kind, person = (data.get(key) for key in ("username", "role", "person"))
        if User.objects.exclude(pk=self.account.pk).filter(username=name).exists():
            self.add_error("username", "Tên đăng nhập đã được sử dụng.")
        if kind == "admin" and person:
            self.add_error("person", "Tài khoản quản trị không gắn hồ sơ cá nhân.")
        if kind and kind != "admin" and (not person or person.kind != kind):
            self.add_error("person", "Cần chọn hồ sơ đúng với vai trò.")
        if self.account.pk == self.actor.pk and (kind != "admin" or not data.get("active")):
            self.add_error("active", "Bạn cần giữ quyền quản trị và quyền đăng nhập cho tài khoản đang dùng.")
        password = data.get("password")
        if password:
            try:
                validate_password(password)
            except forms.ValidationError as error:
                self.add_error("password", error)
        elif not self.account.pk:
            self.add_error("password", "Nhập mật khẩu cho tài khoản mới.")
        return data
