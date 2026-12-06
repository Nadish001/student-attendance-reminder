from django.contrib import admin
from .models import Attendance, Holiday, NotificationLog, Student, Trainer
# admin.site.register([Trainer, Holiday])
admin.site.register(Trainer)
admin.site.register(Holiday)

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "trainer", "is_active")
    list_filter = ("is_active", "trainer")
    search_fields = ("name", "email")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "date", "marked_by", "marked_at")
    list_filter = ("date",)


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "recipient_type", "recipient_name", "recipient_email",
                    "kind", "subject", "status")
    list_filter = ("status", "recipient_type", "kind", "for_date")
    search_fields = ("recipient_name", "recipient_email", "subject", "message", "error")
    readonly_fields = [f.name for f in NotificationLog._meta.fields]

    def has_add_permission(self, request):
        return False