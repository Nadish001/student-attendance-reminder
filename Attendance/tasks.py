from datetime import date

from celery import shared_task
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone

from .models import NotificationLog, NotificationSettings, Student
from .views import is_working_day


def absent_students(day):
    """Active students with no attendance for `day`, read from the DB right now."""
    return (Student.objects.filter(is_active=True)
            .exclude(attendance__date=day)
            .select_related("trainer"))


# ---------------------------------------------------------------- send ONE email
@shared_task(bind=True, max_retries=3)
def send_notification_email(self, recipient_type, name, email, kind, subject, message,
                            for_date, student_id=None):
    day = date.fromisoformat(for_date)

    # Never send the same email twice for the same day (beat fired twice, or time changed).
    if NotificationLog.objects.filter(recipient_email=email, recipient_type=recipient_type,
                                      kind=kind, for_date=day, status="sent").exists():
        return "duplicate"

    # A reminder that was waiting (queue / retry) is dropped if the student marked meanwhile.
    if kind == "reminder" and not absent_students(day).filter(pk=student_id).exists():
        return "skipped"

    log = NotificationLog(recipient_type=recipient_type, recipient_name=name, recipient_email=email,
                          kind=kind, subject=subject, message=message, for_date=day)
    try:
        send_mail(subject, message, None, [email])
    except Exception as exc:
        log.status, log.error = "failed", f"{type(exc).__name__}: {exc}"
        log.save()
        raise self.retry(exc=exc, countdown=60 * 2 ** self.request.retries)   # 60s, 120s, 240s
    log.status = "sent"
    log.save()
    return "sent"


# ---------------------------------------------------------------- reminder (Beat)
@shared_task
def daily_attendance_check():
    today = timezone.localdate()
    if not is_working_day(today):
        return "non-working day"

    queued = 0
    for s in absent_students(today).exclude(email=""):        # no email -> skipped safely
        send_notification_email.delay(
            "student", s.name, s.email, "reminder",
            f"Reminder: mark your attendance for {today:%d %b %Y}",
            f"Hi {s.name},\n\nYou have not marked your attendance today ({today:%A, %d %B %Y}).\n"
            f"Please mark it before your trainer receives the absence report.\n",
            today.isoformat(), s.pk)
        queued += 1
    return f"{queued} reminders queued"


# ---------------------------------------------------------------- report (Beat)
@shared_task
def daily_attendance_report():
    today = timezone.localdate()
    if not is_working_day(today):
        return "non-working day"

    by_trainer, unassigned = {}, []
    for s in absent_students(today).order_by("name"):
        t = s.trainer
        if t and t.is_active and t.email:
            by_trainer.setdefault(t, []).append(s)
        else:
            unassigned.append(s)          # no trainer / inactive trainer / trainer without email -> admin

    queued = 0
    for trainer, students in by_trainer.items():          # trainers with no absentees never appear
        names = "\n".join(f"  {i}. {s.name}" for i, s in enumerate(students, 1))
        send_notification_email.delay(
            "trainer", trainer.name, trainer.email, "report",
            f"Absence report {today:%Y-%m-%d}: {len(students)} absent",
            f"Hello {trainer.name},\n\nAbsent on {today:%A, %d %B %Y}:\n{names}\n\nTotal: {len(students)}\n",
            today.isoformat())
        queued += 1

    if unassigned:
        admin_email = NotificationSettings.load().admin_email
        emails = [admin_email] if admin_email else list(
            get_user_model().objects.filter(is_superuser=True).exclude(email="").values_list("email", flat=True))
        names = "\n".join(f"  {i}. {s.name}" for i, s in enumerate(unassigned, 1))
        for email in emails:
            send_notification_email.delay(
                "admin", "Admin", email, "report",
                f"Absence report {today:%Y-%m-%d}: {len(unassigned)} without a trainer",
                f"Absent students with no trainer on {today:%A, %d %B %Y}:\n{names}\n\nTotal: {len(unassigned)}\n",
                today.isoformat())
            queued += 1
    return f"{queued} report emails queued"



from django.conf import settings
from django_celery_beat.models import CrontabSchedule, PeriodicTask


def sync_schedule(cfg):
    """Mirror the admin's times into the Celery Beat schedule."""
    jobs = (("attendance-reminder", "Attendance.tasks.daily_attendance_check", cfg.reminder_time),
            ("attendance-report", "Attendance.tasks.daily_attendance_report", cfg.report_time))
    for name, task, t in jobs:
        cron, _ = CrontabSchedule.objects.get_or_create(
            minute=str(t.minute), hour=str(t.hour), day_of_week="*", day_of_month="*",
            month_of_year="*", timezone=settings.TIME_ZONE)
        PeriodicTask.objects.update_or_create(
            name=name, defaults={"task": task, "crontab": cron, "enabled": True})