from datetime import date, datetime, time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import tasks
from .models import (
    Attendance,
    AttendanceDayOverride,
    AttendanceSchedule,
    AttendanceTaskRun,
    EmailHistory,
    Student,
    Trainer,
)


class AttendanceEndpointTests(TestCase):
    def setUp(self):
        self.trainer = Trainer.objects.create(name="Trainer", employee_id="T1")
        self.user = get_user_model().objects.create_user(
            username="asha",
            password="pass",
        )
        self.student = Student.objects.create(
            name="Asha",
            email="asha@example.com",
            roll_number="S1",
            user=self.user,
            trainer=self.trainer,
        )
        self.client.force_login(self.user)

    @patch("StudentAttendance.views.timezone.localdate", return_value=date(2026, 12, 4))
    def test_student_marks_today_only_and_cannot_mark_twice(self, _localdate):
        url = reverse("mark_attendance")
        response = self.client.post(
            url,
            {"student_id": 9999, "date": "2020-01-01"},
        )
        self.assertEqual(response.status_code, 201)
        record = Attendance.objects.get()
        self.assertEqual(record.student, self.student)
        self.assertEqual(record.date, date(2026, 12, 4))
        self.assertEqual(record.trainer, self.trainer)
        self.assertEqual(self.client.post(url).status_code, 409)

    @patch("StudentAttendance.views.timezone.localdate", return_value=date(2026, 12, 5))
    def test_weekend_is_not_an_attendance_day_unless_overridden(self, _localdate):
        url = reverse("mark_attendance")
        self.assertEqual(self.client.post(url).status_code, 409)

        AttendanceDayOverride.objects.create(
            date=date(2026, 12, 5),
            attendance_expected=True,
            reason="Make-up class",
        )
        self.assertEqual(self.client.post(url).status_code, 201)


class StudentAuthenticationTests(TestCase):
    def test_registration_creates_student_profile_and_logs_student_in(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "asha.login",
                "first_name": "Asha",
                "last_name": "Patel",
                "email": "asha.register@example.com",
                "roll_number": "R-100",
                "password1": "StrongPass!4567",
                "password2": "StrongPass!4567",
            },
        )

        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(username="asha.login")
        student = Student.objects.get(user=user)
        self.assertEqual(student.name, "Asha Patel")
        self.assertEqual(student.email, "asha.register@example.com")
        self.assertEqual(student.roll_number, "R-100")
        self.assertTrue(student.is_active)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_login_authenticates_registered_student(self):
        user = get_user_model().objects.create_user(
            username="asha.login",
            password="StrongPass!4567",
        )
        Student.objects.create(
            user=user,
            name="Asha Patel",
            email="asha.login@example.com",
            roll_number="R-101",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "asha.login", "password": "StrongPass!4567"},
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)


class AttendanceNotificationTests(TestCase):
    def setUp(self):
        self.day = date(2026, 12, 4)
        self.trainer_a = Trainer.objects.create(
            name="Trainer A", employee_id="TA", email="trainer-a@example.com"
        )
        self.trainer_b = Trainer.objects.create(
            name="Trainer B", employee_id="TB", email="trainer-b@example.com"
        )

    @patch("StudentAttendance.tasks.send_email_notification.delay")
    def test_reminders_skip_present_and_inactive_students(self, send_email):
        present = Student.objects.create(name="Present", roll_number="1", trainer=self.trainer_a)
        absent = Student.objects.create(
            name="Absent",
            roll_number="2",
            email="absent@example.com",
            trainer=self.trainer_a,
        )
        Student.objects.create(name="No email", roll_number="3", trainer=self.trainer_a)
        Student.objects.create(
            name="Inactive",
            roll_number="4",
            email="inactive@example.com",
            trainer=self.trainer_a,
            is_active=False,
        )
        Attendance.objects.create(
            student=present,
            trainer=self.trainer_a,
            date=self.day,
            status="Present",
        )

        queued = tasks.send_daily_reminders.run(self.day.isoformat())

        self.assertEqual(queued, 1)
        send_email.assert_called_once()
        self.assertEqual(send_email.call_args.args[0], absent.email)

    @patch("StudentAttendance.tasks.send_email_notification.delay")
    def test_reports_group_active_absences_and_skip_empty_or_unassigned(self, send_email):
        a_absent = Student.objects.create(
            name="Ben", roll_number="1", trainer=self.trainer_a
        )
        Student.objects.create(name="Dev", roll_number="2", trainer=self.trainer_a)
        b_present = Student.objects.create(
            name="Esha", roll_number="3", trainer=self.trainer_b
        )
        unassigned = Student.objects.create(name="Hari", roll_number="4")
        Student.objects.create(
            name="Inactive", roll_number="5", trainer=self.trainer_b, is_active=False
        )
        Attendance.objects.create(
            student=b_present,
            trainer=self.trainer_b,
            date=self.day,
            status="Present",
        )
        Attendance.objects.create(
            student=unassigned,
            date=self.day,
            status="Present",
        )

        queued = tasks.send_daily_absent_reports.run(self.day.isoformat())

        self.assertEqual(queued, 1)
        send_email.assert_called_once()
        args, kwargs = send_email.call_args
        self.assertEqual(args[0], self.trainer_a.email)
        self.assertIn("2 total", args[3])
        self.assertIn(a_absent.name, args[3])
        self.assertIn("Dev", args[3])

    def test_report_time_must_follow_reminder_time(self):
        schedule = AttendanceSchedule(
            reminder_time=time(17, 0),
            report_time=time(9, 0),
        )
        with self.assertRaises(ValidationError):
            schedule.full_clean()

    @patch("StudentAttendance.tasks.send_daily_reminders.delay")
    @patch("StudentAttendance.tasks.timezone.localtime")
    def test_schedule_changes_are_used_by_the_next_beat_check(
        self, localtime, queue_reminders
    ):
        schedule = AttendanceSchedule.get_solo()
        schedule.reminder_time = time(10, 0)
        schedule.report_time = time(17, 0)
        schedule.save()
        localtime.return_value = datetime(
            2026,
            12,
            4,
            9,
            30,
            tzinfo=timezone.get_default_timezone(),
        )

        tasks.attendance_schedule_tick.run()
        queue_reminders.assert_not_called()

        schedule.reminder_time = time(9, 0)
        schedule.save()
        tasks.attendance_schedule_tick.run()
        tasks.attendance_schedule_tick.run()

        queue_reminders.assert_called_once_with("2026-12-04")
        self.assertEqual(
            AttendanceTaskRun.objects.filter(
                kind=AttendanceTaskRun.Kind.REMINDER,
                run_date=self.day,
            ).count(),
            1,
        )

    @patch("StudentAttendance.tasks.send_mail", return_value=1)
    def test_email_attempt_is_saved_as_sent(self, _send_mail):
        result = tasks.send_email_notification.apply(
            args=(
                "trainer@example.com",
                EmailHistory.NotificationType.TRAINER_REPORT,
                "Report",
                "Absent: Ben",
            )
        )

        self.assertTrue(result.successful())
        history = EmailHistory.objects.get()
        self.assertEqual(history.status, EmailHistory.Status.SENT)
        self.assertEqual(history.recipient, "trainer@example.com")

    @patch("StudentAttendance.tasks.send_mail", side_effect=OSError("SMTP unavailable"))
    def test_failed_email_retries_are_each_recorded(self, _send_mail):
        result = tasks.send_email_notification.apply(
            args=(
                "trainer@example.com",
                EmailHistory.NotificationType.TRAINER_REPORT,
                "Report",
                "Absent: Ben",
            )
        )

        self.assertFalse(result.successful())
        self.assertEqual(EmailHistory.objects.count(), 4)
        self.assertEqual(
            set(EmailHistory.objects.values_list("status", flat=True)),
            {EmailHistory.Status.FAILED},
        )
        self.assertTrue(
            all(
                "SMTP unavailable" in error
                for error in EmailHistory.objects.values_list("error_details", flat=True)
            )
        )

    @patch("StudentAttendance.tasks.send_mail")
    def test_reminder_is_skipped_if_attendance_is_marked_before_delivery(self, send_mail):
        student = Student.objects.create(
            name="Late marker",
            roll_number="late",
            email="late@example.com",
            trainer=self.trainer_a,
        )
        Attendance.objects.create(
            student=student,
            trainer=self.trainer_a,
            date=self.day,
            status="Present",
        )

        result = tasks.send_email_notification.apply(
            args=(
                student.email,
                EmailHistory.NotificationType.STUDENT_REMINDER,
                "Reminder",
                "Mark attendance",
            ),
            kwargs={"student_id": student.pk, "attendance_date": self.day.isoformat()},
        )

        self.assertTrue(result.successful())
        self.assertEqual(result.result, "skipped")
        send_mail.assert_not_called()
        self.assertFalse(EmailHistory.objects.exists())
