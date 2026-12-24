from datetime import timedelta
from decimal import Decimal as D

from django.db import connection
from django.db.models import Sum
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from lending.models import Commitment, Instalment, Loan, Posting
from lending.services import ledger, loans, repayment

from .helpers import client_for, make_user
from .test_loans import balance, cancel, commit, make_lender, make_loan
from .test_repayment import later, post, quoted, rows


def listing(lender, share, rest=None, grade="A"):
    """A loan of 1000 with this lender's share in it; `rest` from someone else pays it out."""
    loan = make_loan("1000")
    Loan.objects.filter(id=loan.id).update(grade=grade)
    assert commit(lender, loan, share).status_code == 201
    if rest:
        assert commit(make_lender(), loan, rest).status_code == 201
        ledger.deposit(loan.borrower, D(2000))
    loan.refresh_from_db()
    return loan


def posted(lender, kind, **where):
    rows = Posting.objects.filter(account__user=lender, entry__kind=kind, **where)
    return rows.aggregate(total=Sum("amount", default=D(0)))["total"]


class PortfolioTests(TransactionTestCase):
    def get(self, lender):
        with CaptureQueriesContext(connection) as queries:
            response = client_for(lender).get("/api/v1/portfolio")
        self.assertEqual(response.status_code, 200)
        return response.json(), len(queries)

    def test_figures_agree_with_the_ledger_and_queries_do_not_grow(self):
        lender = make_lender("10000")
        data, _ = self.get(lender)
        self.assertEqual(set(data["totals"].values()), {"0.00"})
        self.assertEqual((data["grades"], data["results"], data["count"]), ([], [], 0))

        partly = listing(lender, "333.33", "666.67")
        _, queries_for_one = self.get(lender)
        repaid = listing(lender, "200", "800", grade="B")
        bad = listing(lender, "500", "500", grade="C")
        listing(lender, "75")  # still open
        gone, late = listing(lender, "40"), listing(lender, "60")
        cancel(gone.borrower, gone)
        Loan.objects.filter(id=late.id).update(funding_deadline=timezone.now() - timedelta(days=1))
        loans.expire_listings()

        one = rows(partly)[0]
        self.assertEqual(post(partly, "payments", one.principal + one.interest).status_code, 201)
        with later(partly, 0):  # on its due date the second instalment can be paid into
            self.assertEqual(post(partly, "payments", "50").status_code, 201)
        self.assertEqual(post(repaid, "payoff", quoted(repaid)["amount"]).status_code, 201)
        with later(bad, 100):
            repayment.run()
            self.assertEqual(post(bad, "payments", "250").status_code, 201)  # a recovery, late fees first
        self.assertGreater(Instalment.objects.aggregate(total=Sum("fee_paid"))["total"], 0)

        data, queries = self.get(lender)
        self.assertEqual(queries, queries_for_one)
        totals = {name: D(value) for name, value in data["totals"].items()}
        returned = dict(Commitment.objects.filter(lender=lender).values_list("loan_id", "principal_repaid"))
        self.assertEqual(totals["invested"], D("333.33") - returned[partly.id])
        self.assertEqual(totals["defaulted"], 500 - returned[bad.id])
        self.assertEqual((totals["waiting"], totals["returned"]), (D(75), sum(returned.values())))
        self.assertEqual(totals["earned"], posted(lender, "repayment") - totals["returned"])
        self.assertEqual(totals["servicing_fees"], -posted(lender, "servicing_fee"))
        self.assertEqual(totals["net_earned"], totals["earned"] - totals["servicing_fees"])
        # The wallet closes the circle: what was put in, less what is still out, plus what was earned.
        out = totals["invested"] + totals["waiting"] + totals["defaulted"]
        self.assertEqual(balance(lender), 10000 - out + totals["net_earned"])

        self.assertEqual([g["grade"] for g in data["grades"]], ["A", "B", "C"])
        for name, value in totals.items():
            self.assertEqual(sum(D(g[name]) for g in data["grades"]), value, name)
        for row, loan in zip(data["grades"], (partly, repaid, bad), strict=True):
            paid = posted(lender, "repayment", entry__loan__grade=row["grade"])
            self.assertEqual(D(row["earned"]), paid - returned[loan.id])

        found = {s["loan"]: s for s in data["results"]}
        self.assertEqual(data["count"], 6)
        self.assertEqual(found[partly.id]["next_due"], str(rows(partly)[1].due_date))
        self.assertIsNone(found[repaid.id]["next_due"])
        self.assertEqual((found[bad.id]["status"], found[gone.id]["status"]), ("defaulted", "cancelled"))
        self.assertEqual((found[late.id]["status"], found[late.id]["amount"]), ("expired", "60.00"))
        self.assertEqual(self.get(make_user("lender"))[0]["count"], 0)
