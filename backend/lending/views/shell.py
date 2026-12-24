"""The web app's page, the health check and JSON for every error Django raises itself."""

from django.conf import settings
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_safe

from ..errors import body, csrf_failed


@require_safe
def index(request):
    try:
        response = FileResponse((settings.DIST_DIR / "index.html").open("rb"), content_type="text/html")
    except FileNotFoundError:
        raise Http404 from None
    response["Cache-Control"] = "no-cache"
    return response


def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


def error(status, code, message):
    return JsonResponse(body(code, message), status=status)


def bad_request(request, exception):
    return error(400, "bad_request", _("The request could not be read."))


def forbidden(request, exception):
    return error(403, "permission_denied", _("You may not do that."))


def not_found(request, exception):
    return error(404, "not_found", _("Not found."))


def server_error(request):
    return error(500, "server_error", _("Something went wrong on our side."))


def csrf_failure(request, reason=""):
    failure = csrf_failed()
    return error(403, "csrf_failed", failure.detail)
