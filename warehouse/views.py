from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAuditorOrAdmin, IsTechnicianOrAdmin

from .models import DailyOccupancySnapshot, Location, MovementLog, Pallet, Shuttle
from .serializers import (
    LoadPalletInputSerializer,
    LocationSerializer,
    MovementLogSerializer,
    PalletSerializer,
    ShuttleSerializer,
    UnloadPalletInputSerializer,
)

TOTAL_STORAGE_LOCATIONS = 24


def sync_today_snapshot() -> DailyOccupancySnapshot:
    today = timezone.localdate()
    occupied = Pallet.objects.filter(location__is_transfer_point=False).count()
    free = max(0, TOTAL_STORAGE_LOCATIONS - occupied)
    snapshot, _ = DailyOccupancySnapshot.objects.update_or_create(
        date=today,
        defaults={
            "occupied_count": occupied,
            "free_count": free,
            "total_storage": TOTAL_STORAGE_LOCATIONS,
        },
    )
    return snapshot


class HealthView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return Response({"status": "ok", "service": "wms-api"})


class WarehouseMapView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        locations = list(Location.objects.select_related("pallet").order_by("row", "column"))
        occupied_count = sum(
            1 for loc in locations if not loc.is_transfer_point and hasattr(loc, "pallet")
        )
        free_count = max(0, TOTAL_STORAGE_LOCATIONS - occupied_count)
        return Response(
            {
                "transfer_point": "A1",
                "total_storage": TOTAL_STORAGE_LOCATIONS,
                "occupied_count": occupied_count,
                "free_count": free_count,
                "server_time": timezone.now().isoformat(),
                "locations": LocationSerializer(locations, many=True).data,
            }
        )


class LoadPalletView(APIView):
    permission_classes = (IsTechnicianOrAdmin,)

    def post(self, request):
        serializer = LoadPalletInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        dest_code = data["destination_location"]
        pallet_number = data["pallet_number"]

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(code=dest_code)
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{dest_code}' does not exist in the 5x5 warehouse grid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "A1 is the transient transfer point and cannot store pallets."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if Pallet.objects.filter(location=location).exists():
                return Response(
                    {"detail": f"Storage location {dest_code} is already occupied."},
                    status=status.HTTP_409_CONFLICT,
                )

            if Pallet.objects.filter(pallet_number__iexact=pallet_number).exists():
                return Response(
                    {"detail": f"Pallet number '{pallet_number}' is already stored in the warehouse."},
                    status=status.HTTP_409_CONFLICT,
                )

            pallet = Pallet.objects.create(
                location=location,
                pallet_number=pallet_number,
                barcode=data["barcode"],
                item_name=data["item_name"],
                quantity=data["quantity"],
                loaded_by=request.user,
                loaded_by_username=request.user.username,
            )

            MovementLog.objects.create(
                action=MovementLog.Action.LOAD,
                pallet_number=pallet.pallet_number,
                barcode=pallet.barcode,
                item_name=pallet.item_name,
                quantity=pallet.quantity,
                location_code=location.code,
                from_location="A1",
                to_location=location.code,
                performed_by=request.user,
                performed_by_username=request.user.username,
            )

            shuttle = Shuttle.objects.order_by("id").first()
            if shuttle:
                shuttle.last_location_code = location.code
                shuttle.save(update_fields=["last_location_code", "updated_at"])

            snapshot = sync_today_snapshot()

        return Response(
            {
                "detail": f"Pallet {pallet.pallet_number} palletized at A1 and transferred to {location.code}.",
                "pallet": PalletSerializer(pallet).data,
                "occupied_count": snapshot.occupied_count,
                "free_count": snapshot.free_count,
            },
            status=status.HTTP_201_CREATED,
        )


class UnloadPalletView(APIView):
    permission_classes = (IsTechnicianOrAdmin,)

    def post(self, request):
        serializer = UnloadPalletInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loc_code = serializer.validated_data["location_code"]

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(code=loc_code)
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{loc_code}' does not exist in the 5x5 warehouse grid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "A1 is the transfer point and holds no stored pallet to unload."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            pallet = Pallet.objects.select_for_update().filter(location=location).first()
            if not pallet:
                return Response(
                    {"detail": f"Storage location {loc_code} is already free."},
                    status=status.HTTP_409_CONFLICT,
                )

            unloaded_summary = PalletSerializer(pallet).data

            MovementLog.objects.create(
                action=MovementLog.Action.UNLOAD,
                pallet_number=pallet.pallet_number,
                barcode=pallet.barcode,
                item_name=pallet.item_name,
                quantity=pallet.quantity,
                location_code=location.code,
                from_location=location.code,
                to_location="A1",
                performed_by=request.user,
                performed_by_username=request.user.username,
            )

            pallet.delete()

            shuttle = Shuttle.objects.order_by("id").first()
            if shuttle:
                shuttle.last_location_code = "A1"
                shuttle.save(update_fields=["last_location_code", "updated_at"])

            snapshot = sync_today_snapshot()

        return Response(
            {
                "detail": f"Pallet {unloaded_summary['pallet_number']} returned from {loc_code} to A1 and removed from stock.",
                "unloaded_pallet": unloaded_summary,
                "occupied_count": snapshot.occupied_count,
                "free_count": snapshot.free_count,
            },
            status=status.HTTP_200_OK,
        )


class ShuttleStatusView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        shuttle = Shuttle.objects.order_by("id").first()
        if not shuttle:
            return Response(
                {"detail": "No shuttle record is configured."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ShuttleSerializer(shuttle).data)


class AuditorDashboardView(APIView):
    permission_classes = (IsAuditorOrAdmin,)

    def get(self, request):
        today = timezone.localdate()
        start_date = today - timedelta(days=6)

        live_occupied = Pallet.objects.filter(location__is_transfer_point=False).count()
        live_free = max(0, TOTAL_STORAGE_LOCATIONS - live_occupied)
        occupancy_rate = round((live_occupied / TOTAL_STORAGE_LOCATIONS) * 100, 1)

        snapshots = {
            snap.date: snap
            for snap in DailyOccupancySnapshot.objects.filter(date__gte=start_date, date__lte=today)
        }

        history = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            if day == today:
                occupied = live_occupied
                free = live_free
            elif day in snapshots:
                occupied = snapshots[day].occupied_count
                free = snapshots[day].free_count
            else:
                occupied = 0
                free = TOTAL_STORAGE_LOCATIONS

            history.append(
                {
                    "date": day.isoformat(),
                    "label": day.strftime("%b %d"),
                    "occupied_count": occupied,
                    "free_count": free,
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "is_today": day == today,
                }
            )

        pallets = Pallet.objects.select_related("location").order_by("location__row", "location__column")
        movements = MovementLog.objects.all()[:30]

        return Response(
            {
                "summary": {
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "occupied_count": live_occupied,
                    "free_count": live_free,
                    "occupancy_rate": occupancy_rate,
                },
                "history": history,
                "pallets": PalletSerializer(pallets, many=True).data,
                "recent_movements": MovementLogSerializer(movements, many=True).data,
            }
        )
