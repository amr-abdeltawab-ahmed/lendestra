"""Double entry: every movement is an entry whose postings add up to zero."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from ..errors import daily_limit, insufficient_funds
from ..repositories import ledger, loans

# Deposits are simulated, so they are capped.
DEPOSIT_LIMIT = Decimal("10000.00")
DAILY_DEPOSIT_LIMIT = Decimal("25000.00")


def post(kind, actor, moves, check=None, loan=None):
    """
    Lock the accounts, check, then write. `moves` is {account id: amount}. `check` runs under the locks.
    A balance below zero is refused here and, should this be wrong, by the database.
    """
    assert sum(moves.values()) == 0, "an entry must balance"
    with transaction.atomic():
        accounts = ledger.lock_accounts(moves)
        if check:
            check()
        for account_id, amount in moves.items():
            account = accounts[account_id]
            account.balance += amount
            if account.balance < 0 and account.kind != "external":
                raise insufficient_funds()
        return ledger.write_entry(kind, actor, accounts, moves, loan)


def deposit(user, amount):
    cash, bank = ledger.cash_account(user), ledger.system_account("external")

    def within_daily_limit():
        if ledger.deposited_on(cash, timezone.now().date()) + amount > DAILY_DEPOSIT_LIMIT:
            raise daily_limit()

    return post("deposit", user, {cash.id: amount, bank.id: -amount}, within_daily_limit)


def withdraw(user, amount):
    cash, bank = ledger.cash_account(user), ledger.system_account("external")
    return post("withdrawal", user, {cash.id: -amount, bank.id: amount})


def wallet(user):
    cash = ledger.cash_account(user)
    return {
        "balance": cash.balance,
        "deposit_limit": DEPOSIT_LIMIT,
        "daily_deposit_limit": DAILY_DEPOSIT_LIMIT,
        "deposited_today": ledger.deposited_on(cash, timezone.now().date()),
    }


def statement(user, start=None, end=None):
    cash = ledger.cash_account(user)
    opening = ledger.total_before(cash, start) if start else Decimal(0)
    return opening, ledger.statement(cash, start, end)


def entries(kind=None, user=None, start=None, end=None):
    return ledger.entries(kind, user, start, end)


def problems():
    """What `check_ledger` reports. Empty when the books are right."""
    return (
        [f"entry {i} does not balance" for i in ledger.unbalanced_entries()]
        + [f"account {i} differs from its postings" for i in ledger.drifted_accounts()]
        + ([f"escrow differs from the open commitments by {drift}"] if (drift := ledger.escrow_drift()) else [])
        + [f"loan {i} repayments disagree with its schedule" for i in loans.repayment_drift()]
    )
