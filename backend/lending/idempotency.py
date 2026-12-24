"""A money request that carries the same Idempotency-Key twice takes effect once."""

import hashlib
import json
import re
from functools import wraps

from django.db import transaction
from rest_framework.response import Response

from .errors import key_required, key_reused
from .repositories import idempotency as keys

KEY = re.compile(r"[A-Za-z0-9_-]{16,64}")


def idempotent(method):
    """
    The key is written in the same transaction as the operation. A parallel duplicate waits on the unique
    index and then gets the stored answer. A refused operation raises, which rolls the key back with it.
    """

    @wraps(method)
    def wrapper(view, request, *args, **kwargs):
        key = request.headers.get("Idempotency-Key", "")
        if not KEY.fullmatch(key):
            raise key_required()
        sent = json.dumps([request.method, request.path, request.data], sort_keys=True)
        digest = hashlib.sha256(sent.encode()).hexdigest()
        with transaction.atomic():
            record, created = keys.claim(request.user, key, digest)
            if not created:
                if record.request_hash != digest:
                    raise key_reused()
                return Response(record.response, status=record.status)
            response = method(view, request, *args, **kwargs)
            keys.store(record, response.status_code, response.data)
        return response

    return wrapper
