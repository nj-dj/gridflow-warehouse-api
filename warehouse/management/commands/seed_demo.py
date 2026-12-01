import os
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from warehouse.models import (
    DailyOccupancySnapshot,
    Location,
    MovementLog,
    Pallet,
    SeedMarker,
    Shuttle,
)
from warehouse.views import TOTAL_STORAGE_LOCATIONS, sync_today_snapshot

User = get_user_model()

COLUMNS = ("A", "B", "C", "D", "E")
ROWS = (1, 2, 3, 4, 5)

SAMPLE_PALLETS = [
    ("A2", "PLT-1001", "BC-890101-AX", "M8 Stainless Hex Bolts", 240),
    ("B2", "PLT-1002", "BC-890102-BR", "24V Stepper Motor Assembly", 36),
    ("B4", "PLT-1003", "BC-890103-CL", "Industrial Barcode Scanners", 18),
    ("C1", "PLT-1004", "BC-890104-DK", "40x40 Aluminum Extrusion", 60),
    ("C3", "PLT-1005", "BC-890105-EL", "Optical Proximity Sensors", 120),
    ("D2", "PLT-1006", "BC-890106-FM", "Heavy-Duty Caster Wheels", 80),
    ("D5", "PLT-1007", "BC-890107-GN", "Polycarbonate Storage Bins", 150),
    ("E4", "PLT-1008", "BC-890108-HP", "Lithium Battery Pack 48V", 12),
]

# Occupied counts for [today - 6 days ... today - 1 day]
PAST_6_DAY_OCCUPIED = [11, 13, 10, 14, 12, 9]


class Command(BaseCommand):
    help = "Idempotently seed demo accounts, 5x5 warehouse locations, shuttle, sample pallets, and 7-day history."

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-users",
            action="store_true",
            help="Skip reading EVAL_* user credentials and only seed warehouse data.",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            if not options["skip_users"]:
                admin_user = self._seed_demo_users()
            else:
                admin_user = User.objects.filter(role=User.Role.ADMIN).first()

            self._seed_locations()
            self._seed_shuttle()
            self._seed_initial_stock_and_history(admin_user)

        self.stdout.write(self.style.SUCCESS("Demo data seed complete."))

    def _seed_demo_users(self):
        specs = [
            ("EVAL_ADMIN_USERNAME", "EVAL_ADMIN_PASSWORD", User.Role.ADMIN),
            ("EVAL_AUDITOR_USERNAME", "EVAL_AUDITOR_PASSWORD", User.Role.AUDITOR),
            ("EVAL_TECHNICIAN_USERNAME", "EVAL_TECHNICIAN_PASSWORD", User.Role.TECHNICIAN),
        ]

        missing = []
        credentials = []
        for user_env, pass_env, role in specs:
            username = os.environ.get(user_env, "").strip()
            password = os.environ.get(pass_env, "")
            if not username:
                missing.append(user_env)
            if not password:
                missing.append(pass_env)
            credentials.append((username, password, role))

        if missing:
            raise CommandError(
                "Missing required environment variables for demo account setup: "
                + ", ".join(missing)
            )

        admin_user = None
        for username, password, role in credentials:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "role": role,
                    "is_active": True,
                    "is_demo": True,
                    "is_staff": role == User.Role.ADMIN,
                    "is_superuser": role == User.Role.ADMIN,
                },
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f"Created demo user '{username}' ({role}).")
            else:
                changed_fields = []
                if user.role != role:
                    user.role = role
                    changed_fields.append("role")
                if not user.is_active:
                    user.is_active = True
                    changed_fields.append("is_active")
                if not user.is_demo:
                    user.is_demo = True
                    changed_fields.append("is_demo")
                is_admin = role == User.Role.ADMIN
                if user.is_staff != is_admin:
                    user.is_staff = is_admin
                    changed_fields.append("is_staff")
                if user.is_superuser != is_admin:
                    user.is_superuser = is_admin
                    changed_fields.append("is_superuser")
                if not user.check_password(password):
                    user.set_password(password)
                    user.token_version += 1
                    changed_fields.extend(["password", "token_version"])
                if changed_fields:
                    user.save(update_fields=changed_fields)
                self.stdout.write(f"Verified demo user '{username}' ({role}).")

            if role == User.Role.ADMIN:
                admin_user = user

        return admin_user

    def _seed_locations(self):
        for row in ROWS:
            for col in COLUMNS:
                code = f"{col}{row}"
                Location.objects.get_or_create(
                    code=code,
                    defaults={
                        "column": col,
                        "row": row,
                        "is_transfer_point": code == "A1",
                    },
                )

    def _seed_shuttle(self):
        if not Shuttle.objects.exists():
            Shuttle.objects.create(
                identifier="SHT-01",
                status=Shuttle.Status.IDLE,
                battery_percentage=87,
                last_location_code="A1",
            )

    def _seed_initial_stock_and_history(self, actor):
        today = timezone.localdate()
        for idx, occupied in enumerate(PAST_6_DAY_OCCUPIED):
            day = today - timedelta(days=6 - idx)
            DailyOccupancySnapshot.objects.get_or_create(
                date=day,
                defaults={
                    "occupied_count": occupied,
                    "free_count": TOTAL_STORAGE_LOCATIONS - occupied,
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                },
            )

        if SeedMarker.objects.filter(key="initial_warehouse_seed").exists():
            sync_today_snapshot()
            return

        actor_username = actor.username if actor else "system_seed"
        for code, pallet_number, barcode, item_name, quantity in SAMPLE_PALLETS:
            loc = Location.objects.get(code=code)
            if not hasattr(loc, "pallet") and not Pallet.objects.filter(pallet_number=pallet_number).exists():
                Pallet.objects.create(
                    location=loc,
                    pallet_number=pallet_number,
                    barcode=barcode,
                    item_name=item_name,
                    quantity=quantity,
                    loaded_by=actor,
                    loaded_by_username=actor_username,
                )
                MovementLog.objects.create(
                    action=MovementLog.Action.LOAD,
                    pallet_number=pallet_number,
                    barcode=barcode,
                    item_name=item_name,
                    quantity=quantity,
                    location_code=code,
                    from_location="A1",
                    to_location=code,
                    performed_by=actor,
                    performed_by_username=actor_username,
                )

        SeedMarker.objects.create(key="initial_warehouse_seed")
        sync_today_snapshot()
