from django.urls import include, path, re_path

from lending.views import shell

handler400 = shell.bad_request
handler403 = shell.forbidden
handler404 = shell.not_found
handler500 = shell.server_error

urlpatterns = [
    path("api/v1/", include("lending.urls")),
    path("health", shell.health),
    # Every other address is a page of the web app, so that deep links and reloads work.
    re_path(r"^(?!api/|assets/|health$).*$", shell.index),
]
