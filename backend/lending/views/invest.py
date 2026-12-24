from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..idempotency import idempotent
from ..security import Approved, IsLender
from ..serializers import loans as forms
from ..services import auto_invest, loans, reports
from .wallet import KEY_HEADER, Pages


class Marketplace(APIView):
    permission_classes = [IsLender]
    pagination_class = Pages

    @extend_schema(parameters=[forms.MarketFilterSerializer], responses=forms.LoanSerializer(many=True))
    def get(self, request):
        data = forms.MarketFilterSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        pages = Pages()
        page = pages.paginate_queryset(loans.listed(**data.validated_data), request)
        return pages.get_paginated_response(forms.LoanSerializer(page, many=True).data)


class Portfolio(APIView):
    permission_classes = [IsLender]

    @extend_schema(parameters=[OpenApiParameter("page", int)], responses=forms.PortfolioSerializer)
    def get(self, request):
        pages = Pages()
        page = pages.paginate_queryset(reports.shares(request.user), request)
        response = pages.get_paginated_response(forms.ShareSerializer(page, many=True).data)
        totals, grades = reports.portfolio(request.user)
        response.data["totals"] = forms.PortfolioFiguresSerializer(totals).data
        response.data["grades"] = forms.GradePortfolioSerializer(grades, many=True).data
        return response


class Commitments(APIView):
    """Simulated money, held in escrow until the loan is full."""

    permission_classes = [IsLender, Approved]

    @extend_schema(
        parameters=[KEY_HEADER],
        request=forms.CommitSerializer,
        responses={201: forms.CommittedSerializer},
        examples=[OpenApiExample("Commit", {"amount": "100.00"}, request_only=True)],
    )
    @idempotent
    def post(self, request, pk):
        data = forms.CommitSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = loans.commit(request.user, pk, data.validated_data["amount"])
        return Response(forms.CommittedSerializer(result).data, status=201)


class RuleView(APIView):
    """Saving a rule is investing, so it needs an approved identity. Reading and removing do not."""

    def get_permissions(self):
        saving = self.request.method in ("POST", "PUT")
        return [IsLender(), Approved()] if saving else [IsLender()]


def rule_data(request):
    data = forms.RuleSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    return data.validated_data


class AutoInvestRules(RuleView):
    pagination_class = Pages

    @extend_schema(operation_id="auto_invest_list", responses=forms.RuleSerializer(many=True))
    def get(self, request):
        pages = Pages()
        page = pages.paginate_queryset(auto_invest.mine(request.user), request)
        return pages.get_paginated_response(forms.RuleSerializer(page, many=True).data)

    @extend_schema(request=forms.RuleSerializer, responses={201: forms.RuleSerializer})
    def post(self, request):
        rule = auto_invest.create(request.user, rule_data(request))
        return Response(forms.RuleSerializer(rule).data, status=201)


class AutoInvestRule(RuleView):
    @extend_schema(request=forms.RuleSerializer, responses=forms.RuleSerializer)
    def put(self, request, pk):
        rule = auto_invest.update(request.user, pk, rule_data(request))
        return Response(forms.RuleSerializer(rule).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        auto_invest.delete(request.user, pk)
        return Response(status=204)
