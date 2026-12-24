from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..repositories import users
from ..security import IsBorrower, IsMember
from ..serializers import loans as loan_forms
from ..serializers import me as forms
from ..services import identity, loans
from .wallet import Pages


class Verification(APIView):
    """Simulated: no document is asked for or stored."""

    permission_classes = [IsMember]

    @extend_schema(responses=forms.VerificationSerializer)
    def get(self, request):
        return Response(forms.VerificationSerializer(users.profile(request.user)).data)

    @extend_schema(request=forms.VerificationSerializer, responses={201: forms.VerificationSerializer})
    def post(self, request):
        data = forms.VerificationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = identity.submit(request.user, **data.validated_data)
        return Response(forms.VerificationSerializer(profile).data, status=201)


class Credit(APIView):
    """A simulated score, not a credit bureau."""

    permission_classes = [IsBorrower]

    @extend_schema(responses=forms.CreditSerializer)
    def get(self, request):
        return Response(forms.CreditSerializer(identity.credit(request.user)).data)

    @extend_schema(request=forms.FiguresSerializer, responses=forms.CreditSerializer)
    def put(self, request):
        data = forms.FiguresSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(forms.CreditSerializer(identity.declare(request.user, **data.validated_data)).data)


class Loans(APIView):
    permission_classes = [IsBorrower]
    pagination_class = Pages

    @extend_schema(responses=loan_forms.LoanSerializer(many=True))
    def get(self, request):
        pages = Pages()
        page = pages.paginate_queryset(loans.mine(request.user), request)
        return pages.get_paginated_response(loan_forms.LoanSerializer(page, many=True).data)
