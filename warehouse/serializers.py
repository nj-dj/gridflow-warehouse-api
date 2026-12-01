from rest_framework import serializers

from .models import Location, MovementLog, Pallet, Shuttle


class PalletSerializer(serializers.ModelSerializer):
    location_code = serializers.CharField(source="location.code", read_only=True)

    class Meta:
        model = Pallet
        fields = (
            "id",
            "location_code",
            "pallet_number",
            "barcode",
            "item_name",
            "quantity",
            "loaded_at",
            "loaded_by_username",
        )


class LocationSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    pallet = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ("code", "column", "row", "is_transfer_point", "status", "pallet")

    def get_status(self, obj: Location) -> str:
        if obj.is_transfer_point:
            return "TRANSFER_POINT"
        return "OCCUPIED" if hasattr(obj, "pallet") else "FREE"

    def get_pallet(self, obj: Location):
        if obj.is_transfer_point or not hasattr(obj, "pallet"):
            return None
        return PalletSerializer(obj.pallet).data


class LoadPalletInputSerializer(serializers.Serializer):
    pallet_number = serializers.CharField(max_length=64)
    barcode = serializers.CharField(max_length=128)
    item_name = serializers.CharField(max_length=200)
    quantity = serializers.IntegerField(min_value=1, max_value=1_000_000)
    destination_location = serializers.CharField(max_length=2)

    def validate_pallet_number(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Pallet number is required.")
        return cleaned

    def validate_barcode(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Barcode is required.")
        return cleaned

    def validate_item_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Item/product name is required.")
        return cleaned

    def validate_destination_location(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise serializers.ValidationError("Destination location is required.")
        return cleaned


class UnloadPalletInputSerializer(serializers.Serializer):
    location_code = serializers.CharField(max_length=2)

    def validate_location_code(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise serializers.ValidationError("Location code is required.")
        return cleaned


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = (
            "id",
            "identifier",
            "status",
            "battery_percentage",
            "last_location_code",
            "updated_at",
        )


class MovementLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MovementLog
        fields = (
            "id",
            "action",
            "pallet_number",
            "barcode",
            "item_name",
            "quantity",
            "location_code",
            "from_location",
            "to_location",
            "performed_by_username",
            "created_at",
        )
