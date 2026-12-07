from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.contrib.auth import authenticate,login,logout
from django.core.mail import send_mail
from django.conf import settings
from .models import Attendance, Holiday


def is_working_day(day):
    return not Holiday.objects.filter(date=day).exists()

# def homepage(request):
#     if request.method == 'POST':
#         return redirect(loginpage)
    
#     return render (request,'home.html')


def loginpage(request):
    if request.method =='POST':
        n1=request.POST.get('n1')
        p1=request.POST.get('p1')
        # print(n1,p1)
        user = authenticate(request,username=n1,password=p1)
        if user:
            login(request,user)
            messages.success(request,"user loggedIn successfully ")
            return redirect(mark_attendance)
        else:
            print("invalid creditential")
    return render(request,'loginpage.html')

def logoutpage(request):
    logout(request)
    messages.success(request,"user logged out successfully ")
    return redirect(loginpage)

@login_required
def mark_attendance(request):
    user, today = request.user, timezone.localdate()
    me = getattr(user, "student", None)
    trainer = getattr(user, "trainer", None)

    if request.method == "POST":
        # Who is being marked: a student only marks themselves, a trainer only their own students.
        student = None
        if me:
            student = me
        elif trainer and trainer.is_active:
            student_id = request.POST.get("student_id", "")
            student = trainer.students.filter(pk=student_id).first() if student_id.isdigit() else None

        if student is None:
            messages.error(request, "You cannot mark attendance for this student.")
        elif not student.is_active:
            messages.error(request, "Student is inactive.")
        elif not is_working_day(today):
            messages.error(request, "No attendance is expected today.")
        else:
            _, created = Attendance.objects.get_or_create(
                student=student, date=today, defaults={"marked_by": user})
            if created:
                messages.success(request, f"Attendance marked for {student.name}.")
            else:
                messages.error(request, f"Attendance already marked today for {student.name}.")
        return redirect("mark-attendance")

    # GET: show the page
    context = {"today": today, "student": me, "trainer": trainer}
    if me:
        context["already_marked"] = Attendance.objects.filter(student=me, date=today).exists()
    elif trainer:
        marked = set(Attendance.objects.filter(date=today).values_list("student_id", flat=True))
        context["students"] = [(s, s.pk in marked) for s in trainer.students.filter(is_active=True)]
    return render(request, "mark_attendance.html", context)