from django.urls import path

from .views import *

urlpatterns = [path("mark/", mark_attendance, name="mark-attendance")]