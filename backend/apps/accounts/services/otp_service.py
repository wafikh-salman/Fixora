
import secrets
import hmac
import hashlib

from datetime import timedelta
import math

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmailOTP, User
from apps.accounts.tasks import send_otp_email


OTP_LIFETIME_SECONDS = 300
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_RESENDS_PER_HOUR = 5
OTP_RESEND_WINDOW_SECONDS = 3600
MAX_OTP_ATTEMPTS = 5

OTP_ERROR_INVALID = "invalid"
OTP_ERROR_EXPIRED = "expired"
OTP_ERROR_MAX_ATTEMPTS = "max_attempts"
OTP_ERROR_ALREADY_USED = "already_used"
OTP_ERROR_NO_ACTIVE_OTP = "no_active_otp"


def hash_otp(otp):
    return hmac.new(
        settings.SECRET_KEY.encode(),
        otp.encode(),
        hashlib.sha256
    ).hexdigest()


def otp_matches(otp, otp_hash):
    return hmac.compare_digest(hash_otp(otp), otp_hash)


@transaction.atomic
def generate_and_send_otp(user, purpose, resend_count=0):
    """Create an OTP record and queue its email after the transaction commits."""

    otp = str(secrets.randbelow(900000) + 100000)

    current_time = timezone.now()

    EmailOTP.objects.filter(
        user=user,
        purpose=purpose,
        is_used=False
    ).update(is_used=True)

    otp_record = EmailOTP.objects.create(
        user=user,
        purpose=purpose,
        otp_hash=hash_otp(otp),
        expires_at=current_time + timedelta(seconds=OTP_LIFETIME_SECONDS),
        last_sent_at=current_time,
        resend_count=resend_count,
    )

    # auto_now_add sets created_at during INSERT. Base expiry on that persisted
    # timestamp so each OTP is valid for exactly 300 seconds from creation.
    otp_record.expires_at = otp_record.created_at + timedelta(
        seconds=OTP_LIFETIME_SECONDS
    )
    otp_record.save(update_fields=["expires_at"])

    transaction.on_commit(
        lambda: send_otp_email.delay(user.email, otp)
    )

    return otp_record


@transaction.atomic
def resend_customer_registration_otp(email):
    """Issue a registration OTP if its cooldown and hourly limit allow it."""
    email = email.strip().lower()
    user = User.objects.select_for_update().filter(
        email__iexact=email,
        role=User.Role.CUSTOMER,
    ).first()
    if user is None or user.is_active:
        return None, "unavailable", None, 0

    latest_otp = EmailOTP.objects.select_for_update().filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
    ).order_by("-created_at", "-pk").first()

    now = timezone.now()
    cooldown_until = None
    if latest_otp is not None:
        cooldown_until = latest_otp.last_sent_at + timedelta(
            seconds=OTP_RESEND_COOLDOWN_SECONDS
        )

    window_start = now - timedelta(seconds=OTP_RESEND_WINDOW_SECONDS)
    recent_resends = EmailOTP.objects.filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
        resend_count__gt=0,
        created_at__gt=window_start,
    ).order_by("created_at", "pk")
    resend_count_in_window = recent_resends.count()

    rate_limit_until = None
    if resend_count_in_window >= OTP_MAX_RESENDS_PER_HOUR:
        oldest_resend = recent_resends.first()
        rate_limit_until = oldest_resend.created_at + timedelta(
            seconds=OTP_RESEND_WINDOW_SECONDS
        )

    available_at = now
    if cooldown_until is not None and cooldown_until > available_at:
        available_at = cooldown_until
    if rate_limit_until is not None and rate_limit_until > available_at:
        available_at = rate_limit_until

    seconds_until_available = max(
        0,
        math.ceil((available_at - now).total_seconds()),
    )

    if seconds_until_available > 0:
        error_code = (
            "hourly_limit"
            if rate_limit_until is not None
            and rate_limit_until >= available_at
            else "cooldown"
        )
        return latest_otp, error_code, available_at, seconds_until_available

    otp_record = generate_and_send_otp(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
        resend_count=resend_count_in_window + 1,
    )
    return otp_record, None, otp_record.last_sent_at + timedelta(
        seconds=OTP_RESEND_COOLDOWN_SECONDS
    ), OTP_RESEND_COOLDOWN_SECONDS


@transaction.atomic
def verify_customer_registration_otp(email, otp):
    email = email.strip().lower()

    user = User.objects.select_for_update().filter(
        email__iexact=email,
        role=User.Role.CUSTOMER
    ).first()
    if user is None:
        return None, OTP_ERROR_NO_ACTIVE_OTP

    otp_record = EmailOTP.objects.select_for_update().filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION
    ).order_by("-created_at", "-pk").first()
    if otp_record is None:
        return None, OTP_ERROR_NO_ACTIVE_OTP

    if otp_record.is_used:
        return None, OTP_ERROR_ALREADY_USED

    if user.is_active:
        return None, OTP_ERROR_NO_ACTIVE_OTP

    if timezone.now() >= otp_record.expires_at:
        otp_record.is_used = True
        otp_record.save(update_fields=["is_used"])
        return None, OTP_ERROR_EXPIRED

    if otp_record.attempts >= MAX_OTP_ATTEMPTS:
        otp_record.is_used = True
        otp_record.save(update_fields=["is_used"])
        return None, OTP_ERROR_MAX_ATTEMPTS

    if not otp_matches(otp, otp_record.otp_hash):
        otp_record.attempts += 1
        update_fields = ["attempts"]
        if otp_record.attempts >= MAX_OTP_ATTEMPTS:
            otp_record.is_used = True
            update_fields.append("is_used")
        otp_record.save(update_fields=update_fields)
        if otp_record.attempts >= MAX_OTP_ATTEMPTS:
            return None, OTP_ERROR_MAX_ATTEMPTS
        return None, OTP_ERROR_INVALID

    otp_record.is_used = True
    otp_record.save(update_fields=["is_used"])

    user.is_active = True
    user.save(update_fields=["is_active"])
    return user, None
