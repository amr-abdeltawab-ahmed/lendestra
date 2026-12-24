import uuid
from datetime import date, timedelta
from decimal import Decimal as D

from django.db import IntegrityError, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from lending.models import Entry, Instalment, KycProfile, Loan
from lending.repositories import ledger as accounts
from lending.services import identity, ledger, loans

from .helpers import client_for, make_user, pay, together


def make_borrower():
    user = make_user("borrower")
    identity.declare(user, D(5000), D(500), 60)  # grade A
    return user


def make_loan(amount="100", borrower=None):
    return loans.apply(borrower or make_borrower(), D(amount), 6, "A new oven")


def make_lender(money="1000"):
    user = make_user("lender")
    ledger.deposit(user, D(money))
    return user


def commit(lender, loan, amount):
    return client_for(lender).post(
        f"/api/v1/loans/{loan.id}/commitments",
        {"amount": amount},
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )


def cancel(borrower, loan):
    return client_for(borrower).post(f"/api/v1/loans/{loan.id}/cancel", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def balance(user):
    return accounts.cash_account(user).balance


class IdentityTests(TransactionTestCase):
    def test_money_routes_wait_for_approval_and_nobody_approves_themselves(self):
        borrower, lender = make_user("borrower", approved=False), make_user("lender", approved=False)
        staff = client_for(make_user("staff"))
        loan = make_loan()
        ledger.deposit(lender, D(200))
        for response in (
            pay(client_for(lender), "withdrawals", "1"),
            client_for(borrower).post("/api/v1/loans", {}, format="json"),
            commit(lender, loan, "25"),
        ):
            self.assertEqual((response.status_code, response.json()["code"]), (403, "identity_required"))

        person = {"legal_name": "Lina Haddad", "date_of_birth": "1990-05-01", "country": "Egypt"}
        child = person | {"date_of_birth": str(date.today() - timedelta(days=17 * 365))}
        client = client_for(lender)
        self.assertEqual(client.post("/api/v1/me/verification", child, format="json").status_code, 400)
        self.assertEqual(client.post("/api/v1/me/verification", person, format="json").json()["status"], "pending")
        self.assertEqual(client.post("/api/v1/me/verification", person, format="json").status_code, 409)

        row = KycProfile.objects.get(user=lender)
        url = f"/api/v1/admin/verifications/{row.id}/decision"
        self.assertEqual(client.post(url, {"decision": "approved"}, format="json").status_code, 403)
        self.assertEqual(staff.post(url, {"decision": "approved"}, format="json").status_code, 200)
        self.assertEqual(staff.post(url, {"decision": "rejected", "reason": "x"}, format="json").status_code, 409)
        self.assertEqual(pay(client, "withdrawals", "1").status_code, 201)

        own = make_user("staff")
        mine = KycProfile.objects.create(user=own, status="pending")
        response = client_for(own).post(
            f"/api/v1/admin/verifications/{mine.id}/decision", {"decision": "approved"}, format="json"
        )
        self.assertEqual(response.json()["code"], "own_identity")
        with self.assertRaises(IntegrityError), transaction.atomic():
            KycProfile.objects.filter(id=mine.id).update(decided_by=own)


class LoanTests(TransactionTestCase):
    def test_funding_disburses_once_with_the_fee_and_shows_strangers_nothing(self):
        borrower, first, second = make_borrower(), make_lender(), make_lender()
        loan = make_loan("1000.33", borrower)
        self.assertEqual(commit(first, loan, "600").status_code, 201)
        self.assertEqual(commit(second, loan, "400.34").json()["code"], "over_commit")
        self.assertEqual(commit(second, loan, "24.99").json()["code"], "below_minimum")
        self.assertEqual(commit(second, loan, "400.00").json()["remaining"], "0.33")
        self.assertEqual(commit(first, loan, "0.33").json()["status"], "active")  # the rest may be under 25

        self.assertEqual((balance(first), balance(second), balance(borrower)), (D("399.67"), D(600), D("970.32")))
        self.assertEqual(accounts.system_account("fees").balance, D("30.01"))
        self.assertEqual(sum(i.principal for i in Instalment.objects.all()), D("1000.33"))
        self.assertEqual(Entry.objects.filter(kind="disbursement").count(), 1)
        self.assertEqual(ledger.problems(), [])
        with self.assertRaisesMessage(Exception, "already have a loan"):
            make_loan("100", borrower)

        seen = client_for(first).get(f"/api/v1/loans/{loan.id}").json()
        self.assertEqual((seen["shares"], seen["score_reasons"]), (["600.33", "400.00"], []))
        self.assertNotIn("borrower", str(seen))
        stranger = client_for(make_lender())
        self.assertEqual(stranger.get(f"/api/v1/loans/{loan.id}").status_code, 404)
        self.assertEqual(stranger.get(f"/api/v1/loans/{loan.id}/schedule").status_code, 404)
        self.assertEqual(cancel(make_borrower(), loan).status_code, 404)
        self.assertEqual(cancel(borrower, loan).status_code, 409)

    def test_limits(self):
        newcomer = client_for(make_user("borrower")).get("/api/v1/me/credit")
        self.assertEqual((newcomer.status_code, newcomer.json()["max_amount"]), (200, "0.00"))
        borrower = make_borrower()
        client = client_for(borrower)
        for amount, term in [("99.99", 6), ("50000.01", 6), ("100", 2), ("100", 61)]:
            form = {"amount": amount, "term_months": term, "purpose": "x"}
            self.assertEqual(client.post("/api/v1/loans", form, format="json").status_code, 400, form)
        identity.declare(borrower, D(100), D(0), 0)
        over = client.get("/api/v1/loans/quote?amount=1000.01&term_months=6")
        self.assertIn("amount", over.json()["fields"])

    def test_cancel_and_expiry_refund_to_the_cent(self):
        first, second = make_lender("500"), make_lender("500")
        cancelled, expired = make_loan("300"), make_loan("300")
        for loan in (cancelled, expired):
            commit(first, loan, "33.33")
            commit(second, loan, "25.01")
        self.assertEqual(cancel(cancelled.borrower, cancelled).json()["status"], "cancelled")
        Loan.objects.filter(id=expired.id).update(funding_deadline=timezone.now())
        self.assertEqual(commit(first, expired, "25").json()["code"], "loan_closed")
        loans.expire_listings()
        loans.expire_listings()
        self.assertEqual((balance(first), balance(second)), (D(500), D(500)))
        self.assertEqual(Loan.objects.get(id=expired.id).status, "expired")
        self.assertEqual(ledger.problems(), [])


class FundingRaceTests(TransactionTestCase):
    """Real connections against PostgreSQL."""

    def test_parallel_commitments_never_pass_the_amount(self):
        loan = make_loan("100")
        lenders = [make_lender() for _ in range(8)]
        responses = together(*[lambda who=who: commit(who, loan, "60") for who in lenders])
        self.assertEqual(sorted(r.status_code for r in responses), [201] + [409] * 7)
        self.assertEqual(accounts.system_account("escrow").balance, 60)
        self.assertEqual(ledger.problems(), [])

    def test_the_filling_commitment_pays_out_exactly_once(self):
        loan = make_loan("100")
        lenders = [make_lender() for _ in range(8)]
        responses = together(*[lambda who=who: commit(who, loan, "25") for who in lenders])
        self.assertEqual(sorted(r.status_code for r in responses), [201] * 4 + [409] * 4)
        self.assertEqual(Entry.objects.filter(kind="disbursement").count(), 1)
        self.assertEqual(balance(loan.borrower), D("97.00"))
        self.assertEqual(ledger.problems(), [])

    def test_commit_against_cancel(self):
        lender = make_lender()
        for amount in ["50", "100"] * 5:  # a part, and the share that would fill the loan
            loan = make_loan("100")
            before = balance(lender)
            committed, cancelled = together(
                lambda loan=loan, amount=amount: commit(lender, loan, amount),
                lambda loan=loan: cancel(loan.borrower, loan),
            )
            loan.refresh_from_db()
            if loan.status == "cancelled":
                self.assertEqual((cancelled.status_code, balance(lender)), (200, before))
                self.assertIn(committed.status_code, (201, 409))
            else:
                self.assertEqual((loan.status, committed.status_code, cancelled.status_code), ("active", 201, 409))
            self.assertEqual(ledger.problems(), [])

    def test_one_balance_cannot_fund_two_loans(self):
        lender = make_lender("100")
        first, second = make_loan("100"), make_loan("100")
        responses = together(lambda: commit(lender, first, "100"), lambda: commit(lender, second, "100"))
        self.assertEqual(sorted(r.status_code for r in responses), [201, 409])
        self.assertEqual(balance(lender), 0)
        self.assertEqual(ledger.problems(), [])
