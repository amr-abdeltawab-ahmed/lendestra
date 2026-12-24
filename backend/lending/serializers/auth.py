from django.contrib.auth.password_validation import validate_password
from django.core import exceptions
from rest_framework import serializers

from ..models import User
from ..repositories import users


def strong(password, user, field):
    try:
        validate_password(password, user)
    except exceptions.ValidationError as error:
        raise serializers.ValidationError({field: list(error.messages)}) from None


class UserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=User.Role.choices)
    identity_status = serializers.SerializerMethodField()

    def get_identity_status(self, user) -> str:
        return users.identity_status(user)


class SessionSerializer(serializers.Serializer):
    user = UserSerializer(allow_null=True)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    name = serializers.CharField(max_length=100)
    password = serializers.CharField(max_length=128, trim_whitespace=False)
    role = serializers.ChoiceField(choices=["borrower", "lender"])

    def validate(self, data):
        strong(data["password"], User(email=data["email"], name=data["name"]), "password")
        return data


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class PasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate(self, data):
        strong(data["new_password"], self.context["request"].user, "new_password")
        return data
