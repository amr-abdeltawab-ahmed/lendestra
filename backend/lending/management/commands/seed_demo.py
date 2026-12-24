"""
Demo data, made through the services, so that the ledger is true. One thing is not as it would happen:
everything is recorded today, and to give some loans a past, their instalment due dates are moved back,
with the dates on which instalments were paid. Entries and postings are never edited.
"""

import secrets
from datetime import timedelta
from decimal import Decimal as D

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F

from ...models import Instalment
from ...repositories import loans as stored
from ...repositories import users
from ...services import auto_invest, identity, ledger, loans, repayment

# email: (name, role, declared monthly income, monthly debt, months employed)
PEOPLE = {
    "staff": ("Hana Mostafa", "staff"),
    "lender": ("Tarek Nabil", "lender"),
    "lender2": ("Elena Marsh", "lender"),
    "pending": ("Youssef Adel", "lender"),
    "borrower": ("Mariam Fahmy", "borrower", 9000, 600, 96),
    "borrower2": ("Omar Sami", "borrower", 4000, 700, 14),
    "borrower3": ("Jonas Weber", "borrower", 2600, 780, 8),
    "borrower4": ("Salma Ragab", "borrower", 3200, 900, 30),
    "borrower5": ("Adam Collins", "borrower", 1800, 800, 7),
}
EMAILS = {key: f"{key}@example.com" for key in PEOPLE}


def shift(loan, days):
    back = timedelta(days=days)  # a paid instalment moves whole, or it would count as paid late
    Instalment.objects.filter(loan=loan).update(due_date=F("due_date") - back, paid_at=F("paid_at") - back)


def person(key, password, staff):
    name, role, *figures = PEOPLE[key]
    user = users.create(EMAILS[key], password, name, role)
    if role != "staff":
        profile = identity.submit(user, name, "1991-04-12", "Egypt")
        if key != "pending":
            identity.decide(staff, profile.pk, "approved")
    if figures:
        identity.declare(user, *map(D, figures))
    return user


def lend(borrower, amount, term, purpose, *shares):
    """Lists a loan and commits each (lender, amount). A loan that fills is paid out."""
    loan = loans.apply(borrower, D(amount), term, purpose)
    for lender, share in shares:
        loans.commit(lender, loan.id, D(share))
    return loan


def repay(borrower, loan):
    """One instalment a month: the dates move back until the next one is due today, then it is paid."""
    ledger.deposit(borrower, loan.amount / 5)  # for the fee and the interest
    for number in range(loan.term_months):
        row = stored.instalments(loan)[number]
        shift(loan, (row.due_date - repayment.today()).days)
        repayment.pay(borrower, loan.id, row.principal + row.interest)


def seed(password):
    staff = person("staff", password, None)
    lender, second, _, mariam, omar, jonas, salma, adam = [person(k, password, staff) for k in list(PEOPLE)[1:]]
    for user in (lender, second):
        ledger.deposit(user, D(10000))

    repay(mariam, lend(mariam, 2400, 6, "A new oven for a home bakery", (lender, 1400), (second, 1000)))
    repay(omar, lend(omar, 1500, 3, "Repairing a delivery van", (lender, 1500)))
    repay(jonas, lend(jonas, 800, 4, "Tools for a bicycle repair stall", (second, 800)))

    current = lend(mariam, 9000, 24, "Fitting out a second bakery counter", (lender, 5000), (second, 4000))
    repayment.pay(mariam, current.id, sum(repayment.owed(stored.instalments(current)[0])))

    # Late: the first instalment is about two weeks overdue. Defaulted: it is over 90 days overdue.
    for borrower, amount, term, purpose, days in (
        (salma, 1200, 12, "Two sewing machines for a tailoring shop", 45),
        (adam, 900, 9, "A laptop and camera for freelance work", 130),
    ):
        loan = lend(borrower, amount, term, purpose, (lender, amount - 300), (second, 300))
        ledger.withdraw(borrower, D(amount) - loans.fee_of(D(amount), loan.origination_rate))  # spent
        shift(loan, days)
    repayment.run()

    lend(omar, 4000, 18, "Stock for a phone accessories shop", (lender, 1500))
    lend(jonas, 2000, 12, "A course and equipment for solar panel fitting", (lender, 300))
    rule = {"grades": "ABC", "max_term": 24, "amount_per_loan": D(250)}
    auto_invest.create(second, rule | {"max_exposure": D(8000), "cash_reserve": D(500)})
    auto_invest.run()


class Command(BaseCommand):
    help = "Create demo accounts and loans, once. Needs DEMO_MODE=1."

    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("Demo data is off. Set DEMO_MODE=1 to allow it.")
        password = secrets.token_urlsafe(12)
        with transaction.atomic():
            if users.any_with(EMAILS.values()):
                raise CommandError("The demo accounts already exist. Nothing was changed.")
            seed(password)
        self.stdout.write("Demo data created. These accounts share one password, shown only now.")
        for key, (name, role, *_) in PEOPLE.items():
            note = " (identity check waiting)" if key == "pending" else ""
            self.stdout.write(f"  {role:<9}{EMAILS[key]:<23}{name}{note}")
        self.stdout.write(f"Password: {password}")
