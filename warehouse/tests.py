from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import Location, MovementLog, Pallet

User = get_user_model()


class WarehouseWorkflowTests(TestCase):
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
        call_command("seed_demo", "--skip-users")

    def _auth(self, username: str):
        res = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": "Password1234"},
            format="json",
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_health_endpoint_unauthenticated(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], "ok")

    def test_warehouse_grid_has_25_locations_and_a1_transfer_point(self):
        self._auth("tech_u")
        res = self.client.get("/api/warehouse/map/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data["locations"]), 25)
        self.assertEqual(res.data["total_storage"], 24)
        a1 = next(loc for loc in res.data["locations"] if loc["code"] == "A1")
        self.assertTrue(a1["is_transfer_point"])
        self.assertEqual(a1["status"], "TRANSFER_POINT")

    def test_technician_load_and_unload_constraints(self):
        self._auth("tech_u")

        # Cannot load to A1
        res_a1 = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-9999",
                "barcode": "BC-9999",
                "item_name": "Widget",
                "quantity": 10,
                "destination_location": "A1",
            },
            format="json",
        )
        self.assertEqual(res_a1.status_code, status.HTTP_400_BAD_REQUEST)

        # Load to free location E5
        res_load = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-9999",
                "barcode": "BC-9999",
                "item_name": "Control Board",
                "quantity": 15,
                "destination_location": "E5",
            },
            format="json",
        )
        self.assertEqual(res_load.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Pallet.objects.filter(location__code="E5", pallet_number="PLT-9999").exists())

        # Cannot load again to occupied E5
        res_dup = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-8888",
                "barcode": "BC-8888",
                "item_name": "Other",
                "quantity": 5,
                "destination_location": "E5",
            },
            format="json",
        )
        self.assertEqual(res_dup.status_code, status.HTTP_409_CONFLICT)

        # Unload E5
        res_unload = self.client.post(
            "/api/warehouse/unload/",
            {"location_code": "E5"},
            format="json",
        )
        self.assertEqual(res_unload.status_code, status.HTTP_200_OK)
        self.assertFalse(Pallet.objects.filter(location__code="E5").exists())
        self.assertEqual(MovementLog.objects.filter(pallet_number="PLT-9999").count(), 2)

    def test_auditor_read_only_and_dashboard(self):
        self._auth("auditor_u")
        dash = self.client.get("/api/auditor/dashboard/")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertEqual(len(dash.data["history"]), 7)

        # Auditor cannot load or unload
        load_res = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-7777",
                "barcode": "BC-7777",
                "item_name": "Test",
                "quantity": 1,
                "destination_location": "E5",
            },
            format="json",
        )
        self.assertEqual(load_res.status_code, status.HTTP_403_FORBIDDEN)

        unload_res = self.client.post(
            "/api/warehouse/unload/",
            {"location_code": "A2"},
            format="json",
        )
        self.assertEqual(unload_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_technician_cannot_access_auditor_dashboard(self):
        self._auth("tech_u")
        res = self.client.get("/api/auditor/dashboard/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        shuttle_res = self.client.get("/api/shuttle/")
        self.assertEqual(shuttle_res.status_code, status.HTTP_200_OK)
        self.assertEqual(shuttle_res.data["identifier"], "SHT-01")
