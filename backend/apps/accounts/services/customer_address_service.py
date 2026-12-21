from django.db import transaction

from apps.accounts.models import CustomerAddress, User


def format_customer_address(address_data):
    """Build one readable address from its structured fields."""
    address_parts = [
        address_data.get("house_flat_number", ""),
        address_data.get("building_apartment", ""),
        address_data.get("street", ""),
        address_data.get("locality", ""),
        address_data.get("city", ""),
        address_data.get("district", ""),
        address_data.get("state", ""),
        address_data.get("pincode", ""),
        address_data.get("landmark", ""),
    ]
    cleaned_parts = [part.strip() for part in address_parts if part.strip()]
    return ", ".join(cleaned_parts)


@transaction.atomic
def create_customer_address(user, address_data):
    """Create an address and make it default when it is the first one."""
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    has_existing_address = CustomerAddress.objects.filter(
        user=locked_user
    ).exists()

    address_data["user"] = locked_user
    address_data["is_default"] = not has_existing_address
    address_data["formatted_address"] = format_customer_address(address_data)

    return CustomerAddress.objects.create(**address_data)


@transaction.atomic
def update_customer_address(user, address_id, address_data):
    """Update an owned address and regenerate its formatted value."""
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    address = CustomerAddress.objects.select_for_update().filter(
        user=locked_user,
        pk=address_id,
    ).first()
    if address is None:
        return None

    for field_name, value in address_data.items():
        setattr(address, field_name, value)

    address.formatted_address = format_customer_address({
        "house_flat_number": address.house_flat_number,
        "building_apartment": address.building_apartment,
        "street": address.street,
        "locality": address.locality,
        "city": address.city,
        "district": address.district,
        "state": address.state,
        "pincode": address.pincode,
        "landmark": address.landmark,
    })
    address.save()
    return address


@transaction.atomic
def set_default_customer_address(user, address_id):
    """Set one owned address as default while holding the customer lock."""
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    address = CustomerAddress.objects.select_for_update().filter(
        user=locked_user,
        pk=address_id,
    ).first()
    if address is None:
        return None

    CustomerAddress.objects.filter(
        user=locked_user,
        is_default=True,
    ).exclude(pk=address.pk).update(is_default=False)

    if not address.is_default:
        address.is_default = True
        address.save(update_fields=["is_default", "updated_at"])

    return address


@transaction.atomic
def delete_customer_address(user, address_id):
    """Permanently delete one owned address without promoting another."""
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    address = CustomerAddress.objects.select_for_update().filter(
        user=locked_user,
        pk=address_id,
    ).first()
    if address is None:
        return False

    address.delete()
    return True
