import os
import re
import warnings

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.urls import reverse

from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from .models import CustomerAddress, User, CustomerProfile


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


class CustomerProfileReadSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    phone = serializers.CharField(
        read_only=True,
        allow_null=True,
        allow_blank=True,
    )
    role = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    full_name = serializers.SerializerMethodField()
    profile_photo_url = serializers.SerializerMethodField()

    def get_full_name(self, user):
        customer_profile = getattr(user, 'customer_profile', None)
        if customer_profile is None:
            return ''
        return customer_profile.full_name

    def get_profile_photo_url(self, user):
        customer_profile = getattr(user, 'customer_profile', None)
        if customer_profile is None or not customer_profile.profile_photo:
            return None
        return reverse('customer-profile-photo')


class CustomerProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)

    def validate_full_name(self, value):
        return CustomerRegistrationSerializer().validate_full_name(value)

    def validate(self, attrs):
        read_only_fields = (
            'id',
            'email',
            'phone',
            'role',
            'is_active',
            'profile_photo_url',
        )
        read_only_errors = {}

        for field_name in read_only_fields:
            if field_name in self.initial_data:
                read_only_errors[field_name] = 'This field is read-only.'

        if read_only_errors:
            raise serializers.ValidationError(read_only_errors)

        return attrs

    def update(self, user, validated_data):
        if 'full_name' not in validated_data:
            return user

        customer_profile = getattr(user, 'customer_profile', None)
        if customer_profile is None:
            CustomerProfile.objects.create(
                user=user,
                full_name=validated_data['full_name'],
            )
            return user

        customer_profile.full_name = validated_data['full_name']
        customer_profile.save(update_fields=['full_name', 'updated_at'])
        return user


class CustomerProfilePhotoUploadSerializer(serializers.Serializer):
    profile_photo = serializers.FileField()

    def validate_profile_photo(self, uploaded_file):
        maximum_file_size = 2 * 1024 * 1024
        maximum_image_dimension = 5000
        maximum_image_pixels = 25_000_000

        if uploaded_file.size > maximum_file_size:
            raise serializers.ValidationError(
                'Profile photo must be 2 MB or smaller.'
            )

        extension = os.path.splitext(uploaded_file.name)[1].lower()
        allowed_formats = {
            '.jpg': 'JPEG',
            '.jpeg': 'JPEG',
            '.png': 'PNG',
        }
        if extension not in allowed_formats:
            raise serializers.ValidationError(
                'Profile photo must be a JPG, JPEG, or PNG image.'
            )

        uploaded_file.seek(0)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(uploaded_file) as image:
                    image_format = image.format
                    image_width, image_height = image.size

                    if (
                        image_width > maximum_image_dimension
                        or image_height > maximum_image_dimension
                        or image_width * image_height > maximum_image_pixels
                    ):
                        raise serializers.ValidationError(
                            'Profile photo dimensions must not exceed '
                            '5000 by 5000 pixels.'
                        )

                    image.verify()
        except (
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ):
            raise serializers.ValidationError(
                'The uploaded image is invalid or its dimensions are too large.'
            )
        finally:
            uploaded_file.seek(0)

        if image_format != allowed_formats[extension]:
            raise serializers.ValidationError(
                'The file extension does not match the image format.'
            )

        return uploaded_file


class CustomerAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddress
        fields = [
            "id",
            "label",
            "house_flat_number",
            "building_apartment",
            "street",
            "locality",
            "city",
            "district",
            "state",
            "pincode",
            "landmark",
            "formatted_address",
            "latitude",
            "longitude",
            "google_place_id",
            "selection_method",
            "is_default",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "formatted_address",
            "google_place_id",
            "selection_method",
            "is_default",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        protected_fields = (
            "formatted_address",
            "google_place_id",
            "selection_method",
            "user",
            "is_default",
        )
        protected_errors = {}

        for field_name in protected_fields:
            if field_name in self.initial_data:
                protected_errors[field_name] = "This field is managed by the server."

        if protected_errors:
            raise serializers.ValidationError(protected_errors)

        if self.partial:
            has_latitude = "latitude" in self.initial_data
            has_longitude = "longitude" in self.initial_data
            if has_latitude != has_longitude:
                raise serializers.ValidationError({
                    "coordinates": "Latitude and longitude must be provided together."
                })

        latitude = attrs.get("latitude")
        longitude = attrs.get("longitude")
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({
                "coordinates": "Latitude and longitude must be provided together."
            })

        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({
                "latitude": "Latitude must be between -90 and 90."
            })

        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({
                "longitude": "Longitude must be between -180 and 180."
            })

        return attrs
