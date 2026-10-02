import threading
from django.db import transaction, connection
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from datetime import datetime, timedelta

from appointment_app.models import Patient, Provider, Appointment, AppointmentHistory, Notification
from .serializers import (
    PatientSerializer,
    ProviderSerializer,
    AppointmentSerializer,
    AppointmentListSerializer,
    AppointmentHistorySerializer,
    NotificationSerializer,
    AppointmentCancelSerializer,
    AppointmentConfirmSerializer,
    AppointmentRescheduleSerializer,
)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def send_notification_async(notification_id):
    """Background thread to send notification. Fixed crash-on-missing bug."""
    connection.close()
    try:
        notification = Notification.objects.get(id=notification_id)
    except Notification.DoesNotExist:
        print("  -> Failed: Notification not found")
        return

    try:
        if notification.status == "pending":
            # TODO: replace with actual email/SMS/push logic
            notification.status = "sent"
            notification.save()
            print("  -> Notification sent successfully")
    except Exception as e:
        notification.status = "failed"
        notification.save()
        print(f"  -> Notification failed: {e}")


def has_overlap(provider, date, time, duration_minutes, exclude_id=None):
    """Check if a time slot overlaps with any confirmed appointment."""
    start = datetime.combine(date, time)
    end = start + timedelta(minutes=duration_minutes)

    # Widen date range to catch appointments spanning midnight
    candidates = Appointment.objects.filter(
        provider=provider,
        status="confirmed",
        date__range=[date - timedelta(days=1), date + timedelta(days=1)],
    )
    if exclude_id:
        candidates = candidates.exclude(id=exclude_id)

    for existing in candidates:
        e_start = datetime.combine(existing.date, existing.time)
        e_end = e_start + timedelta(minutes=existing.duration_minutes)
        if start < e_end and e_start < end:
            return True
    return False


# ------------------------------------------------------------------
# ViewSets
# ------------------------------------------------------------------

class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer

    @action(detail=True, methods=["get"])
    def appointments(self, request, pk=None):
        """GET /api/patients/{id}/appointments/"""
        patient = self.get_object()
        appointments = patient.appointments.all()
        serializer = AppointmentListSerializer(appointments, many=True)
        return Response(serializer.data)


class ProviderViewSet(viewsets.ModelViewSet):
    queryset = Provider.objects.all()
    serializer_class = ProviderSerializer

    @action(detail=True, methods=["get"])
    def appointments(self, request, pk=None):
        """GET /api/providers/{id}/appointments/"""
        provider = self.get_object()
        appointments = provider.appointments.all()
        serializer = AppointmentListSerializer(appointments, many=True)
        return Response(serializer.data)


class AppointmentViewSet(viewsets.ModelViewSet):
    queryset = Appointment.objects.all()

    def get_serializer_class(self):
        if self.action == "list":
            return AppointmentListSerializer
        return AppointmentSerializer

    def get_queryset(self):
        queryset = Appointment.objects.all()
        patient_id = self.request.query_params.get("patient_id")
        provider_id = self.request.query_params.get("provider_id")
        status = self.request.query_params.get("status")

        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)
        if provider_id:
            queryset = queryset.filter(provider_id=provider_id)
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    # ------------------------------------------------------------------
    # POST /api/appointments/{id}/cancel/
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        serializer = AppointmentCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        patient = get_object_or_404(Patient, id=data["patient_id"])

        if appointment.patient_id != patient.id:
            return Response(
                {"detail": "You can only cancel your own appointments."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if appointment.version != data["version"]:
            return Response(
                {"detail": "This appointment was changed by someone else. Please refresh and try again."},
                status=status.HTTP_409_CONFLICT,
            )

        if appointment.status != "confirmed":
            return Response(
                {"detail": "Only confirmed appointments can be cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            old_date, old_time, old_status = appointment.date, appointment.time, appointment.status

            appointment.status = "cancelled"
            appointment.version += 1
            appointment.save()

            AppointmentHistory.objects.create(
                appointment=appointment,
                old_date=old_date,
                old_time=old_time,
                old_status=old_status,
                new_date=appointment.date,
                new_time=appointment.time,
                new_status=appointment.status,
                changed_by=f"{patient.name} (patient)",
            )

        return Response(AppointmentSerializer(appointment).data)

    # ------------------------------------------------------------------
    # POST /api/appointments/{id}/confirm/
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        appointment = self.get_object()
        serializer = AppointmentConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        provider = get_object_or_404(Provider, id=serializer.validated_data["provider_id"])

        with transaction.atomic():
            try:
                locked = Appointment.objects.select_for_update().get(
                    pk=appointment.pk, provider=provider
                )
            except Appointment.DoesNotExist:
                return Response(
                    {"detail": "You can only confirm appointments assigned to you."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if locked.status != "pending":
                return Response(
                    {"detail": "This appointment is not pending."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if has_overlap(
                provider=provider,
                date=locked.date,
                time=locked.time,
                duration_minutes=locked.duration_minutes,
                exclude_id=locked.id,
            ):
                return Response(
                    {"detail": "This time slot overlaps with another confirmed appointment."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            old_date, old_time, old_status = locked.date, locked.time, locked.status

            locked.status = "confirmed"
            locked.version += 1
            locked.save()

            AppointmentHistory.objects.create(
                appointment=locked,
                old_date=old_date,
                old_time=old_time,
                old_status=old_status,
                new_date=locked.date,
                new_time=locked.time,
                new_status=locked.status,
                changed_by=f"{provider.name} (provider)",
            )

            notification = Notification.objects.create(
                appointment=locked,
                patient=locked.patient,
                message=f"Your appointment on {locked.date} at {locked.time} is confirmed.",
            )

        # Fire-and-forget background notification
        threading.Thread(
            target=send_notification_async, args=(notification.id,)
        ).start()

        return Response(AppointmentSerializer(locked).data)

    # ------------------------------------------------------------------
    # POST /api/appointments/{id}/reschedule/
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        appointment = self.get_object()
        serializer = AppointmentRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        provider = get_object_or_404(Provider, id=data["provider_id"])

        if appointment.provider_id != provider.id:
            return Response(
                {"detail": "You can only reschedule appointments assigned to you."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if appointment.version != data["version"]:
            return Response(
                {"detail": "This appointment was changed by someone else. Please refresh and try again."},
                status=status.HTTP_409_CONFLICT,
            )

        if appointment.status not in ("pending", "confirmed"):
            return Response(
                {"detail": "Cannot reschedule a cancelled appointment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_date, new_time = data["date"], data["time"]

        if has_overlap(
            provider=provider,
            date=new_date,
            time=new_time,
            duration_minutes=appointment.duration_minutes,
            exclude_id=appointment.id,
        ):
            return Response(
                {"detail": "This time slot overlaps with another confirmed appointment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            old_date, old_time, old_status = appointment.date, appointment.time, appointment.status

            appointment.date = new_date
            appointment.time = new_time
            appointment.version += 1
            appointment.save()

            AppointmentHistory.objects.create(
                appointment=appointment,
                old_date=old_date,
                old_time=old_time,
                old_status=old_status,
                new_date=appointment.date,
                new_time=appointment.time,
                new_status=appointment.status,
                changed_by=f"{provider.name} (provider)",
            )

        return Response(AppointmentSerializer(appointment).data)


class AppointmentHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AppointmentHistory.objects.all()
    serializer_class = AppointmentHistorySerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        appointment_id = self.request.query_params.get("appointment_id")
        if appointment_id:
            queryset = queryset.filter(appointment_id=appointment_id)
        return queryset


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        appointment_id = self.request.query_params.get("appointment_id")
        patient_id = self.request.query_params.get("patient_id")
        if appointment_id:
            queryset = queryset.filter(appointment_id=appointment_id)
        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)
        return queryset