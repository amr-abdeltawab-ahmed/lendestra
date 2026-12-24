from django.contrib.auth import authenticate, login, update_session_auth_hash
from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from ..errors import invalid_credentials
from ..repositories import users


def register(request, email, password, name, role):
    try:
        with transaction.atomic():
            user = users.create(email, password, name, role)
    except IntegrityError:
        raise ValidationError({"email": [_("An account with this email already exists.")]}) from None
    login(request, user)
    return user


def sign_in(request, email, password):
    user = authenticate(request, username=email.lower(), password=password)
    if user is None:
        raise invalid_credentials()
    login(request, user)  # new session key and new CSRF token
    return user


def change_password(request, old_password, new_password):
    user = request.user
    if not user.check_password(old_password):
        raise ValidationError({"old_password": [_("This is not your current password.")]})
    user.set_password(new_password)
    user.save(update_fields=["password"])
    update_session_auth_hash(request, user)  # this browser stays signed in, every other one stops
