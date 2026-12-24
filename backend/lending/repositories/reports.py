"""Read-only figures, summed by the database."""

from decimal import Decimal

from django.db.models import Count, F, OuterRef, Q, Subquery, Sum

from ..models import Commitment, Instalment, Loan, Posting
from .loans import with_totals

# Cancelled and expired loans were refunded in full, so they are in no figure.
HELD = ["open", "active", "defaulted", "repaid"]


def total(expression, **where):
    return Sum(expression, filter=Q(**where), default=Decimal("0.00"))


def lender_figures(lender):
    """(totals, {grade: figures}): what the shares say, and what the ledger paid into the lender's cash."""
    owed = F("amount") - F("principal_repaid")
    shares = (
        Commitment.objects.filter(lender=lender, loan__status__in=HELD),
        "loan__grade",
        {
            "invested": total(owed, loan__status="active"),
            "waiting": total("amount", loan__status="open"),
            "defaulted": total(owed, loan__status="defaulted"),
            "returned": total("principal_repaid"),
        },
    )
    postings = (
        Posting.objects.filter(account__user=lender, entry__kind__in=["repayment", "servicing_fee"]),
        "entry__loan__grade",
        {
            "received": total("amount", entry__kind="repayment"),
            "charged": total(-F("amount"), entry__kind="servicing_fee"),
        },
    )
    totals, grades = {}, {}
    for rows, grade, sums in (shares, postings):
        totals |= rows.aggregate(**sums)
        for row in rows.values(letter=F(grade)).annotate(**sums).order_by("letter"):
            grades.setdefault(row.pop("letter"), {}).update(row)
    return totals, grades


def lender_shares(lender):
    """The lender's shares, newest first, each with the date of the oldest instalment still unpaid."""
    unpaid = Instalment.objects.filter(loan=OuterRef("loan_id"), paid_at=None).order_by("number")
    mine = Commitment.objects.filter(lender=lender).select_related("loan")
    return mine.annotate(next_due=Subquery(unpaid.values("due_date")[:1])).order_by("-id")


PAID_OUT = ["active", "repaid", "defaulted"]


def loan_counts():
    """{status: how many loans}."""
    return dict(Loan.objects.values_list("status").annotate(Count("id")))


def volume():
    """What the loans that were ever paid out add up to."""
    return Loan.objects.filter(status__in=PAID_OUT).aggregate(total=total("amount"))["total"]


def principal_owed(late_before):
    """All principal still owed, and the part on loans defaulted or with an instalment unpaid since before that day."""
    unpaid = Instalment.objects.filter(loan__status__in=["active", "defaulted"])
    late = unpaid.filter(Q(loan__status="defaulted") | Q(paid_at=None, due_date__lt=late_before)).values("loan_id")
    owed = F("principal") - F("principal_paid")
    return unpaid.aggregate(owed=total(owed), late=total(owed, loan_id__in=late))


def fee_income():
    """From the platform account's own postings."""
    return Posting.objects.filter(account__kind="fees").aggregate(
        origination_fees=total("amount", entry__kind="origination_fee"),
        servicing_fees=total("amount", entry__kind="servicing_fee"),
        fee_income=total("amount"),
    )


def all_loans(status, late_before):
    """Newest first, each with its borrower and the date of the oldest instalment still unpaid."""
    unpaid = Instalment.objects.filter(loan=OuterRef("pk"), paid_at=None).order_by("number")
    rows = with_totals().select_related("borrower").annotate(next_due=Subquery(unpaid.values("due_date")[:1]))
    if status:
        rows = rows.filter(status=status)
    if late_before:
        rows = rows.filter(next_due__lt=late_before)
    return rows.order_by("-id")
