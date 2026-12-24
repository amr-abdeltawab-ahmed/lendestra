"""Schedules and splits. Money is Decimal with two places; APR is a percentage, so 12 means 12% a year."""

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

CENT = Decimal("0.01")


class Instalment(NamedTuple):
    number: int
    due_date: date
    principal: Decimal
    interest: Decimal
    balance: Decimal  # principal still owed after this instalment


def to_cents(amount):
    return amount.quantize(CENT, ROUND_HALF_UP)


def add_months(start, months):
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return date(year, month + 1, min(start.day, monthrange(year, month + 1)[1]))


def schedule(amount, apr, term_months, start):
    """Annuity; the last instalment takes what is left. ValueError if the terms cannot be repaid that way."""
    rate = apr / 1200
    payment = to_cents(amount * rate / (1 - (1 + rate) ** -term_months) if rate else amount / term_months)
    balance, rows = to_cents(amount), []
    for number in range(1, term_months + 1):
        interest = to_cents(balance * apr / 1200)  # divide last, or exact half cents round down
        principal = balance if number == term_months else payment - interest
        # No principal: the loan never amortises. All of it too early: the later instalments would be zero.
        if principal <= 0 or (number < term_months and principal >= balance):
            raise ValueError("these terms cannot be repaid in equal instalments")
        balance -= principal
        rows.append(Instalment(number, add_months(start, number), principal, interest, balance))
    return rows


def split(amount, weights):
    """
    Divide `amount` in proportion to `weights` ({id: Decimal}) by largest remainder, ties to the lowest id.
    Nobody gets more than their weight as long as `amount` is not above the sum of the weights.
    """
    cents = {key: int(weight * 100) for key, weight in weights.items()}
    total, whole = int(amount * 100), sum(cents.values())
    shares = {key: total * weight // whole for key, weight in cents.items()}
    by_remainder = sorted(cents, key=lambda key: (-(total * cents[key] % whole), key))
    for key in by_remainder[: total - sum(shares.values())]:
        shares[key] += 1
    return {key: share * CENT for key, share in shares.items()}
