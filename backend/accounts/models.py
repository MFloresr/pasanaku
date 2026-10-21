from django.conf import settings
from django.db import models


class Profile(models.Model):
    class Language(models.TextChoices):
        ES = "es", "Español"
        EN = "en", "English"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile", verbose_name="usuario")
    avatar_url = models.URLField("imagen de perfil", max_length=500, blank=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    language = models.CharField("idioma", max_length=5, choices=Language.choices, default=Language.ES)
    privacy_accepted_at = models.DateTimeField("política de privacidad aceptada el", null=True, blank=True)

    class Meta:
        verbose_name = "perfil"
        verbose_name_plural = "perfiles"

    def __str__(self):
        return f"Profile of {self.user}"
