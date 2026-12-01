from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .permissions import IsAdminRole
from .serializers import (
    CustomTokenObtainPairSerializer,
    CustomTokenRefreshSerializer,
    PasswordResetSerializer,
    UserCreateSerializer,
    UserSummarySerializer,
    UserUpdateSerializer,
)

User = get_user_model()


class LoginView(TokenObtainPairView):
    permission_classes = (AllowAny,)
    serializer_class = CustomTokenObtainPairSerializer


class RefreshView(TokenRefreshView):
    permission_classes = (AllowAny,)
    serializer_class = CustomTokenRefreshSerializer


class CurrentUserView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)


class UserListCreateView(APIView):
    permission_classes = (IsAdminRole,)

    def get(self, request):
        users = User.objects.order_by("username")
        return Response(UserSummarySerializer(users, many=True).data)

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSummarySerializer(user).data, status=status.HTTP_201_CREATED)


class UserDetailView(APIView):
    permission_classes = (IsAdminRole,)

    def patch(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        serializer = UserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if target.pk == request.user.pk:
            if data.get("is_active") is False:
                return Response(
                    {"detail": "You cannot deactivate your own account."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if "role" in data and data["role"] != target.role:
                return Response(
                    {"detail": "You cannot change your own role."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        changed = False
        if "role" in data and data["role"] != target.role:
            target.role = data["role"]
            changed = True
        if "is_active" in data and data["is_active"] != target.is_active:
            target.is_active = data["is_active"]
            changed = True

        if changed:
            target.token_version += 1
            target.save(update_fields=["role", "is_active", "token_version"])

        return Response(UserSummarySerializer(target).data)

    def delete(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        if target.pk == request.user.pk:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        username = target.username
        target.delete()
        return Response(
            {"detail": f"User '{username}' access removed."},
            status=status.HTTP_200_OK,
        )


class UserPasswordResetView(APIView):
    permission_classes = (IsAdminRole,)

    def post(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target.set_password(serializer.validated_data["password"])
        target.token_version += 1
        target.save(update_fields=["password", "token_version"])
        return Response(
            {"detail": f"Password updated for '{target.username}'."},
            status=status.HTTP_200_OK,
        )
