"""The simulated scorecard: not a credit bureau. Points add up to the score, each with a reason code."""

from decimal import Decimal
from typing import NamedTuple

from .amortization import to_cents

# Grade: (lowest score, APR, largest loan)
GRADES = {
    "A": (80, Decimal("8.00"), Decimal("50000.00")),
    "B": (65, Decimal("12.00"), Decimal("30000.00")),
    "C": (50, Decimal("18.00"), Decimal("15000.00")),
    "D": (35, Decimal("24.00"), Decimal("7500.00")),
    "E": (0, Decimal("32.00"), Decimal("2500.00")),
}
MIN_AMOUNT = Decimal("100.00")
INCOME_MULTIPLE = 10


class Score(NamedTuple):
    score: int  # 0 to 100
    grade: str
    apr: Decimal
    max_amount: Decimal  # zero: cannot borrow
    reasons: tuple  # (code, points), one per factor


def debt_reason(income, debt):
    if not income:
        return "debt_no_income", 0
    ratio = debt / income
    for limit, code, points in (
        ("0.10", "very_low", 40),
        ("0.20", "low", 30),
        ("0.35", "moderate", 20),
        ("0.50", "high", 10),
    ):
        if ratio <= Decimal(limit):
            return f"debt_{code}", points
    return "debt_very_high", 0


def income_reason(income):
    for least, code, points in ((5000, "high", 20), (3000, "good", 15), (1500, "moderate", 10)):
        if income >= least:
            return f"income_{code}", points
    return ("income_low", 5) if income else ("income_none", 0)


def employment_reason(months):
    for least, code, points in ((60, "long", 20), (24, "established", 15), (12, "one_year", 10), (6, "recent", 5)):
        if months >= least:
            return f"employment_{code}", points
    return "employment_new", 0


def history_reason(repaid_loans, late_instalments, defaulted_loans):
    if defaulted_loans:
        return "history_defaulted", 0
    if late_instalments:
        return "history_late", 5
    return ("history_repaid", 20) if repaid_loans else ("history_none", 10)


def score(monthly_income, monthly_debt, employment_months, repaid_loans=0, late_instalments=0, defaulted_loans=0):
    reasons = (
        debt_reason(monthly_income, monthly_debt),
        income_reason(monthly_income),
        employment_reason(employment_months),
        history_reason(repaid_loans, late_instalments, defaulted_loans),
    )
    total = sum(points for _, points in reasons)
    # A past default means grade E whatever the rest says.
    grade = "E" if defaulted_loans else next(g for g, (least, _, _) in GRADES.items() if total >= least)
    _, apr, cap = GRADES[grade]
    largest = min(cap, to_cents(monthly_income * INCOME_MULTIPLE))
    return Score(total, grade, apr, largest if largest >= MIN_AMOUNT else Decimal("0.00"), reasons)
