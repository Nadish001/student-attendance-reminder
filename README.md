# Student attendance reminders

This project uses the existing `StudentAttendance` app. A `Student` row is the
student profile and links one-to-one to Django's user account.

## Run locally

From this directory, migrate the database and create an admin account:

```powershell
..\env\Scripts\python.exe manage.py migrate
..\env\Scripts\python.exe manage.py createsuperuser
```

Start Redis, then run each command in its own terminal:

```powershell
..\env\Scripts\python.exe manage.py runserver
..\env\Scripts\celery.exe -A student worker --loglevel=info --pool=solo
..\env\Scripts\celery.exe -A student beat --loglevel=info
```

Celery Beat checks the database schedule every minute. It does not need to be
reconfigured when an administrator changes a time.

## Configure the institute

1. Visit `/admin/` and create trainers with their email addresses.
2. Set reminder and report times in **Attendance schedules**. The report time
   must be later than the reminder time.
3. Use **Attendance day overrides** to mark a holiday or declare a weekend
   make-up class. Monday through Friday are attendance days by default.
4. Students can register at `/student/register/`. The registration signal
   creates their linked `Student` profile. The signup form requires a unique
   roll number and email. Existing students can be linked to their accounts
   and assigned trainers in the admin.
5. Students sign in at `/student/login/` and mark attendance from the home
   page. The endpoint is `/student/attendance/mark/`.

Email uses Django's console backend by default. For SMTP, set `EMAIL_BACKEND`,
`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL` in the process environment.

## Unassigned students and daily behavior

Active students without a trainer still receive attendance reminders when an
email address is available. They are excluded from trainer reports because
there is no assigned trainer to receive the report; administrators can find
them by filtering Students for no trainer. A trainer with no absent students
receives no report.

Reminder tasks recheck that a student is active and has not marked attendance
before sending. Reports use the active roster and trainer assignments at
report-generation time. Deactivated students are excluded, and an absent
student reassigned before report generation appears under the new trainer.
Once a report has been generated, it is a snapshot for that run. Holidays skip
both tasks.

For the supplied demonstration data:

- Reminder emails go to Ben, Dev, Esha, Farid, and active unassigned student
  Hari. Present students Asha, Chitra, and Gita receive none; inactive Ira
  receives none.
- Trainer A receives Ben and Dev (2 absent).
- Trainer B receives Esha and Farid (2 absent).
- Trainer C receives no email because Gita was present.
- Hari has no trainer report; inactive Ira is excluded from reports.

Each actual email attempt creates an `EmailHistory` entry. Failures are retried
up to three times, with each attempt recorded separately.
"# student-attendance-reminder" 
