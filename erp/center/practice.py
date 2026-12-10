from collections import defaultdict
from calendar import Calendar, monthrange
import json
import os
from urllib.request import Request, urlopen
from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode

from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .access import allow, students_for
from .models import Attendance, Classroom, Lesson, LessonContest, MonthlyFeedback, Person, BillingMonth, PARENT, STUDENT, TUTOR
from .billing import ledger
from .oj import OJError, read_object


def activity_pages(profile_id, classroom, contest_ids, start):
    params = {}
    if start:
        params["since"] = timezone.make_aware(datetime.combine(start, time.min)).isoformat()
    if classroom:
        params["ids"] = ",".join(map(str, contest_ids))
    cursor = 0
    while True:
        params["after"] = cursor
        page = read_object(f"/api/erp/classes/{classroom}/activity/{profile_id}?" + urlencode(params),
                           classroom or None)
        try:
            if (page["profile"] != profile_id or type(page["more"]) is not bool
                    or not isinstance(page["members"], dict) or not isinstance(page["rows"], list)):
                raise ValueError
            members = {}
            for key, problems in page["members"].items():
                if int(key) not in contest_ids or not isinstance(problems, list) or any(type(p) is not int for p in problems):
                    raise ValueError
                members[int(key)] = problems
            events = []
            for pk, stamp, problem, contest, solved in page["rows"]:
                if (type(pk) is not int or pk <= cursor or type(problem) is not int or type(solved) is not bool
                        or contest is not None and type(contest) is not int):
                    raise ValueError
                moment = timezone.localtime(datetime.fromisoformat(stamp))
                events.append((pk, moment, problem, contest, solved))
                cursor = pk
            if page["more"] and not events:
                raise ValueError
        except (TypeError, KeyError, ValueError, OverflowError) as error:
            raise OJError("Dữ liệu luyện bài chưa đầy đủ.") from error
        yield members, events
        if not page["more"]:
            return


def student_activity(student, account, start, today):
    roster = Attendance.objects.filter(student=student, lesson__cancelled_at__isnull=True)
    lessons = roster.filter(lesson__date__lte=today)
    if start:
        lessons = lessons.filter(lesson__date__gte=start)
    slots = defaultdict(list)
    for day, begin, end in lessons.exclude(status__in=[Attendance.ABSENT, Attendance.EXCUSED]).values_list(
            "lesson__date", "lesson__start", "lesson__end"):
        slots[day].append((begin, end))
    assignments = defaultdict(list)
    groups = defaultdict(set)
    for room, contest, category, day in LessonContest.objects.filter(
            lesson__marks__in=roster, lesson__date__lte=today).values_list(
            "lesson__classroom_id", "contest_id", "category", "lesson__date"):
        assignments[contest].append((day, category))
        groups[room].add(contest)

    events = {}
    for _, rows in activity_pages(account.profile_id, 0, (), start):
        events.update((row[0], row) for row in rows)
    problem_assignments = defaultdict(set)
    readable = set()
    for room, contest_ids in groups.items():
        ids = sorted(contest_ids)
        for offset in range(0, len(ids), 100):
            for members, rows in activity_pages(account.profile_id, room, ids[offset:offset + 100], start):
                readable.update(members)
                for contest, problems in members.items():
                    for problem in problems:
                        problem_assignments[problem].update(assignments[contest])
                events.update((row[0], row) for row in rows)

    homework_dates = {}
    for problem, links in problem_assignments.items():
        dates = [day for day, category in links if category == "homework" and (not start or start <= day)]
        if dates:
            homework_dates[problem] = min(dates)
    homework_done = set()
    activity = []
    for _, moment, problem, contest, solved in events.values():
        day = moment.date()
        if day > today or start and day < start:
            continue
        if solved and problem in homework_dates and day >= homework_dates[problem]:
            homework_done.add(problem)
        if contest in assignments:
            categories = {category for _, category in assignments[contest]}
        else:
            categories = {category for assigned, category in problem_assignments[problem] if assigned <= day}
        if not categories:
            in_class = any(begin <= moment.time() < end for begin, end in slots[day])
            categories = {"classwork" if in_class else "independent"}
        activity.append((day, problem, solved, categories))
    partial = bool(assignments.keys() - readable)
    homework_progress = (len(homework_done), len(homework_dates)) if homework_dates and not partial else None
    return activity, partial, homework_progress


def chart(activity, period, start, today, included):
    totals, buckets, days = {}, defaultdict(dict), set()
    first = start or min((row[0] for row in activity), default=today).replace(day=1)
    grouping = period
    if period == "custom":
        span = (today - first).days + 1
        grouping = "day" if span <= 14 else "month" if span <= 84 else "all"
    for day, problem, solved, categories in activity:
        if categories.isdisjoint(included):
            continue
        days.add(day)
        key = day
        if grouping == "month":
            key = max(first, day - timedelta(days=day.weekday()))
        elif grouping == "all":
            key = max(first, day.replace(day=1))
        buckets[key][problem] = buckets[key].get(problem, False) or solved
        totals[problem] = totals.get(problem, False) or solved
    bars = []
    last = first + timedelta(days=6) if period == "week" else today
    day = first
    while day <= last:
        if grouping == "all":
            following = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
            label = day.strftime("%m/%y")
        elif grouping == "month":
            following = day + timedelta(days=7 - day.weekday())
            label = f"{day.day}–{min(today, following - timedelta(days=1)).day}"
            if period == "custom":
                label = day.strftime("%d/%m")
        else:
            following = day + timedelta(days=1)
            label = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")[day.weekday()]
            if period == "custom":
                label = day.strftime("%d/%m")
        values = buckets[day]
        bars.append({"label": label, "date": day, "future": day > today, "total": len(values),
                     "solved": sum(values.values())})
        day = following
    peak = max(1, max(b["total"] for b in bars))
    for bar in bars:
        bar["height"] = round(100 * bar["total"] / peak)
        bar["green"] = round(100 * bar["solved"] / bar["total"]) if bar["total"] else 0
    return {"bars": bars, "days": len(days), "total": len(totals), "solved": sum(totals.values()),
            "first": first, "weekly_columns": period == "custom" and grouping == "month"}


def current_classes(student, today):
    rows = student.enrollments.filter(classroom__state=Classroom.ACTIVE, joined_on__lte=today).select_related(
        "classroom").order_by("classroom__name", "classroom_id", "joined_on")
    classes = {}
    for row in rows:
        item = classes.setdefault(row.classroom_id, {"name": row.classroom.name, "days": 0, "end": None,
                                                     "current": False})
        end = min(row.left_on or today, today)
        start = max(row.joined_on, item["end"] + timedelta(days=1)) if item["end"] else row.joined_on
        item["days"] += max(0, (end - start).days + 1)
        item["end"] = max(end, item["end"] or end)
        item["current"] |= row.left_on is None
    return [item for item in classes.values() if item["current"]]


def monthly_attendance(student, selected, today):
    try:
        month = date.fromisoformat(selected + "-01")
    except ValueError:
        month = today.replace(day=1)
    last_day = monthrange(month.year, month.month)[1]
    marks = student.marks.filter(lesson__date__range=(month, month.replace(day=last_day))).select_related(
        "lesson__classroom").order_by("lesson__date", "lesson__start", "pk")
    sessions = []
    by_day = defaultdict(list)
    scheduled = present = absent = 0
    now = timezone.localtime()
    for mark in marks:
        lesson = mark.lesson
        label = mark.get_status_display()
        tone = "outline"
        if lesson.cancelled_at:
            label = "Đã hủy"
        else:
            scheduled += 1
            if mark.status == Attendance.PRESENT:
                present += 1
                tone = "good"
            elif mark.status in (Attendance.EXCUSED, Attendance.ABSENT):
                absent += 1
                tone = "warn"
            elif (lesson.date, lesson.start) > (today, now.time()):
                label = "Sắp học"
        session = {"lesson": lesson, "label": label, "tone": tone}
        sessions.append(session)
        by_day[lesson.date.day].append(session)
    weeks = [[(day, by_day.get(day, ())) for day in week]
             for week in Calendar().monthdayscalendar(month.year, month.month)]
    return {"month": month, "sessions": sessions, "weeks": weeks, "scheduled": scheduled,
            "present": present, "absent": absent}


def report_fees(user, student):
    today = timezone.localdate()
    months = {day.replace(day=1) for day in student.marks.filter(
        lesson__cancelled_at__isnull=True, lesson__date__lte=today
    ).values_list("lesson__date", flat=True)}
    months.update(student.payment_set.values_list("month", flat=True))
    months.update(student.billingadjustment_set.values_list("period_id", flat=True))
    closed_months = set(BillingMonth.objects.filter(pk__in=months).values_list("pk", flat=True))
    closed, pending = [], []
    for month in sorted(months, reverse=True):
        entries, _ = ledger(user, month, student_id=student.pk,
                            as_of=None if month in closed_months else today)
        for _, classroom, count, total, paid in entries.values():
            row = {"month": month, "classroom": classroom, "count": count, "total": total, "paid": paid,
                   "due": max(0, total - paid), "credit": max(0, paid - total)}
            (closed if month in closed_months else pending).append(row)
    amounts = {key: sum(row[key] for row in closed) for key in ("total", "paid", "due", "credit")}
    amounts.update(closed=closed, pending=pending)
    return amounts


@never_cache
@allow("admin", PARENT, STUDENT)
def report(request, pk):
    student = get_object_or_404(students_for(request.user), pk=pk)
    today = timezone.localdate()
    periods = {"week": "Tuần này", "month": "Tháng này", "all": "Toàn bộ", "custom": "Tùy chọn"}
    period = request.GET.get("period", "week")
    if period not in periods:
        period = "week"
    monday = today - timedelta(days=today.weekday())
    start = {"week": monday, "month": today.replace(day=1), "all": None, "custom": monday}[period]
    end = today
    homework = request.GET.get("homework", "0" if "filters" in request.GET else "1") == "1"
    classwork = request.GET.get("classwork") == "1"
    included = {"independent"}
    if homework:
        included.add("homework")
    if classwork:
        included.add("classwork")
    context = {"student": student, "title": "Báo cáo học tập", "period": period, "periods": periods,
               "today": today, "homework": homework, "classwork": classwork, "classes": current_classes(student, today)}
    context["attendance"] = monthly_attendance(student, request.GET.get("attendance_month", today.strftime("%Y-%m")), today)
    classrooms = Classroom.objects.filter(
        state=Classroom.ACTIVE, enrollments__student=student,
        enrollments__left_on__isnull=True, enrollments__joined_on__lte=today,
    ).distinct()
    tutor_classes = defaultdict(set)
    for classroom in classrooms:
        tutor_classes[classroom.tutor_id].add(classroom.name)
    context["tutors"] = list(Person.objects.filter(kind=TUTOR, pk__in=tutor_classes))
    for tutor in context["tutors"]:
        tutor.report_classes = sorted(tutor_classes[tutor.pk])
        tutor.report_achievements = [line.strip() for line in tutor.achievements.splitlines() if line.strip()]
    context["fees"] = report_fees(request.user, student)
    now = timezone.localtime()
    context["next_lesson"] = Lesson.objects.filter(
        marks__student=student, marks__status=Attendance.PENDING, cancelled_at__isnull=True,
    ).filter(Q(date__gt=today) | Q(date=today, start__gt=now.time())).order_by("date", "start", "pk").first()
    if period == "custom":
        context["from_date"] = request.GET.get("from", monday.isoformat())
        context["to_date"] = request.GET.get("to", today.isoformat())
        try:
            start, end = date.fromisoformat(context["from_date"]), date.fromisoformat(context["to_date"])
            if not start <= end <= today:
                raise ValueError
        except ValueError:
            context["message"] = "Hãy chọn đủ hai ngày. Ngày kết thúc phải từ ngày bắt đầu đến hôm nay."
            end = today
    context["end"] = end
    context["feedback_month"] = end.replace(day=1)
    feedback = list(student.monthly_feedback.filter(month=end.replace(day=1)).select_related("author__person").order_by("pk"))
    context["feedback"] = sorted(feedback, key=lambda item: not item.achievement)
    context["has_summary"] = any(item.achievement for item in feedback)
    if "message" in context:
        return render(request, "practice.html", context)
    account = getattr(student, "oj_account", None)
    if not account:
        context["message"] = "Học sinh chưa liên kết tài khoản luyện bài."
    else:
        try:
            rows, context["partial"], context["homework_progress"] = student_activity(student, account, start, end)
            context.update(chart(rows, period, start, end, included))
            context["unsolved"] = context["total"] - context["solved"]
        except OJError:
            context["message"] = "Chưa tải được lịch sử luyện bài. Vui lòng thử lại sau."
    return render(request, "practice.html", context)


@allow("admin", TUTOR)
def feedback_edit(request, pk):
    student = get_object_or_404(students_for(request.user), pk=pk)
    today = timezone.localdate()
    data = request.POST if request.method == "POST" else request.GET
    try:
        month = date.fromisoformat(data.get("month", today.strftime("%Y-%m")) + "-01")
        if month > today:
            raise ValueError
    except ValueError:
        return render(request, "feedback_edit.html", {"student": student, "error": "Tháng nhận xét chưa hợp lệ."}, status=400)
    record = MonthlyFeedback.objects.filter(student=student, author=request.user, month=month)
    previous = record.first()
    tutor = data.get("tutor_note", previous.tutor_note if previous else "").strip()
    ai = data.get("ai_note", previous.ai_note if previous else "").strip()
    summary = {key: data.get(key, getattr(previous, key, "")).strip()
               for key in ("achievement", "difficulty", "next_step")}
    error = ""
    saved = False
    if request.method == "POST":
        if data.get("action") == "generate":
            model = os.environ.get("GDG_FEEDBACK_MODEL")
            account = getattr(student, "oj_account", None)
            if not model:
                error = "Chưa cấu hình mô hình AI cục bộ. Bạn vẫn có thể công bố nhận xét của mình."
            elif not account:
                error = "Học sinh chưa liên kết tài khoản luyện bài."
            else:
                try:
                    end = min(today, (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))
                    rows, partial, _ = student_activity(student, account, month, end)
                    facts = {}
                    for kind in ("classwork", "homework", "independent"):
                        stats = chart(rows, "month", month, end, {kind})
                        facts[kind] = {key: stats[key] for key in ("days", "solved", "total")}
                    prompt = ("Viết tối đa 2 câu tiếng Việt cho phụ huynh, dựa đúng số liệu tháng. "
                              "classwork là trên lớp, homework là về nhà, independent là tự làm thêm. "
                              "days là số ngày luyện, solved/total là bài đúng/bài đã thử. "
                              "Không cộng các nhóm, không suy đoán thái độ. " + json.dumps(facts))
                    if partial:
                        prompt += " Dữ liệu chưa đủ, hãy nêu rõ."
                    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
                    with urlopen(Request("http://127.0.0.1:11434/api/generate", data=payload,
                                         headers={"Content-Type": "application/json"}), timeout=60) as response:
                        ai = json.load(response)["response"].strip()[:2000]
                except (OJError, OSError, ValueError, KeyError, AttributeError):
                    error = "Chưa tạo được nhận xét AI. Vui lòng thử lại."
        elif data.get("action") == "publish":
            if max(len(ai), len(tutor)) > 2000:
                error = "Mỗi nhận xét tối đa 2.000 ký tự."
            elif any(len(value) > 240 for value in summary.values()):
                error = "Mỗi dòng nhận xét nhanh tối đa 240 ký tự."
            elif any(summary.values()) and not all(summary.values()):
                error = "Hãy điền đủ ba dòng để công bố nhận xét nhanh."
            elif tutor or ai or all(summary.values()):
                MonthlyFeedback.objects.update_or_create(student=student, author=request.user, month=month,
                                                        defaults={"tutor_note": tutor, "ai_note": ai, **summary})
                saved = True
            else:
                error = "Hãy nhập nội dung trước khi công bố."
    return render(request, "feedback_edit.html", {"student": student, "month": month, "tutor_note": tutor,
                  "ai_note": ai, **summary, "error": error, "saved": saved, "title": "Nhận xét học tập"})
