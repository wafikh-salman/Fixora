
from django.urls import path
from .views import (
    CustomerOTPVerificationAPIView,
    CustomerOTPResendAPIView,
    CustomerRegistrationAPIView,
)

urlpatterns = [
    path(
        "register/",
        CustomerRegistrationAPIView.as_view(),
        name="customer-register"
    ),
    path(
        "verify-otp/",
        CustomerOTPVerificationAPIView.as_view(),
        name="customer-verify-otp"
    ),
    path(
        "resend-otp/",
        CustomerOTPResendAPIView.as_view(),
        name="customer-resend-otp",
    ),
]
