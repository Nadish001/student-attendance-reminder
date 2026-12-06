from django.apps import AppConfig


class AttendanceConfig(AppConfig):
    name = "Attendance"

    def ready(self):
        from . import signals  # noqa: F401