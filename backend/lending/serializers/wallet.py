from decimal import Decimal

from rest_framework import serializers

from ..services.ledger import DEPOSIT_LIMIT


def money(**kwargs):
    return serializers.DecimalField(max_digits=14, decimal_places=2, **kwargs)


def money_examples(result, **_):
    """For the API description: without an example, Swagger UI invents amounts such as "-33756945."."""
    for schema in result["components"]["schemas"].values():
        for field in schema.get("properties", {}).values():
            if field.get("format") == "decimal":
                field["example"] = "100.00"
    return result


class DepositSerializer(serializers.Serializer):
    amount = money(min_value=Decimal("1.00"), max_value=DEPOSIT_LIMIT)


class WithdrawalSerializer(serializers.Serializer):
    amount = money(min_value=Decimal("1.00"))


class WalletSerializer(serializers.Serializer):
    balance = money()
    deposit_limit = money()
    daily_deposit_limit = money()
    deposited_today = money()


class ReceiptSerializer(serializers.Serializer):
    entry = serializers.IntegerField()
    balance = money()


class PeriodSerializer(serializers.Serializer):
    def get_fields(self):
        # `from` is a Python word, so the fields are named here.
        return {"from": serializers.DateField(required=False), "to": serializers.DateField(required=False)}


class StatementRowSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.CharField(source="entry.kind")
    created_at = serializers.DateTimeField(source="entry.created_at")
    amount = money()
    balance = serializers.SerializerMethodField()

    def get_balance(self, posting) -> str:
        return f"{self.context['opening'] + posting.running:.2f}"
