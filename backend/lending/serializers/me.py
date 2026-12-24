from datetime import date
from decimal import Decimal

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from ..amortization import add_months
from .wallet import money


class VerificationSerializer(serializers.Serializer):
    status = serializers.CharField(read_only=True)
    reason = serializers.CharField(read_only=True)
    legal_name = serializers.CharField(max_length=100)
    date_of_birth = serializers.DateField()
    country = serializers.CharField(max_length=60)

    def validate_date_of_birth(self, value):
        if value.year < 1900 or add_months(value, 18 * 12) > date.today():
            raise serializers.ValidationError(_("You must be at least 18 years old."))
        return value


class ReviewSerializer(VerificationSerializer):
    id = serializers.IntegerField()
    email = serializers.EmailField(source="user.email")
    role = serializers.CharField(source="user.role")


class DecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approved", "rejected"])
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)

    def validate(self, data):
        if data["decision"] == "rejected" and not data.get("reason"):
            raise serializers.ValidationError({"reason": [_("Say why, so that the person can fix it.")]})
        return data


class FiguresSerializer(serializers.Serializer):
    monthly_income = money(min_value=Decimal(0), max_value=Decimal(1_000_000))
    monthly_debt = money(min_value=Decimal(0), max_value=Decimal(1_000_000))
    employment_months = serializers.IntegerField(min_value=0, max_value=720)


class ReasonSerializer(serializers.Serializer):
    code = serializers.CharField()
    points = serializers.IntegerField()


class CreditSerializer(serializers.Serializer):
    declared = serializers.BooleanField()
    monthly_income = money(allow_null=True)
    monthly_debt = money(allow_null=True)
    employment_months = serializers.IntegerField(allow_null=True)
    score = serializers.IntegerField()
    grade = serializers.CharField()
    apr = money()
    max_amount = money()
    reasons = ReasonSerializer(many=True)
