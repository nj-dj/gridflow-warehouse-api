from rest_framework.permissions import BasePermission

from .models import User


class IsAdminRole(BasePermission):
    message = "Administrator access is required."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role == User.Role.ADMIN
        )


class IsAuditorOrAdmin(BasePermission):
    message = "Auditor or administrator access is required."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role in (User.Role.AUDITOR, User.Role.ADMIN)
        )


class IsTechnicianOrAdmin(BasePermission):
    message = "Technician or administrator access is required."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role in (User.Role.TECHNICIAN, User.Role.ADMIN)
        )
