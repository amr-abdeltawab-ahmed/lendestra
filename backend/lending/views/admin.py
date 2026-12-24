from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..repositories import users
from ..security import IsStaff
from ..serializers import admin as figures
from ..serializers import me as forms
from ..services import identity, ledger, reports
from .wallet import Pages


class Verifications(APIView):
    permission_classes = [IsStaff]
    pagination_class = Pages

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=["pending", "approved", "rejected"])],
        responses=forms.ReviewSerializer(many=True),
    )
    def get(self, request):
        pages = Pages()
        page = pages.paginate_queryset(users.verifications(request.query_params.get("status")), request)
        return pages.get_paginated_response(forms.ReviewSerializer(page, many=True).data)


class Decision(APIView):
    permission_classes = [IsStaff]

    @extend_schema(request=forms.DecisionSerializer, responses=forms.ReviewSerializer)
    def post(self, request, pk):
        data = forms.DecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(forms.ReviewSerializer(identity.decide(request.user, pk, **data.validated_data)).data)


class Reports(APIView):
    permission_classes = [IsStaff]

    @extend_schema(responses=figures.ReportSerializer)
    def get(self, request):
        return Response(figures.ReportSerializer(reports.platform()).data)


class Loans(APIView):
    permission_classes = [IsStaff]
    pagination_class = Pages

    @extend_schema(
        operation_id="admin_loans_list",
        parameters=[figures.AdminLoanFilterSerializer],
        responses=figures.AdminLoanSerializer(many=True),
    )
    def get(self, request):
        data = figures.AdminLoanFilterSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        pages = Pages()
        page = pages.paginate_queryset(reports.all_loans(**data.validated_data), request)
        return pages.get_paginated_response(figures.AdminLoanSerializer(page, many=True).data)


class Entries(APIView):
    permission_classes = [IsStaff]
    pagination_class = Pages

    @extend_schema(parameters=[figures.EntryFilterSerializer], responses=figures.EntrySerializer(many=True))
    def get(self, request):
        data = figures.EntryFilterSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        chosen = map(data.validated_data.get, ("kind", "user", "from", "to"))
        pages = Pages()
        page = pages.paginate_queryset(ledger.entries(*chosen), request)
        return pages.get_paginated_response(figures.EntrySerializer(page, many=True).data)
