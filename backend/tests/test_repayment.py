import random
import uuid
from datetime import timedelta
from decimal import Decimal as D
from unittest.mock import patch

from django.core.management import call_command
from django.db.models import Sum
from django.test import TransactionTestCase

from lending.models import Commitment, Entry, Instalment, Loan, Posting
from lending.repositories import loans as records
from lending.services import ledger, repayment

from .helpers import client_for, together
from .test_loans import balance, commit, make_lender, make_loan


def active_loan(amount="1000", shares=("600", "400")):
    """A 6 month grade A loan, paid out, with money in the borrower's wallet to repay it."""
    loan = make_loan(amount)
    lenders = [make_lender() for _ in shares]
    for lender, share in zip(lenders, shares, strict=True):
        assert commit(lender, loan, share).status_code == 201
    ledger.deposit(loan.borrower, D(2000))
    loan.refresh_from_db()
    return loan, lenders


def post(loan, what, amount, key=None):
    return client_for(loan.borrower).post(
        f"/api/v1/loans/{loan.id}/{what}",
        {"amount": str(amount)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or uuid.uuid4().hex,
    )


def quoted(loan):
    return client_for(loan.borrower).get(f"/api/v1/loans/{loan.id}/payoff").json()


def rows(loan):
    return records.instalments(loan)


def later(loan, days):
    """Moves the loan's clock: everything the service calls today is that many days after the first due date."""
    day = rows(loan)[0].due_date + timedelta(days=days)
    return patch("lending.services.repayment.today", return_value=day)


class RepaymentTests(TransactionTestCase):
    def test_a_retried_payment_pays_once_and_never_more_than_is_payable(self):
        loan, (first, second) = active_loan()
        one = rows(loan)[0]
        due, key = one.principal + one.interest, uuid.uuid4().hex
        self.assertEqual(post(loan, "payments", due + D("0.01")).json()["code"], "over_payment")
        for _ in range(2):
            self.assertEqual(post(loan, "payments", due, key).status_code, 201)
        self.assertEqual(Entry.objects.filter(kind="repayment").count(), 1)
        self.assertEqual([r.paid_at is not None for r in rows(loan)[:2]], [True, False])
        # Servicing is 1% of what was repaid, taken from the lenders.
        charged = Posting.objects.filter(entry__kind="servicing_fee", amount__gt=0).get().amount
        self.assertEqual(charged, (due / 100).quantize(D("0.01")))
        self.assertEqual(balance(first) + balance(second), D(1000) + due - charged)
        self.assertEqual(ledger.problems(), [])
        self.assertEqual(client_for(first).get(f"/api/v1/loans/{loan.id}/payoff").status_code, 403)

    def test_the_last_payment_returns_exactly_what_remains_to_every_lender(self):
        loan, lenders = active_loan("100.07", ("33.36", "33.36", "33.35"))
        random.seed(8)
        with later(loan, 200):
            while Loan.objects.get(id=loan.id).status != "repaid":
                payable = D(client_for(loan.borrower).get(f"/api/v1/loans/{loan.id}").json()["payable"])
                amount = min(payable, D(random.randint(1, 900)) / 100)
                self.assertEqual(post(loan, "payments", amount).status_code, 201)
                self.assertEqual(ledger.problems(), [])
        for share in Commitment.objects.all():
            self.assertEqual(share.principal_repaid, share.amount)
        for entry in Entry.objects.filter(kind="servicing_fee"):
            for side in entry.postings.filter(amount__lt=0):
                repaid = Posting.objects.filter(account=side.account, entry__kind="repayment", entry__id__lt=entry.id)
                self.assertGreaterEqual(repaid.order_by("-id")[0].amount, -side.amount)
        self.assertEqual(post(loan, "payments", "1").json()["code"], "not_repayable")

    def test_late_fee_once_default_at_90_days_and_recovery(self):
        loan, _ = active_loan()
        first = rows(loan)[0]
        with later(loan, 5):
            repayment.run()
        self.assertEqual(rows(loan)[0].late_fee, 0)
        with later(loan, 6):
            call_command("run_jobs")  # the scheduler itself
            call_command("run_jobs")
        fee = max(D(15), ((first.principal + first.interest) / 20).quantize(D("0.01")))
        self.assertEqual([r.late_fee for r in rows(loan)[:2]], [fee, 0])
        with later(loan, 89):
            repayment.run()
        self.assertEqual(Loan.objects.get(id=loan.id).status, "active")
        with later(loan, 90):
            repayment.run()
            loan.refresh_from_db()
            self.assertEqual(loan.status, "defaulted")
            # Fee first, then interest, then principal, oldest instalment first.
            self.assertEqual(post(loan, "payments", fee + 1).status_code, 201)
            row = rows(loan)[0]
            self.assertEqual((row.fee_paid, row.interest_paid, row.principal_paid), (fee, D(1), D(0)))
            self.assertEqual(post(loan, "payoff", quoted(loan)["amount"]).json()["status"], "repaid")
        self.assertEqual(records.history(loan.borrower, first.due_date)[::2], (0, 1))
        self.assertEqual(ledger.problems(), [])

    def test_payoff_at_several_dates_and_a_stale_quote_is_refused(self):
        loan, _ = active_loan()
        schedule = rows(loan)
        start, one, two = records.disbursed_on(loan), schedule[0], schedule[1]
        half = start + (one.due_date - start) / 2
        middle = (one.interest * (half - start).days / (one.due_date - start).days).quantize(D("0.01"))
        for day, interest, fees in [
            (start, D(0), D(0)),  # the same day costs no interest
            (half, middle, D(0)),
            (one.due_date, one.interest, D(0)),  # a whole period costs the scheduled amount
            (two.due_date, one.interest + two.interest, max(D(15), (one.principal + one.interest) / 20)),
        ]:
            with patch("lending.services.repayment.today", return_value=day):
                quote = quoted(loan)
            expected = (interest, fees.quantize(D("0.01")), D(1000))
            self.assertEqual(tuple(D(quote[k]) for k in ("interest", "fees", "principal")), expected, day)

        with patch("lending.services.repayment.today", return_value=half):
            old = quoted(loan)["amount"]
            post(loan, "payments", "10")
            self.assertEqual(post(loan, "payoff", old).json()["code"], "stale_quote")
        with patch("lending.services.repayment.today", return_value=one.due_date):
            fresh = quoted(loan)["amount"]
        with patch("lending.services.repayment.today", return_value=one.due_date + timedelta(days=1)):
            self.assertEqual(post(loan, "payoff", fresh).json()["code"], "stale_quote")
            self.assertEqual(post(loan, "payoff", quoted(loan)["amount"]).json()["status"], "repaid")
        self.assertEqual(Instalment.objects.filter(paid_at=None).count(), 0)
        charged = Instalment.objects.aggregate(total=Sum("interest_paid"))["total"]
        self.assertLess(charged, Instalment.objects.aggregate(total=Sum("interest"))["total"])
        self.assertEqual(ledger.problems(), [])


class RepaymentRaceTests(TransactionTestCase):
    """Real connections against PostgreSQL."""

    def test_parallel_payments_of_one_instalment_take_effect_once(self):
        loan, _ = active_loan()
        one = rows(loan)[0]
        due = one.principal + one.interest
        responses = together(*[lambda: post(loan, "payments", due) for _ in range(8)])
        self.assertEqual(sorted(r.status_code for r in responses), [201] + [409] * 7)
        self.assertEqual(balance(loan.borrower), D(970) + 2000 - due)
        self.assertEqual(ledger.problems(), [])

    def test_two_schedulers_a_payment_and_a_payoff(self):
        for _ in range(3):
            loan, _ = active_loan()
            with later(loan, 100):
                amount = quoted(loan)["amount"]
                paid, settled, *jobs = together(
                    lambda loan=loan: post(loan, "payments", "20"),
                    lambda loan=loan, amount=amount: post(loan, "payoff", amount),
                    repayment.run,
                    repayment.run,
                )
            self.assertEqual(jobs, [None, None])
            loan.refresh_from_db()
            # Whichever came first, the other sees what it did.
            if settled.status_code == 201:
                self.assertEqual((loan.status, paid.json()["code"]), ("repaid", "not_repayable"))
            else:
                self.assertEqual((settled.json()["code"], paid.status_code), ("stale_quote", 201))
                self.assertEqual(loan.status, "defaulted")
            # Every instalment past its grace has exactly one fee of 15.00 (5% of these is less).
            day = rows(loan)[0].due_date + timedelta(days=100)
            late = [r for r in rows(loan) if r.due_date + timedelta(days=5) < day]
            self.assertEqual([r.late_fee for r in late], [D(15)] * len(late))  # 5% of these is less
            self.assertEqual(ledger.problems(), [])
