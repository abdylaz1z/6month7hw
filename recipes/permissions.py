from rest_framework import permissions


class IsAuthorOrStaffOrReadOnly(permissions.BasePermission):
    """
    Read for all. Write/modify only for author or staff.
    """

    def has_permission(self, request, view):
        # safe methods allowed to all
        if request.method in permissions.SAFE_METHODS:
            return True
        # allow authenticated for create
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff or getattr(obj, "author", None) == request.user


class IsAuthorOrStaff(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff or getattr(obj, "author", None) == request.user
