from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from smtplib import SMTPException
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, close_old_connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from celery.exceptions import Retry
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.services.password_reset_service import reset_customer_password
from apps.accounts.tasks import send_password_reset_email

from .models import CustomerProfile, EmailOTP, User
from .serializers import CustomerRegistrationSerializer
from .services.otp_service import (
    MAX_OTP_ATTEMPTS,
    OTP_LIFETIME_SECONDS,
    OTP_MAX_RESENDS_PER_HOUR,
    OTP_RESEND_COOLDOWN_SECONDS,
    OTP_RESEND_WINDOW_SECONDS,
    generate_and_send_otp,
    hash_otp,
    otp_matches,
)


class PasswordResetAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(email='recovery@example.com', password='Original@123', is_active=True)
        self.data = {
            'uid': urlsafe_base64_encode(force_bytes(self.user.pk)),
            'token': default_token_generator.make_token(self.user),
            'password': 'Replacement@456', 'confirm_password': 'Replacement@456',
        }

    def reset(self):
        return self.client.post(reverse('customer-reset-password'), self.data, format='json')

    def test_generic_responses_and_commit_scheduling(self):
        with patch('apps.accounts.services.password_reset_service.send_password_reset_email.apply_async') as task:
            with self.captureOnCommitCallbacks(execute=True):
                eligible = self.client.post(reverse('customer-forgot-password'), {'email': self.user.email})
                task.assert_not_called()
            task.assert_called_once()
            self.assertIn('http://localhost:5173/reset-password?', task.call_args.kwargs['args'][1])
            task.reset_mock()
            addresses = ['unknown@example.com']
            for role in (User.Role.ADMIN, User.Role.TECHNICIAN):
                user = User.objects.create_user(email=role + '@example.com', password='Original@123', role=role)
                addresses.append(user.email)
            self.user.is_active = False
            self.user.save()
            addresses.append(self.user.email)
            for email in addresses:
                response = self.client.post(reverse('customer-forgot-password'), {'email': email})
                self.assertEqual(response.status_code, eligible.status_code)
                self.assertEqual(response.data, eligible.data)
            task.assert_not_called()
            response = self.client.post(reverse('customer-forgot-password'), {'email': self.user.email})
            self.assertEqual(response.status_code, 429)

    def test_success_replay_login_and_refresh_revocation(self):
        refresh = RefreshToken.for_user(self.user)
        access = str(refresh.access_token)
        self.assertEqual(self.reset().status_code, 200)
        self.assertEqual(self.reset().status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Replacement@456'))
        for password, expected in [('Original@123', 401), ('Replacement@456', 200)]:
            response = self.client.post(reverse('customer-login'), {'email': self.user.email, 'password': password})
            self.assertEqual(response.status_code, expected)
        response = self.client.post(reverse('customer-token-refresh'), {'refresh': str(refresh)})
        self.assertEqual(response.status_code, 401)
        from rest_framework_simplejwt.authentication import JWTAuthentication
        authentication = JWTAuthentication()
        self.assertEqual(authentication.get_user(authentication.get_validated_token(access)), self.user)

    def test_invalid_inputs_leave_password_unchanged(self):
        original = self.data.copy()
        cases = [('token', 'invalid'), ('uid', 'invalid'), ('password', 'weak'), ('confirm_password', 'Mismatch@123')]
        other = User.objects.create_user(email='other.recovery@example.com', password='Original@123')
        cases.append(('uid', urlsafe_base64_encode(force_bytes(other.pk))))
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.data = original.copy()
                self.data[field] = value
                self.assertEqual(self.reset().status_code, 400)
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password('Original@123'))

    def test_expired_token(self):
        with patch.object(default_token_generator, '_now', return_value=datetime(2020, 1, 1)):
            self.data['token'] = default_token_generator.make_token(self.user)
        self.assertEqual(self.reset().status_code, 400)

    def test_email_task_contains_link(self):
        with patch('apps.accounts.tasks.send_mail') as mail:
            send_password_reset_email.run(self.user.email, 'https://example.com/reset?token=example')
        self.assertIn('https://example.com/reset?token=example', mail.call_args.kwargs['message'])

    def test_smtp_exception_requests_celery_retry(self):
        with patch('apps.accounts.tasks.send_mail', side_effect=SMTPException):
            with patch.object(
                send_password_reset_email,
                'retry',
                side_effect=Retry(),
            ) as retry:
                with self.assertRaises(Retry):
                    send_password_reset_email.run(
                        self.user.email,
                        'https://example.com/reset?token=example',
                    )

        retry.assert_called_once()
        self.assertEqual(
            str(retry.call_args.kwargs['exc']),
            'Password reset email delivery failed.',
        )

    def test_oserror_requests_celery_retry(self):
        with patch('apps.accounts.tasks.send_mail', side_effect=OSError):
            with patch.object(
                send_password_reset_email,
                'retry',
                side_effect=Retry(),
            ) as retry:
                with self.assertRaises(Retry):
                    send_password_reset_email.run(
                        self.user.email,
                        'https://example.com/reset?token=example',
                    )

        retry.assert_called_once()

    def test_unrelated_exception_does_not_request_retry(self):
        with patch(
            'apps.accounts.tasks.send_mail',
            side_effect=ImproperlyConfigured('Email backend is not configured.'),
        ):
            with patch.object(send_password_reset_email, 'retry') as retry:
                with self.assertRaises(ImproperlyConfigured):
                    send_password_reset_email.run(
                        self.user.email,
                        'https://example.com/reset?token=example',
                    )

        retry.assert_not_called()

    def test_retry_limit_allows_three_retries(self):
        self.assertEqual(send_password_reset_email.max_retries, 3)
        self.assertEqual(send_password_reset_email.default_retry_delay, 10)

        with patch(
            'apps.accounts.tasks.send_mail',
            side_effect=SMTPException,
        ) as send_mail:
            result = send_password_reset_email.apply(
                args=[
                    self.user.email,
                    'https://example.com/reset?token=example',
                ],
            )

        # Celery runs the first attempt, then retries it three times.
        self.assertEqual(send_mail.call_count, 4)
        self.assertTrue(result.failed())
        self.assertIsInstance(result.result, RuntimeError)

    def test_timeout_is_1800_seconds(self):
        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 1800)
        issued_at = datetime(2026, 1, 1)
        with patch.object(default_token_generator, '_now', return_value=issued_at):
            token = default_token_generator.make_token(self.user)
        for seconds, expected in [(1799, True), (1800, True), (1801, False)]:
            with patch.object(default_token_generator, '_now', return_value=issued_at + timedelta(seconds=seconds)):
                self.assertEqual(default_token_generator.check_token(self.user, token), expected)

    def test_broker_failure_preserves_generic_response(self):
        with patch('apps.accounts.services.password_reset_service.send_password_reset_email.apply_async', side_effect=OperationalError):
            with self.assertLogs('apps.accounts.services.password_reset_service', level='ERROR'):
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(reverse('customer-forgot-password'), {'email': self.user.email})
        self.assertEqual(response.status_code, 202)

    def test_blacklisting_failure_rolls_back_password(self):
        RefreshToken.for_user(self.user)
        with patch('apps.accounts.services.password_reset_service.BlacklistedToken.objects.get_or_create', side_effect=DatabaseError):
            with self.assertRaises(DatabaseError):
                self.reset()
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Original@123'))


class PasswordResetConcurrencyTests(TransactionTestCase):
    def test_only_one_concurrent_reset_succeeds(self):
        user = User.objects.create_user(email='concurrent.reset@example.com', password='Original@123')
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        barrier = Barrier(2)

        def reset_password(index):
            close_old_connections()
            try:
                barrier.wait()
                return reset_customer_password(uid, token, 'Replacement@456')
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(reset_password, range(2)))
        self.assertCountEqual(results, [True, False])


class CustomerRegistrationSerializerTests(TestCase):

    def setUp(self):
        self.valid_data = {
            "full_name": "Wafikh Salman",
            "email": "wafikh.test@example.com",
            "phone": "9876543210",
            "password": "Strong@123",
            "confirm_password": "Strong@123",
        }

    def test_valid_registration_data(self):
        serializer = CustomerRegistrationSerializer(data=self.valid_data)

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_invalid_email(self):
        data = self.valid_data.copy()
        data["email"] = "invalid-email"

        serializer = CustomerRegistrationSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_invalid_phone(self):
        data = self.valid_data.copy()
        data["phone"] = "1234567890"

        serializer = CustomerRegistrationSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("phone", serializer.errors)

    def test_password_mismatch(self):
        data = self.valid_data.copy()
        data["confirm_password"] = "Different@123"

        serializer = CustomerRegistrationSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("confirm_password", serializer.errors)


class CustomerOTPVerificationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.email = "customer.verify@example.com"
        self.raw_otp = "123456"
        self.user = User.objects.create_user(
            email=self.email,
            phone="+919876543210",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=False,
        )
        self.profile = CustomerProfile.objects.create(
            user=self.user,
            full_name="Test Customer",
        )

    def create_otp(self, otp=None, is_used=False):
        now = timezone.now()
        return EmailOTP.objects.create(
            user=self.user,
            purpose=EmailOTP.Purpose.REGISTRATION,
            otp_hash=hash_otp(otp or self.raw_otp),
            expires_at=now + timedelta(seconds=OTP_LIFETIME_SECONDS),
            last_sent_at=now,
            is_used=is_used,
        )

    def verify(self, email=None, otp=None):
        return self.client.post(
            reverse("customer-verify-otp"),
            {
                "email": email or self.email,
                "otp": otp or self.raw_otp,
            },
            format="json",
        )

    def test_valid_otp_activates_customer_and_returns_jwt_tokens(self):
        otp_record = self.create_otp()

        response = self.verify(email=self.email.upper())

        self.user.refresh_from_db()
        otp_record.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.user.is_active)
        self.assertTrue(otp_record.is_used)
        self.assertEqual(
            response.data["message"],
            "Email verified successfully. You are now logged in.",
        )
        user_data = response.data["data"]["user"]
        self.assertEqual(user_data["id"], self.user.id)
        self.assertEqual(user_data["email"], self.email)
        self.assertEqual(user_data["full_name"], "Test Customer")
        self.assertEqual(user_data["role"], User.Role.CUSTOMER)
        self.assertTrue(user_data["is_active"])
        self.assertTrue(response.data["data"]["tokens"]["access"])
        self.assertTrue(response.data["data"]["tokens"]["refresh"])

        reused_response = self.verify()
        self.assertEqual(reused_response.status_code, 400)
        self.assertEqual(
            reused_response.data["message"],
            "This OTP has already been used.",
        )

    def test_successful_verification_handles_missing_customer_profile(self):
        self.profile.delete()
        self.create_otp()

        response = self.verify()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["user"]["full_name"], "")

    def test_invalid_otp_increments_attempt_count_without_activation(self):
        otp_record = self.create_otp()

        response = self.verify(otp="654321")

        self.user.refresh_from_db()
        otp_record.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "Invalid OTP. Please try again.",
        )
        self.assertEqual(otp_record.attempts, 1)
        self.assertFalse(otp_record.is_used)
        self.assertFalse(self.user.is_active)

    def test_otp_is_locked_after_maximum_failed_attempts(self):
        otp_record = self.create_otp()

        for attempt_number in range(1, MAX_OTP_ATTEMPTS + 1):
            response = self.verify(otp="654321")
            self.assertEqual(response.status_code, 400)
            expected_message = (
                "Maximum verification attempts exceeded. "
                "Please register again to receive a new OTP."
                if attempt_number == MAX_OTP_ATTEMPTS
                else "Invalid OTP. Please try again."
            )
            self.assertEqual(response.data["message"], expected_message)

        otp_record.refresh_from_db()
        self.assertEqual(otp_record.attempts, MAX_OTP_ATTEMPTS)
        self.assertTrue(otp_record.is_used)
        further_attempt = self.verify()
        self.assertEqual(further_attempt.status_code, 400)
        self.assertEqual(
            further_attempt.data["message"],
            "This OTP has already been used.",
        )
        otp_record.refresh_from_db()
        self.assertEqual(otp_record.attempts, MAX_OTP_ATTEMPTS)

    def test_expired_otp_is_rejected_and_consumed(self):
        otp_record = self.create_otp()
        expired_created_at = timezone.now() - timedelta(
            seconds=OTP_LIFETIME_SECONDS + 1
        )
        EmailOTP.objects.filter(pk=otp_record.pk).update(
            created_at=expired_created_at,
            expires_at=expired_created_at + timedelta(
                seconds=OTP_LIFETIME_SECONDS
            ),
        )

        response = self.verify()

        self.user.refresh_from_db()
        otp_record.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "OTP has expired. Please request a new OTP.",
        )
        self.assertTrue(otp_record.is_used)
        self.assertFalse(self.user.is_active)

    def test_otp_is_expired_at_exact_300_second_boundary(self):
        otp_record = self.create_otp()
        otp_record.refresh_from_db()
        expiration = otp_record.expires_at

        with patch("apps.accounts.services.otp_service.timezone.now", return_value=expiration):
            response = self.verify()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "OTP has expired. Please request a new OTP.",
        )
        otp_record.refresh_from_db()
        self.assertTrue(otp_record.is_used)

    def test_otp_is_valid_immediately_before_persisted_expiry(self):
        otp_record = self.create_otp()
        otp_record.refresh_from_db()
        before_expiry = otp_record.expires_at - timedelta(seconds=1)

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=before_expiry,
        ):
            response = self.verify()

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_verification_uses_persisted_expiry_without_recalculating(self):
        otp_record = self.create_otp()
        persisted_expiry = timezone.now() - timedelta(seconds=1)
        EmailOTP.objects.filter(pk=otp_record.pk).update(
            expires_at=persisted_expiry
        )

        response = self.verify()

        self.assertEqual(response.status_code, 400)
        otp_record.refresh_from_db()
        self.assertEqual(otp_record.expires_at, persisted_expiry)
        self.assertTrue(otp_record.is_used)

    def test_already_used_otp_is_rejected(self):
        self.create_otp(is_used=True)

        response = self.verify()

        self.user.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "This OTP has already been used.",
        )
        self.assertFalse(self.user.is_active)

    def test_missing_otp_is_rejected_without_activating_account(self):
        response = self.verify()

        self.user.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "No active verification OTP found. "
            "Please register again to receive a new OTP.",
        )
        self.assertFalse(self.user.is_active)

    def test_unknown_email_uses_same_generic_failure(self):
        response = self.verify(email="missing@example.com")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "No active verification OTP found. "
            "Please register again to receive a new OTP.",
        )

    def test_email_and_otp_are_validated(self):
        invalid_email = self.client.post(
            reverse("customer-verify-otp"),
            {"email": "not-an-email", "otp": self.raw_otp},
            format="json",
        )
        invalid_otp = self.client.post(
            reverse("customer-verify-otp"),
            {"email": self.email, "otp": "12ab"},
            format="json",
        )

        self.assertEqual(invalid_email.status_code, 400)
        self.assertIn("email", invalid_email.data)
        self.assertEqual(invalid_otp.status_code, 400)
        self.assertIn("otp", invalid_otp.data)

    def test_generated_otp_expires_exactly_300_seconds_after_creation(self):
        with patch("apps.accounts.services.otp_service.send_otp_email.delay") as send_email:
            with self.captureOnCommitCallbacks(execute=True):
                otp_record = generate_and_send_otp(
                    self.user,
                    EmailOTP.Purpose.REGISTRATION,
                )

        otp_record.refresh_from_db()
        self.assertEqual(
            otp_record.expires_at - otp_record.created_at,
            timedelta(seconds=300),
        )
        send_email.assert_called_once()


class CustomerLoginAPITests(TestCase):

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.email = "login.customer@example.com"
        self.password = "Strong@123"
        self.user = User.objects.create_user(
            email=self.email,
            phone="+919876543219",
            password=self.password,
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        CustomerProfile.objects.create(
            user=self.user,
            full_name="Login Customer",
        )

    def login(self, data=None):
        request_data = data or {
            "email": self.email,
            "password": self.password,
        }
        return self.client.post(
            reverse("customer-login"),
            request_data,
            format="json",
        )

    def test_customer_can_log_in_and_receives_user_and_jwt_data(self):
        response = self.login({
            "email": self.email.upper(),
            "password": self.password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["message"], "Login successful.")
        user_data = response.data["data"]["user"]
        tokens = response.data["data"]["tokens"]
        self.assertEqual(user_data["id"], self.user.id)
        self.assertEqual(user_data["email"], self.email)
        self.assertEqual(user_data["full_name"], "Login Customer")
        self.assertEqual(user_data["role"], User.Role.CUSTOMER)
        self.assertTrue(user_data["is_active"])
        self.assertTrue(tokens["access"])
        self.assertTrue(tokens["refresh"])
        self.assertEqual(set(tokens), {"access", "refresh"})

    def test_customer_without_profile_can_log_in_with_empty_full_name(self):
        self.user.customer_profile.delete()

        response = self.login()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["user"]["full_name"], "")

    def test_wrong_password_and_unknown_email_have_the_same_response(self):
        wrong_password = self.login({
            "email": self.email,
            "password": "WrongPassword123!",
        })
        unknown_email = self.login({
            "email": "unknown.login@example.com",
            "password": self.password,
        })

        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(unknown_email.status_code, 401)
        self.assertEqual(wrong_password.data, unknown_email.data)
        self.assertEqual(
            wrong_password.data["message"],
            "Invalid email or password.",
        )

    def test_missing_email_is_rejected(self):
        response = self.login({"password": self.password})

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_missing_password_is_rejected(self):
        response = self.login({"email": self.email})

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_invalid_email_is_rejected(self):
        response = self.login({
            "email": "not-an-email",
            "password": self.password,
        })

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_unverified_customer_cannot_log_in(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.login()

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_inactive_customer_cannot_log_in(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.login()

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_technician_cannot_log_in_through_customer_endpoint(self):
        technician = User.objects.create_user(
            email="login.technician@example.com",
            password=self.password,
            role=User.Role.TECHNICIAN,
            is_active=True,
        )

        response = self.login({
            "email": technician.email,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_admin_cannot_log_in_through_customer_endpoint(self):
        admin = User.objects.create_user(
            email="login.admin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_active=True,
        )

        response = self.login({
            "email": admin.email,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_login_is_throttled_after_ten_requests_per_hour_per_ip(self):
        for attempt_number in range(10):
            response = self.login({
                "email": "unknown.login@example.com",
                "password": "WrongPassword123!",
            })
            self.assertEqual(response.status_code, 401, attempt_number)

        throttled_response = self.login({
            "email": "unknown.login@example.com",
            "password": "WrongPassword123!",
        })

        self.assertEqual(throttled_response.status_code, 429)


class CustomerTokenRefreshAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="refresh.customer@example.com",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=True,
        )

    def refresh(self, token):
        return self.client.post(
            reverse("customer-token-refresh"),
            {"refresh": token},
            format="json",
        )

    def test_valid_refresh_returns_valid_access_and_rotated_refresh_tokens(self):
        old_refresh = RefreshToken.for_user(self.user)

        response = self.refresh(str(old_refresh))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "Access token refreshed successfully.",
        )
        access_token = AccessToken(response.data["data"]["access"])
        new_refresh = RefreshToken(response.data["data"]["refresh"])
        self.assertEqual(access_token["user_id"], str(self.user.pk))
        self.assertEqual(new_refresh["user_id"], str(self.user.pk))
        self.assertNotEqual(str(old_refresh), str(new_refresh))

    def test_old_refresh_token_is_rejected_after_rotation(self):
        old_refresh = RefreshToken.for_user(self.user)
        old_refresh_value = str(old_refresh)

        first_response = self.refresh(old_refresh_value)
        second_response = self.refresh(old_refresh_value)

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 401)
        self.assertEqual(
            second_response.data["message"],
            "Invalid or expired refresh token.",
        )

    def test_missing_refresh_token_returns_clear_validation_response(self):
        response = self.client.post(
            reverse("customer-token-refresh"),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "Refresh token is required.",
        )

    def test_malformed_refresh_token_is_rejected_without_internal_details(self):
        response = self.refresh("not-a-jwt")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data,
            {
                "success": False,
                "message": "Invalid or expired refresh token.",
            },
        )

    def test_expired_refresh_token_is_rejected(self):
        expired_refresh = RefreshToken.for_user(self.user)
        expired_refresh.set_exp(lifetime=timedelta(seconds=-1))

        response = self.refresh(str(expired_refresh))

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"],
            "Invalid or expired refresh token.",
        )

    def test_blacklisted_refresh_token_is_rejected(self):
        blacklisted_refresh = RefreshToken.for_user(self.user)
        blacklisted_refresh.blacklist()

        response = self.refresh(str(blacklisted_refresh))

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"],
            "Invalid or expired refresh token.",
        )

    def test_access_token_is_rejected_as_a_refresh_token(self):
        refresh = RefreshToken.for_user(self.user)
        access_token = str(refresh.access_token)

        response = self.refresh(access_token)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"],
            "Invalid or expired refresh token.",
        )


class CustomerLogoutAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            email="logout.customer@example.com",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        self.other_customer = User.objects.create_user(
            email="other.logout.customer@example.com",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=True,
        )

    def logout(self, refresh_token, client=None):
        request_client = client or self.client
        return request_client.post(
            reverse("customer-logout"),
            {"refresh": refresh_token} if refresh_token is not None else {},
            format="json",
        )

    def authenticate_as(self, user):
        refresh_token = RefreshToken.for_user(user)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh_token.access_token}"
        )
        return refresh_token

    def test_customer_can_logout_and_refresh_token_is_blacklisted(self):
        refresh_token = self.authenticate_as(self.customer)

        response = self.logout(str(refresh_token))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data,
            {"success": True, "message": "Logout successful."},
        )
        refresh_response = APIClient().post(
            reverse("customer-token-refresh"),
            {"refresh": str(refresh_token)},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, 401)

    def test_missing_refresh_token_is_rejected(self):
        self.authenticate_as(self.customer)

        response = self.logout(None)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["message"], "Refresh token is required.")

    def test_malformed_refresh_token_is_rejected_without_token_details(self):
        self.authenticate_as(self.customer)

        response = self.logout("not-a-jwt")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data,
            {"success": False, "message": "Invalid or expired refresh token."},
        )

    def test_expired_refresh_token_is_rejected(self):
        refresh_token = self.authenticate_as(self.customer)
        refresh_token.set_exp(lifetime=timedelta(seconds=-1))

        response = self.logout(str(refresh_token))

        self.assertEqual(response.status_code, 401)

    def test_already_blacklisted_refresh_token_is_rejected(self):
        refresh_token = self.authenticate_as(self.customer)
        refresh_token.blacklist()

        response = self.logout(str(refresh_token))

        self.assertEqual(response.status_code, 401)

    def test_access_token_cannot_be_submitted_as_refresh_token(self):
        refresh_token = self.authenticate_as(self.customer)

        response = self.logout(str(refresh_token.access_token))

        self.assertEqual(response.status_code, 401)

    def test_customer_cannot_blacklist_another_customers_refresh_token(self):
        self.authenticate_as(self.customer)
        other_refresh = RefreshToken.for_user(self.other_customer)

        response = self.logout(str(other_refresh))

        self.assertEqual(response.status_code, 401)
        self.assertNotIn(str(other_refresh), str(response.data))
        refresh_response = APIClient().post(
            reverse("customer-token-refresh"),
            {"refresh": str(other_refresh)},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, 200)

    def test_anonymous_user_cannot_logout(self):
        refresh_token = RefreshToken.for_user(self.customer)

        response = self.logout(str(refresh_token))

        self.assertEqual(response.status_code, 401)

    def test_technician_and_admin_cannot_use_customer_logout(self):
        for role in (User.Role.TECHNICIAN, User.Role.ADMIN):
            with self.subTest(role=role):
                user = User.objects.create_user(
                    email=f"{role.lower()}.logout@example.com",
                    password="Strong@123",
                    role=role,
                    is_active=True,
                )
                client = APIClient()
                refresh_token = RefreshToken.for_user(user)
                client.credentials(
                    HTTP_AUTHORIZATION=f"Bearer {refresh_token.access_token}"
                )

                response = self.logout(str(refresh_token), client=client)

                self.assertEqual(response.status_code, 403)

    def test_access_token_remains_valid_after_refresh_token_logout(self):
        first_refresh = self.authenticate_as(self.customer)
        second_refresh = RefreshToken.for_user(self.customer)

        logout_response = self.logout(str(first_refresh))
        second_logout_response = self.logout(str(second_refresh))

        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(second_logout_response.status_code, 200)


class CustomerRegistrationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.email = "wafikh.registration@example.com"
        self.registration_data = {
            "full_name": "Wafikh Salman",
            "email": self.email,
            "phone": "9876543210",
            "password": "Strong@123",
            "confirm_password": "Strong@123",
        }

    def register(self, data=None):
        return self.client.post(
            reverse("customer-register"),
            data if data is not None else self.registration_data,
            format="json",
        )

    def test_registration_response_includes_persisted_otp_expiry(self):
        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.register()

        otp_record = EmailOTP.objects.get(
            user__email=self.email,
            purpose=EmailOTP.Purpose.REGISTRATION,
        )
        user = User.objects.get(email=self.email)
        self.assertEqual(response.status_code, 201)
        self.assertFalse(user.is_active)
        self.assertEqual(
            response.data["data"]["expires_at"],
            otp_record.expires_at,
        )
        self.assertNotIn("otp", response.data["data"])
        self.assertNotIn("otp_hash", response.data["data"])
        send_email.assert_called_once()

    def test_inactive_customer_registration_restarts_verification_only(self):
        user = User.objects.create_user(
            email=self.email,
            phone="+919876543210",
            password="Original@123",
            role=User.Role.CUSTOMER,
            is_active=False,
        )
        original_user_id = user.pk
        profile = CustomerProfile.objects.create(
            user=user,
            full_name="Original Customer",
        )
        old_otp = EmailOTP.objects.create(
            user=user,
            purpose=EmailOTP.Purpose.REGISTRATION,
            otp_hash=hash_otp("111111"),
            expires_at=timezone.now() + timedelta(seconds=OTP_LIFETIME_SECONDS),
            last_sent_at=timezone.now() - timedelta(
                seconds=OTP_RESEND_COOLDOWN_SECONDS
            ),
        )

        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email, patch(
            "apps.accounts.services.otp_service.secrets.randbelow",
            return_value=23456,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                # A verification restart only needs the email. Supplied
                # registration fields must not overwrite saved customer data.
                response = self.register({"email": self.email})

        user.refresh_from_db()
        profile.refresh_from_db()
        old_otp.refresh_from_db()
        new_otp = EmailOTP.objects.filter(
            user=user,
            purpose=EmailOTP.Purpose.REGISTRATION,
        ).order_by("-created_at", "-pk").first()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(user.pk, original_user_id)
        self.assertFalse(user.is_active)
        self.assertEqual(user.phone, "+919876543210")
        self.assertTrue(check_password("Original@123", user.password))
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertEqual(profile.pk, user.customer_profile.pk)
        self.assertEqual(profile.full_name, "Original Customer")
        self.assertEqual(User.objects.filter(email=self.email).count(), 1)
        self.assertEqual(
            CustomerProfile.objects.filter(user=user).count(),
            1,
        )
        self.assertTrue(old_otp.is_used)
        self.assertIsNotNone(new_otp)
        self.assertNotEqual(new_otp.pk, old_otp.pk)
        self.assertFalse(new_otp.is_used)
        self.assertEqual(
            new_otp.expires_at - new_otp.created_at,
            timedelta(seconds=OTP_LIFETIME_SECONDS),
        )
        self.assertTrue(otp_matches("123456", new_otp.otp_hash))
        self.assertEqual(EmailOTP.objects.filter(user=user, is_used=False).count(), 1)
        self.assertEqual(response.data["data"]["email"], self.email)
        self.assertEqual(
            response.data["data"]["expires_at"],
            new_otp.expires_at,
        )
        self.assertEqual(send_email.call_count, 1)
        self.assertEqual(send_email.call_args.args, (self.email, "123456"))

    def test_active_customer_cannot_restart_registration(self):
        user = User.objects.create_user(
            email=self.email,
            phone="+919876543210",
            password="Original@123",
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        profile = CustomerProfile.objects.create(
            user=user,
            full_name="Original Customer",
        )

        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            response = self.register({"email": self.email})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"],
            "An account with this email already exists.",
        )
        self.assertEqual(User.objects.filter(email=self.email).count(), 1)
        self.assertEqual(CustomerProfile.objects.filter(user=user).count(), 1)
        self.assertEqual(EmailOTP.objects.filter(user=user).count(), 0)
        user.refresh_from_db()
        profile.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(profile.full_name, "Original Customer")
        send_email.assert_not_called()

    def test_technician_and_admin_accounts_cannot_be_reused_as_customers(self):
        for index, role in enumerate((User.Role.TECHNICIAN, User.Role.ADMIN)):
            with self.subTest(role=role):
                email = f"{role.lower()}.existing@example.com"
                user = User.objects.create_user(
                    email=email,
                    phone=f"+91987654321{index}",
                    password="Original@123",
                    role=role,
                    is_active=False,
                )
                with patch(
                    "apps.accounts.services.otp_service.send_otp_email.delay"
                ) as send_email:
                    response = self.register({"email": email})

                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.data["message"],
                    "An account with this email already exists.",
                )
                user.refresh_from_db()
                self.assertEqual(user.role, role)
                self.assertEqual(User.objects.filter(email=email).count(), 1)
                self.assertEqual(
                    EmailOTP.objects.filter(user=user).count(),
                    0,
                )
                send_email.assert_not_called()


class CustomerOTPResendAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.email = "resend.customer@example.com"
        self.user = User.objects.create_user(
            email=self.email,
            phone="+919876543210",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=False,
        )
        CustomerProfile.objects.create(
            user=self.user,
            full_name="Resend Customer",
        )
        self.current_time = timezone.now()
        self.otp_record = self.create_otp(
            created_at=self.current_time - timedelta(seconds=120),
            last_sent_at=self.current_time - timedelta(seconds=120),
        )

    def create_otp(self, created_at=None, last_sent_at=None, resend_count=0):
        now = timezone.now()
        otp_record = EmailOTP.objects.create(
            user=self.user,
            purpose=EmailOTP.Purpose.REGISTRATION,
            otp_hash=hash_otp("123456"),
            expires_at=now + timedelta(seconds=OTP_LIFETIME_SECONDS),
            last_sent_at=last_sent_at or now,
            resend_count=resend_count,
        )
        if created_at is not None:
            EmailOTP.objects.filter(pk=otp_record.pk).update(
                created_at=created_at,
            )
            otp_record.refresh_from_db()
        return otp_record

    def resend(self, data=None):
        return self.client.post(
            reverse("customer-resend-otp"),
            data if data is not None else {"email": self.email},
            format="json",
        )

    def test_successful_resend_invalidates_old_otp_and_sets_new_expiry(self):
        old_expiry = self.otp_record.expires_at
        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.resend()

        self.otp_record.refresh_from_db()
        new_otp = EmailOTP.objects.filter(
            user=self.user,
            purpose=EmailOTP.Purpose.REGISTRATION,
        ).order_by("-created_at", "-pk").first()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.otp_record.is_used)
        self.assertNotEqual(new_otp.pk, self.otp_record.pk)
        self.assertFalse(new_otp.is_used)
        self.assertEqual(
            new_otp.expires_at - new_otp.created_at,
            timedelta(seconds=OTP_LIFETIME_SECONDS),
        )
        self.assertEqual(self.otp_record.expires_at, old_expiry)
        self.assertEqual(response.data["data"]["expires_at"], new_otp.expires_at)
        self.assertEqual(
            response.data["data"]["resend_after_seconds"],
            OTP_RESEND_COOLDOWN_SECONDS,
        )
        self.assertFalse(response.data["data"]["can_resend"])
        self.assertNotIn("otp", response.data["data"])
        self.assertNotIn("otp_hash", response.data["data"])
        send_email.assert_called_once()

    def test_resend_email_is_queued_only_after_transaction_commit(self):
        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            with self.captureOnCommitCallbacks(execute=False) as callbacks:
                response = self.resend()
                self.assertEqual(response.status_code, 200)
                send_email.assert_not_called()

            self.assertEqual(len(callbacks), 1)
            send_email.assert_not_called()

    def test_request_within_cooldown_is_rejected_with_remaining_seconds(self):
        self.otp_record.last_sent_at = self.current_time
        self.otp_record.save(update_fields=["last_sent_at"])

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time + timedelta(seconds=20),
        ), patch(
            "apps.accounts.views.timezone.now",
            return_value=self.current_time + timedelta(seconds=20),
        ):
            response = self.resend()

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["data"]["resend_after_seconds"], 40)
        self.assertEqual(EmailOTP.objects.filter(user=self.user).count(), 1)

    def test_resend_is_allowed_after_cooldown(self):
        self.otp_record.last_sent_at = (
            self.current_time - timedelta(seconds=OTP_RESEND_COOLDOWN_SECONDS)
        )
        self.otp_record.save(update_fields=["last_sent_at"])

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time,
        ):
            with patch(
                "apps.accounts.services.otp_service.send_otp_email.delay"
            ) as send_email:
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.resend()

        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()

    def test_hourly_limit_does_not_reset_after_cooldown(self):
        self.otp_record.last_sent_at = (
            self.current_time - timedelta(seconds=OTP_RESEND_COOLDOWN_SECONDS)
        )
        self.otp_record.save(update_fields=["last_sent_at"])
        for index in range(OTP_MAX_RESENDS_PER_HOUR):
            self.create_otp(
                created_at=self.current_time - timedelta(minutes=10, seconds=index),
                last_sent_at=self.current_time - timedelta(minutes=10, seconds=index),
                resend_count=index + 1,
            )
        latest = EmailOTP.objects.filter(user=self.user).order_by(
            "-created_at", "-pk"
        ).first()
        latest.last_sent_at = self.current_time - timedelta(
            seconds=OTP_RESEND_COOLDOWN_SECONDS
        )
        latest.save(update_fields=["last_sent_at"])
        record_count = EmailOTP.objects.filter(user=self.user).count()

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time,
        ):
            response = self.resend()

        self.assertEqual(response.status_code, 429)
        self.assertIn("limit reached", response.data["message"])
        self.assertGreater(response.data["data"]["resend_after_seconds"], 0)
        self.assertEqual(EmailOTP.objects.filter(user=self.user).count(), record_count)

    def test_hourly_limit_resets_only_when_oldest_resend_leaves_window(self):
        oldest_resend = self.current_time - timedelta(
            seconds=OTP_RESEND_WINDOW_SECONDS
        )
        for index in range(OTP_MAX_RESENDS_PER_HOUR):
            self.create_otp(
                created_at=oldest_resend + timedelta(seconds=index),
                last_sent_at=oldest_resend + timedelta(seconds=index),
                resend_count=index + 1,
            )
        latest = EmailOTP.objects.filter(user=self.user).order_by(
            "-created_at", "-pk"
        ).first()
        latest.last_sent_at = self.current_time - timedelta(
            seconds=OTP_RESEND_COOLDOWN_SECONDS
        )
        latest.save(update_fields=["last_sent_at"])

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time + timedelta(seconds=5),
        ):
            with patch(
                "apps.accounts.services.otp_service.send_otp_email.delay"
            ) as send_email:
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.resend()

        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()

    def test_unknown_and_active_accounts_have_same_generic_response(self):
        unknown_response = self.resend({"email": "unknown@example.com"})
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        active_response = self.resend()

        self.assertEqual(unknown_response.status_code, 202)
        self.assertEqual(active_response.status_code, 202)
        self.assertEqual(unknown_response.data, active_response.data)

    def test_missing_and_invalid_email_are_rejected(self):
        missing_email = self.resend({})
        invalid_email = self.resend({"email": "not-an-email"})

        self.assertEqual(missing_email.status_code, 400)
        self.assertIn("email", missing_email.data)
        self.assertEqual(invalid_email.status_code, 400)
        self.assertIn("email", invalid_email.data)

    def test_registration_recovery_uses_the_same_cooldown_and_hourly_limit(self):
        self.otp_record.last_sent_at = self.current_time
        self.otp_record.save(update_fields=["last_sent_at"])

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time + timedelta(seconds=15),
        ), patch(
            "apps.accounts.views.timezone.now",
            return_value=self.current_time + timedelta(seconds=15),
        ):
            response = self.client.post(
                reverse("customer-register"),
                {"email": self.email},
                format="json",
            )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["data"]["resend_after_seconds"], 45)
        self.assertEqual(EmailOTP.objects.filter(user=self.user).count(), 1)

    def test_registration_recovery_cannot_bypass_hourly_resend_limit(self):
        for index in range(OTP_MAX_RESENDS_PER_HOUR):
            self.create_otp(
                created_at=self.current_time - timedelta(minutes=5, seconds=index),
                last_sent_at=self.current_time - timedelta(minutes=5, seconds=index),
                resend_count=index + 1,
            )
        latest = EmailOTP.objects.filter(user=self.user).order_by(
            "-created_at", "-pk"
        ).first()
        latest.last_sent_at = self.current_time - timedelta(
            seconds=OTP_RESEND_COOLDOWN_SECONDS
        )
        latest.save(update_fields=["last_sent_at"])
        record_count = EmailOTP.objects.filter(user=self.user).count()

        with patch(
            "apps.accounts.services.otp_service.timezone.now",
            return_value=self.current_time,
        ):
            response = self.client.post(
                reverse("customer-register"),
                {"email": self.email},
                format="json",
            )

        self.assertEqual(response.status_code, 429)
        self.assertIn("limit reached", response.data["message"])
        self.assertEqual(EmailOTP.objects.filter(user=self.user).count(), record_count)

    def test_repeated_requests_are_serialized_by_the_customer_and_otp_locks(self):
        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            with self.captureOnCommitCallbacks(execute=True):
                first_response = self.resend()
            second_response = self.resend()

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 429)
        self.assertEqual(EmailOTP.objects.filter(user=self.user, is_used=False).count(), 1)
        send_email.assert_called_once()


class CustomerOTPResendConcurrencyTests(TransactionTestCase):

    def test_concurrent_resend_requests_cannot_both_issue_otp(self):
        user = User.objects.create_user(
            email="concurrent.resend@example.com",
            password="Strong@123",
            role=User.Role.CUSTOMER,
            is_active=False,
        )
        now = timezone.now()
        EmailOTP.objects.create(
            user=user,
            purpose=EmailOTP.Purpose.REGISTRATION,
            otp_hash=hash_otp("123456"),
            expires_at=now + timedelta(seconds=OTP_LIFETIME_SECONDS),
            last_sent_at=now - timedelta(seconds=OTP_RESEND_COOLDOWN_SECONDS),
        )
        request_barrier = Barrier(2)

        def send_resend_request():
            close_old_connections()
            client = APIClient()
            request_barrier.wait()
            try:
                response = client.post(
                    reverse("customer-resend-otp"),
                    {"email": user.email},
                    format="json",
                )
                return response.status_code
            finally:
                close_old_connections()

        with patch(
            "apps.accounts.services.otp_service.send_otp_email.delay"
        ) as send_email:
            with ThreadPoolExecutor(max_workers=2) as executor:
                responses = list(executor.map(
                    lambda _index: send_resend_request(),
                    range(2),
                ))

        self.assertCountEqual(responses, [200, 429])
        self.assertEqual(
            EmailOTP.objects.filter(user=user, is_used=False).count(),
            1,
        )
        send_email.assert_called_once()
