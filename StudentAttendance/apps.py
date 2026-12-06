from importlib import import_module

from django.apps import AppConfig


class StudentattendanceConfig(AppConfig):
    name = "StudentAttendance"

    def ready(self):
        import_module(".signals", package=self.name)
