from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction

from .models import Student


class StudentRegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    roll_number = forms.CharField(max_length=20)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "last_name", "email")

    def clean_roll_number(self):
        roll_number = self.cleaned_data["roll_number"]
        if Student.objects.filter(roll_number=roll_number).exists():
            raise forms.ValidationError("This roll number is already registered.")
        return roll_number

    def clean_email(self):
        email = self.cleaned_data["email"]
        if Student.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        user._student_profile_data = {
            "name": f"{user.first_name} {user.last_name}".strip(),
            "roll_number": self.cleaned_data["roll_number"],
        }

        if commit:
            with transaction.atomic():
                user.save()
                self.save_m2m()
        return user
