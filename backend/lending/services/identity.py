"""The simulated identity check and the declared figures behind the credit grade."""

from decimal import Decimal

from django.db import transaction
from django.http import Http404
from django.utils import timezone

from .. import scoring
from ..errors import identity_pending, not_pending, own_identity
from ..repositories import loans, users


def submit(user, legal_name, date_of_birth, country):
    with transaction.atomic():
        profile = users.locked_profile(user)
        if profile.status in ("pending", "approved"):
            raise identity_pending()
        profile.legal_name, profile.date_of_birth, profile.country = legal_name, date_of_birth, country
        profile.status, profile.reason, profile.decided_by, profile.decided_at = "pending", "", None, None
        profile.save()
    return profile


def decide(staff, pk, decision, reason=""):
    with transaction.atomic():
        profile = users.lock_verification(pk)
        if profile is None:
            raise Http404
        if profile.user_id == staff.id:
            raise own_identity()
        if profile.status != "pending":
            raise not_pending()
        profile.status, profile.reason = decision, reason if decision == "rejected" else ""
        profile.decided_by, profile.decided_at = staff, timezone.now()
        profile.save()
    return profile


def declare(user, monthly_income, monthly_debt, employment_months):
    with transaction.atomic():
        profile = users.locked_profile(user)
        profile.monthly_income, profile.monthly_debt = monthly_income, monthly_debt
        profile.employment_months = employment_months
        profile.save(update_fields=["monthly_income", "monthly_debt", "employment_months"])
    return credit(user)


def credit(user):
    """The declared figures and what they score. Without figures nobody can borrow."""
    profile = users.profile(user)
    declared = profile.monthly_income is not None
    result = scoring.score(
        profile.monthly_income or Decimal(0),
        profile.monthly_debt or Decimal(0),
        profile.employment_months or 0,
        *loans.history(user, timezone.now().date()),
    )
    return {
        "declared": declared,
        "monthly_income": profile.monthly_income,
        "monthly_debt": profile.monthly_debt,
        "employment_months": profile.employment_months,
        "score": result.score,
        "grade": result.grade,
        "apr": result.apr,
        "max_amount": result.max_amount if declared else Decimal(0),
        "reasons": [{"code": code, "points": points} for code, points in result.reasons],
    }
