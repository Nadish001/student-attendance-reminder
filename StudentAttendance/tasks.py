from datetime import date

from celery import shared_task
from django.core.mail import send_mail
from django.db import IntegrityError
from django.utils import timezone

from .models import (
    Attendance,
    AttendanceDayOverride,
    AttendanceSchedule,
    AttendanceTaskRun,
    EmailHistory,
    Student,
)


def _is_attendance_day(day):
    override = AttendanceDayOverride.objects.filter(date=day).first()
    if override is not None:
        return override.attendance_expected
    return day.weekday() < 5


def _queue_once(kind, day, task):
    try:
        _, created = AttendanceTaskRun.objects.get_or_create(kind=kind, run_date=day)
    except IntegrityError:
        if AttendanceTaskRun.objects.filter(kind=kind, run_date=day).exists():
            return
        raise
    if not created:
        return

    try:
        task.delay(day.isoformat())
    except Exception:
        AttendanceTaskRun.objects.filter(kind=kind, run_date=day).delete()
        raise


@shared_task
def attendance_schedule_tick():
    now = timezone.localtime()
    today = now.date()
    if not _is_attendance_day(today):
        return

    schedule = AttendanceSchedule.get_solo()
    if now.time() >= schedule.reminder_time:
        _queue_once(AttendanceTaskRun.Kind.REMINDER, today, send_daily_reminders)
    if now.time() >= schedule.report_time:
        _queue_once(AttendanceTaskRun.Kind.REPORT, today, send_daily_absent_reports)


@shared_task
def send_daily_reminders(day_value=None):
    day = date.fromisoformat(day_value) if day_value else timezone.localdate()
    if not _is_attendance_day(day):
        return 0

    students = Student.objects.filter(is_active=True).exclude(
        attendance_records__date=day,
        attendance_records__status="Present",
    )
    queued = 0
    for student in students.only("id", "name", "email").iterator():
        if not student.email:
            continue
        subject = "Reminder: mark today's attendance"
        message = (
            f"Hello {student.name},\n\n"
            "Our records show that you have not marked attendance for today. "
            "Please sign in to the institute application and mark it."
        )
        send_email_notification.delay(
            student.email,
            EmailHistory.NotificationType.STUDENT_REMINDER,
            subject,
            message,
            student_id=student.id,
            attendance_date=day.isoformat(),
        )
        queued += 1
    return queued


@shared_task
def send_daily_absent_reports(day_value=None):
    day = date.fromisoformat(day_value) if day_value else timezone.localdate()
    if not _is_attendance_day(day):
        return 0

    absent_students = (
        Student.objects.filter(is_active=True, trainer__isnull=False)
        .exclude(
            attendance_records__date=day,
            attendance_records__status="Present",
        )
        .select_related("trainer")
        .order_by("trainer__name", "name")
    )
    by_trainer = {}
    for student in absent_students.iterator():
        by_trainer.setdefault(student.trainer, []).append(student.name)

    queued = 0
    for trainer, names in by_trainer.items():
        if not trainer.email:
            continue
        absent_list = "\n".join(f"- {name}" for name in names)
        subject = f"Daily attendance report for {day.isoformat()}"
        message = (
            f"Absent students for {day.isoformat()} ({len(names)} total):\n\n"
            f"{absent_list}"
        )
        send_email_notification.delay(
            trainer.email,
            EmailHistory.NotificationType.TRAINER_REPORT,
            subject,
            message,
        )
        queued += 1
    return queued


@shared_task(bind=True, max_retries=3)
def send_email_notification(
    self,
    recipient,
    notification_type,
    subject,
    message,
    student_id=None,
    attendance_date=None,
):
    if notification_type == EmailHistory.NotificationType.STUDENT_REMINDER:
        student = Student.objects.filter(pk=student_id, is_active=True).first()
        if (
            student is None
            or not student.email
            or Attendance.objects.filter(
                student=student,
                date=attendance_date,
                status="Present",
            ).exists()
        ):
            return "skipped"
        recipient = student.email

    history = EmailHistory.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        subject=subject,
        message=message,
        status=EmailHistory.Status.FAILED,
        error_details="Email attempt did not complete.",
    )
    try:
        sent_count = send_mail(subject, message, None, [recipient], fail_silently=False)
        if sent_count != 1:
            raise RuntimeError(
                f"Email backend reported {sent_count} messages sent; expected 1."
            )
    except Exception as exc:
        history.error_details = str(exc)
        history.save(update_fields=("error_details",))
        raise self.retry(exc=exc, countdown=60)

    history.status = EmailHistory.Status.SENT
    history.error_details = ""
    history.save(update_fields=("status", "error_details"))
    return history.pk