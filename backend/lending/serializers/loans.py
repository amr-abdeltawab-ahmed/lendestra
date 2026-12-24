from decimal import Decimal

from django.utils.translation import gettext as _
from rest_framework import serializers

from ..scoring import GRADES, MIN_AMOUNT
from ..services.loans import MIN_COMMITMENT
from .me import ReasonSerializer
from .wallet import money

MAX_AMOUNT = GRADES["A"][2]


class TermsSerializer(serializers.Serializer):
    """The product limits. The rounding of a schedule is only small inside them."""

    amount = money(min_value=MIN_AMOUNT, max_value=MAX_AMOUNT)
    term_months = serializers.IntegerField(min_value=3, max_value=60)


class ApplySerializer(TermsSerializer):
    purpose = serializers.CharField(max_length=200)


class RowSerializer(serializers.Serializer):
    number = serializers.IntegerField()
    due_date = serializers.DateField()
    principal = money()
    interest = money()
    payment = money()
    balance = money()
    late_fee = money()
    paid = money()
    state = serializers.ChoiceField(choices=["upcoming", "due", "late", "paid"])


class QuoteSerializer(serializers.Serializer):
    grade = serializers.CharField()
    apr = money()
    origination_fee = money()
    received = money()
    monthly_payment = money()
    total_interest = money()
    total_repaid = money()
    schedule = RowSerializer(many=True)


class LoanSerializer(serializers.Serializer):
    """What anyone who may see a loan sees. Nothing here names the borrower."""

    id = serializers.IntegerField()
    amount = money()
    raised = money()
    remaining = serializers.SerializerMethodField()
    term_months = serializers.IntegerField()
    apr = money()
    grade = serializers.CharField()
    purpose = serializers.CharField()
    status = serializers.CharField()
    lenders = serializers.IntegerField()
    funding_deadline = serializers.DateTimeField()

    def get_remaining(self, loan) -> str:
        return f"{loan.amount - Decimal(loan.raised):.2f}"


class LoanDetailSerializer(LoanSerializer):
    mine = serializers.BooleanField()
    committed = money()
    automatic = serializers.BooleanField()
    shares = serializers.ListField(child=money())
    score_reasons = ReasonSerializer(many=True)
    origination_fee = money()
    monthly_payment = money()
    repaid = money()
    payable = money()
    overdue = money()


class CommitSerializer(serializers.Serializer):
    amount = money(min_value=Decimal("0.01"), max_value=MAX_AMOUNT)


class CommittedSerializer(serializers.Serializer):
    loan = serializers.IntegerField()
    committed = money()
    remaining = money()
    status = serializers.CharField()


class StateSerializer(serializers.Serializer):
    loan = serializers.IntegerField()
    status = serializers.CharField()


class RuleSerializer(serializers.Serializer):
    """An auto-invest rule, in and out. Every field is sent each time, so nothing changes by omission."""

    id = serializers.IntegerField(read_only=True)
    grades = serializers.ListField(child=serializers.ChoiceField(choices=list(GRADES)), allow_empty=False)
    max_term = serializers.IntegerField(min_value=3, max_value=60)
    amount_per_loan = money(min_value=MIN_COMMITMENT, max_value=MAX_AMOUNT)
    max_exposure = money(min_value=MIN_COMMITMENT)
    cash_reserve = money(min_value=Decimal("0"))
    active = serializers.BooleanField()
    created_at = serializers.DateTimeField(read_only=True)

    def validate_grades(self, grades):
        return "".join(sorted(set(grades)))

    def validate(self, data):
        if data["max_exposure"] < data["amount_per_loan"]:
            raise serializers.ValidationError(
                {"max_exposure": [_("The maximum exposure cannot be less than the amount per loan.")]}
            )
        return data


class MarketFilterSerializer(serializers.Serializer):
    grade = serializers.ChoiceField(choices=list(GRADES), required=False)
    term_months = serializers.IntegerField(min_value=3, max_value=60, required=False)


class PaymentSerializer(serializers.Serializer):
    amount = money(min_value=Decimal("0.01"))


class PaidSerializer(serializers.Serializer):
    loan = serializers.IntegerField()
    paid = money()
    status = serializers.CharField()


class PayoffSerializer(serializers.Serializer):
    date = serializers.DateField()
    fees = money()
    interest = money()
    principal = money()
    amount = money()


class PortfolioFiguresSerializer(serializers.Serializer):
    """`earned` is interest and late fees together; `net_earned` takes the servicing fees off."""

    invested = money()
    waiting = money()
    returned = money()
    earned = money()
    servicing_fees = money()
    net_earned = money()
    defaulted = money()


class GradePortfolioSerializer(PortfolioFiguresSerializer):
    grade = serializers.CharField()


class ShareSerializer(serializers.Serializer):
    """One lender's part of one loan."""

    loan = serializers.IntegerField(source="loan_id")
    purpose = serializers.CharField(source="loan.purpose")
    grade = serializers.CharField(source="loan.grade")
    apr = money(source="loan.apr")
    status = serializers.CharField(source="loan.status")
    amount = money()
    principal_repaid = money()
    next_due = serializers.DateField(allow_null=True)
    automatic = serializers.BooleanField()


class PortfolioSerializer(serializers.Serializer):
    """A page of shares, with the figures over all of them."""

    totals = PortfolioFiguresSerializer()
    grades = GradePortfolioSerializer(many=True)
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = ShareSerializer(many=True)
