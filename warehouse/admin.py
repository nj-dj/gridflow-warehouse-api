from django.contrib import admin

from .models import DailyOccupancySnapshot, Location, MovementLog, Pallet, SeedMarker, Shuttle

admin.site.register(Location)
admin.site.register(Pallet)
admin.site.register(Shuttle)
admin.site.register(MovementLog)
admin.site.register(DailyOccupancySnapshot)
admin.site.register(SeedMarker)
