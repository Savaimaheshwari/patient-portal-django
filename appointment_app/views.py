import threading
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.db import transaction, connection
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
            print("  -> Sent Successfully")

    except Exception as e:
        notification = Notification.objects.get(id=notification_id)
        notification.status = "failed"
        notification.save()
        print(f"  -> Failed: {e}")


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
        appointments = patient.appointments.all()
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
        appointment = get_object_or_404(Appointment, id=appointment_id, patient=patient)

        submitted_version = int(request.POST.get("version", 0))
        if appointment.version != submitted_version:
            return render(request, "error.html", {
                "message": "This appointment was changed by someone else. Please refresh and try again."
            })

        if appointment.status != "confirmed":
            return render(request, "error.html", {
                "message": "Only confirmed appointments can be cancelled."
            })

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
        appointments = provider.appointments.all()
        return render(request, "provider_list.html", {
            "provider": provider,
            "appointments": appointments,
        })


class ProviderConfirmView(View):
    def post(self, request, provider_id, appointment_id):
        provider = get_object_or_404(Provider, id=provider_id)

        with transaction.atomic():
            main_appointment = Appointment.objects.select_for_update().get(
                id=appointment_id, provider=provider
            )

            if main_appointment.status != "pending":
                return render(request, "error.html", {
                    "message": "This appointment is not pending."
                })

            # Check for overlapping confirmed appointments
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
                    return render(request, "error.html", {
                        "message": "This time slot overlaps with another confirmed appointment."
                    })

            old_date = main_appointment.date
            old_time = main_appointment.time
            old_status = main_appointment.status
            main_appointment.status = "confirmed"
            main_appointment.version += 1
            main_appointment.save()

            # Save history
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

            # Create notification
            notification = Notification.objects.create(
                appointment=main_appointment,
                patient=main_appointment.patient,
                message=f"Your appointment on {main_appointment.date} at {main_appointment.time} is confirmed.",
            )

        # Send notification in background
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
        appointment = get_object_or_404(Appointment, id=appointment_id, provider=provider)

        form = AppointmentRescheduleForm(request.POST, instance=appointment)
        if form.is_valid():
            old_date = appointment.date
            old_time = appointment.time
            old_status = appointment.status

            appointment = form.save(commit=False)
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