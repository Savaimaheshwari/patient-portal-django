import threading
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.db import transaction, connection
from django.utils import timezone
from datetime import datetime, timedelta

from .models import Patient, Provider, Appointment, AppointmentHistory, Notification
from .forms import AppointmentRequestForm, AppointmentRescheduleForm


def send_notification_async(notification_id):
    """Run in background thread to send notification to patient."""
    try:
        # Close old DB connection (threads need their own)
        connection.close()

        notification = Notification.objects.get(id=notification_id)

        if notification.status == "pending":
            notification.status = "sent"
            notification.save()
            print(f"Would send '{notification.message}' to {notification.patient.email}")

    except Exception as e:
        try:
            notification = Notification.objects.get(id=notification_id)
            notification.status = "failed"
            notification.save()
        except Notification.DoesNotExist:
            pass
        print(f"Would send failed: {e}")


class RoleSelectView(View):
    """pick Patient or Provider role."""
    def get(self, request):
        patients = Patient.objects.all()
        providers = Provider.objects.all()
        return render(request, "role.html", {
            "patients": patients,
            "providers": providers,
        })


# PATIENT VIEWS

class PatientAppointmentListView(View):
    """Show all appointments for the selected patient."""
    def get(self, request, patient_id):
        patient = get_object_or_404(Patient, id=patient_id)
        today = timezone.now().date()
        appointments = patient.appointments.filter(date__gte=today).order_by("date", "time")
        return render(request, "patient_list.html", {
            "patient": patient,
            "appointments": appointments,
        })

    def post(self, request, patient_id):
        return self.get(request, patient_id)


class PatientRequestView(View):
    """Request a new appointment."""
    def get(self, request, patient_id):
        patient = get_object_or_404(Patient, id=patient_id)
        form = AppointmentRequestForm()
        return render(request, "patient_appointment_request.html", {
            "patient": patient,
            "form": form,
        })

    def post(self, request, patient_id):
        patient = get_object_or_404(Patient, id=patient_id)
        form = AppointmentRequestForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.patient = patient
            appointment.status = "pending"
            appointment.save()
            return redirect("patient_list", patient_id=patient.id)
        return render(request, "patient_appointment_request.html", {
            "patient": patient,
            "form": form,
        })


class PatientCancelView(View):
    """Cancel a confirmed appointment."""
    def post(self, request, patient_id, appointment_id):
        patient = get_object_or_404(Patient, id=patient_id)

        submitted_version = int(request.POST.get("version", 0))
        with transaction.atomic():
            appointment = Appointment.objects.select_for_update().get(
                id=appointment_id, patient=patient
            )
            if appointment.version != submitted_version:
                messages.error(request, "This appointment was changed by someone else. Please refresh and try again.")
                return redirect("patient_list", patient_id=patient.id)

            if appointment.status != "confirmed":
                messages.error(request, "Only confirmed appointments can be cancelled.")
                return redirect("patient_list", patient_id=patient.id)

            old_date = appointment.date
            old_time = appointment.time
            old_status = appointment.status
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

        return redirect("patient_list", patient_id=patient.id)


# PROVIDER VIEWS

class ProviderAppointmentListView(View):
    """Show all appointments for a provider."""
    def get(self, request, provider_id):
        provider = get_object_or_404(Provider, id=provider_id)
        appointments = provider.appointments.all().order_by("date", "time")
        return render(request, "provider_list.html", {
            "provider": provider,
            "appointments": appointments,
        })


class ProviderConfirmView(View):
    def post(self, request, provider_id, appointment_id):
        submitted_version = int(request.POST.get("version", 0))

        with transaction.atomic():
            # 1. Lock the provider row to serialize all schedule changes for this provider
            provider = Provider.objects.select_for_update().get(id=provider_id)

            # 2. Lock the specific appointment
            main_appointment = Appointment.objects.select_for_update().get(
                id=appointment_id, provider=provider
            )
            # 3. Optimistic concurrency check (existing business rule)
            if main_appointment.version != submitted_version:
                messages.error(request, "This appointment was changed by someone else. Please refresh and try again.")
                return redirect("provider_list", provider_id=provider.id)

            if main_appointment.status != "pending":
                messages.error(request, "This appointment is not pending.")
                return redirect("provider_list", provider_id=provider.id)

            # 4. Overlap check — now protected by the provider lock
            start = datetime.combine(main_appointment.date, main_appointment.time)
            end = start + timedelta(minutes=main_appointment.duration_minutes)

            existing_appointments = Appointment.objects.filter(
                provider=provider,
                status="confirmed",
                date=main_appointment.date,
            ).exclude(id=main_appointment.id)

            for existing in existing_appointments:
                existing_start = datetime.combine(existing.date, existing.time)
                existing_end = existing_start + timedelta(minutes=existing.duration_minutes)

                if start < existing_end and existing_start < end:
                    messages.error(request, "This time slot overlaps with another confirmed appointment.")
                    return redirect("provider_list", provider_id=provider.id)

            # 5. Confirm and audit (existing business rules)
            old_date = main_appointment.date
            old_time = main_appointment.time
            old_status = main_appointment.status
            main_appointment.status = "confirmed"
            main_appointment.version += 1
            main_appointment.save()

            AppointmentHistory.objects.create(
                appointment=main_appointment,
                old_date=old_date,
                old_time=old_time,
                old_status=old_status,
                new_date=main_appointment.date,
                new_time=main_appointment.time,
                new_status=main_appointment.status,
                changed_by=f"{provider.name} (provider)",
            )

            # 6. Create notification (inside transaction so it rolls back if confirm fails)
            notification = Notification.objects.create(
                appointment=main_appointment,
                patient=main_appointment.patient,
                message=f"Your appointment on {main_appointment.date} at {main_appointment.time} is confirmed.",
            )

        # 7. Fire-and-forget notification outside the transaction
        thread = threading.Thread(
            target=send_notification_async,
            args=(notification.id,)
        )
        thread.start()

        return redirect("provider_list", provider_id=provider.id)


class ProviderRescheduleView(View):
    """Reschedule a pending appointment."""
    def get(self, request, provider_id, appointment_id):
        provider = get_object_or_404(Provider, id=provider_id)
        appointment = get_object_or_404(Appointment, id=appointment_id, provider=provider)
        form = AppointmentRescheduleForm(instance=appointment)
        return render(request, "provider_reschedule_appointments.html", {
            "provider": provider,
            "appointment": appointment,
            "form": form,
        })

    def post(self, request, provider_id, appointment_id):
        provider = get_object_or_404(Provider, id=provider_id)
        submitted_version = int(request.POST.get("version", 0))

        with transaction.atomic():
            Provider.objects.select_for_update().get(id=provider_id)
            appointment = Appointment.objects.select_for_update().get(
                id=appointment_id, provider=provider
            )
            if appointment.version != submitted_version:
                messages.error(request, "This appointment was changed by someone else. Please refresh and try again.")
                return redirect("provider_list", provider_id=provider.id)

            if appointment.status == "cancelled":
                messages.error(request, "This appointment was changed by someone else. Please refresh and try again.")
                return redirect("provider_list", provider_id=provider.id)

            form = AppointmentRescheduleForm(request.POST, instance=appointment)
            old_date = appointment.date
            old_time = appointment.time
            old_status = appointment.status
            if form.is_valid():
                new_date = form.cleaned_data["date"]
                new_time = form.cleaned_data["time"]

                start = datetime.combine(new_date, new_time)
                end = start + timedelta(minutes=appointment.duration_minutes)

                existing_appointments = Appointment.objects.filter(
                    provider=provider,
                    status="confirmed",
                    date=new_date,
                ).exclude(id=appointment.id)

                for existing in existing_appointments:
                    existing_start = datetime.combine(existing.date, existing.time)
                    existing_end = existing_start + timedelta(minutes=existing.duration_minutes)

                    if start < existing_end and existing_start < end:
                        messages.error(request, "This time slot overlaps with another confirmed appointment.")
                        return redirect("provider_list", provider_id=provider.id)

                appointment = form.save(commit=False)
                appointment.status = "confirmed"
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

                return redirect("provider_list", provider_id=provider.id)

        return render(request, "provider_reschedule_appointments.html", {
            "provider": provider,
            "appointment": appointment,
            "form": form,
        })