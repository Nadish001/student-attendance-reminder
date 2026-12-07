from django.urls import path

from .views import *

urlpatterns = [
    # path('home',homepage,name='home'),
    path('',loginpage,name="login"),
    path('logout',logoutpage,name='logout'),
    path("mark/", mark_attendance, name="mark-attendance")
               ]