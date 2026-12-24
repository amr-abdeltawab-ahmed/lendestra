from django.db import connection, transaction

from ..models import KycProfile, User


def create(email, password, name, role):
    return User.objects.create_user(email, password, name, role)


def profile(user):
    return KycProfile.objects.get_or_create(user=user)[0]


def locked_profile(user):
    with transaction.atomic():
        profile(user)
        return KycProfile.objects.select_for_update().get(user=user)


def identity_status(user):
    return KycProfile.objects.filter(user=user).values_list("status", flat=True).first() or "none"


def is_approved(user):
    return identity_status(user) == "approved"


def verifications(status):
    rows = KycProfile.objects.exclude(status="none").select_related("user").order_by("id")
    return rows.filter(status=status) if status else rows


def lock_verification(pk):
    return KycProfile.objects.select_for_update().select_related("user").filter(pk=pk).first()


def any_with(emails):
    return User.objects.filter(email__in=emails).exists()


def lock_address(address):
    """Until the transaction ends. For the sign-in limit; no row stands for an address."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [address])
