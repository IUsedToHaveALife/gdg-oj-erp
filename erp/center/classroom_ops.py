from collections import defaultdict

from django.db.models import Q
from django.utils import timezone

from .models import Attendance, BillingMonth, ClassChange, Enrollment, Lesson


def record_change(classroom, actor, summary):
    ClassChange.objects.create(classroom=classroom, actor=actor, summary=summary)


def sync_enrollments(classroom, actor):
    current = {record.student_id: record for record in
               classroom.enrollments.filter(left_on__isnull=True).select_related("student")}
    students = {student.pk: student for student in classroom.students.all()}
    today = timezone.localdate()
    for pk in students.keys() - current.keys():
        Enrollment.objects.create(classroom=classroom, student=students[pk], joined_on=today)
        record_change(classroom, actor, f"Ghi danh {students[pk].name}.")
    for pk in current.keys() - students.keys():
        leave_enrollment(current[pk], actor)


def leave_enrollment(enrollment, actor):
    enrollment.left_on = timezone.localdate()
    enrollment.save(update_fields=["left_on"])
    enrollment.classroom.students.remove(enrollment.student)
    record_change(enrollment.classroom, actor, f"Kết thúc ghi danh của {enrollment.student.name}.")


def roster_rates(classroom):
    student_ids = set(classroom.students.values_list("pk", flat=True))
    overrides = dict(classroom.enrollments.filter(left_on__isnull=True).values_list("student_id", "rate"))
    return {pk: overrides.get(pk) for pk in student_ids}


def sync_roster(lesson):
    rates = roster_rates(lesson.classroom)
    student_ids = rates.keys()
    lesson.marks.exclude(student_id__in=student_ids).delete()
    existing = {mark.student_id: mark for mark in lesson.marks.all()}
    Attendance.objects.bulk_create([Attendance(lesson=lesson, student_id=pk, rate=rates[pk])
                                    for pk in student_ids - existing.keys()])
    changed = []
    for pk, mark in existing.items():
        if mark.rate != rates[pk]:
            mark.rate = rates[pk]
            changed.append(mark)
    Attendance.objects.bulk_update(changed, ["rate"])


def create_lessons(classroom, slots, topic=""):
    rates = roster_rates(classroom)
    lessons = Lesson.objects.bulk_create([
        Lesson(classroom=classroom, tutor=classroom.tutor, date=day, start=start, end=end, topic=topic,
               rate=classroom.rate, tutor_fee=classroom.tutor_fee)
        for day, start, end in slots
    ])
    Attendance.objects.bulk_create([
        Attendance(lesson=lesson, student_id=student, rate=rate)
        for lesson in lessons for student, rate in rates.items()
    ])
    return lessons


def schedule_issue(classroom, slots, lesson=None, excluded_ids=()):
    months = {day.replace(day=1) for day, _, _ in slots}
    if BillingMonth.objects.filter(pk__in=months).exists():
        return "date", "Có buổi thuộc kỳ học phí đã chốt."

    tutor_id = lesson.tutor_id if lesson else classroom.tutor_id
    proposed = defaultdict(list)
    for day, start, end in sorted(slots):
        if proposed[day] and proposed[day][-1][1] > start:
            return "start", f"Hai khung giờ trong loạt lịch bị trùng ({day:%d/%m/%Y})."
        proposed[day].append((start, end))
    occupied = Lesson.objects.filter(Q(classroom=classroom) | Q(tutor_id=tutor_id),
                                     date__in=proposed, cancelled_at__isnull=True)
    if lesson:
        occupied = occupied.exclude(pk=lesson.pk)
    occupied = occupied.exclude(pk__in=excluded_ids)
    for day, start, end in occupied.values_list("date", "start", "end"):
        if any(planned_start < end and start < planned_end for planned_start, planned_end in proposed[day]):
            return "start", f"Lớp hoặc gia sư đã có buổi học trong khung giờ này ({day:%d/%m/%Y})."
    return None


def sync_upcoming(classroom, snapshot_fields=(), roster_changed=False):
    for lesson in classroom.lessons.filter(date__gte=timezone.localdate(), roll_started=False, cancelled_at__isnull=True):
        if roster_changed:
            sync_roster(lesson)
        for field in snapshot_fields:
            setattr(lesson, field, getattr(classroom, field))
        lesson.version += 1
        lesson.save(update_fields=["version", *snapshot_fields])
