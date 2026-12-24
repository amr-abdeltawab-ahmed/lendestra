from datetime import timedelta
from decimal import Decimal

from ..amortization import to_cents
from ..models import Loan
from ..repositories import loans, reports
from . import ledger, repayment

NOTHING = dict.fromkeys(["received", "charged"], 0)


def figures(sums):
    """
    Interest and late fees are one figure: a repayment pays a lender fees, interest and principal in one
    posting, and only the principal is kept per share.
    """
    sums = NOTHING | sums
    earned = sums.pop("received") - sums["returned"]
    charged = sums.pop("charged")
    return sums | {"earned": earned, "servicing_fees": charged, "net_earned": earned - charged}


def portfolio(lender):
    totals, grades = reports.lender_figures(lender)
    return figures(totals), [{"grade": grade} | figures(sums) for grade, sums in grades.items()]


def shares(lender):
    return reports.lender_shares(lender)


def late_before():
    """An instalment due before this day, and still unpaid, is past its grace."""
    return repayment.today() - timedelta(days=loans.GRACE_DAYS)


def percent(part, whole):
    """None when there is nothing to divide by."""
    return to_cents(part * 100 / whole) if whole else None


def platform():
    counts = dict.fromkeys(Loan.Status.values, 0) | reports.loan_counts()
    # Volume: every loan ever paid out. Funding rate: of the listings that ended, those that filled.
    paid_out = sum(counts[s] for s in reports.PAID_OUT)
    ended = paid_out + counts["cancelled"] + counts["expired"]
    # Delinquency: of all principal still owed, the part on loans that are late or defaulted.
    principal = reports.principal_owed(late_before())
    return reports.fee_income() | {
        "statuses": counts,
        "paid_out": paid_out,
        "volume": reports.volume(),
        "listings_ended": ended,
        "funding_rate": percent(Decimal(paid_out), ended),
        "principal_owed": principal["owed"],
        "principal_late": principal["late"],
        "delinquency_rate": percent(principal["late"], principal["owed"]),
        "problems": ledger.problems(),  # reads the whole ledger on every request: the data is small
    }


def all_loans(status=None, overdue=None):
    return reports.all_loans(status, late_before() if overdue else None)
