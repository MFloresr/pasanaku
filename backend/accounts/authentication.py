"""JWT sessions that can be closed from the server: tokens issued before `Profile.sessions_valid_from` are refused."""

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings

from .models import Profile


def is_revoked(user_id, token) -> bool:
    valid_from = Profile.objects.filter(user_id=user_id).values_list("sessions_valid_from", flat=True).first()
    return valid_from is not None and token.get("iat", 0) < int(valid_from.timestamp())


class SessionJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if is_revoked(user.pk, validated_token):
            raise InvalidToken("La sesión se ha cerrado. Vuelve a entrar.")
        return user


class SessionRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        # Checked on the token received: rotating it would give it a fresh issue date
        token = self.token_class(attrs["refresh"])
        if is_revoked(token.get(api_settings.USER_ID_CLAIM), token):
            raise InvalidToken("La sesión se ha cerrado. Vuelve a entrar.")
        return super().validate(attrs)
