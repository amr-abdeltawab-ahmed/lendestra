import re
from io import StringIO

from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from lending.models import AutoInvestRule, Entry, KycProfile, Loan, User
from lending.repositories import loans
from lending.services import ledger, reports


def counts():
    return [model.objects.count() for model in (User, Loan, Entry)]


class SeedDemoTests(TransactionTestCase):
    def test_demo_data_is_made_once_and_only_in_demo_mode(self):
        cache.clear()  # throttle counters
        with override_settings(DEMO_MODE=False), self.assertRaises(CommandError):
            call_command("seed_demo")
        self.assertEqual(counts(), [0, 0, 0])

        out = StringIO()
        with override_settings(DEMO_MODE=True):
            call_command("seed_demo", stdout=out)
        self.assertEqual(set(Loan.objects.values_list("status", flat=True)), {"open", "active", "repaid", "defaulted"})
        self.assertEqual(reports.all_loans(overdue=True).filter(status="active").count(), 1)
        self.assertEqual(AutoInvestRule.objects.count(), 1)
        self.assertEqual(KycProfile.objects.filter(status="pending").count(), 1)
        self.assertEqual(ledger.problems(), [])
        # Who repaid on time is not scored as late.
        omar = User.objects.get(email="borrower2@example.com")
        self.assertEqual(loans.history(omar, timezone.now().date()), (1, 0, 0))

        password = re.search(r"Password: (\S+)", out.getvalue()).group(1)
        login = {"email": "borrower@example.com", "password": password}
        self.assertEqual(APIClient().post("/api/v1/auth/login", login, format="json").status_code, 200)

        before = counts()
        with override_settings(DEMO_MODE=True), self.assertRaises(CommandError):
            call_command("seed_demo")
        self.assertEqual(counts(), before)
