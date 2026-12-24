from datetime import timedelta

from django.utils import timezone

from ..models import IdempotencyKey


def claim(user, key, digest):
    """Inserting a key that another transaction holds waits until that one ends."""
    return IdempotencyKey.objects.get_or_create(user=user, key=key, defaults={"request_hash": digest})


def store(record, status, response):
    record.status, record.response = status, response
    record.save(update_fields=["status", "response"])


def purge(days=7):
    IdempotencyKey.objects.filter(created_at__lt=timezone.now() - timedelta(days=days)).delete()
