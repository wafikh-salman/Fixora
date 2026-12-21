from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import BytesIO
from smtplib import SMTPException
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, IntegrityError, close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from celery.exceptions import Retry
from kombu.exceptions import OperationalError
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.services.password_reset_service import reset_customer_password
from apps.accounts.services.customer_profile_service import (
    remove_customer_profile_photo,
    replace_customer_profile_photo,
)
from apps.accounts.tasks import send_password_reset_email

from .models import CustomerAddress, CustomerProfile, EmailOTP, User
from .serializers import (
    CustomerProfilePhotoUploadSerializer,
    CustomerRegistrationSerializer,
)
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


class CustomerAddressManagementAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            email="address.customer@example.com", password="Strong@123",
            role=User.Role.CUSTOMER, is_active=True,
        )
        self.other_customer = User.objects.create_user(
            email="address.other@example.com", password="Strong@123",
            role=User.Role.CUSTOMER, is_active=True,
        )
        self.authenticate_as(self.customer)
        self.address_data = {
            "label": "HOME",
            "house_flat_number": " 12 ",
            "building_apartment": " Cedar House ",
            "street": "Lake Road",
            "locality": "North Park",
            "city": "Kochi",
            "district": "Ernakulam",
            "state": "Kerala",
            "pincode": "682001",
            "landmark": "Near the library",
        }

    def authenticate_as(self, user):
        token = RefreshToken.for_user(user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def create_address(self, data=None):
        return self.client.post(
            reverse("customer-address-list-create"),
            self.address_data if data is None else data,
            format="json",
        )

    def detail_url(self, address_id):
        return reverse("customer-address-detail", kwargs={"address_id": address_id})

    def test_first_address_is_default_and_formatted_in_approved_order(self):
        response = self.create_address()

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["data"]["is_default"])
        self.assertEqual(
            response.data["data"]["formatted_address"],
            "12, Cedar House, Lake Road, North Park, Kochi, Ernakulam, "
            "Kerala, 682001, Near the library",
        )

    def test_additional_address_is_not_default_and_list_is_owner_scoped(self):
        first = self.create_address()
        second = self.create_address(dict(self.address_data, house_flat_number="14"))
        CustomerAddress.objects.create(
            user=self.other_customer, **self.address_data,
            formatted_address="Other address",
        )

        response = self.client.get(reverse("customer-address-list-create"))

        self.assertTrue(first.data["data"]["is_default"])
        self.assertFalse(second.data["data"]["is_default"])
        self.assertEqual(len(response.data["data"]), 2)

    def test_empty_list_and_detail_retrieval(self):
        empty_response = self.client.get(reverse("customer-address-list-create"))
        created = self.create_address()
        detail_response = self.client.get(self.detail_url(created.data["data"]["id"]))

        self.assertEqual(empty_response.data["data"], [])
        self.assertEqual(detail_response.status_code, 200)

    def test_update_regenerates_formatted_address_and_keeps_valid_fields(self):
        created = self.create_address()
        address_id = created.data["data"]["id"]
        response = self.client.patch(
            self.detail_url(address_id),
            {"city": "Thrissur", "landmark": "  "},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["city"], "Thrissur")
        self.assertEqual(
            response.data["data"]["formatted_address"],
            "12, Cedar House, Lake Road, North Park, Thrissur, Ernakulam, Kerala, 682001",
        )

    def test_each_protected_field_is_rejected_on_create(self):
        protected_fields = {
            "formatted_address": "Fake",
            "google_place_id": "place_fake_id",
            "selection_method": "SEARCH",
            "user": self.other_customer.pk,
            "is_default": True,
        }
        for field_name, value in protected_fields.items():
            with self.subTest(field=field_name):
                response = self.create_address(dict(
                    self.address_data, **{field_name: value}
                ))
                self.assertEqual(response.status_code, 400)
                self.assertIn(field_name, response.data)

    def test_each_protected_field_is_rejected_on_update(self):
        created = self.create_address()
        address_id = created.data["data"]["id"]
        protected_values = (
            ("formatted_address", "Fake"),
            ("google_place_id", "place_fake_id"),
            ("selection_method", "GPS"),
            ("user", self.other_customer.pk),
            ("is_default", False),
        )
        for field_name, value in protected_values:
            with self.subTest(field=field_name):
                response = self.client.patch(
                    self.detail_url(address_id), {field_name: value}, format="json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(field_name, response.data)

    def test_location_metadata_is_preserved_when_other_fields_are_updated(self):
        created = self.create_address()
        address = CustomerAddress.objects.get(pk=created.data["data"]["id"])
        address.google_place_id = "place_saved_value"
        address.selection_method = CustomerAddress.SelectionMethod.GPS
        address.save(update_fields=["google_place_id", "selection_method"])

        response = self.client.patch(
            self.detail_url(address.pk), {"city": "Thrissur"}, format="json"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["city"], "Thrissur")
        self.assertEqual(response.data["data"]["google_place_id"], "place_saved_value")
        self.assertEqual(
            response.data["data"]["selection_method"],
            CustomerAddress.SelectionMethod.GPS,
        )

    def test_coordinates_are_optional_but_must_be_a_valid_pair(self):
        missing_pair = self.create_address(dict(self.address_data, latitude="10"))
        invalid_latitude = self.create_address(dict(
            self.address_data, latitude="90.1", longitude="70"
        ))
        invalid_longitude = self.create_address(dict(
            self.address_data, latitude="10", longitude="180.1"
        ))
        valid = self.create_address(dict(
            self.address_data, latitude="10", longitude="70"
        ))
        clear = self.client.patch(
            self.detail_url(valid.data["data"]["id"]),
            {"latitude": None, "longitude": None}, format="json",
        )

        self.assertEqual(missing_pair.status_code, 400)
        self.assertEqual(invalid_latitude.status_code, 400)
        self.assertEqual(invalid_longitude.status_code, 400)
        self.assertEqual(valid.status_code, 201)
        self.assertEqual(clear.status_code, 200)
        self.assertIsNone(clear.data["data"]["latitude"])
        self.assertIsNone(clear.data["data"]["longitude"])

    def test_patch_rejects_a_single_coordinate(self):
        created = self.create_address()
        response = self.client.patch(
            self.detail_url(created.data["data"]["id"]),
            {"latitude": "10"}, format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("coordinates", response.data)

    def test_optional_fields_and_invalid_choices(self):
        optional_removed = dict(self.address_data)
        optional_removed.pop("building_apartment")
        optional_removed.pop("landmark")
        valid_response = self.create_address(optional_removed)
        bad_label = self.create_address(dict(self.address_data, label="PALACE"))
        bad_method = self.create_address(dict(
            self.address_data, selection_method="UNKNOWN"
        ))

        self.assertEqual(valid_response.status_code, 201)
        self.assertEqual(bad_label.status_code, 400)
        self.assertEqual(bad_method.status_code, 400)

    def test_default_can_be_changed(self):
        first = self.create_address()
        second = self.create_address(dict(self.address_data, house_flat_number="14"))
        response = self.client.patch(
            reverse("customer-address-default", kwargs={
                "address_id": second.data["data"]["id"]
            }), {}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomerAddress.objects.get(
            pk=first.data["data"]["id"]
        ).is_default)
        self.assertTrue(CustomerAddress.objects.get(
            pk=second.data["data"]["id"]
        ).is_default)

    def test_delete_is_permanent_and_does_not_promote_default(self):
        default_address = self.create_address()
        remaining_address = self.create_address(dict(
            self.address_data, house_flat_number="14"
        ))
        address_id = default_address.data["data"]["id"]
        first_delete = self.client.delete(self.detail_url(address_id))
        repeated_delete = self.client.delete(self.detail_url(address_id))

        self.assertEqual(first_delete.status_code, 200)
        self.assertEqual(repeated_delete.status_code, 404)
        self.assertFalse(CustomerAddress.objects.filter(pk=address_id).exists())
        self.assertFalse(CustomerAddress.objects.get(
            pk=remaining_address.data["data"]["id"]
        ).is_default)

    def test_new_address_stays_non_default_when_addresses_exist_without_a_default(self):
        first = self.create_address()
        second = self.create_address(dict(
            self.address_data, house_flat_number="14"
        ))
        second_address_id = second.data["data"]["id"]

        self.assertTrue(first.data["data"]["is_default"])
        self.assertFalse(second.data["data"]["is_default"])

        self.client.delete(self.detail_url(first.data["data"]["id"]))
        second_address = CustomerAddress.objects.get(pk=second_address_id)
        self.assertFalse(second_address.is_default)

        third_response = self.create_address(dict(
            self.address_data, house_flat_number="16"
        ))

        self.assertEqual(third_response.status_code, 201)
        third = CustomerAddress.objects.get(pk=third_response.data["data"]["id"])
        self.assertFalse(third.is_default)

    def test_address_created_after_all_addresses_are_deleted_becomes_default(self):
        created = self.create_address()
        self.client.delete(self.detail_url(created.data["data"]["id"]))

        recreated = self.create_address(dict(
            self.address_data, house_flat_number="18"
        ))

        self.assertEqual(recreated.status_code, 201)
        self.assertTrue(recreated.data["data"]["is_default"])

    def test_foreign_owned_addresses_return_404_for_read_update_delete_default(self):
        foreign_address = CustomerAddress.objects.create(
            user=self.other_customer, **self.address_data,
            formatted_address="Other address",
        )
        address_id = foreign_address.pk
        read_response = self.client.get(self.detail_url(address_id))
        update_response = self.client.patch(
            self.detail_url(address_id), {"city": "Kochi"}, format="json"
        )
        delete_response = self.client.delete(self.detail_url(address_id))
        default_response = self.client.patch(
            reverse("customer-address-default", kwargs={"address_id": address_id}),
            {}, format="json",
        )

        self.assertEqual(read_response.status_code, 404)
        self.assertEqual(update_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertEqual(default_response.status_code, 404)
        self.assertTrue(CustomerAddress.objects.filter(pk=address_id).exists())

    def test_missing_address_update_returns_404(self):
        response = self.client.patch(
            self.detail_url(999999), {"city": "Kochi"}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_endpoints_require_authentication_and_customer_role(self):
        self.client.credentials()
        response = self.client.get(reverse("customer-address-list-create"))
        self.assertEqual(response.status_code, 401)

        technician = User.objects.create_user(
            email="address.technician@example.com", password="Strong@123",
            role=User.Role.TECHNICIAN, is_active=True,
        )
        self.authenticate_as(technician)
        forbidden = self.client.get(reverse("customer-address-list-create"))
        self.assertEqual(forbidden.status_code, 403)

    def test_admin_cannot_access_customer_address_endpoints(self):
        address = self.create_address()
        address_id = address.data["data"]["id"]
        admin = User.objects.create_user(
            email="address.admin@example.com", password="Strong@123",
            role=User.Role.ADMIN, is_active=True,
        )
        self.authenticate_as(admin)

        endpoints = (
            ("GET", reverse("customer-address-list-create"), None),
            ("POST", reverse("customer-address-list-create"), self.address_data),
            ("GET", self.detail_url(address_id), None),
            ("PATCH", self.detail_url(address_id), {"city": "Kochi"}),
            ("DELETE", self.detail_url(address_id), None),
            (
                "PATCH",
                reverse("customer-address-default", kwargs={"address_id": address_id}),
                {},
            ),
        )

        for method, url, data in endpoints:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method.lower())(
                    url,
                    data,
                    format="json",
                ) if data is not None else getattr(self.client, method.lower())(url)
                self.assertEqual(response.status_code, 403)

    def test_database_constraints_reject_coordinate_pair_and_range_violations(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomerAddress.objects.create(
                    user=self.customer, **self.address_data,
                    formatted_address="Bad pair", latitude="10",
                )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomerAddress.objects.create(
                    user=self.customer, **self.address_data,
                    formatted_address="Bad range", latitude="91", longitude="70",
                )

        CustomerAddress.objects.create(
            user=self.customer, **self.address_data,
            formatted_address="First default", is_default=True,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomerAddress.objects.create(
                    user=self.customer, **self.address_data,
                    formatted_address="Second default", is_default=True,
                )


class CustomerAddressConcurrencyTests(TransactionTestCase):

    def test_concurrent_first_creates_leave_exactly_one_default(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL row-locking behaviour is required.")

        user = User.objects.create_user(
            email="address.concurrent@example.com", password="Strong@123",
            role=User.Role.CUSTOMER, is_active=True,
        )
        barrier = Barrier(2)
        address_fields = {
            "label": "HOME", "street": "Lake Road", "locality": "North Park",
            "city": "Kochi", "district": "Ernakulam", "state": "Kerala",
            "pincode": "682001",
        }

        def create_address(house_number):
            close_old_connections()
            client = APIClient()
            token = RefreshToken.for_user(user).access_token
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            barrier.wait()
            try:
                response = client.post(
                    reverse("customer-address-list-create"),
                    dict(address_fields, house_flat_number=str(house_number)),
                    format="json",
                )
                return response.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(create_address, (12, 14)))

        self.assertEqual(statuses, [201, 201])
        self.assertEqual(CustomerAddress.objects.filter(user=user).count(), 2)
        self.assertEqual(
            CustomerAddress.objects.filter(user=user, is_default=True).count(), 1
        )


def create_test_image(filename, image_format):
    image_buffer = BytesIO()
    image = Image.new('RGB', (5, 5), color='red')
    image.save(image_buffer, format=image_format)
    return SimpleUploadedFile(
        filename,
        image_buffer.getvalue(),
        content_type=f'image/{image_format.lower()}',
    )


class CustomerProfileManagementAPITests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_directory.cleanup)

        self.client = APIClient()
        self.customer = User.objects.create_user(
            email='profile.customer@example.com',
            phone='+919876543210',
            password='Strong@123',
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        self.other_customer = User.objects.create_user(
            email='other.profile.customer@example.com',
            phone='+919876543211',
            password='Strong@123',
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        self.profile = CustomerProfile.objects.create(
            user=self.customer,
            full_name='Asha Kumar',
        )
        CustomerProfile.objects.create(
            user=self.other_customer,
            full_name='Other Customer',
        )
        self.authenticate_as(self.customer)

    def authenticate_as(self, user):
        refresh_token = RefreshToken.for_user(user)
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh_token.access_token}'
        )

    def upload_photo(self, uploaded_file):
        return self.client.put(
            reverse('customer-profile-photo'),
            {'profile_photo': uploaded_file},
            format='multipart',
        )

    def test_customer_can_view_profile_and_account_details(self):
        response = self.client.get(reverse('customer-profile'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['id'], self.customer.id)
        self.assertEqual(response.data['data']['full_name'], 'Asha Kumar')
        self.assertEqual(
            response.data['data']['email'],
            'profile.customer@example.com',
        )
        self.assertEqual(response.data['data']['phone'], '+919876543210')
        self.assertEqual(response.data['data']['role'], User.Role.CUSTOMER)
        self.assertTrue(response.data['data']['is_active'])
        self.assertIsNone(response.data['data']['profile_photo_url'])

    def test_unauthenticated_customer_endpoints_are_rejected(self):
        self.client.credentials()

        profile_response = self.client.get(reverse('customer-profile'))
        photo_response = self.client.get(reverse('customer-profile-photo'))

        self.assertEqual(profile_response.status_code, 401)
        self.assertEqual(photo_response.status_code, 401)

    def test_only_customer_role_can_use_profile_endpoints(self):
        for role in (User.Role.TECHNICIAN, User.Role.ADMIN):
            with self.subTest(role=role):
                user = User.objects.create_user(
                    email=f'{role.lower()}@example.com',
                    password='Strong@123',
                    role=role,
                    is_active=True,
                )
                self.authenticate_as(user)

                profile_response = self.client.get(reverse('customer-profile'))
                photo_response = self.client.get(reverse('customer-profile-photo'))

                self.assertEqual(profile_response.status_code, 403)
                self.assertEqual(photo_response.status_code, 403)

        self.authenticate_as(self.customer)

    def test_customer_cannot_select_another_profile_by_request_data(self):
        response = self.client.get(
            reverse('customer-profile'),
            {'user_id': self.other_customer.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['full_name'], 'Asha Kumar')
        self.assertNotEqual(
            response.data['data']['email'],
            self.other_customer.email,
        )

    def test_customer_can_update_full_name(self):
        response = self.client.patch(
            reverse('customer-profile'),
            {'full_name': '  Asha   R. Kumar  '},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['full_name'], 'Asha R. Kumar')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, 'Asha R. Kumar')

    def test_profile_update_creates_missing_customer_profile(self):
        self.profile.delete()

        get_response = self.client.get(reverse('customer-profile'))
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.data['data']['full_name'], '')

        patch_response = self.client.patch(
            reverse('customer-profile'),
            {'full_name': 'Asha Restored'},
            format='json',
        )

        self.assertEqual(patch_response.status_code, 200)
        self.assertEqual(
            patch_response.data['data']['full_name'],
            'Asha Restored',
        )
        self.assertTrue(
            CustomerProfile.objects.filter(user=self.customer).exists()
        )

    def test_profile_update_rejects_invalid_full_name(self):
        for full_name in ('', 'A', 'Name123', 'Name@Customer'):
            with self.subTest(full_name=full_name):
                response = self.client.patch(
                    reverse('customer-profile'),
                    {'full_name': full_name},
                    format='json',
                )

                self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, 'Asha Kumar')

    def test_email_phone_role_and_account_status_are_read_only(self):
        response = self.client.patch(
            reverse('customer-profile'),
            {
                'full_name': 'Asha Updated',
                'email': 'changed@example.com',
                'phone': '+919999999999',
                'role': User.Role.ADMIN,
                'is_active': False,
                'id': self.other_customer.id,
                'profile_photo_url': '/api/v1/accounts/profile/photo/',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.customer.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertEqual(self.customer.email, 'profile.customer@example.com')
        self.assertEqual(self.customer.phone, '+919876543210')
        self.assertEqual(self.customer.role, User.Role.CUSTOMER)
        self.assertTrue(self.customer.is_active)
        self.assertEqual(self.profile.full_name, 'Asha Kumar')

    def test_photo_upload_accepts_jpg_jpeg_and_png(self):
        images = (
            ('customer.jpg', 'JPEG'),
            ('customer.jpeg', 'JPEG'),
            ('customer.png', 'PNG'),
        )
        for filename, image_format in images:
            with self.subTest(filename=filename):
                response = self.upload_photo(
                    create_test_image(filename, image_format)
                )

                self.assertEqual(response.status_code, 200)
                self.profile.refresh_from_db()
                self.assertTrue(self.profile.profile_photo)
                self.assertTrue(
                    self.profile.profile_photo.storage.exists(
                        self.profile.profile_photo.name
                    )
                )

    def test_photo_upload_rejects_unsupported_extension(self):
        response = self.upload_photo(create_test_image('customer.gif', 'PNG'))

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_upload_rejects_extension_that_does_not_match_contents(self):
        response = self.upload_photo(create_test_image('customer.jpg', 'PNG'))

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_upload_rejects_invalid_image_contents(self):
        uploaded_file = SimpleUploadedFile(
            'customer.png',
            b'this is not a valid image',
            content_type='image/png',
        )

        response = self.upload_photo(uploaded_file)

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_upload_rejects_excessively_large_dimensions(self):
        image_buffer = BytesIO()
        image = Image.new('RGB', (5001, 1), color='red')
        image.save(image_buffer, format='PNG')
        uploaded_file = SimpleUploadedFile(
            'wide.png',
            image_buffer.getvalue(),
            content_type='image/png',
        )

        response = self.upload_photo(uploaded_file)

        self.assertEqual(response.status_code, 400)
        self.assertIn('dimensions', str(response.data).lower())
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_upload_rejects_pillow_decompression_bomb_warning(self):
        uploaded_file = create_test_image('customer.png', 'PNG')

        with patch(
            'apps.accounts.serializers.Image.open',
            side_effect=Image.DecompressionBombWarning('too many pixels'),
        ):
            response = self.upload_photo(uploaded_file)

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_upload_rejects_pillow_decompression_bomb_error(self):
        uploaded_file = create_test_image('customer.png', 'PNG')

        with patch(
            'apps.accounts.serializers.Image.open',
            side_effect=Image.DecompressionBombError('too many pixels'),
        ):
            response = self.upload_photo(uploaded_file)

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_validation_rewinds_uploaded_file(self):
        uploaded_file = create_test_image('customer.png', 'PNG')
        serializer = CustomerProfilePhotoUploadSerializer(
            data={'profile_photo': uploaded_file}
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(uploaded_file.tell(), 0)

    def test_photo_upload_rejects_files_larger_than_two_megabytes(self):
        uploaded_file = SimpleUploadedFile(
            'large.png',
            b'x' * (2 * 1024 * 1024 + 1),
            content_type='image/png',
        )

        response = self.upload_photo(uploaded_file)

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)

    def test_photo_can_be_retrieved_only_by_its_owner(self):
        self.profile.profile_photo.save(
            'private.png',
            create_test_image('private.png', 'PNG'),
            save=True,
        )
        response = self.client.get(reverse('customer-profile-photo'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(b''.join(response.streaming_content)[:8], b'\x89PNG\r\n\x1a\n')

        self.authenticate_as(self.other_customer)
        other_response = self.client.get(reverse('customer-profile-photo'))
        self.assertEqual(other_response.status_code, 404)

    def test_photo_replacement_deletes_old_file_after_database_commit(self):
        self.profile.profile_photo.save(
            'old.png',
            create_test_image('old.png', 'PNG'),
            save=True,
        )
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage

        with self.captureOnCommitCallbacks(execute=True):
            response = self.upload_photo(
                create_test_image('replacement.jpg', 'JPEG')
            )

        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertNotEqual(self.profile.profile_photo.name, old_photo_name)
        self.assertFalse(photo_storage.exists(old_photo_name))
        self.assertTrue(
            photo_storage.exists(self.profile.profile_photo.name)
        )

    def test_photo_can_be_removed_and_repeated_removal_is_safe(self):
        self.profile.profile_photo.save(
            'remove.png',
            create_test_image('remove.png', 'PNG'),
            save=True,
        )
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(reverse('customer-profile-photo'))

        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)
        self.assertFalse(photo_storage.exists(old_photo_name))

        repeated_response = self.client.delete(
            reverse('customer-profile-photo')
        )
        self.assertEqual(repeated_response.status_code, 200)

    def test_photo_upload_requires_existing_profile(self):
        self.profile.delete()

        response = self.upload_photo(create_test_image('new.png', 'PNG'))

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            CustomerProfile.objects.filter(user=self.customer).exists()
        )

    def test_photo_delete_is_safe_when_profile_is_missing(self):
        self.profile.delete()

        response = self.client.delete(reverse('customer-profile-photo'))

        self.assertEqual(response.status_code, 200)

    def test_storage_save_failure_keeps_existing_photo(self):
        self.profile.profile_photo.save(
            'existing.png',
            create_test_image('existing.png', 'PNG'),
            save=True,
        )
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage
        self.client.raise_request_exception = False

        with patch.object(photo_storage, 'save', side_effect=OSError):
            response = self.upload_photo(
                create_test_image('replacement.png', 'PNG')
            )

        self.assertEqual(response.status_code, 500)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.profile_photo.name, old_photo_name)
        self.assertTrue(photo_storage.exists(old_photo_name))

    def test_database_failure_cleans_new_file_and_keeps_old_photo(self):
        self.profile.profile_photo.save(
            'existing.png',
            create_test_image('existing.png', 'PNG'),
            save=True,
        )
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage
        self.client.raise_request_exception = False

        with patch.object(CustomerProfile, 'save', side_effect=DatabaseError):
            response = self.upload_photo(
                create_test_image('replacement.png', 'PNG')
            )

        self.assertEqual(response.status_code, 500)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.profile_photo.name, old_photo_name)
        self.assertTrue(photo_storage.exists(old_photo_name))
        stored_files = photo_storage.listdir('profiles/customers')[1]
        self.assertEqual(stored_files, [old_photo_name.rsplit('/', 1)[-1]])

    def test_photo_removal_database_failure_keeps_old_photo(self):
        self.profile.profile_photo.save(
            'existing.png',
            create_test_image('existing.png', 'PNG'),
            save=True,
        )
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage
        self.client.raise_request_exception = False

        with patch.object(CustomerProfile, 'save', side_effect=DatabaseError):
            response = self.client.delete(reverse('customer-profile-photo'))

        self.assertEqual(response.status_code, 500)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.profile_photo.name, old_photo_name)
        self.assertTrue(photo_storage.exists(old_photo_name))


class CustomerProfilePhotoCleanupTests(TransactionTestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_directory.cleanup)

        self.user = User.objects.create_user(
            email='photo.cleanup@example.com',
            password='Strong@123',
            role=User.Role.CUSTOMER,
            is_active=True,
        )
        self.profile = CustomerProfile.objects.create(
            user=self.user,
            full_name='Photo Cleanup',
        )
        self.profile.profile_photo.save(
            'old.png',
            create_test_image('old.png', 'PNG'),
            save=True,
        )

    def test_old_file_cleanup_failure_keeps_new_photo_available(self):
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage

        with patch.object(photo_storage, 'delete', side_effect=OSError):
            with self.assertLogs('django.db.backends.base', level='ERROR'):
                replace_customer_profile_photo(
                    self.profile.pk,
                    create_test_image('replacement.png', 'PNG'),
                )

        self.profile.refresh_from_db()
        self.assertNotEqual(self.profile.profile_photo.name, old_photo_name)
        self.assertTrue(
            photo_storage.exists(self.profile.profile_photo.name)
        )
        self.assertTrue(photo_storage.exists(old_photo_name))

    def test_photo_removal_storage_failure_keeps_database_clear(self):
        old_photo_name = self.profile.profile_photo.name
        photo_storage = self.profile.profile_photo.storage

        with patch.object(photo_storage, 'delete', side_effect=OSError):
            with self.assertLogs('django.db.backends.base', level='ERROR'):
                remove_customer_profile_photo(self.profile.pk)

        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_photo)
        self.assertTrue(photo_storage.exists(old_photo_name))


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
