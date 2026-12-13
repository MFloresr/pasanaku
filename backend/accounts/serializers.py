import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from . import two_factor
from .models import Profile

User = get_user_model()

PHONE_RE = re.compile(r"^[0-9+()\s.\-]{6,20}$")


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["avatar_url", "phone", "language"]

    def validate_avatar_url(self, value):
        if value and not value.startswith("https://"):
            raise serializers.ValidationError("La imagen debe ser una dirección https.")
        return value

    def validate_phone(self, value):
        if value and not PHONE_RE.match(value):
            raise serializers.ValidationError("El teléfono no parece válido.")
        return value


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)
    display_name = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "display_name", "profile", "has_password"]

    def get_has_password(self, user) -> bool:
        return user.has_usable_password()  # false for accounts created with Google or GitHub

    def get_display_name(self, user) -> str:
        return user.first_name or user.username


class MeUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=60, required=False, allow_blank=True)
    profile = ProfileSerializer(required=False)

    def update(self, user, validated):
        if "first_name" in validated:
            user.first_name = validated["first_name"]
            user.save(update_fields=["first_name"])
        profile_data = validated.get("profile")
        if profile_data:
            profile, _ = Profile.objects.get_or_create(user=user)
            for field, value in profile_data.items():
                setattr(profile, field, value)
            profile.save()
        return user


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    accept_privacy = serializers.BooleanField(write_only=True)

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "password", "accept_privacy"]
        extra_kwargs = {"email": {"required": True}, "first_name": {"required": False}}

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ese nombre de usuario ya está en uso.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Ya existe una cuenta con ese correo.")
        return value.lower()

    def validate_accept_privacy(self, value):
        if value is not True:
            raise serializers.ValidationError("Para crear la cuenta tienes que aceptar la política de privacidad.")
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs.get("username", ""), email=attrs.get("email", "")))
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)}) from None  # shown next to the field
        return attrs

    def create(self, validated):
        validated.pop("accept_privacy")
        user = User.objects.create_user(**validated)
        Profile.objects.create(user=user, privacy_accepted_at=timezone.now())
        return user


class LoginSerializer(TokenObtainPairSerializer):
    """Accepts `email` or `username` together with the password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].required = False
        self.fields["email"] = serializers.EmailField(required=False, write_only=True)

    def validate(self, attrs):
        email = attrs.pop("email", None)
        if email and not attrs.get("username"):
            user = User.objects.filter(email__iexact=email).first()
            attrs["username"] = user.get_username() if user else email
        if not attrs.get("username"):
            raise serializers.ValidationError("Indica tu correo o tu nombre de usuario.")
        try:
            tokens = super().validate(attrs)
        except AuthenticationFailed:
            raise AuthenticationFailed("Usuario o contraseña incorrectos.") from None
        # With a second factor those tokens are dropped: the session waits for the code
        return two_factor.session_for(self.user) if two_factor.is_enabled(self.user) else tokens
