from django.urls import path
from .views import (
    StudentLoginView,
    StudentLogoutView,
    home,
    mark_attendance,
    register,
)

urlpatterns = [
    path('', home, name='home'),
    path('register/', register, name='register'),
    path('login/', StudentLoginView.as_view(), name='login'),
    path('logout/', StudentLogoutView.as_view(), name='logout'),
    path('attendance/mark/', mark_attendance, name='mark_attendance'),
]