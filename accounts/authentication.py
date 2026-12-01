from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class VersionedJWTAuthentication(JWTAuthentication):
    """Validates JWT tokens against user active status and token_version."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_version = validated_token.get("token_version")
        if token_version is None or int(token_version) != user.token_version:
            raise AuthenticationFailed(
                "Session has been invalidated. Please sign in again.",
                code="token_version_mismatch",
            )
        return user
