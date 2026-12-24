from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .helpers import PASSWORD, make_user, together


class SignInTests(TestCase):
    def setUp(self):
        self.user = make_user(email="lina@example.com")
        self.browser = APIClient(enforce_csrf_checks=True)  # the default client skips CSRF

    def token(self, client):
        client.get("/api/v1/auth/session")
        return client.cookies["lendestra_csrf"].value

    def sign_in(self, client, **headers):
        credentials = {"email": "Lina@example.com", "password": PASSWORD}
        return client.post("/api/v1/auth/login", credentials, format="json", **headers)

    def test_login_and_register_need_the_csrf_token_and_our_origin(self):
        for response in (self.sign_in(self.browser), self.browser.post("/api/v1/auth/register", {}, format="json")):
            self.assertEqual((response.status_code, response.json()["code"]), (403, "csrf_failed"))
        token = self.token(self.browser)
        foreign = self.sign_in(self.browser, HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://evil.example")
        self.assertEqual(foreign.status_code, 403)

        response = self.sign_in(self.browser, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        cookie = response.cookies["lendestra_session"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Strict")
        self.assertNotIn(cookie.value, response.content.decode())
        self.assertNotEqual(self.browser.cookies["lendestra_csrf"].value, token)

        # Every signed-in write without the token is refused too.
        for path in ("wallet/deposits", "wallet/withdrawals", "auth/password", "auth/logout"):
            refused = self.browser.post(f"/api/v1/{path}", {}, format="json")
            self.assertEqual((refused.status_code, refused.json()["code"]), (403, "csrf_failed"), path)

    def test_a_session_ends_eight_hours_after_sign_in(self):
        self.sign_in(self.browser, HTTP_X_CSRFTOKEN=self.token(self.browser))
        for hours, status in [(7, 200), (9, 401)]:
            with patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(hours=hours)):
                self.assertEqual(self.browser.get("/api/v1/wallet").status_code, status)

    def test_logout_and_password_change_end_sessions(self):
        other = APIClient()
        self.sign_in(self.browser, HTTP_X_CSRFTOKEN=self.token(self.browser))
        self.sign_in(other)
        response = self.browser.post(
            "/api/v1/auth/password",
            {"old_password": PASSWORD, "new_password": "another-long-passphrase"},
            format="json",
            HTTP_X_CSRFTOKEN=self.browser.cookies["lendestra_csrf"].value,
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.browser.get("/api/v1/wallet").status_code, 200)
        self.assertEqual(other.get("/api/v1/wallet").status_code, 401)

        old = self.browser.cookies["lendestra_session"].value
        token = self.browser.cookies["lendestra_csrf"].value
        self.browser.post("/api/v1/auth/logout", HTTP_X_CSRFTOKEN=token)
        other.cookies["lendestra_session"] = old
        self.assertEqual(other.get("/api/v1/wallet").status_code, 401)

    def test_throttle_ignores_forwarded_for_and_errors_follow_the_language(self):
        client = APIClient()
        cache.clear()
        statuses = []
        for n in range(11):
            response = client.post(
                "/api/v1/auth/login",
                {"email": "lina@example.com", "password": "wrong"},
                format="json",
                HTTP_X_FORWARDED_FOR=f"10.0.0.{n}",
                HTTP_ACCEPT_LANGUAGE="ar",
            )
            statuses.append(response.status_code)
            if n == 0:
                self.assertEqual(response.json()["code"], "invalid_credentials")
                self.assertEqual(response.json()["message"], "البريد الإلكتروني أو كلمة المرور غير صحيحة.")
        self.assertEqual(statuses, [401] * 10 + [429])

    def test_a_new_account_brings_no_new_guesses(self):
        cache.clear()
        client = APIClient()
        form = {"email": "guess@example.com", "name": "Guess", "password": PASSWORD, "role": "lender"}
        self.assertEqual(client.post("/api/v1/auth/register", form, format="json").status_code, 201)
        wrong = {"email": "lina@example.com", "password": "wrong"}
        statuses = [client.post("/api/v1/auth/login", wrong, format="json").status_code for _ in range(10)]
        self.assertEqual(statuses, [401] * 9 + [429])
        form["email"] = "again@example.com"
        self.assertEqual(client.post("/api/v1/auth/register", form, format="json").status_code, 429)

    def test_register_cannot_make_staff_or_take_an_email_twice(self):
        client = APIClient()
        form = {"email": "LINA@example.com", "name": "Lina", "password": PASSWORD, "role": "staff"}
        self.assertIn("role", client.post("/api/v1/auth/register", form, format="json").json()["fields"])
        form["role"] = "lender"
        self.assertIn("email", client.post("/api/v1/auth/register", form, format="json").json()["fields"])
        form.update(email="new@example.com", password="1")
        self.assertIn("password", client.post("/api/v1/auth/register", form, format="json").json()["fields"])


class ParallelSignInTests(TransactionTestCase):
    def test_the_limit_is_exact_when_attempts_arrive_together(self):
        cache.clear()

        def guess():
            wrong = {"email": "nobody@example.com", "password": "wrong"}
            return APIClient().post("/api/v1/auth/login", wrong, format="json").status_code

        self.assertEqual(sorted(together(*[guess] * 16)), [401] * 10 + [429] * 6)


class PermissionTests(TestCase):
    # path: (method, anonymous, staff)
    ROUTES = {
        "auth/session": ("get", 200, 200),
        "auth/register": ("post", 400, 400),
        "auth/login": ("post", 400, 400),
        "auth/logout": ("post", 204, 204),
        "auth/password": ("post", 401, 400),
        "wallet": ("get", 401, 403),
        "wallet/deposits": ("post", 401, 403),
        "wallet/withdrawals": ("post", 401, 403),
        "wallet/statement": ("get", 401, 403),
        "me/verification": ("get", 401, 403),
        "me/credit": ("get", 401, 403),
        "me/loans": ("get", 401, 403),
        "loans/quote": ("get", 401, 403),
        "loans": ("post", 401, 403),
        "loans/<int:pk>": ("get", 401, 404),
        "loans/<int:pk>/schedule": ("get", 401, 404),
        "loans/<int:pk>/cancel": ("post", 401, 403),
        "loans/<int:pk>/commitments": ("post", 401, 403),
        "loans/<int:pk>/payments": ("post", 401, 403),
        "loans/<int:pk>/payoff": ("get", 401, 403),
        "marketplace": ("get", 401, 403),
        "portfolio": ("get", 401, 403),
        "auto-invest": ("get", 401, 403),
        "auto-invest/<int:pk>": ("delete", 401, 403),
        "admin/reports": ("get", 401, 200),
        "admin/loans": ("get", 401, 200),
        "admin/ledger/entries": ("get", 401, 200),
        "admin/verifications": ("get", 401, 200),
        "admin/verifications/<int:pk>/decision": ("post", 401, 400),
        "schema": ("get", 200, 200),
    }

    def test_every_route(self):
        from lending.urls import urlpatterns

        self.assertEqual({str(p.pattern) for p in urlpatterns}, set(self.ROUTES))
        anonymous, staff = APIClient(), APIClient()
        staff.force_authenticate(make_user("staff"))
        for path, (method, *expected) in self.ROUTES.items():
            cache.clear()
            got = [
                getattr(c, method)(f"/api/v1/{path.replace('<int:pk>', '999')}", format="json").status_code
                for c in (anonymous, staff)
            ]
            self.assertEqual(got, expected, path)

    def test_unknown_path_is_json(self):
        response = self.client.get("/api/v1/nothing")
        self.assertEqual((response.status_code, response.json()["code"]), (404, "not_found"))
