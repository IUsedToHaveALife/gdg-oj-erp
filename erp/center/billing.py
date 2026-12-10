from datetime import date
from json import dumps

from django.db.models import Count, F, Sum
from django.db.models.functions import Coalesce
from django.http import Http404
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .access import students_for
from .models import Attendance, BillingAdjustment, BillingMonth, Lesson, Payment


def billing_period(value):
    try:
        return date.fromisoformat(value + "-01")
    except (ValueError, TypeError):
        raise Http404("Tháng không hợp lệ")


def month_lessons(month):
    return Lesson.objects.filter(date__year=month.year, date__month=month.month, cancelled_at__isnull=True)


def completed_lessons(month):
    return month_lessons(month).filter(date__lte=timezone.localdate(), marks__isnull=False).exclude(marks__status="").distinct()


def is_closed(day):
    return BillingMonth.objects.filter(pk=day.replace(day=1)).exists()


def ledger(user, month, student_id=None, as_of=None):
    students = students_for(user)
    if student_id is not None:
        students = students.filter(pk=student_id)
    charges = Attendance.objects.filter(
        student__in=students, status__in=Attendance.BILLABLE, lesson__in=month_lessons(month),
    )
    if as_of is not None:
        charges = charges.filter(lesson__date__lte=as_of)
    charges = charges.values("student_id", "student__name", cid=F("lesson__classroom_id"), cname=F("lesson__classroom__name"))
    charges = charges.annotate(sessions=Count("pk"), total=Sum(Coalesce("rate", "lesson__rate"))).order_by()
    result = {(c["student_id"], c["cid"]): [c["student__name"], c["cname"], c["sessions"], c["total"], 0]
              for c in charges}
    adjustments = BillingAdjustment.objects.filter(student__in=students, period_id=month).select_related("student", "classroom")
    for change in adjustments:
        row = result.setdefault((change.student_id, change.classroom_id), [change.student.name, change.classroom.name, 0, 0, 0])
        row[3] += change.amount
    receipts = Payment.objects.filter(student__in=students, month=month).select_related("student", "classroom")
    for receipt in receipts:
        row = result.setdefault((receipt.student_id, receipt.classroom_id), [receipt.student.name, receipt.classroom.name, 0, 0, 0])
        row[4] += receipt.signed_amount
    return result, receipts


def closing_preview(month):
    lessons = month_lessons(month)
    not_ready = lessons.filter(marks__status=Attendance.PENDING).distinct().count()
    empty = lessons.filter(marks__isnull=True).count()
    if month >= timezone.localdate().replace(day=1):
        return "Chỉ có thể chốt sau khi tháng kết thúc.", ""
    if not lessons.exists():
        return "Tháng này chưa có buổi học để đối soát.", ""
    if not_ready or empty:
        return f"Còn {not_ready + empty} buổi thiếu danh sách hoặc lượt điểm danh.", ""
    missing_fees = lessons.filter(tutor_fee__isnull=True).count()
    if missing_fees:
        return f"Còn {missing_fees} buổi chưa xác nhận thù lao gia sư.", ""

    lesson_state = list(lessons.order_by("pk").values_list("pk", "version", "rate", "tutor_fee", "tutor_id"))
    marks = Attendance.objects.filter(lesson__in=lessons).order_by("pk")
    mark_state = list(marks.values_list("lesson_id", "student_id", "status", "rate"))
    receipt_state = list(Payment.objects.filter(month=month).order_by("pk").values_list("pk", "kind", "amount"))
    preview = dumps([month.isoformat(), lesson_state, mark_state, receipt_state])
    return "", salted_hmac("gdg-erp.billing-close", preview, algorithm="sha256").hexdigest()
