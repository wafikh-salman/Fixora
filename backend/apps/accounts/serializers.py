import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction

from rest_framework import serializers

from .models import User, CustomerProfile


class CustomerRegistrationSerializer(serializers.Serializer):

    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=16)
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_full_name(self, value):
        value = " ".join(value.split())

        if len(value) < 2:
            raise serializers.ValidationError(
                "Full name must contain at least 2 characters."
            )

        if not all(
            char.isalpha() or char.isspace() or char in ".'’-"
            for char in value
        ):
            raise serializers.ValidationError(
                "Full name contains invalid characters."
            )

        return value

    def validate_email(self, value):
        value = value.strip().lower()

        if len(value) > 254:
            raise serializers.ValidationError(
                "Email address is too long."
            )

        try:
            validate_email(value)
        except DjangoValidationError:
            raise serializers.ValidationError(
                "Enter a valid email address."
            )

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )

        return value

    def validate_phone(self, value):
        value = value.strip()

        if value.startswith("+91"):
            value = value[3:]

        elif value.startswith("91") and len(value) == 12:
            value = value[2:]

        if not re.fullmatch(r"[6-9]\d{9}", value):
            raise serializers.ValidationError(
                "Enter a valid 10-digit Indian mobile number."
            )

        normalized_phone = "+91" + value

        if User.objects.filter(phone=normalized_phone).exists():
            raise serializers.ValidationError(
                "An account with this phone number already exists."
            )

        return normalized_phone

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError(
                "Password must contain at least 8 characters."
            )

        if not re.search(r"[A-Z]", value):
            raise serializers.ValidationError(
                "Password must contain an uppercase letter."
            )

        if not re.search(r"[a-z]", value):
            raise serializers.ValidationError(
                "Password must contain a lowercase letter."
            )

        if not re.search(r"\d", value):
            raise serializers.ValidationError(
                "Password must contain a number."
            )

        if not re.search(r"[^A-Za-z0-9]", value):
            raise serializers.ValidationError(
                "Password must contain a special character."
            )

        try:
            validate_password(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "Passwords do not match."
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop("confirm_password")

        password = validated_data.pop("password")
        full_name = validated_data.pop("full_name")

        user = User.objects.create_user(
            password=password,
            role=User.Role.CUSTOMER,
            is_active=False,
            **validated_data
        )

        CustomerProfile.objects.create(
            user=user,
            full_name=full_name
        )

        return user


class CustomerOTPVerificationSerializer(serializers.Serializer):

    email = serializers.EmailField()
    otp = serializers.RegexField(
        regex=r"^\d{6}$",
        min_length=6,
        max_length=6,
        trim_whitespace=False
    )

    def validate_email(self, value):
        return value.strip().lower()


class CustomerOTPResendSerializer(serializers.Serializer):

    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class CustomerLoginSerializer(serializers.Serializer):

    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate_email(self, value):
        return value.strip().lower()


class CustomerLogoutSerializer(serializers.Serializer):

    refresh = serializers.CharField(write_only=True, trim_whitespace=True)


class CustomerForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.strip().lower()


class CustomerResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=100)
    token = serializers.CharField(max_length=200, write_only=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_password(self, value):
        # Reuse the current registration policy without changing registration.
        return CustomerRegistrationSerializer().validate_password(value)

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                'confirm_password': 'Passwords do not match.'
            })
        return attrs
