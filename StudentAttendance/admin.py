from django.contrib import admin
from .models import (
    Attendance,
    AttendanceDayOverride,
    AttendanceSchedule,
    EmailHistory,
    Student,
    Trainer,
)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "roll_number", "email", "trainer", "is_active", "user")
    list_filter = ("is_active", "trainer")
    search_fields = ("name", "roll_number", "email")


@admin.register(Trainer)
class TrainerAdmin(admin.ModelAdmin):
    search_fields = ("name", "employee_id", "email")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "trainer", "date", "status")
    list_filter = ("date", "status", "trainer")
    search_fields = ("student__name", "student__roll_number", "trainer__name")


@admin.register(AttendanceSchedule)
class AttendanceScheduleAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not AttendanceSchedule.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AttendanceDayOverride)
class AttendanceDayOverrideAdmin(admin.ModelAdmin):
    list_display = ("date", "attendance_expected", "reason")
    list_filter = ("attendance_expected",)
    search_fields = ("reason",)


@admin.register(EmailHistory)
class EmailHistoryAdmin(admin.ModelAdmin):
    list_display = ("attempted_at", "recipient", "notification_type", "status")
    list_filter = ("notification_type", "status", "attempted_at")
    search_fields = ("recipient", "subject", "message", "error_details")
    readonly_fields = (
        "recipient",
        "notification_type",
        "subject",
        "message",
        "status",
        "error_details",
        "attempted_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False