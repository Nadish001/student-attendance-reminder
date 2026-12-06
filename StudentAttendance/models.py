from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Student(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, blank=True, null=True)
    roll_number = models.CharField(max_length=20, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="attendance_student",
        null=True,
        blank=True,
    )
    trainer = models.ForeignKey(
        "Trainer",
        on_delete=models.SET_NULL,
        related_name="students",
        null=True,
        blank=True,
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Trainer(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, blank=True, null=True)
    employee_id = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class Attendance(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="attendance_records"
    )
    trainer = models.ForeignKey(
        Trainer,
        on_delete=models.SET_NULL,
        related_name="attendance_records",
        null=True,
        blank=True,
    )
    date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=[("Present", "Present"), ("Absent", "Absent")],
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("student", "date"),
                name="unique_student_attendance_per_day",
            )
        ]

    def __str__(self):
        return f"{self.student.name} - {self.date} - {self.status}"


class AttendanceSchedule(models.Model):
    reminder_time = models.TimeField(default="09:00")
    report_time = models.TimeField(default="17:00")

    def clean(self):
        super().clean()
        if self.reminder_time and self.report_time and self.report_time <= self.reminder_time:
            raise ValidationError(
                {"report_time": "Report time must be later than reminder time."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        self.pk = 1
        return super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        schedule, _ = cls.objects.get_or_create(
            pk=1,
            defaults={"reminder_time": "09:00", "report_time": "17:00"},
        )
        return schedule

    def __str__(self):
        return "Attendance notification schedule"


class AttendanceDayOverride(models.Model):
    date = models.DateField(unique=True)
    attendance_expected = models.BooleanField(default=False)
    reason = models.CharField(max_length=200, blank=True)

    def __str__(self):
        kind = "class day" if self.attendance_expected else "holiday"
        return f"{self.date}: {kind}"


class AttendanceTaskRun(models.Model):
    class Kind(models.TextChoices):
        REMINDER = "reminder", "Daily reminder"
        REPORT = "report", "Daily report"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    run_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("kind", "run_date"),
                name="unique_daily_attendance_task_run",
            )
        ]


class EmailHistory(models.Model):
    class NotificationType(models.TextChoices):
        STUDENT_REMINDER = "student_reminder", "Student reminder"
        TRAINER_REPORT = "trainer_report", "Trainer absent report"

    class Status(models.TextChoices):
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    recipient = models.EmailField()
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
    )
    subject = models.CharField(max_length=255)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices)
    error_details = models.TextField(blank=True)
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-attempted_at",)

    def __str__(self):
        return (
            f"{self.get_notification_type_display()} to {self.recipient} "
            f"({self.status})"
        )
