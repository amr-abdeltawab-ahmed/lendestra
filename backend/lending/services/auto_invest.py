"""
Auto-invest: the rules, and the scheduled job that commits for them through the same path as a lender.
Lock order: the loan, the rule, then the accounts.
"""

from django.db import transaction
from django.http import Http404
from django.utils import timezone

from ..repositories import loans, rules, users
from .loans import fund


def mine(user):
    return rules.of_lender(user)


def create(user, fields):
    return rules.create(user, fields)


def own_rule(user, pk):
    rule = rules.lock(pk)
    if rule is None or rule.lender_id != user.id:
        raise Http404
    return rule


def update(user, pk, fields):
    with transaction.atomic():
        rule = own_rule(user, pk)
        rules.update(rule, fields)
    return rule


def delete(user, pk):
    with transaction.atomic():
        rules.delete(own_rule(user, pk))


def run():
    """Oldest rule first, one match per transaction. Running twice, or two at once, commits nothing twice."""
    for rule in rules.oldest_first():
        for loan_id in loans.matching(timezone.now(), rule):
            match(rule.id, loan_id)


def match(rule_id, loan_id):
    """Everything is read again under the locks. A match that no longer fits is skipped."""
    with transaction.atomic():
        loan = loans.lock(loan_id)
        if loan.status != "open" or loan.funding_deadline <= timezone.now():
            return
        rule = rules.lock(rule_id)
        if rule is None or not rule.active or loan.grade not in rule.grades or loan.term_months > rule.max_term:
            return
        held = loans.commitments(loan)
        if any(c.lender_id == rule.lender_id for c in held) or not users.is_approved(rule.lender):
            return
        remaining = loan.amount - sum(c.amount for c in held)
        # A rule's amount is at least the smallest share, so less than that is only ever the whole remainder.
        amount = min(rule.amount_per_loan, remaining)

        def within_limits(cash):
            return (
                cash.balance - amount >= rule.cash_reserve and loans.exposure(rule.lender) + amount <= rule.max_exposure
            )

        fund(loan, rule.lender, amount, remaining, allow=within_limits)
