"""Every error leaves the API as {code, message, fields}."""

from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import APIException, ValidationError


class Error(APIException):
    def __init__(self, code, status, message):
        self.status_code = status
        super().__init__(message, code)


def invalid_credentials():
    return Error("invalid_credentials", 401, _("Wrong email or password."))


def csrf_failed():
    return Error("csrf_failed", 403, _("The security token is missing or out of date. Reload the page and try again."))


def insufficient_funds():
    return Error("insufficient_funds", 409, _("The wallet does not hold that much."))


def daily_limit():
    return Error("daily_limit", 409, _("This deposit would pass the daily deposit limit."))


def key_required():
    return Error("idempotency_key_required", 400, _("This request needs an Idempotency-Key header."))


def key_reused():
    return Error("idempotency_key_reused", 422, _("This Idempotency-Key was already used for a different request."))


def identity_pending():
    return Error("already_submitted", 409, _("Your identity is already being checked or has been approved."))


def not_pending():
    return Error("not_pending", 409, _("This request has already been decided."))


def own_identity():
    return Error("own_identity", 403, _("You may not decide on your own identity."))


def cannot_borrow():
    return Error("cannot_borrow", 409, _("Your figures do not qualify for a loan yet."))


def has_loan():
    return Error("has_loan", 409, _("You already have a loan that is open or being repaid."))


def terms_unavailable():
    return Error("terms_unavailable", 400, _("This amount cannot be repaid in equal instalments over this term."))


def loan_closed():
    return Error("loan_closed", 409, _("This loan is no longer open."))


def over_commit():
    return Error("over_commit", 409, _("That is more than the loan still needs."))


def below_minimum():
    return Error("below_minimum", 400, _("The smallest share is $25.00, unless less than that is left."))


def not_repayable():
    return Error("not_repayable", 409, _("This loan has nothing to repay."))


def over_payment():
    return Error("over_payment", 409, _("That is more than can be paid now. Pay off the loan to settle all of it."))


def stale_quote():
    return Error("stale_quote", 409, _("The payoff amount has changed. Check the new figure."))


def body(code, message, fields=None):
    return {"code": code, "message": str(message), "fields": fields or {}}


def handler(exc, context):
    # Imported here: rest_framework.views loads the authentication class, which needs this module.
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is None:
        return None  # a real 500: handler500 words it
    if isinstance(exc, ValidationError):
        fields = response.data if isinstance(response.data, dict) else {"non_field_errors": response.data}
        response.data = body("validation_error", _("Check the highlighted fields."), fields)
    else:
        detail = response.data["detail"]
        response.data = body(detail.code, detail)
    return response
