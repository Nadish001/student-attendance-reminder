from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import StudentRegistrationForm
from .models import Attendance, AttendanceDayOverride, Student


# def home(request):
#     return render(request, 'home.html')


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = StudentRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "registration/register.html", {"form": form})


class StudentLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = AuthenticationForm


class StudentLogoutView(LogoutView):
    next_page = "home"


def is_attendance_day(day):
    override = AttendanceDayOverride.objects.filter(date=day).first()
    if override is not None:
        return override.attendance_expected
    return day.weekday() < 5


@login_required
@require_POST
def mark_attendance(request):
    student = Student.objects.filter(user=request.user).first()
    if student is None or not student.is_active:
        return JsonResponse({"error": "An active student account is required."}, status=403)

    today = timezone.localdate()
    if not is_attendance_day(today):
        return JsonResponse({"error": "Attendance is not expected today."}, status=409)

    try:
        with transaction.atomic():
            Attendance.objects.create(
                student=student,
                trainer=student.trainer,
                date=today,
                status="Present",
            )
    except IntegrityError:
        if Attendance.objects.filter(student=student, date=today).exists():
            return JsonResponse(
                {"error": "Attendance has already been marked today."}, status=409
            )
        raise

    return JsonResponse({"status": "present", "date": today.isoformat()}, status=201)