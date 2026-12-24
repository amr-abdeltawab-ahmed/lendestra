import threading
import uuid

from django.core.cache import cache
from django.db import connections
from rest_framework.test import APIClient

from lending.models import KycProfile, User

PASSWORD = "correct-horse-battery-staple"


def make_user(role="lender", email=None, approved=True):
    cache.clear()  # throttle counters
    user = User.objects.create_user(email or f"{uuid.uuid4().hex[:8]}@example.com", PASSWORD, "Test Person", role)
    if approved and role != "staff":
        KycProfile.objects.create(user=user, status="approved")
    return user


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def pay(client, what, amount, key=None):
    return client.post(
        f"/api/v1/wallet/{what}", {"amount": amount}, format="json", HTTP_IDEMPOTENCY_KEY=key or uuid.uuid4().hex
    )


def together(*calls):
    """Run the calls at the same moment, each on its own database connection. At most 20."""
    assert len(calls) <= 20
    barrier, results = threading.Barrier(len(calls)), [None] * len(calls)

    def run(index, call):
        try:
            barrier.wait()
            results[index] = call()
        except Exception as error:
            results[index] = error
        finally:
            connections.close_all()

    threads = [threading.Thread(target=run, args=item) for item in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    return results
