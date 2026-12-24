from django.contrib.auth import logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from ..security import AddressThrottle
from ..serializers import auth as forms
from ..services import auth


def session_of(user):
    return forms.SessionSerializer({"user": user if user.is_authenticated else None}).data


class Session(APIView):
    """Who is signed in. Also hands out the first CSRF token: the web app is a static file."""

    permission_classes = [AllowAny]

    @extend_schema(responses=forms.SessionSerializer)
    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response(session_of(request.user))


class Throttled(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


# DRF checks CSRF only for signed-in users, so the public writes are protected here.
@method_decorator(csrf_protect, name="dispatch")
class Register(Throttled):
    permission_classes = [AllowAny]
    throttle_classes = [AddressThrottle]

    @extend_schema(request=forms.RegisterSerializer, responses={201: forms.SessionSerializer})
    def post(self, request):
        data = forms.RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(session_of(auth.register(request, **data.validated_data)), status=201)


@method_decorator(csrf_protect, name="dispatch")
class Login(Throttled):
    permission_classes = [AllowAny]
    throttle_classes = [AddressThrottle]

    @extend_schema(
        request=forms.LoginSerializer,
        responses=forms.SessionSerializer,
        examples=[
            OpenApiExample("Sign in", {"email": "lender@example.com", "password": "your-password"}, request_only=True)
        ],
    )
    def post(self, request):
        data = forms.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(session_of(auth.sign_in(request, **data.validated_data)))


class Logout(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=204)


class Password(Throttled):
    @extend_schema(request=forms.PasswordSerializer, responses={204: None})
    def post(self, request):
        data = forms.PasswordSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        auth.change_password(request, **data.validated_data)
        return Response(status=204)
