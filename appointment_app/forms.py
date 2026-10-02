from django.utils import timezone
from django import forms
from django.core.exceptions import ValidationError

from .models import Appointment


class AppointmentRequestForm(forms.ModelForm):
    """Patient uses this to request a new appointment."""

    def clean_date(self):
        date = self.cleaned_data.get("date")
        if date and date < timezone.now().date():
            raise ValidationError("Appointment date must be in the future.")
        return date

    def clean_time(self):
        time = self.cleaned_data.get("time")
        if time:
            return time.replace(second=0, microsecond=0)
        return time

    class Meta:
        model = Appointment
        fields = ["provider", "appointment_type", "date", "time", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }


class AppointmentRescheduleForm(forms.ModelForm):
    """Provider uses this to reschedule an appointment."""

    def clean_date(self):
        date = self.cleaned_data.get("date")
        if date and date < timezone.now().date():
            raise ValidationError("Appointment date must be in the future.")
        return date

    def clean_time(self):
        time = self.cleaned_data.get("time")
        if time:
            return time.replace(second=0, microsecond=0)
        return time

    class Meta:
        model = Appointment
        fields = ["date", "time"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }