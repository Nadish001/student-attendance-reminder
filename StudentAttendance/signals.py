from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Student


@receiver(post_save, sender=get_user_model())
def create_student_profile(sender, instance, created, **kwargs):
    profile_data = getattr(instance, "_student_profile_data", None)
    if not created or profile_data is None:
        return

    Student.objects.create(
        user=instance,
        name=profile_data["name"],
        email=instance.email or None,
        roll_number=profile_data["roll_number"],
    )
