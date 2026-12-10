from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .access import allow, lessons_for, marks_for
from .models import LessonContest, OJAccount, Person, STUDENT, TUTOR
from .oj import OJ_URL, OJError, OJNotVisible, fetch_contest, find_account, lesson_scores, save_snapshot


class AccountForm(forms.Form):
    username = forms.RegexField(r"^\w+\Z", label="Tên đăng nhập trên GDG OJ", max_length=150, required=False,
                                help_text="Để trống rồi lưu để gỡ liên kết.")
    previous = forms.CharField(required=False, widget=forms.HiddenInput)


@allow("admin")
@require_http_methods(["GET", "POST"])
def account(request, pk):
    student = get_object_or_404(Person, pk=pk, kind=STUDENT)
    existing = getattr(student, "oj_account", None)
    back = reverse("person_profile", args=["students", pk])
    form = AccountForm(request.POST if request.method == "POST" else None,
                       initial={"username": existing.username if existing else "",
                                "previous": existing.profile_id if existing else ""})
    if form.is_valid():
        try:
            username = form.cleaned_data["username"]
            identity = find_account(username) if username else None
            with transaction.atomic():
                current = OJAccount.objects.filter(student=student).first()
                if form.cleaned_data["previous"] != (str(current.profile_id) if current else ""):
                    raise OJError("Liên kết đã thay đổi. Hãy mở lại hồ sơ.")
                if identity:
                    OJAccount.objects.update_or_create(student=student, defaults={
                        "profile_id": identity[0], "username": identity[1]})
                elif current:
                    current.delete()
            messages.success(request, "Đã cập nhật liên kết tài khoản OJ.")
            return redirect(back)
        except IntegrityError:
            form.add_error("username", "Tài khoản OJ này đã liên kết với học sinh khác.")
        except OJError as error:
            form.add_error("username", str(error))
    return render(request, "edit.html", {"form": form, "back": back, "title": f"Tài khoản OJ · {student.name}"})


class ContestForm(forms.Form):
    key = forms.RegexField(r"^[a-z0-9]+\Z", max_length=20, label="Mã contest trên GDG OJ",
                           help_text="Ví dụ: gdgkhoidong")


@allow("admin", TUTOR)
@require_http_methods(["GET", "POST"])
def contest(request, pk):
    lessons = lessons_for(request.user)
    lesson = get_object_or_404(lessons.select_related("classroom"), pk=pk)
    links = lesson.oj_contests.all()
    action = request.POST.get("action")
    category = request.POST.get("category", LessonContest.Category.CLASSWORK)
    forms_by_category = {
        code: ContestForm(request.POST if action == "attach" and category == code else None,
                          auto_id=f"id_{code}_%s")
        for code in LessonContest.Category.values
    }
    error = ""
    if request.method == "POST":
        if lesson.cancelled_at:
            raise PermissionDenied
        link = None
        started = timezone.now()
        try:
            if action == "attach":
                form = forms_by_category.get(category)
                if form is None or not form.is_valid():
                    raise OJError("Kiểm tra lại mục và mã contest.")
                snapshot = fetch_contest(form.cleaned_data["key"], lesson.classroom_id)
            elif action in ("sync", "remove"):
                target = request.POST.get("previous", "")
                if not target.isascii() or not target.isdigit() or len(target) > 18:
                    raise OJError("Chưa chọn contest của buổi học.")
                link = get_object_or_404(links, pk=target)
                if action == "sync":
                    snapshot = fetch_contest(link.key, lesson.classroom_id)
            else:
                raise OJError("Thao tác không hợp lệ.")
            with transaction.atomic():
                get_object_or_404(lessons.select_for_update().filter(cancelled_at__isnull=True,
                                                                      classroom_id=lesson.classroom_id), pk=pk)
                if action == "attach":
                    data = snapshot[1]
                    if links.filter(category=category).filter(Q(key=data["key"]) | Q(contest_id=data["id"])).exists():
                        raise OJError("Contest này đã có trong mục đã chọn.")
                    save_snapshot(LessonContest(lesson=lesson, category=category, contest_id=data["id"],
                                                key=data["key"]), snapshot)
                else:
                    current = get_object_or_404(links.select_for_update(), pk=link.pk)
                    if action == "remove":
                        current.delete()
                    elif current.synced_at < snapshot[0]:
                        save_snapshot(current, snapshot)
            messages.success(request, {"attach": "Đã gắn contest.", "sync": "Đã đồng bộ bảng điểm.",
                                       "remove": "Đã gỡ contest."}[action])
            return redirect("lesson_oj", pk=pk)
        except OJNotVisible as exc:
            error = str(exc)
            if link:
                links.filter(pk=link.pk, synced_at__lt=started).update(
                    visible=False, scores={}, problems=[], synced_at=started)
        except OJError as exc:
            error = str(exc)
    marks = marks_for(request.user).filter(lesson=lesson).select_related("student__oj_account").order_by("student__name")
    groups = {code: {"code": code, "label": label, "form": forms_by_category[code], "contests": []}
              for code, label in LessonContest.Category.choices}
    for link in links.order_by("pk"):
        groups[link.category]["contests"].append((link, lesson_scores(link, marks)))
    return render(request, "lesson_oj.html", {"title": "Contest và điểm OJ", "lesson": lesson,
                  "groups": groups.values(), "error": error, "oj_url": OJ_URL})
