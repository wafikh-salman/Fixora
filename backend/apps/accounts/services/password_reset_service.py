import logging
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode

from kombu.exceptions import OperationalError
from rest_framework import serializers
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from apps.accounts.models import User
from apps.accounts.tasks import send_password_reset_email


logger = logging.getLogger(__name__)


def queue_password_reset_email(email, reset_url):
    """Keep broker outages from revealing whether the account exists."""
    try:
        send_password_reset_email.apply_async(
            args=[email, reset_url], argsrepr='[redacted]'
        )
    except OperationalError:
        logger.error('Password reset email could not be queued.')


@transaction.atomic
def request_password_reset(email):
    """Queue a reset email after commit for an eligible customer."""
    user = User.objects.filter(email__iexact=email, is_active=True,
                               role=User.Role.CUSTOMER).first()
    if user is None or not user.has_usable_password():
        return
    base_url = settings.PASSWORD_RESET_FRONTEND_URL
    parsed_url = urlsplit(base_url)
    if (parsed_url.scheme not in ('http', 'https') or not parsed_url.netloc
            or parsed_url.query or parsed_url.fragment or parsed_url.username
            or (parsed_url.scheme == 'http' and parsed_url.hostname not in
                ('localhost', '127.0.0.1'))):
        raise ImproperlyConfigured('Configure a trusted password reset page URL.')
    reset_url = base_url + '?' + urlencode({
        'uid': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': default_token_generator.make_token(user),
    })
    transaction.on_commit(lambda: queue_password_reset_email(user.email, reset_url))


@transaction.atomic
def reset_customer_password(uid, token, password):
    """Check the token under a row lock and atomically reset credentials."""
    try:
        user_id = int(urlsafe_base64_decode(uid).decode())
    except (ValueError, UnicodeDecodeError, TypeError, OverflowError):
        return False
    if user_id < 1 or user_id > 9223372036854775807:
        return False
    user = User.objects.select_for_update().filter(
        pk=user_id, is_active=True, role=User.Role.CUSTOMER
    ).first()
    # The lock makes a concurrent request see the newly saved password hash.
    if user is None or not default_token_generator.check_token(user, token):
        return False
    try:
        validate_password(password, user=user)
    except ValidationError as error:
        raise serializers.ValidationError({'password': error.messages})
    user.set_password(password)
    user.save(update_fields=['password'])
    for outstanding_token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding_token)
    return True
