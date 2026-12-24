from decimal import Decimal as D

from django.core.management import call_command
from django.test import TransactionTestCase

from lending.models import AutoInvestRule, Commitment, KycProfile, Loan, Posting
from lending.repositories import ledger as accounts
from lending.repositories import loans as records
from lending.services import auto_invest, ledger, loans

from .helpers import client_for, make_user, pay, together
from .test_loans import balance, commit, make_lender, make_loan

URL = "/api/v1/auto-invest"
FORM = {
    "grades": ["A"],
    "max_term": 12,
    "amount_per_loan": "50",
    "max_exposure": "1000",
    "cash_reserve": "0",
    "active": True,
}


def make_rule(lender, **changes):
    response = client_for(lender).post(URL, FORM | changes, format="json")
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def run_job():
    call_command("run_jobs")


def share(lender, loan):
    held = Commitment.objects.filter(loan=loan, lender=lender).first()
    return held.amount if held else D(0)


class MatchingTests(TransactionTestCase):
    def test_matching_table(self):
        # name, rule changes, cash, already committed elsewhere, funded by others, expected
        table = [
            ("match", {}, "1000", "0", "0", "50"),
            ("grade left out", {"grades": ["B", "E"]}, "1000", "0", "0", "0"),
            ("term too long", {"max_term": 5}, "1000", "0", "0", "0"),
            ("term equal", {"max_term": 6}, "1000", "0", "0", "50"),
            ("paused", {"active": False}, "1000", "0", "0", "0"),
            ("remainder under the minimum", {}, "1000", "0", "80", "20"),
            ("reaches the exposure", {"max_exposure": "90"}, "1000", "40", "0", "50"),
            ("passes the exposure", {"max_exposure": "89.99"}, "1000", "40", "0", "0"),
            ("leaves the reserve", {"cash_reserve": "50"}, "100", "0", "0", "50"),
            ("breaks the reserve", {"cash_reserve": "50.01"}, "100", "0", "0", "0"),
        ]
        for name, changes, cash, elsewhere, others, expected in table:
            with self.subTest(name):
                lender = make_lender(str(D(cash) + D(elsewhere)))
                other = make_loan("100", None)
                if D(elsewhere):
                    commit(lender, other, elsewhere)
                Loan.objects.filter(id=other.id).update(grade="C")  # outside every rule here
                loan = make_loan("100")
                if D(others):
                    commit(make_lender(), loan, others)
                rule = make_rule(lender, **changes)
                run_job()
                run_job()  # never a second share
                self.assertEqual(share(lender, loan), D(expected))
                self.assertEqual(balance(lender), D(cash) - D(expected))
                loan.refresh_from_db()
                self.assertEqual(loan.status, "active" if D(others) else "open")
                AutoInvestRule.objects.filter(id=rule).delete()
                if loan.status == "open":
                    loans.cancel(loan.borrower, loan.id)
        self.assertEqual(ledger.problems(), [])

    def test_oldest_rule_first_and_the_skipped_do_not_stop_the_job(self):
        unapproved, poor, first, second, by_hand = (make_lender(m) for m in ("500", "10", "500", "500", "500"))
        loan = make_loan("100")
        commit(by_hand, loan, "25")
        for lender in (unapproved, poor, by_hand):
            make_rule(lender)
        make_rule(first)
        make_rule(first)  # a second rule of the same lender adds nothing
        make_rule(second)
        KycProfile.objects.filter(user=unapproved).update(status="rejected")
        run_job()
        shares = [share(who, loan) for who in (unapproved, poor, by_hand, first, second)]
        self.assertEqual(shares, [D(0), D(0), D(25), D(50), D(25)])
        loan.refresh_from_db()
        self.assertEqual(loan.status, "active")
        self.assertEqual(Commitment.objects.filter(loan=loan, automatic=True).count(), 2)
        # The money of a running loan still counts against the exposure.
        self.assertEqual(records.exposure(first), D(50))
        seen = [client_for(who).get(f"/api/v1/loans/{loan.id}").json()["automatic"] for who in (first, by_hand)]
        self.assertEqual(seen, [True, False])
        self.assertEqual(ledger.problems(), [])


class RuleApiTests(TransactionTestCase):
    def test_who_may_do_what(self):
        owner, other = make_lender(), make_lender()
        url = f"{URL}/{make_rule(owner, grades=['C', 'A', 'C'])}"
        listed = client_for(owner).get(URL).json()["results"]
        self.assertEqual((listed[0]["grades"], listed[0]["amount_per_loan"]), (["A", "C"], "50.00"))
        self.assertEqual(client_for(other).get(URL).json()["count"], 0)
        self.assertEqual(client_for(other).put(url, FORM, format="json").status_code, 404)
        self.assertEqual(client_for(other).delete(url).status_code, 404)
        for role in ("borrower", "staff"):
            client = client_for(make_user(role))
            self.assertEqual(client.get(URL).status_code, 403)
            self.assertEqual(client.post(URL, FORM, format="json").status_code, 403)
            self.assertEqual(client.delete(url).status_code, 403)

        waiting = client_for(make_user("lender", approved=False))
        self.assertEqual(waiting.get(URL).status_code, 200)
        self.assertEqual(waiting.post(URL, FORM, format="json").json()["code"], "identity_required")
        self.assertEqual(waiting.put(url, FORM, format="json").json()["code"], "identity_required")

        client = client_for(owner)
        for field, value in [
            ("grades", []),
            ("grades", ["F"]),
            ("grades", "A"),
            ("max_term", 61),
            ("amount_per_loan", "24.99"),
            ("max_exposure", "49.99"),
            ("cash_reserve", "-1"),
        ]:
            response = client.put(url, FORM | {field: value}, format="json")
            self.assertEqual((response.status_code, list(response.json()["fields"])), (400, [field]), value)
        arabic = client.post(URL, FORM | {"max_exposure": "30"}, format="json", HTTP_ACCEPT_LANGUAGE="ar")
        self.assertIn("لا يمكن أن يقل", arabic.json()["fields"]["max_exposure"][0])
        partial = client.put(url, {k: v for k, v in FORM.items() if k != "active"}, format="json")
        self.assertIn("active", partial.json()["fields"])
        changed = client.put(url, FORM | {"active": False}, format="json")
        self.assertEqual((changed.status_code, changed.json()["active"]), (200, False))
        self.assertEqual(client.delete(url).status_code, 204)
        self.assertEqual(client.delete(url).status_code, 404)


class AutoInvestRaceTests(TransactionTestCase):
    """Real connections against PostgreSQL."""

    def test_two_schedulers_a_manual_commit_and_a_withdrawal(self):
        for round_ in range(5):
            with self.subTest(round_):
                first, second, by_hand = make_lender("300"), make_lender("300"), make_lender()
                opened = [make_loan("100") for _ in range(5)]
                rules = [make_rule(who, max_exposure="150", cash_reserve="100") for who in (first, second)]
                results = together(
                    auto_invest.run,
                    auto_invest.run,
                    lambda loan=opened[0], who=by_hand: commit(who, loan, "75"),
                    lambda loan=opened[1], who=first: commit(who, loan, "60"),
                    lambda who=first: pay(client_for(who), "withdrawals", "150"),
                )
                self.assertEqual([r for r in results if isinstance(r, Exception)], [])
                for loan in opened:
                    loan.refresh_from_db()
                    raised = sum(c.amount for c in records.commitments(loan))
                    self.assertLessEqual(raised, loan.amount)
                    self.assertEqual(loan.status == "active", raised == loan.amount)
                for lender in (first, second):
                    self.check_automatic(lender, D(150), D(100))
                self.assertEqual(ledger.problems(), [])
                AutoInvestRule.objects.filter(id__in=rules).delete()
                for loan in opened:
                    if loan.status == "open":
                        loans.cancel(loan.borrower, loan.id)

    def check_automatic(self, lender, max_exposure, reserve):
        """Replays the wallet in order: every automatic commitment kept both limits at the time."""
        cash, committed, automatic = D(0), D(0), []
        account = accounts.cash_account(lender)
        for posting in Posting.objects.filter(account=account).select_related("entry").order_by("id"):
            cash += posting.amount
            if posting.entry.kind == "commitment":
                committed -= posting.amount
                if posting.entry.actor_id is None:
                    automatic.append(posting.entry.loan_id)
                    self.assertGreaterEqual(cash, reserve)
                    self.assertLessEqual(committed, max_exposure)
        self.assertEqual(len(automatic), len(set(automatic)))
