from django.db import models
from django.contrib.auth.models import AbstractUser
from .managers import UserManager


class User(AbstractUser):

    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        TECHNICIAN = "TECHNICIAN", "Technician"
        ADMIN = "ADMIN", "Admin"

    username = None

    email = models.EmailField(unique=True)

    phone = models.CharField(
    max_length=16,
    unique=True,
    null=True,
    blank=True
)

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.email




class EmailOTP(models.Model):

    class Purpose(models.TextChoices):
        REGISTRATION = "REGISTRATION", "Registration"
        FORGOT_PASSWORD = "FORGOT_PASSWORD", "Forgot Password"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_otps"
    )

    purpose = models.CharField(
        max_length=20,
        choices=Purpose.choices
    )

    otp_hash = models.CharField(max_length=255)

    expires_at = models.DateTimeField()

    attempts = models.PositiveSmallIntegerField(default=0)

    resend_count = models.PositiveSmallIntegerField(default=0)

    last_sent_at = models.DateTimeField()

    is_used = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "purpose", "is_used"],
                name="emailotp_user_purpose_idx"
            ),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.purpose}"



class CustomerProfile(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="customer_profile"
    )

    full_name = models.CharField(max_length=150)

    profile_photo = models.ImageField(
        upload_to="profiles/customers/",
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name


class CustomerAddress(models.Model):

    class Label(models.TextChoices):
        HOME = "HOME", "Home"
        WORK = "WORK", "Work"
        OTHER = "OTHER", "Other"

    class SelectionMethod(models.TextChoices):
        SEARCH = "SEARCH", "Search"
        GPS = "GPS", "GPS"
        MAP_PIN = "MAP_PIN", "Map pin"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="customer_addresses",
    )
    label = models.CharField(max_length=5, choices=Label.choices)
    house_flat_number = models.CharField(max_length=100)
    building_apartment = models.CharField(max_length=150, blank=True)
    street = models.CharField(max_length=255)
    locality = models.CharField(max_length=150)
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=20)
    landmark = models.CharField(max_length=255, blank=True)
    formatted_address = models.TextField()
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    google_place_id = models.CharField(max_length=512, blank=True)
    selection_method = models.CharField(
        max_length=7,
        choices=SelectionMethod.choices,
        blank=True,
    )
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="one_default_address_per_customer",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True, longitude__isnull=True)
                    | models.Q(latitude__isnull=False, longitude__isnull=False)
                ),
                name="address_coordinates_both_or_neither",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True)
                    | models.Q(latitude__gte=-90, latitude__lte=90)
                ),
                name="address_latitude_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(longitude__isnull=True)
                    | models.Q(longitude__gte=-180, longitude__lte=180)
                ),
                name="address_longitude_in_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_default"],
                name="cust_addr_user_default_idx",
            ),
        ]

    def __str__(self):
        return f"{self.label} address for {self.user.email}"
