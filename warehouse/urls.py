from django.urls import path

from .views import (
    AuditorDashboardView,
    HealthView,
    LoadPalletView,
    ShuttleStatusView,
    UnloadPalletView,
    WarehouseMapView,
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("api/warehouse/map/", WarehouseMapView.as_view(), name="warehouse-map"),
    path("api/warehouse/load/", LoadPalletView.as_view(), name="warehouse-load"),
    path("api/warehouse/unload/", UnloadPalletView.as_view(), name="warehouse-unload"),
    path("api/shuttle/", ShuttleStatusView.as_view(), name="shuttle-status"),
    path("api/auditor/dashboard/", AuditorDashboardView.as_view(), name="auditor-dashboard"),
]
