from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models

User = get_user_model()


class Trainer(models.Model):
    user = models.OneToOneField(User, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    trainer = models.ForeignKey(Trainer, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="students")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Attendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    date = models.DateField()
    marked_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)  # student's or trainer's login
    marked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # one record per student per day, whoever marks it
        constraints = [models.UniqueConstraint(fields=["student", "date"], name="one_attendance_per_day")]

    def __str__(self):
        return f"{self.student} {self.date}"


class Holiday(models.Model):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f"{self.date} {self.name}".strip()


class NotificationSettings(models.Model):
    """Single row, edited by the admin."""
    reminder_time = models.TimeField(default=time(16, 0))
    report_time = models.TimeField(default=time(18, 0))
    admin_email = models.EmailField(blank=True, help_text="Receives students who have no trainer.")

    class Meta:
        verbose_name_plural = "Notification settings"

    def clean(self):
        if self.report_time <= self.reminder_time:
            raise ValidationError({"report_time": "Report time must be later than the reminder time."})

    def save(self, *args, **kwargs):
        from .tasks import sync_schedule    # imported here to avoid a circular import
        self.pk = 1                         # keep it a single row
        self.clean()
        super().save(*args, **kwargs)
        sync_schedule(self)                 # creates/updates the Celery Beat entries

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]

    def __str__(self):
        return f"Reminder {self.reminder_time:%H:%M}, report {self.report_time:%H:%M}"


class NotificationLog(models.Model):
    RECIPIENT_TYPES = [("student", "Student"), ("trainer", "Trainer"), ("admin", "Admin")]
    KINDS = [("reminder", "Reminder"), ("report", "Report")]
    STATUSES = [("sent", "Sent"), ("failed", "Failed")]

    recipient_type = models.CharField(max_length=10, choices=RECIPIENT_TYPES)
    recipient_name = models.CharField(max_length=120)
    recipient_email = models.EmailField()
    kind = models.CharField(max_length=10, choices=KINDS)
    subject = models.CharField(max_length=255)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=STATUSES)
    error = models.TextField(blank=True)
    for_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} to {self.recipient_email} ({self.status})"