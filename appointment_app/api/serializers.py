from rest_framework import serializers
from appointment_app.models import Patient, Provider, Appointment, AppointmentHistory, Notification


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = ["id", "name", "email"]


class ProviderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Provider
        fields = ["id", "name", "specialty"]


class AppointmentHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AppointmentHistory
        fields = [
            "id", "appointment", "old_date", "old_time", "old_status",
            "new_date", "new_time", "new_status", "changed_by", "changed_at",
        ]
        read_only_fields = ["changed_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "appointment", "patient", "message", "status", "created_at"]
        read_only_fields = ["status", "created_at"]


class AppointmentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    provider_name = serializers.CharField(source="provider.name", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id", "patient_name", "provider_name", "appointment_type",
            "date", "time", "status", "duration_minutes", "version",
        ]


class AppointmentSerializer(serializers.ModelSerializer):
    patient = PatientSerializer(read_only=True)
    patient_id = serializers.PrimaryKeyRelatedField(
        queryset=Patient.objects.all(), source="patient", write_only=True
    )
    provider = ProviderSerializer(read_only=True)
    provider_id = serializers.PrimaryKeyRelatedField(
        queryset=Provider.objects.all(), source="provider", write_only=True
    )
    history = AppointmentHistorySerializer(many=True, read_only=True)
    notifications = NotificationSerializer(many=True, read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id", "patient", "patient_id", "provider", "provider_id",
            "appointment_type", "date", "time", "reason", "duration_minutes",
            "status", "version", "created_at", "updated_at",
            "history", "notifications",
        ]
        read_only_fields = ["status", "version", "created_at", "updated_at"]

    def create(self, validated_data):
        validated_data["status"] = "pending"
        validated_data["version"] = 1
        return super().create(validated_data)


# --- Action-specific serializers for input validation ---

class AppointmentCancelSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    patient_id = serializers.IntegerField()


class AppointmentConfirmSerializer(serializers.Serializer):
    provider_id = serializers.IntegerField()


class AppointmentRescheduleSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    provider_id = serializers.IntegerField()
    date = serializers.DateField()
    time = serializers.TimeField()