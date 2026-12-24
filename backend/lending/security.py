from django.db import transaction
from django.utils.translation import gettext_lazy as _
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.throttling import ScopedRateThrottle

from .errors import csrf_failed
from .repositories import users


class SessionAuth(SessionAuthentication):
    def authenticate_header(self, request):
        return "Session"  # a missing session is 401, not DRF's default 403

    def enforce_csrf(self, request):
        try:
            super().enforce_csrf(request)
        except PermissionDenied:
            raise csrf_failed() from None


class SessionScheme(OpenApiAuthenticationExtension):
    """How the API description names the session cookie."""

    target_class = SessionAuth
    name = "session"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "cookie", "name": "lendestra_session"}


class AddressThrottle(ScopedRateThrottle):
    """Counts by address for signed-in callers too, or every new account would bring new guesses at a password."""

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}

    def allow_request(self, request, view):
        # DRF reads the count and then writes it, so requests from one address take turns.
        with transaction.atomic():
            users.lock_address(self.get_ident(request))
            return super().allow_request(request, view)


class IsMember(BasePermission):
    """Borrowers and lenders have wallets. Staff don't."""

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role in ("borrower", "lender"))


class IsBorrower(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == "borrower")


class IsLender(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == "lender")


class IsStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == "staff")


class Approved(BasePermission):
    """Withdrawing, borrowing and investing need an approved identity."""

    code = "identity_required"
    message = _("Your identity must be approved first.")

    def has_permission(self, request, view):
        return users.is_approved(request.user)


def no_store(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response

    return middleware
