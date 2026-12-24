"""
Loan states and the money that moves with them. Lock order: the loan, then every account the step
touches, in one call, by id.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from .. import amortization
from ..errors import below_minimum, cannot_borrow, has_loan, loan_closed, over_commit, terms_unavailable
from ..repositories import ledger as accounts
from ..repositories import loans
from . import identity, ledger, repayment

ORIGINATION_RATE = Decimal("0.03")  # taken from what the borrower receives
SERVICING_RATE = Decimal("0.01")  # of repayments, from the lenders
FUNDING_WINDOW = timedelta(days=14)
MIN_COMMITMENT = Decimal("25.00")


def plan(amount, apr, term_months, start):
    try:
        return amortization.schedule(amount, apr, term_months, start)
    except ValueError:
        raise terms_unavailable() from None


def offer(user, amount):
    """The borrower's grade, after checking that they may ask for this much."""
    credit = identity.credit(user)
    if not credit["max_amount"]:
        raise cannot_borrow()
    if amount > credit["max_amount"]:
        message = _("The most you can borrow is $%(max)s.") % {"max": f"{credit['max_amount']:,}"}
        raise ValidationError({"amount": [message]})
    return credit


def fee_of(amount, rate):
    return amortization.to_cents(amount * rate)


def quote(user, amount, term_months):
    credit = offer(user, amount)
    rows = plan(amount, credit["apr"], term_months, timezone.now().date())
    fee = fee_of(amount, ORIGINATION_RATE)
    interest = sum(r.interest for r in rows)
    return {
        "grade": credit["grade"],
        "apr": credit["apr"],
        "origination_fee": fee,
        "received": amount - fee,
        "monthly_payment": rows[0].principal + rows[0].interest,
        "total_interest": interest,
        "total_repaid": amount + interest,
        "schedule": [with_payment(r) for r in rows],
    }


def with_payment(row):
    values = {**row._asdict(), "payment": row.principal + row.interest}
    return values | {"late_fee": repayment.ZERO, "paid": repayment.ZERO, "state": "upcoming"}


def apply(user, amount, term_months, purpose):
    credit = offer(user, amount)
    plan(amount, credit["apr"], term_months, timezone.now().date())
    try:
        with transaction.atomic():
            return loans.create(
                borrower=user,
                amount=amount,
                term_months=term_months,
                purpose=purpose,
                grade=credit["grade"],
                apr=credit["apr"],
                score=credit["score"],
                reasons=[[r["code"], r["points"]] for r in credit["reasons"]],
                origination_rate=ORIGINATION_RATE,
                servicing_rate=SERVICING_RATE,
                funding_deadline=timezone.now() + FUNDING_WINDOW,
            )
    except IntegrityError:
        raise has_loan() from None


def commit(lender, loan_id, amount):
    """Over-commitment is refused, never trimmed. The commitment that fills the loan pays it out."""
    with transaction.atomic():
        loan = loans.lock(loan_id)
        if loan is None:
            raise Http404
        if loan.status != "open" or loan.funding_deadline <= timezone.now():
            raise loan_closed()
        remaining = loan.amount - sum(c.amount for c in loans.commitments(loan))
        if amount > remaining:
            raise over_commit()
        if amount < MIN_COMMITMENT and amount != remaining:
            raise below_minimum()

        mine = fund(loan, lender, amount, remaining)
    return {"loan": loan.id, "committed": mine.amount, "remaining": remaining - amount, "status": loan.status}


def fund(loan, lender, amount, remaining, allow=None):
    """
    Only under the loan's lock, on an open loan. `allow` sees the lender's locked cash account and may
    refuse, which is how an auto-invest rule is checked: nothing is written then.
    """
    cash = accounts.cash_account(lender)
    escrow, fees = accounts.system_account("escrow"), accounts.system_account("fees")
    borrower = accounts.cash_account(loan.borrower)
    locked = accounts.lock_accounts([cash.id, escrow.id, fees.id, borrower.id])
    if allow and not allow(locked[cash.id]):
        return None

    automatic = allow is not None
    actor = None if automatic else lender  # null: the system
    ledger.post("commitment", actor, {cash.id: -amount, escrow.id: amount}, loan=loan)
    mine = loans.commit(loan, lender, amount, automatic)
    if amount == remaining:
        disburse(loan, escrow, borrower, fees)
    return mine


def disburse(loan, escrow, borrower, fees):
    """Only ever called under the loan's lock, on an open loan, which leaves that state here."""
    ledger.post("disbursement", None, {escrow.id: -loan.amount, borrower.id: loan.amount}, loan=loan)
    if fee := fee_of(loan.amount, loan.origination_rate):
        ledger.post("origination_fee", None, {borrower.id: -fee, fees.id: fee}, loan=loan)
    loans.add_instalments(loan, plan(loan.amount, loan.apr, loan.term_months, timezone.now().date()))
    loans.set_status(loan, "active")


def cancel(user, loan_id):
    with transaction.atomic():
        loan = loans.lock(loan_id)
        if loan is None or loan.borrower_id != user.id:
            raise Http404
        if loan.status != "open":
            raise loan_closed()
        close(loan, "cancelled", user)
    return {"loan": loan.id, "status": loan.status}


def expire_listings():
    """Safe to run twice or late: each loan is re-read under its lock."""
    for loan_id in loans.overdue_listings(timezone.now()):
        with transaction.atomic():
            loan = loans.lock(loan_id)
            if loan.status == "open":
                close(loan, "expired", None)


def close(loan, status, actor):
    """Every lender gets back exactly what they put in."""
    if held := loans.commitments(loan):
        escrow = accounts.system_account("escrow")
        moves = {accounts.cash_account(c.lender).id: c.amount for c in held}
        moves[escrow.id] = -sum(c.amount for c in held)
        ledger.post("refund", actor, moves, loan=loan)
    loans.set_status(loan, status)


def mine(user):
    return loans.of_borrower(user)


def listed(grade=None, term_months=None):
    return loans.listed(timezone.now(), grade, term_months)


def visible(user, loan_id):
    loan = loans.visible_to(user).filter(pk=loan_id).first()
    if loan is None:
        raise Http404
    return loan


def detail(user, loan_id):
    """What this reader may know. A lender learns nothing about the borrower or the other lenders."""
    loan = visible(user, loan_id)
    held = loans.commitments(loan)
    committed = sum((c.amount for c in held if c.lender_id == user.id), Decimal(0))
    owner = user.role in ("borrower", "staff")
    shares = [c.amount for c in held] if owner else [a for a in (committed, loan.raised - committed) if a]
    fee = fee_of(loan.amount, loan.origination_rate)
    first = plan(loan.amount, loan.apr, loan.term_months, loan.listed_at.date())[0]
    loan.shares, loan.committed, loan.origination_fee = shares, committed, fee
    loan.automatic = any(c.automatic for c in held if c.lender_id == user.id)
    loan.monthly_payment = first.principal + first.interest
    loan.mine = user.id == loan.borrower_id
    loan.score_reasons = [{"code": code, "points": points} for code, points in loan.reasons] if owner else []
    rows = loans.instalments(loan)
    standing = repayment.standing(rows, repayment.today()) if rows else {}
    loan.repaid = standing.get("repaid", repayment.ZERO)
    # What is due now is the borrower's business; a lender sees it in the schedule.
    for name in ("payable", "overdue"):
        setattr(loan, name, standing.get(name, repayment.ZERO) if owner else repayment.ZERO)
    return loan


def schedule(user, loan_id):
    """The stored instalments once paid out; a preview while open; nothing for a loan that never was."""
    loan = visible(user, loan_id)
    if loan.status in ("cancelled", "expired"):
        return []
    if loan.status == "open":
        return [with_payment(r) for r in plan(loan.amount, loan.apr, loan.term_months, timezone.now().date())]
    balance, rows, day = loan.amount, [], repayment.today()
    stored = loans.instalments(loan)
    repayment.accrue(stored, day)
    for row in stored:
        balance -= row.principal
        state = "paid" if row.paid_at else "late" if row.due_date < day else "due" if row.due_date == day else None
        rows.append(
            {
                "number": row.number,
                "due_date": row.due_date,
                "principal": row.principal,
                "interest": row.interest,
                "payment": row.principal + row.interest,
                "balance": balance,
                "late_fee": row.late_fee,
                "paid": row.fee_paid + row.interest_paid + row.principal_paid,
                "state": state or "upcoming",
            }
        )
    return rows
