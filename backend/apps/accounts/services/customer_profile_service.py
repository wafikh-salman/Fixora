import logging

from django.db import transaction

from apps.accounts.models import CustomerProfile


logger = logging.getLogger(__name__)


@transaction.atomic
def replace_customer_profile_photo(profile_id, uploaded_file):
    """Store a replacement photo and delete the old one after commit."""
    profile = CustomerProfile.objects.select_for_update().get(pk=profile_id)
    photo_storage = profile.profile_photo.storage
    old_photo_name = profile.profile_photo.name
    new_photo_name = None

    try:
        upload_path = profile.profile_photo.field.generate_filename(
            profile,
            uploaded_file.name,
        )
        new_photo_name = photo_storage.save(upload_path, uploaded_file)
        profile.profile_photo.name = new_photo_name
        profile.save(update_fields=['profile_photo', 'updated_at'])
    except Exception:
        if new_photo_name is not None:
            try:
                photo_storage.delete(new_photo_name)
            except Exception:
                logger.exception(
                    'Unable to remove an unused customer profile photo.'
                )
        raise

    if old_photo_name and old_photo_name != new_photo_name:
        transaction.on_commit(
            lambda: photo_storage.delete(old_photo_name),
            robust=True,
        )

    return profile


@transaction.atomic
def remove_customer_profile_photo(profile_id):
    """Clear a photo reference, then remove its file after commit."""
    profile = CustomerProfile.objects.select_for_update().get(pk=profile_id)
    old_photo_name = profile.profile_photo.name
    if not old_photo_name:
        return profile

    photo_storage = profile.profile_photo.storage
    profile.profile_photo = None
    profile.save(update_fields=['profile_photo', 'updated_at'])

    transaction.on_commit(
        lambda: photo_storage.delete(old_photo_name),
        robust=True,
    )
    return profile
