from django.conf import settings
from django.db import models


class Profile(models.Model):
    class Language(models.TextChoices):
        ES = "es", "Español"
        EN = "en", "English"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    avatar_url = models.URLField(max_length=500, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    language = models.CharField(max_length=5, choices=Language.choices, default=Language.ES)

    def __str__(self):
        return f"Profile of {self.user}"
