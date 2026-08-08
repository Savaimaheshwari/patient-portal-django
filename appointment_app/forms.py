from django import forms
from .models import Appointment


class AppointmentRequestForm(forms.ModelForm):
    """Patient uses this to request a new appointment."""
    class Meta:
        model = Appointment
        fields = ["provider", "appointment_type", "date", "time", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }


class AppointmentRescheduleForm(forms.ModelForm):
    """Provider uses this to reschedule an appointment."""
    class Meta:
        model = Appointment
        fields = ["date", "time"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }