from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from . import oauth, services, two_factor
from .models import Profile
from .serializers import LoginSerializer, MeUpdateSerializer, RegisterSerializer, UserSerializer


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_scope = "auth"


class PasswordSerializer(serializers.Serializer):
    password = serializers.CharField()


class MeView(APIView):
    def get(self, request):
        Profile.objects.get_or_create(user=request.user)
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = MeUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.update(request.user, serializer.validated_data)
        return Response(UserSerializer(request.user).data)

    def delete(self, request):
        """Deletes (anonymises) the account. Needs the password."""
        serializer = PasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.delete_account(request.user, serializer.validated_data["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExportView(APIView):
    """Everything we hold about the user, as JSON (GDPR art. 15 and 20)."""

    def get(self, request):
        response = Response(services.export_user_data(request.user))
        response["Content-Disposition"] = 'attachment; filename="pasanaku-mis-datos.json"'
        return response


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=40)
    token = serializers.CharField(max_length=100)
    password = serializers.CharField(max_length=128)


class PasswordResetRequestView(APIView):
    """Always answers the same, so nobody can use it to find out which e-mails have an account."""

    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_password_reset(serializer.validated_data["email"])
        return Response({"detail": "Si hay una cuenta con ese correo, te hemos enviado un enlace para restablecer la contraseña."})


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.reset_password(**serializer.validated_data)
        return Response({"detail": "Contraseña cambiada. Ya puedes entrar."})


class GoogleSerializer(serializers.Serializer):
    id_token = serializers.CharField(max_length=4096)


class GitHubSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=200)
    redirect_uri = serializers.CharField(max_length=300)


class SocialLoginView(APIView):
    """Turns what the provider gave the browser into a session of ours."""

    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_scope = "oauth"
    serializer_class: type[serializers.Serializer]

    def identify(self, data: dict) -> oauth.Identity:
        raise NotImplementedError

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, password_removed, link = oauth.resolve_user(self.identify(serializer.validated_data))
        return Response({**two_factor.session_for(user, link), "password_removed": password_removed})


class GoogleLoginView(SocialLoginView):
    serializer_class = GoogleSerializer

    def identify(self, data):
        return oauth.google_identity(data["id_token"])


class GitHubLoginView(SocialLoginView):
    serializer_class = GitHubSerializer

    def identify(self, data):
        return oauth.github_identity(data["code"], data["redirect_uri"])


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)


class ChallengeSerializer(CodeSerializer):
    temp_token = serializers.CharField(max_length=600)


class TwoFactorVerifyView(APIView):
    """Second step of signing in: the challenge plus a code gives the session."""

    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_scope = "two_factor"

    def post(self, request):
        serializer = ChallengeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(two_factor.complete_sign_in(**serializer.validated_data))


class TwoFactorStatusView(APIView):
    def get(self, request):
        return Response(two_factor.status(request.user))


class TwoFactorActionView(APIView):
    """Base of the changes to the second factor, all of them rate limited."""

    throttle_scope = "two_factor"
    serializer_class: type[serializers.Serializer] = CodeSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.run(request.user, serializer.validated_data)


class TwoFactorSetupView(TwoFactorActionView):
    serializer_class = PasswordSerializer

    def run(self, user, data):
        return Response(two_factor.start_setup(user, data["password"]))


class TwoFactorEnableView(TwoFactorActionView):
    def run(self, user, data):
        return Response(two_factor.enable(user, data["code"]))


class TwoFactorDisableView(TwoFactorActionView):
    def run(self, user, data):
        two_factor.disable(user, data["code"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class TwoFactorRecoveryView(TwoFactorActionView):
    def run(self, user, data):
        return Response({"recovery_codes": two_factor.renew_recovery_codes(user, data["code"])})
