from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Q, Sum

from ..models import Commitment, Entry, Instalment, Loan, Posting

# An instalment is late when it was not paid this many days after it was due.
GRACE_DAYS = 5


def history(borrower, today):
    """(loans repaid without a default, late instalments, loans that ever defaulted) on this platform."""
    mine = Loan.objects.filter(borrower=borrower)
    late = Instalment.objects.filter(
        Q(paid_at__isnull=True, due_date__lt=today - timedelta(days=GRACE_DAYS))
        | Q(paid_at__date__gt=F("due_date") + timedelta(days=GRACE_DAYS)),
        loan__borrower=borrower,
    )
    repaid = mine.filter(status="repaid", defaulted_at=None)
    return repaid.count(), late.count(), mine.exclude(defaulted_at=None).count()


def create(**fields):
    return Loan.objects.create(**fields)


def with_totals(loans=None):
    loans = Loan.objects.all() if loans is None else loans
    return loans.annotate(raised=Sum("commitments__amount", default=0), lenders=Count("commitments"))


def of_borrower(user):
    return with_totals(Loan.objects.filter(borrower=user)).order_by("-id")


def visible_to(user):
    """Staff see all; a borrower their own; a lender the open ones and those they are in."""
    if user.role == "staff":
        return with_totals()
    if user.role == "borrower":
        return with_totals(Loan.objects.filter(borrower=user))
    mine = Commitment.objects.filter(lender=user).values("loan_id")
    return with_totals(Loan.objects.filter(Q(status="open") | Q(id__in=mine)))


def listed(now, grade, term_months):
    loans = Loan.objects.filter(status="open", funding_deadline__gt=now)
    if grade:
        loans = loans.filter(grade=grade)
    if term_months:
        loans = loans.filter(term_months=term_months)
    return with_totals(loans).order_by("funding_deadline", "id")


def lock(pk):
    """Taken before any account lock."""
    return Loan.objects.select_for_update().filter(pk=pk).first()


def overdue_listings(now):
    return list(Loan.objects.filter(status="open", funding_deadline__lte=now).values_list("id", flat=True))


def set_status(loan, status):
    loan.status = status
    loan.save(update_fields=["status"])


def commitments(loan):
    return list(Commitment.objects.filter(loan=loan).order_by("id"))


def commit(loan, lender, amount, automatic=False):
    defaults = {"amount": amount, "automatic": automatic}
    commitment, created = Commitment.objects.get_or_create(loan=loan, lender=lender, defaults=defaults)
    if not created:
        commitment.amount += amount
        commitment.save(update_fields=["amount"])
    return commitment


def exposure(lender):
    """Principal the lender is still owed, open commitments included."""
    held = Commitment.objects.filter(lender=lender, loan__status__in=Loan.UNSETTLED)
    return held.aggregate(total=Sum(F("amount") - F("principal_repaid"), default=Decimal(0)))["total"]


def matching(now, rule):
    """Open loans the rule fits and its lender is not in yet, the closest deadline first."""
    fits = Loan.objects.filter(
        status="open", funding_deadline__gt=now, grade__in=list(rule.grades), term_months__lte=rule.max_term
    )
    fits = fits.exclude(commitments__lender=rule.lender_id).order_by("funding_deadline", "id")
    return list(fits.values_list("id", flat=True))


def add_instalments(loan, rows):
    Instalment.objects.bulk_create(
        Instalment(loan=loan, number=r.number, due_date=r.due_date, principal=r.principal, interest=r.interest)
        for r in rows
    )


def instalments(loan):
    return list(Instalment.objects.filter(loan=loan).order_by("number"))


def find(pk):
    return Loan.objects.filter(pk=pk).first()


def behind(due_before):
    """Loans with an instalment unpaid since before that day."""
    unpaid = Instalment.objects.filter(paid_at=None, due_date__lt=due_before, loan__status__in=["active", "defaulted"])
    return list(unpaid.values_list("loan_id", flat=True).distinct().order_by("loan_id"))


def save_instalment(row):
    row.save(update_fields=["late_fee", "fee_paid", "interest_paid", "principal_paid", "paid_at"])


def mark_defaulted(loan, now):
    loan.status, loan.defaulted_at = "defaulted", now
    loan.save(update_fields=["status", "defaulted_at"])


def add_repaid(held, principal):
    """`principal` is {commitment id: amount}."""
    for commitment in held:
        commitment.principal_repaid += principal[commitment.id]
    Commitment.objects.bulk_update(held, ["principal_repaid"])


def disbursed_on(loan):
    return Entry.objects.get(loan=loan, kind=Entry.Kind.DISBURSEMENT).created_at.date()


def repayment_drift():
    """
    Loans whose books disagree: what the ledger says the borrower repaid against what the instalments say,
    or the principal still owed to the lenders against the principal still unpaid.
    """
    paid_out = Loan.objects.filter(status__in=["active", "defaulted", "repaid"])
    ledger = dict(
        Posting.objects.filter(entry__kind=Entry.Kind.REPAYMENT, amount__lt=0)
        .values_list("entry__loan_id")
        .annotate(total=-Sum("amount"))
    )
    booked = {
        row["loan_id"]: row
        for row in Instalment.objects.values("loan_id").annotate(
            total=Sum(F("fee_paid") + F("interest_paid") + F("principal_paid")), principal=Sum("principal_paid")
        )
    }
    returned = dict(Commitment.objects.values_list("loan_id").annotate(total=Sum("principal_repaid")))
    return [
        loan.id
        for loan in paid_out
        if ledger.get(loan.id, 0) != booked[loan.id]["total"]
        or returned.get(loan.id, 0) != booked[loan.id]["principal"]
        or (loan.status == "repaid") != (booked[loan.id]["principal"] == loan.amount)
    ]
