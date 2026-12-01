from django.urls import path

from .views import (
    CurrentUserView,
    LoginView,
    RefreshView,
    UserDetailView,
    UserListCreateView,
    UserPasswordResetView,
)

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/me/", CurrentUserView.as_view(), name="auth-me"),
    path("users/", UserListCreateView.as_view(), name="user-list-create"),
    path("users/<int:user_id>/", UserDetailView.as_view(), name="user-detail"),
    path("users/<int:user_id>/reset-password/", UserPasswordResetView.as_view(), name="user-reset-password"),
]
