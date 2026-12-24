from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..idempotency import idempotent
from ..security import Approved, IsBorrower
from ..serializers import loans as forms
from ..services import loans, repayment
from .wallet import KEY_HEADER


class Quote(APIView):
    permission_classes = [IsBorrower]

    @extend_schema(parameters=[forms.TermsSerializer], responses=forms.QuoteSerializer)
    def get(self, request):
        data = forms.TermsSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        return Response(forms.QuoteSerializer(loans.quote(request.user, **data.validated_data)).data)


class Apply(APIView):
    permission_classes = [IsBorrower, Approved]

    @extend_schema(
        request=forms.ApplySerializer,
        responses={201: forms.StateSerializer},
        examples=[
            OpenApiExample(
                "Apply", {"amount": "1000.00", "term_months": 12, "purpose": "Work laptop"}, request_only=True
            )
        ],
    )
    def post(self, request):
        data = forms.ApplySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        loan = loans.apply(request.user, **data.validated_data)
        return Response({"loan": loan.id, "status": loan.status}, status=201)


class Loan(APIView):
    @extend_schema(responses=forms.LoanDetailSerializer)
    def get(self, request, pk):
        return Response(forms.LoanDetailSerializer(loans.detail(request.user, pk)).data)


class Schedule(APIView):
    @extend_schema(responses=forms.RowSerializer(many=True))
    def get(self, request, pk):
        return Response(forms.RowSerializer(loans.schedule(request.user, pk), many=True).data)


class Cancel(APIView):
    permission_classes = [IsBorrower]

    @extend_schema(parameters=[KEY_HEADER], request=None, responses=forms.StateSerializer)
    @idempotent
    def post(self, request, pk):
        return Response(forms.StateSerializer(loans.cancel(request.user, pk)).data)


def money_in(request):
    data = forms.PaymentSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    return data.validated_data["amount"]


class Payments(APIView):
    """Simulated: no real money moves."""

    permission_classes = [IsBorrower]

    @extend_schema(parameters=[KEY_HEADER], request=forms.PaymentSerializer, responses={201: forms.PaidSerializer})
    @idempotent
    def post(self, request, pk):
        paid = repayment.pay(request.user, pk, money_in(request))
        return Response(forms.PaidSerializer(paid).data, status=201)


class Payoff(APIView):
    """Simulated: no real money moves."""

    permission_classes = [IsBorrower]

    @extend_schema(responses=forms.PayoffSerializer)
    def get(self, request, pk):
        return Response(forms.PayoffSerializer(repayment.quote(request.user, pk)).data)

    @extend_schema(parameters=[KEY_HEADER], request=forms.PaymentSerializer, responses={201: forms.PaidSerializer})
    @idempotent
    def post(self, request, pk):
        paid = repayment.payoff(request.user, pk, money_in(request))
        return Response(forms.PaidSerializer(paid).data, status=201)
