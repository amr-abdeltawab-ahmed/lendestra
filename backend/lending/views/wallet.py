import csv

from django.http import HttpResponse
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from ..idempotency import idempotent
from ..security import Approved, IsMember
from ..serializers import wallet as forms
from ..services import ledger

KEY_HEADER = OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER, required=True)


class Wallet(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=forms.WalletSerializer)
    def get(self, request):
        return Response(forms.WalletSerializer(ledger.wallet(request.user)).data)


class Money(APIView):
    permission_classes = [IsMember]
    serializer_class = operation = None

    @idempotent
    def post(self, request):
        data = self.serializer_class(data=request.data)
        data.is_valid(raise_exception=True)
        entry = self.operation(request.user, data.validated_data["amount"])
        receipt = {"entry": entry.id, "balance": ledger.wallet(request.user)["balance"]}
        return Response(forms.ReceiptSerializer(receipt).data, status=201)


@extend_schema(
    parameters=[KEY_HEADER],
    request=forms.DepositSerializer,
    responses={201: forms.ReceiptSerializer},
    examples=[OpenApiExample("Deposit", {"amount": "500.00"}, request_only=True)],
)
class Deposit(Money):
    """Simulated: no real money moves."""

    serializer_class = forms.DepositSerializer
    operation = staticmethod(ledger.deposit)


@extend_schema(parameters=[KEY_HEADER], request=forms.WithdrawalSerializer, responses={201: forms.ReceiptSerializer})
class Withdrawal(Money):
    """Simulated: no real money moves."""

    permission_classes = [IsMember, Approved]
    serializer_class = forms.WithdrawalSerializer
    operation = staticmethod(ledger.withdraw)


class Pages(PageNumberPagination):
    page_size = 20


class Statement(APIView):
    permission_classes = [IsMember]
    pagination_class = Pages  # for the API description; APIView itself does not read it

    @extend_schema(
        parameters=[forms.PeriodSerializer, OpenApiParameter("download", str, enum=["csv"])],
        responses=forms.StatementRowSerializer(many=True),
    )
    def get(self, request):
        period = forms.PeriodSerializer(data=request.query_params)
        period.is_valid(raise_exception=True)
        opening, postings = ledger.statement(request.user, *map(period.validated_data.get, ("from", "to")))
        context = {"opening": opening}
        if request.query_params.get("download") == "csv":
            return as_csv(forms.StatementRowSerializer(postings, many=True, context=context).data)
        pages = Pages()
        page = pages.paginate_queryset(postings, request)
        return pages.get_paginated_response(forms.StatementRowSerializer(page, many=True, context=context).data)


def as_csv(rows):
    # Every cell is written by the server (dates, kinds, numbers), so none can be a spreadsheet formula.
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="lendestra-statement.csv"'
    writer = csv.writer(response)
    writer.writerow(["date", "kind", "amount", "balance"])
    writer.writerows([row["created_at"], row["kind"], row["amount"], row["balance"]] for row in rows)
    return response
