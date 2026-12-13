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
    # Set when the person proves the address is theirs (social login or password recovery); registering does not
    email_verified_at = models.DateTimeField("correo comprobado el", null=True, blank=True)
    # Tokens issued before this moment are refused
    sessions_valid_from = models.DateTimeField("sesiones válidas desde", null=True, blank=True)

    class Meta:
        verbose_name = "perfil"
        verbose_name_plural = "perfiles"

    def __str__(self):
        return f"Profile of {self.user}"


class SocialAccount(models.Model):
    """A Google or GitHub identity that can open a user's account."""

    class Provider(models.TextChoices):
        GOOGLE = "google", "Google"
        GITHUB = "github", "GitHub"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_accounts", verbose_name="usuario")
    provider = models.CharField("proveedor", max_length=10, choices=Provider.choices)
    provider_uid = models.CharField("identificador en el proveedor", max_length=255)
    created_at = models.DateTimeField("vinculada el", auto_now_add=True)

    class Meta:
        verbose_name = "cuenta vinculada"
        verbose_name_plural = "cuentas vinculadas"
        constraints = [models.UniqueConstraint(fields=["provider", "provider_uid"], name="unique_social_identity")]

    def __str__(self):
        return f"{self.get_provider_display()} de {self.user}"


class TwoFactor(models.Model):
    """The authenticator app of an account. Active once `confirmed_at` is set."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor", verbose_name="usuario")
    secret = models.TextField("secreto cifrado")
    confirmed_at = models.DateTimeField("activada el", null=True, blank=True)
    last_used_step = models.BigIntegerField(null=True, blank=True, editable=False)  # so a code works once
    recovery_codes = models.JSONField(default=list, blank=True, editable=False)  # hashes
    failed_attempts = models.PositiveSmallIntegerField(default=0, editable=False)
    locked_until = models.DateTimeField("bloqueada hasta", null=True, blank=True)

    class Meta:
        verbose_name = "verificación en dos pasos"
        verbose_name_plural = "verificaciones en dos pasos"

    def __str__(self):
        return f"Verificación en dos pasos de {self.user}"
