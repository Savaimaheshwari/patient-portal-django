from django.contrib import admin
from .models import Patient, Provider, Appointment, AppointmentHistory, Notification


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "email"]


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "specialty"]


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = [
        "id", "patient", "provider", "appointment_type",
        "date", "time", "reason", "duration_minutes",
        "status", "version", "created_at", "updated_at",
    ]


@admin.register(AppointmentHistory)
class AppointmentHistoryAdmin(admin.ModelAdmin):
    list_display = [
        "id", "appointment", "old_date", "old_time", "old_status",
        "new_date", "new_time", "new_status", "changed_by", "changed_at",
    ]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = [
        "id", "appointment", "patient", "message", "status", "created_at",
    ]