# Generated for CustomerAddress after 0005_alter_user_phone.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_alter_user_phone"),
    ]

    operations = [
        migrations.CreateModel(
            name="CustomerAddress",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "label",
                    models.CharField(
                        choices=[("HOME", "Home"), ("WORK", "Work"), ("OTHER", "Other")],
                        max_length=5,
                    ),
                ),
                ("house_flat_number", models.CharField(max_length=100)),
                ("building_apartment", models.CharField(blank=True, max_length=150)),
                ("street", models.CharField(max_length=255)),
                ("locality", models.CharField(max_length=150)),
                ("city", models.CharField(max_length=100)),
                ("district", models.CharField(max_length=100)),
                ("state", models.CharField(max_length=100)),
                ("pincode", models.CharField(max_length=20)),
                ("landmark", models.CharField(blank=True, max_length=255)),
                ("formatted_address", models.TextField()),
                (
                    "latitude",
                    models.DecimalField(
                        blank=True, decimal_places=6, max_digits=9, null=True
                    ),
                ),
                (
                    "longitude",
                    models.DecimalField(
                        blank=True, decimal_places=6, max_digits=9, null=True
                    ),
                ),
                ("google_place_id", models.CharField(blank=True, max_length=512)),
                (
                    "selection_method",
                    models.CharField(
                        blank=True,
                        choices=[("SEARCH", "Search"), ("GPS", "GPS"), ("MAP_PIN", "Map pin")],
                        max_length=7,
                    ),
                ),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="customer_addresses",
                        to="accounts.user",
                    ),
                ),
            ],
            options={"ordering": ["-created_at", "-pk"]},
        ),
        migrations.AddIndex(
            model_name="customeraddress",
            index=models.Index(
                fields=["user", "is_default"],
                name="cust_addr_user_default_idx",
            ),
        ),
        migrations.AddConstraint(
            model_name="customeraddress",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_default", True)),
                fields=("user",),
                name="one_default_address_per_customer",
            ),
        ),
        migrations.AddConstraint(
            model_name="customeraddress",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(("latitude__isnull", True), ("longitude__isnull", True))
                    | models.Q(("latitude__isnull", False), ("longitude__isnull", False))
                ),
                name="address_coordinates_both_or_neither",
            ),
        ),
        migrations.AddConstraint(
            model_name="customeraddress",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(("latitude__isnull", True))
                    | models.Q(("latitude__gte", -90), ("latitude__lte", 90))
                ),
                name="address_latitude_in_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="customeraddress",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(("longitude__isnull", True))
                    | models.Q(("longitude__gte", -180), ("longitude__lte", 180))
                ),
                name="address_longitude_in_range",
            ),
        ),
    ]
