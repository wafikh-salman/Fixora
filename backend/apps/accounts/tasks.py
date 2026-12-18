
from celery import shared_task
from django.core.mail import send_mail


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
