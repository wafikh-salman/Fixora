import math

from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.http import FileResponse
from django.urls import reverse
from django.utils import timezone

from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import CustomerAddress, EmailOTP, User
from apps.accounts.serializers import (
    CustomerAddressSerializer,
    CustomerForgotPasswordSerializer,
    CustomerOTPVerificationSerializer,
    CustomerOTPResendSerializer,
    CustomerRegistrationSerializer,
    CustomerLoginSerializer,
    CustomerLogoutSerializer,
    CustomerProfilePhotoUploadSerializer,
    CustomerProfileReadSerializer,
    CustomerProfileUpdateSerializer,
    CustomerResetPasswordSerializer,
)
from apps.accounts.permissions import IsCustomer
from apps.accounts.services.customer_profile_service import (
    remove_customer_profile_photo,
    replace_customer_profile_photo,
)
from apps.accounts.services.customer_address_service import (
    create_customer_address,
    delete_customer_address,
    set_default_customer_address,
    update_customer_address,
)
from apps.accounts.services.password_reset_service import (
    request_password_reset,
    reset_customer_password,
)
from apps.accounts.services.otp_service import (
    OTP_ERROR_ALREADY_USED,
    OTP_ERROR_EXPIRED,
    OTP_ERROR_INVALID,
    OTP_ERROR_MAX_ATTEMPTS,
    OTP_ERROR_NO_ACTIVE_OTP,
    OTP_LIFETIME_SECONDS,
    generate_and_send_otp,
    resend_customer_registration_otp,
    verify_customer_registration_otp,
)


OTP_VERIFICATION_MESSAGES = {
    OTP_ERROR_INVALID: "Invalid OTP. Please try again.",
    OTP_ERROR_EXPIRED: "OTP has expired. Please request a new OTP.",
    OTP_ERROR_MAX_ATTEMPTS: (
        "Maximum verification attempts exceeded. "
        "Please register again to receive a new OTP."
    ),
    OTP_ERROR_ALREADY_USED: "This OTP has already been used.",
    OTP_ERROR_NO_ACTIVE_OTP: (
        "No active verification OTP found. "
        "Please register again to receive a new OTP."
    ),
}


def registration_success_response(user, otp_record):
    return Response(
        {
            "success": True,
            "message": (
                "Registration successful. "
                "Please check your email for the verification OTP."
            ),
            "data": {
                "email": user.email,
                "is_active": user.is_active,
                "expires_at": otp_record.expires_at,
            },
        },
        status=status.HTTP_201_CREATED,
    )


def customer_authentication_data(user):
    """Build the shared user and JWT response data for customer login."""
    customer_profile = getattr(user, "customer_profile", None)
    refresh = RefreshToken.for_user(user)

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": (
                customer_profile.full_name
                if customer_profile is not None
                else ""
            ),
            "role": user.role,
            "is_active": user.is_active,
        },
        "tokens": {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
    }


class CustomerLoginAnonRateThrottle(AnonRateThrottle):
    """Limit repeated customer login attempts from one IP address."""

    scope = "customer_login"


class CustomerForgotPasswordThrottle(AnonRateThrottle):
    scope = 'customer_forgot_password'
    rate = '5/hour'


class CustomerForgotPasswordAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [CustomerForgotPasswordThrottle]

    def post(self, request):
        serializer = CustomerForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(serializer.validated_data['email'])
        return Response({
            'success': True,
            'message': 'If an eligible account exists, password reset instructions will be sent.',
        }, status=status.HTTP_202_ACCEPTED)


class CustomerResetPasswordAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CustomerResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not reset_customer_password(data['uid'], data['token'], data['password']):
            return Response({
                'success': False,
                'message': 'Invalid or expired password reset link.',
            }, status=status.HTTP_400_BAD_REQUEST)
        return Response({'success': True, 'message': 'Password reset successful. Please log in.'})


class CustomerProfileAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        profile_data = CustomerProfileReadSerializer(request.user).data
        return Response({
            'success': True,
            'message': 'Customer profile retrieved successfully.',
            'data': profile_data,
        }, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = CustomerProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user.refresh_from_db()

        return Response({
            'success': True,
            'message': 'Customer profile updated successfully.',
            'data': CustomerProfileReadSerializer(user).data,
        }, status=status.HTTP_200_OK)


class CustomerAddressListCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        addresses = CustomerAddress.objects.filter(user=request.user)
        return Response({
            "success": True,
            "message": "Customer addresses retrieved successfully.",
            "data": CustomerAddressSerializer(addresses, many=True).data,
        }, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = CustomerAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = create_customer_address(
            request.user,
            serializer.validated_data,
        )
        return Response({
            "success": True,
            "message": "Customer address created successfully.",
            "data": CustomerAddressSerializer(address).data,
        }, status=status.HTTP_201_CREATED)


class CustomerAddressDetailAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_address(self, request, address_id):
        return CustomerAddress.objects.filter(
            user=request.user,
            pk=address_id,
        ).first()

    def get(self, request, address_id):
        address = self.get_address(request, address_id)
        if address is None:
            return Response({
                "success": False,
                "message": "Address not found.",
            }, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "message": "Customer address retrieved successfully.",
            "data": CustomerAddressSerializer(address).data,
        }, status=status.HTTP_200_OK)

    def patch(self, request, address_id):
        address = self.get_address(request, address_id)
        if address is None:
            return Response({
                "success": False,
                "message": "Address not found.",
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = CustomerAddressSerializer(
            address,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        address = update_customer_address(
            request.user,
            address_id,
            serializer.validated_data,
        )
        if address is None:
            return Response({
                "success": False,
                "message": "Address not found.",
            }, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "message": "Customer address updated successfully.",
            "data": CustomerAddressSerializer(address).data,
        }, status=status.HTTP_200_OK)

    def delete(self, request, address_id):
        was_deleted = delete_customer_address(request.user, address_id)
        if not was_deleted:
            return Response({
                "success": False,
                "message": "Address not found.",
            }, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "message": "Customer address deleted successfully.",
        }, status=status.HTTP_200_OK)


class CustomerAddressDefaultAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomer]

    def patch(self, request, address_id):
        address = set_default_customer_address(request.user, address_id)
        if address is None:
            return Response({
                "success": False,
                "message": "Address not found.",
            }, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "message": "Default address updated successfully.",
            "data": CustomerAddressSerializer(address).data,
        }, status=status.HTTP_200_OK)


class CustomerProfilePhotoAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomer]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        customer_profile = getattr(request.user, 'customer_profile', None)
        if customer_profile is None or not customer_profile.profile_photo:
            return Response({
                'success': False,
                'message': 'Profile photo not found.',
            }, status=status.HTTP_404_NOT_FOUND)

        extension = customer_profile.profile_photo.name.rsplit('.', 1)[-1].lower()
        content_type = {
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
        }.get(extension, 'application/octet-stream')

        try:
            photo_file = customer_profile.profile_photo.open('rb')
        except FileNotFoundError:
            return Response({
                'success': False,
                'message': 'Profile photo not found.',
            }, status=status.HTTP_404_NOT_FOUND)

        response = FileResponse(
            photo_file,
            as_attachment=False,
            content_type=content_type,
            filename=f'profile-photo.{extension}',
        )
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'private, no-store'
        return response

    def put(self, request):
        customer_profile = getattr(request.user, 'customer_profile', None)
        if customer_profile is None:
            return Response({
                'success': False,
                'message': 'Create your customer profile before uploading a photo.',
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = CustomerProfilePhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        replace_customer_profile_photo(
            customer_profile.pk,
            serializer.validated_data['profile_photo'],
        )
        return Response({
            'success': True,
            'message': 'Profile photo uploaded successfully.',
            'data': {
                'profile_photo_url': reverse('customer-profile-photo'),
            },
        }, status=status.HTTP_200_OK)

    def delete(self, request):
        customer_profile = getattr(request.user, 'customer_profile', None)
        if customer_profile is not None:
            remove_customer_profile_photo(customer_profile.pk)

        return Response({
            'success': True,
            'message': 'Profile photo removed successfully.',
        }, status=status.HTTP_200_OK)


class CustomerLoginAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [CustomerLoginAnonRateThrottle]

    def post(self, request):
        serializer = CustomerLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request=request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )

        if (
            user is None
            or user.role != User.Role.CUSTOMER
            or not user.is_active
        ):
            return Response(
                {
                    "success": False,
                    "message": "Invalid email or password.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                "success": True,
                "message": "Login successful.",
                "data": customer_authentication_data(user),
            },
            status=status.HTTP_200_OK,
        )


class CustomerTokenRefreshAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if not hasattr(request.data, "get") or not request.data.get("refresh"):
            return Response(
                {
                    "success": False,
                    "message": "Refresh token is required.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = TokenRefreshSerializer(data=request.data)
        try:
            is_valid = serializer.is_valid()
        except TokenError:
            # Simple JWT 5.5.1 raises TokenError for invalid token contents.
            is_valid = False

        if not is_valid:
            # Do not return Simple JWT's token parsing or validation details.
            return Response(
                {
                    "success": False,
                    "message": "Invalid or expired refresh token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                "success": True,
                "message": "Access token refreshed successfully.",
                "data": {
                    "access": serializer.validated_data["access"],
                    "refresh": serializer.validated_data["refresh"],
                },
            },
            status=status.HTTP_200_OK,
        )


class CustomerLogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.role != User.Role.CUSTOMER:
            return Response(
                {
                    "success": False,
                    "message": "Only customers can log out here.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CustomerLogoutSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "success": False,
                    "message": "Refresh token is required.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh_token = RefreshToken(
                serializer.validated_data["refresh"]
            )
        except TokenError:
            return Response(
                {
                    "success": False,
                    "message": "Invalid or expired refresh token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if str(refresh_token.get("user_id")) != str(request.user.pk):
            return Response(
                {
                    "success": False,
                    "message": "Invalid or expired refresh token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            refresh_token.blacklist()
        except TokenError:
            return Response(
                {
                    "success": False,
                    "message": "Invalid or expired refresh token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                "success": True,
                "message": "Logout successful.",
            },
            status=status.HTTP_200_OK,
        )


class CustomerRegistrationAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        # Validate the email independently so an existing inactive customer
        # can restart verification without resubmitting or changing profile
        # and password fields.
        email_field = serializers.EmailField()
        try:
            email = email_field.run_validation(request.data.get("email"))
        except serializers.ValidationError:
            serializer = CustomerRegistrationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            raise

        email = email.strip().lower()

        with transaction.atomic():
            user = User.objects.select_for_update().filter(
                email__iexact=email
            ).first()

            if user is not None:
                if (
                    user.role == User.Role.CUSTOMER
                    and not user.is_active
                ):
                    otp_record, error_code, available_at, seconds = (
                        resend_customer_registration_otp(user.email)
                    )
                    if error_code is not None:
                        return resend_limit_response(
                            error_code,
                            available_at,
                            seconds,
                            otp_record,
                        )
                    return registration_success_response(user, otp_record)

                return Response(
                    {
                        "success": False,
                        "message": "An account with this email already exists.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = CustomerRegistrationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            try:
                # Isolate unique-constraint races while keeping user/profile
                # creation and OTP issuance within the outer transaction.
                with transaction.atomic():
                    user = serializer.save()
            except IntegrityError:
                existing_user = User.objects.select_for_update().filter(
                    email__iexact=email
                ).first()
                if (
                    existing_user is not None
                    and existing_user.role == User.Role.CUSTOMER
                    and not existing_user.is_active
                ):
                    otp_record, error_code, available_at, seconds = (
                        resend_customer_registration_otp(existing_user.email)
                    )
                    if error_code is not None:
                        return resend_limit_response(
                            error_code,
                            available_at,
                            seconds,
                            otp_record,
                        )
                    return registration_success_response(
                        existing_user,
                        otp_record,
                    )
                if existing_user is not None:
                    return Response(
                        {
                            "success": False,
                            "message": (
                                "An account with this email already exists."
                            ),
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                raise

            otp_record = generate_and_send_otp(
                user=user,
                purpose=EmailOTP.Purpose.REGISTRATION,
            )
            return registration_success_response(user, otp_record)


def resend_limit_response(error_code, available_at, seconds, otp_record=None):
    if error_code == "hourly_limit":
        message = "OTP resend limit reached. Please try again later."
    else:
        message = "Please wait before requesting another OTP."

    return Response(
        {
            "success": False,
            "message": message,
            "data": {
                "expires_at": (
                    otp_record.expires_at if otp_record is not None else None
                ),
                "otp_remaining_seconds": max(
                    0,
                    math.ceil(
                        (otp_record.expires_at - timezone.now()).total_seconds()
                    ),
                ) if otp_record is not None else 0,
                "resend_available_at": available_at,
                "resend_after_seconds": seconds,
                "can_resend": False,
            },
        },
        status=status.HTTP_429_TOO_MANY_REQUESTS,
    )


class CustomerOTPResendAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CustomerOTPResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        otp_record, error_code, available_at, seconds = (
            resend_customer_registration_otp(
                serializer.validated_data["email"]
            )
        )

        # Keep unknown addresses and active accounts indistinguishable.
        if error_code == "unavailable":
            return Response(
                {
                    "success": True,
                    "message": (
                        "If the account is eligible, a verification email "
                        "will be sent."
                    ),
                    "data": {
                        "expires_at": None,
                        "otp_remaining_seconds": 0,
                        "resend_available_at": None,
                        "resend_after_seconds": 0,
                        "can_resend": False,
                    },
                },
                status=status.HTTP_202_ACCEPTED,
            )

        if error_code is not None:
            return resend_limit_response(
                error_code,
                available_at,
                seconds,
                otp_record,
            )

        return Response(
            {
                "success": True,
                "message": "A new verification OTP has been sent.",
                "data": {
                    "email": otp_record.user.email,
                    "expires_at": otp_record.expires_at,
                    "otp_remaining_seconds": OTP_LIFETIME_SECONDS,
                    "resend_available_at": available_at,
                    "resend_after_seconds": seconds,
                    "can_resend": False,
                },
            },
            status=status.HTTP_200_OK,
        )


class CustomerOTPVerificationAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CustomerOTPVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, error_code = verify_customer_registration_otp(
            email=serializer.validated_data["email"],
            otp=serializer.validated_data["otp"],
        )
        if user is None:
            return Response(
                {
                    "success": False,
                    "message": OTP_VERIFICATION_MESSAGES.get(
                        error_code,
                        OTP_VERIFICATION_MESSAGES[OTP_ERROR_NO_ACTIVE_OTP],
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "Email verified successfully. You are now logged in.",
                "data": customer_authentication_data(user),
            },
            status=status.HTTP_200_OK,
        )

