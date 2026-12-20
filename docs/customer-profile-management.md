# Customer Profile Management API

All customer profile routes require a valid JWT access token and a user with
the `CUSTOMER` role. The API always uses the signed-in user as the owner. It
does not accept a user ID for choosing a profile.

## View profile

`GET /api/v1/accounts/profile/`

Example response:

```json
{
  "success": true,
  "message": "Customer profile retrieved successfully.",
  "data": {
    "id": 42,
    "email": "customer@example.com",
    "phone": "+919876543210",
    "role": "CUSTOMER",
    "is_active": true,
    "full_name": "Asha Kumar",
    "profile_photo_url": "/api/v1/accounts/profile/photo/"
  }
}
```

When the customer has no `CustomerProfile`, `full_name` is an empty string
and `profile_photo_url` is `null`. The account details are still returned.
The account fields `id`, `email`, `phone`, `role`, and `is_active` are
read-only. `profile_photo_url` is also read-only on this endpoint; profile
photos are managed through the separate photo route.

## Update full name

`PATCH /api/v1/accounts/profile/`

Send JSON containing `full_name` only:

```json
{
  "full_name": "Asha R. Kumar"
}
```

If the profile is missing, a valid full name creates it. Email and phone are
read-only. The API rejects attempts to change `id`, email, phone, role,
account status, or `profile_photo_url`.

## Retrieve, upload, replace, and remove the profile photo

- `GET /api/v1/accounts/profile/photo/` returns the photo bytes. The route
  requires the customer's JWT and only returns that customer's photo.
- `PUT /api/v1/accounts/profile/photo/` accepts `multipart/form-data` with a
  file field named `profile_photo`. It uploads a new photo or replaces the
  current one.
- `DELETE /api/v1/accounts/profile/photo/` removes the photo. Repeating this
  request is safe.

Only JPG, JPEG, and PNG images with valid image contents are accepted. The
maximum file size is 2 MiB, and neither image dimension may exceed 5,000
pixels. A customer without a profile must first set a valid full name before
uploading a photo.

Photo files use Django's configured storage. Development uses local media
storage. The API does not expose a public media URL; photo reads go through the
authenticated photo route. Replacing or removing a photo updates the database
first and removes the old storage file after the database transaction commits.
