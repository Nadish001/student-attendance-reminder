from django.contrib.auth.models import User
from django.utils import timezone

from Attendance.models import Attendance, Student, Trainer

today = timezone.localdate()


def make_user(username):
    u, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@example.com"})
    if created:
        u.set_password("pass1234")
        u.save()
    return u


def make_trainer(name):
    u = make_user(name.lower().replace(" ", ""))
    t, _ = Trainer.objects.get_or_create(user=u, defaults={"name": name, "email": u.email})
    return t


def make_student(name, trainer=None, marked=False, active=True):
    u = make_user(name.lower())
    s, _ = Student.objects.update_or_create(
        user=u, defaults={"name": name, "email": u.email, "trainer": trainer, "is_active": active})
    if marked:
        Attendance.objects.get_or_create(student=s, date=today, defaults={"marked_by": u})
    return s


a, b, c = make_trainer("Trainer A"), make_trainer("Trainer B"), make_trainer("Trainer C")

make_student("Asha", a, marked=True)
make_student("Ben", a)
make_student("Chitra", a, marked=True)
make_student("Dev", a)
make_student("Esha", b)
make_student("Farid", b)
make_student("Gita", c, marked=True)
make_student("Hari")                      # no trainer
make_student("Ira", active=False)         # inactive, no trainer

print("Trainers:", Trainer.objects.count(), "| Students:", Student.objects.count(),
      "| Attendance today:", Attendance.objects.filter(date=today).count())