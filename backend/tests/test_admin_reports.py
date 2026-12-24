from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from unittest.mock import patch

from django.db import connection
from django.db.models import F, Sum
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from lending.models import Account, Commitment, Instalment, Loan, Posting
from lending.services import ledger, loans, repayment

from .helpers import client_for, make_user
from .test_loans import cancel, commit, make_lender, make_loan
from .test_repayment import active_loan, post, quoted, rows


def backdate(loan, days):
    Instalment.objects.filter(loan=loan).update(due_date=F("due_date") - timedelta(days=days))


def total(queryset, field="amount"):
    return queryset.aggregate(total=Sum(field, default=D(0)))["total"]


class AdminReportTests(TransactionTestCase):
    def get(self, path):
        with CaptureQueriesContext(connection) as queries:
            response = client_for(self.staff).get(f"/api/v1/admin/{path}")
        self.assertEqual(response.status_code, 200)
        return response.json(), len(queries)

    def setUp(self):
        self.staff = make_user("staff")

    def test_an_empty_platform_has_no_rates(self):
        data, _ = self.get("reports")
        self.assertEqual((data["funding_rate"], data["delinquency_rate"], data["problems"]), (None, None, []))
        self.assertEqual((data["volume"], data["principal_owed"], data["fee_income"]), ("0.00",) * 3)
        self.assertEqual(set(data["statuses"].values()), {0})
        self.assertEqual(self.get("loans")[0]["count"], 0)

    def test_figures_agree_with_the_ledger_and_queries_do_not_grow(self):
        partly, _ = active_loan()
        queries_for_one = self.get("reports")[1], self.get("loans")[1]
        current, _ = active_loan()
        repaid, _ = active_loan()
        late, _ = active_loan()
        bad, _ = active_loan()
        one = rows(partly)[0]
        self.assertEqual(post(partly, "payments", one.principal + one.interest).status_code, 201)
        self.assertEqual(post(repaid, "payoff", quoted(repaid)["amount"]).status_code, 201)
        backdate(late, 45)
        backdate(bad, 130)
        repayment.run()
        self.assertEqual(post(bad, "payments", "300").status_code, 201)  # a recovery
        lender = make_lender()
        open_, gone, expired = make_loan("1000"), make_loan("1000"), make_loan("1000")
        commit(lender, open_, "100")
        cancel(gone.borrower, gone)
        Loan.objects.filter(id=expired.id).update(funding_deadline=timezone.now())
        loans.expire_listings()

        data, queries = self.get("reports")
        self.assertEqual((queries, self.get("loans")[1]), queries_for_one)
        self.assertEqual(
            data["statuses"], {"open": 1, "active": 3, "cancelled": 1, "expired": 1, "repaid": 1, "defaulted": 1}
        )
        self.assertEqual((data["paid_out"], data["volume"]), (5, "5000.00"))
        self.assertEqual((data["listings_ended"], data["funding_rate"]), (7, "71.43"))

        def owed(*which):
            held = Commitment.objects.filter(loan__in=which)
            return total(held) - total(held, "principal_repaid")

        everything, behind = owed(partly, current, late, bad), owed(late, bad)
        self.assertEqual((D(data["principal_owed"]), D(data["principal_late"])), (everything, behind))
        self.assertEqual(D(data["delinquency_rate"]), (behind * 100 / everything).quantize(D("0.01")))
        platform = Posting.objects.filter(account__kind="fees")
        for name, kind in (("origination_fees", "origination_fee"), ("servicing_fees", "servicing_fee")):
            self.assertEqual(D(data[name]), total(platform.filter(entry__kind=kind)))
        self.assertEqual(D(data["fee_income"]), Account.objects.get(kind="fees").balance)
        self.assertEqual(data["origination_fees"], "150.00")
        self.assertEqual(data["problems"], [])
        Account.objects.filter(kind="fees").update(balance=F("balance") + 1)
        self.assertEqual(len(self.get("reports")[0]["problems"]), 1)

        listed = {row["id"]: row for row in self.get("loans")[0]["results"]}
        self.assertEqual(list(listed), sorted(listed, reverse=True))
        self.assertEqual(len(listed), 8)
        self.assertEqual((listed[late.id]["borrower"], listed[late.id]["raised"]), ("Test Person", "1000.00"))
        self.assertEqual(listed[late.id]["days_late"], (timezone.now().date() - rows(late)[0].due_date).days)
        self.assertEqual((listed[current.id]["days_late"], listed[open_.id]["next_due"]), (0, None))
        for query, expected in (
            ("overdue=true", {late.id, bad.id}),
            ("status=defaulted", {bad.id}),
            ("status=active&overdue=true", {late.id}),
            ("status=repaid&overdue=true", set()),
            ("status=", set(listed)),  # empty is no filter
        ):
            self.assertEqual({r["id"] for r in self.get(f"loans?{query}")[0]["results"]}, expected, query)
        staff = client_for(self.staff)
        for query in ("status=zzz", "overdue=maybe", "overdue=false"):
            self.assertEqual(staff.get(f"/api/v1/admin/loans?{query}").status_code, 400, query)
        self.assertEqual(staff.get("/api/v1/admin/loans?page=zzz").status_code, 404)
        for path in ("reports", "loans"):
            self.assertEqual(client_for(lender).get(f"/api/v1/admin/{path}").status_code, 403)
            self.assertEqual(client_for(bad.borrower).get(f"/api/v1/admin/{path}").status_code, 403)

    def test_ledger_entries_balance_and_filter(self):
        lender = make_lender()
        queries_for_one = self.get("ledger/entries")[1]
        with patch("django.utils.timezone.now", return_value=datetime(2026, 3, 1, 23, 30, tzinfo=UTC)):
            ledger.deposit(lender, D(5))
        loan, _ = active_loan()
        commit(lender, make_loan("1000"), "100")
        for _ in range(12):
            ledger.deposit(lender, D(1))

        first, queries = self.get("ledger/entries")
        self.assertEqual(queries, queries_for_one)
        second = self.get("ledger/entries?page=2")[0]["results"]
        everything = first["results"] + second
        self.assertEqual(len(everything), first["count"])
        self.assertEqual([e["id"] for e in everything], sorted((e["id"] for e in everything), reverse=True))
        for entry in everything:
            self.assertEqual(sum(D(p["amount"]) for p in entry["postings"]), 0, entry)

        def found(query):
            return self.get(f"ledger/entries?{query}")[0]["results"]

        (paid_out,) = found("kind=disbursement")
        self.assertEqual(paid_out["loan"], loan.id)
        borrower = next(p for p in paid_out["postings"] if p["user"])
        self.assertEqual((borrower["user"], borrower["amount"]), (loan.borrower_id, "1000.00"))
        self.assertEqual(borrower["name"], "Test Person")
        mine = found(f"user={lender.id}")
        self.assertEqual(len(mine), 15)
        self.assertTrue(all(lender.id in {p["user"] for p in e["postings"]} for e in mine))
        # The same days as in the wallet statement: UTC.
        day = "from=2026-03-01&to=2026-03-01"
        self.assertEqual([e["postings"][0]["amount"] for e in found(day)], ["5.00"])
        self.assertEqual(client_for(lender).get(f"/api/v1/wallet/statement?{day}").json()["count"], 1)
        self.assertEqual(found("from=2026-03-02&to=2026-03-01"), [])
        self.assertEqual(len(found("kind=&user=&from=&to=")), 20)

        staff = client_for(self.staff)
        for query in ("kind=zzz", "user=abc", "user=0", f"user={10**30}", "from=2026-13-01", "to=%00", "kind=%00"):
            self.assertEqual(staff.get(f"/api/v1/admin/ledger/entries?{query}").status_code, 400, query)
        self.assertEqual(client_for(lender).get("/api/v1/admin/ledger/entries").status_code, 403)
