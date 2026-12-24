"""
Paying a loan back. Every write happens under the loan's lock, then every account it touches in one call.
The job and the payments bring a loan up to date with the same function, so their order does not matter.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.http import Http404
from django.utils import timezone

from ..amortization import split, to_cents
from ..errors import not_repayable, over_payment, stale_quote
from ..repositories import ledger as accounts
from ..repositories import loans
from . import ledger

LATE_FEE_MINIMUM = Decimal("15.00")
LATE_FEE_RATE = Decimal("0.05")  # of the instalment; charged once, after the grace days
DEFAULT_AFTER = timedelta(days=90)
ZERO = Decimal("0.00")


def today():
    return timezone.now().date()


def owed(row):
    """(late fee, interest, principal) still unpaid, which is also the order they are paid in."""
    return row.late_fee - row.fee_paid, row.interest - row.interest_paid, row.principal - row.principal_paid


def total(rows):
    return sum((sum(owed(r)) for r in rows), ZERO)


def accrue(rows, day):
    """Puts the late fees that are due on the rows, in memory. Returns the rows it changed."""
    changed = []
    for row in rows:
        if row.paid_at is None and not row.late_fee and day > row.due_date + timedelta(days=loans.GRACE_DAYS):
            row.late_fee = max(LATE_FEE_MINIMUM, to_cents((row.principal + row.interest) * LATE_FEE_RATE))
            changed.append(row)
    return changed


def payable_rows(rows, day):
    """What is due, and the next instalment ahead of its date. Anything further is a payoff."""
    horizon = next((r.due_date for r in rows if r.due_date > day), rows[-1].due_date)
    return [r for r in rows if r.due_date <= horizon]


def standing(rows, day):
    accrue(rows, day)
    return {
        "payable": total(payable_rows(rows, day)),
        "overdue": total(r for r in rows if r.due_date < day),
        "repaid": sum((r.principal_paid for r in rows), ZERO),
    }


def refresh(loan, day):
    """Late fees and default, saved. Only under the loan's lock. Running it twice changes nothing."""
    rows = loans.instalments(loan)
    for row in accrue(rows, day):
        loans.save_instalment(row)
    if loan.status == "active" and any(r.paid_at is None and day - r.due_date >= DEFAULT_AFTER for r in rows):
        loans.mark_defaulted(loan, timezone.now())
    return rows


def run():
    """The scheduled job, one loan per transaction."""
    day = today()
    for loan_id in loans.behind(day - timedelta(days=loans.GRACE_DAYS)):
        with transaction.atomic():
            refresh(loans.lock(loan_id), day)


def own_loan(user, loan):
    if loan is None or loan.borrower_id != user.id:
        raise Http404
    if loan.status not in ("active", "defaulted"):
        raise not_repayable()
    return loan


def pay(user, loan_id, amount):
    with transaction.atomic():
        loan = own_loan(user, loans.lock(loan_id))
        day = today()
        rows = refresh(loan, day)
        due = payable_rows(rows, day)
        if amount > total(due):
            raise over_payment()
        parts, left = [ZERO, ZERO, ZERO], amount
        for row in due:
            if row.paid_at or not left:
                continue
            taken = []
            for unpaid in owed(row):
                taken.append(min(left, unpaid))
                left -= taken[-1]
            row.fee_paid += taken[0]
            row.interest_paid += taken[1]
            row.principal_paid += taken[2]
            if not sum(owed(row)):
                row.paid_at = timezone.now()
            loans.save_instalment(row)
            parts = [a + b for a, b in zip(parts, taken, strict=True)]
        distribute(loan, user, *parts)
        settle(loan, rows)
    return {"loan": loan.id, "paid": amount, "status": loan.status}


def payoff_parts(loan, rows, day):
    """
    Late fees, interest due, this period's interest by the days gone, and all the principal left.
    Returns the three totals and what each instalment is charged in interest.
    """
    interest, start = {}, loans.disbursed_on(loan)
    for row in rows:
        unpaid = owed(row)[1]
        if row.due_date <= day:
            interest[row.number] = unpaid
            start = row.due_date
            continue
        accrued = to_cents(row.interest * (day - start).days / (row.due_date - start).days)
        interest[row.number] = max(ZERO, accrued - row.interest_paid)
        break
    fees = sum((owed(r)[0] for r in rows), ZERO)
    principal = sum((owed(r)[2] for r in rows), ZERO)
    return fees, sum(interest.values(), ZERO), principal, interest


def quote(user, loan_id):
    loan = own_loan(user, loans.find(loan_id))
    day = today()
    rows = loans.instalments(loan)
    accrue(rows, day)
    fees, interest, principal, _ = payoff_parts(loan, rows, day)
    return {"date": day, "fees": fees, "interest": interest, "principal": principal} | {
        "amount": fees + interest + principal
    }


def payoff(user, loan_id, amount):
    """The quoted amount or nothing: a new day or another payment makes a quote stale."""
    with transaction.atomic():
        loan = own_loan(user, loans.lock(loan_id))
        day = today()
        rows = refresh(loan, day)
        fees, interest, principal, per_row = payoff_parts(loan, rows, day)
        if amount != fees + interest + principal:
            raise stale_quote()
        for row in rows:
            if row.paid_at is None:
                row.fee_paid = row.late_fee
                row.interest_paid += per_row.get(row.number, ZERO)  # later interest is never charged
                row.principal_paid = row.principal
                row.paid_at = timezone.now()
                loans.save_instalment(row)
        distribute(loan, user, fees, interest, principal)
        settle(loan, rows)
    return {"loan": loan.id, "paid": amount, "status": loan.status}


def distribute(loan, borrower, fees, interest, principal):
    """
    To the lenders in proportion to the principal each is still owed, then the servicing fee out of
    what each received. The last payment therefore returns exactly what remains to everyone.
    """
    held = loans.commitments(loan)
    weights = {c.id: c.amount - c.principal_repaid for c in held}
    by_part = [split(amount, weights) for amount in (fees, interest, principal)]
    received = {c.id: sum(part[c.id] for part in by_part) for c in held}
    paid = fees + interest + principal
    service = split(to_cents(paid * loan.servicing_rate), received)

    cash = {c.id: accounts.cash_account(c.lender).id for c in held}
    mine, platform = accounts.cash_account(borrower).id, accounts.system_account("fees").id
    accounts.lock_accounts([mine, platform, *cash.values()])
    moves = {cash[i]: amount for i, amount in received.items() if amount}
    ledger.post("repayment", borrower, moves | {mine: -paid}, loan=loan)
    if charged := sum(service.values()):
        moves = {cash[i]: -amount for i, amount in service.items() if amount}
        ledger.post("servicing_fee", None, moves | {platform: charged}, loan=loan)
    loans.add_repaid(held, by_part[2])


def settle(loan, rows):
    if all(r.paid_at for r in rows):
        loans.set_status(loan, "repaid")
