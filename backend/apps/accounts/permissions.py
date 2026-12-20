from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsCustomer(BasePermission):
    """Allow profile access only to authenticated customer accounts."""

    message = 'Only customers can access this endpoint.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == User.Role.CUSTOMER
        )
