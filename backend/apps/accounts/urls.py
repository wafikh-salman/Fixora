
from django.urls import path
from .views import (
    CustomerAddressDefaultAPIView,
    CustomerAddressDetailAPIView,
    CustomerAddressListCreateAPIView,
    CustomerForgotPasswordAPIView,
    CustomerResetPasswordAPIView,
    CustomerOTPVerificationAPIView,
    CustomerOTPResendAPIView,
    CustomerRegistrationAPIView,
    CustomerLoginAPIView,
    CustomerTokenRefreshAPIView,
    CustomerLogoutAPIView,
    CustomerProfileAPIView,
    CustomerProfilePhotoAPIView,
)

urlpatterns = [
    path(
        'addresses/',
        CustomerAddressListCreateAPIView.as_view(),
        name='customer-address-list-create',
    ),
    path(
        'addresses/<int:address_id>/default/',
        CustomerAddressDefaultAPIView.as_view(),
        name='customer-address-default',
    ),
    path(
        'addresses/<int:address_id>/',
        CustomerAddressDetailAPIView.as_view(),
        name='customer-address-detail',
    ),
    path('profile/', CustomerProfileAPIView.as_view(), name='customer-profile'),
    path(
        'profile/photo/',
        CustomerProfilePhotoAPIView.as_view(),
        name='customer-profile-photo',
    ),
    path('forgot-password/', CustomerForgotPasswordAPIView.as_view(), name='customer-forgot-password'),
    path('reset-password/', CustomerResetPasswordAPIView.as_view(), name='customer-reset-password'),
    path(
        "logout/",
        CustomerLogoutAPIView.as_view(),
        name="customer-logout",
    ),
    path(
        "token/refresh/",
        CustomerTokenRefreshAPIView.as_view(),
        name="customer-token-refresh"
    ),
    path(
        "login/",
        CustomerLoginAPIView.as_view(),
        name="customer-login"
    ),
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
