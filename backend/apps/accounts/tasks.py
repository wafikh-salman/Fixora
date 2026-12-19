from smtplib import SMTPException

from django.core.mail import send_mail

from celery import shared_task


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=10
)
def send_otp_email(self, email, otp):

    try:
        send_mail(
            subject="Fixora - Email Verification OTP",
            message=(
                f"Hello,\n\n"
                f"Your Fixora verification OTP is: {otp}\n\n"
                f"This OTP expires in 5 minutes.\n"
                f"Please do not share it with anyone."
            ),
            from_email=None,
            recipient_list=[email],
            fail_silently=False
        )

        return f"OTP email sent to {email}"

    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=10, ignore_result=True)
def send_password_reset_email(self, email, reset_url):
    """Send recovery instructions without returning or logging the link."""
    try:
        send_mail(
            subject='Fixora - Reset your password',
            message=(f'Reset your password using this link:\n\n{reset_url}\n\n'
                     'This link expires in 30 minutes. If you did not request '
                     'this email, you can ignore it.'),
            from_email=None, recipient_list=[email], fail_silently=False,
        )
    except (SMTPException, OSError):
        # Do not attach provider exceptions that might contain message content.
        raise self.retry(exc=RuntimeError('Password reset email delivery failed.'))
