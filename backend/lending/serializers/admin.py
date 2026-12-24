from rest_framework import serializers

from ..models import Entry, Loan
from ..services import repayment
from .wallet import PeriodSerializer, money


class ReportSerializer(serializers.Serializer):
    statuses = serializers.DictField(child=serializers.IntegerField())
    paid_out = serializers.IntegerField()
    volume = money()
    listings_ended = serializers.IntegerField()
    funding_rate = money(allow_null=True)  # percent
    principal_owed = money()
    principal_late = money()
    delinquency_rate = money(allow_null=True)  # percent
    origination_fees = money()
    servicing_fees = money()
    fee_income = money()
    problems = serializers.ListField(child=serializers.CharField())


class AdminLoanFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Loan.Status.values, required=False)
    overdue = serializers.ChoiceField(choices=["true"], required=False)


class AdminLoanSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    borrower = serializers.CharField(source="borrower.name")
    grade = serializers.CharField()
    apr = money()
    amount = money()
    raised = money()
    status = serializers.CharField()
    next_due = serializers.DateField(allow_null=True)
    days_late = serializers.SerializerMethodField()

    def get_days_late(self, loan) -> int:
        """Days since the oldest unpaid instalment was due; 0 when none is past its date."""
        return max((repayment.today() - loan.next_due).days, 0) if loan.next_due else 0


class EntryFilterSerializer(PeriodSerializer):
    def get_fields(self):
        return super().get_fields() | {
            "kind": serializers.ChoiceField(choices=Entry.Kind.values, required=False),
            "user": serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False),
        }


class PostingSerializer(serializers.Serializer):
    account = serializers.CharField(source="account.kind")
    user = serializers.IntegerField(source="account.user_id", allow_null=True)
    name = serializers.CharField(source="account.user.name", allow_null=True)
    amount = money()


class EntrySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    kind = serializers.CharField()
    loan = serializers.IntegerField(source="loan_id", allow_null=True)
    postings = PostingSerializer(many=True)
