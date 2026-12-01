import os
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


class AccountsRBACTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="admin_u", password="Password1234", role=User.Role.ADMIN
        )
        self.auditor = User.objects.create_user(
            username="auditor_u", password="Password1234", role=User.Role.AUDITOR
        )
        self.tech = User.objects.create_user(
            username="tech_u", password="Password1234", role=User.Role.TECHNICIAN
        )

    def _login(self, username: str, password: str = "Password1234") -> str:
        res = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        return res.data["access"]

    def test_non_admin_cannot_access_user_management(self):
        for uname in ("auditor_u", "tech_u"):
            token = self._login(uname)
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            res = self.client.get("/api/users/")
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_reset_password_and_remove_access(self):
        admin_token = self._login("admin_u")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")

        create_res = self.client.post(
            "/api/users/",
            {"username": "new_tech", "password": "TempPass1234", "role": "technician"},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        user_id = create_res.data["id"]

        # New user logs in
        tech_token = self._login("new_tech", "TempPass1234")

        # Admin resets password -> invalidates old JWT immediately
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        reset_res = self.client.post(
            f"/api/users/{user_id}/reset-password/",
            {"password": "UpdatedPass99"},
            format="json",
        )
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tech_token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, status.HTTP_401_UNAUTHORIZED)

        # New password works
        new_token = self._login("new_tech", "UpdatedPass99")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, status.HTTP_200_OK)

        # Admin removes user access
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        del_res = self.client.delete(f"/api/users/{user_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(User.objects.filter(pk=user_id).exists())

    def test_seed_demo_is_idempotent(self):
        env_backup = os.environ.copy()
        try:
            os.environ["EVAL_ADMIN_USERNAME"] = "eval_admin"
            os.environ["EVAL_ADMIN_PASSWORD"] = "AdminPass12345"
            os.environ["EVAL_AUDITOR_USERNAME"] = "eval_auditor"
            os.environ["EVAL_AUDITOR_PASSWORD"] = "AuditorPass12345"
            os.environ["EVAL_TECHNICIAN_USERNAME"] = "eval_tech"
            os.environ["EVAL_TECHNICIAN_PASSWORD"] = "TechPass12345"

            call_command("seed_demo")
            call_command("seed_demo")

            self.assertEqual(User.objects.filter(username="eval_admin").count(), 1)
            self.assertEqual(User.objects.filter(username="eval_auditor").count(), 1)
            self.assertEqual(User.objects.filter(username="eval_tech").count(), 1)
        finally:
            os.environ.clear()
            os.environ.update(env_backup)
