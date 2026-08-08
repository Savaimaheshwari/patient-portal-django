from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from appointment_app.models import Patient, Provider, Appointment


class Command(BaseCommand):

    def handle(self, *args, **kwargs):
        today = timezone.now().date()
        now = timezone.now().time()

        # 3 Patients
        p1, _ = Patient.objects.get_or_create(name="Savai Maheshwari", email="savai.maheshwari@example.com")
        p2, _ = Patient.objects.get_or_create(name="Mayur Gamit", email="mayur.gamit@example.com")
        p3, _ = Patient.objects.get_or_create(name="Jay Patel", email="jay.patel@example.com")

        # 2 Providers
        pr1, _ = Provider.objects.get_or_create(name="Dr. Rajesh Sharma", specialty="Cardiology")
        pr2, _ = Provider.objects.get_or_create(name="Dr. Priya Patel", specialty="General Practice")

        Appointment.objects.get_or_create(
            patient=p1, provider=pr1,
            defaults={
                "appointment_type": "General Checkup",
                "date": today,
                "time": now,
                "reason": "Annual physical examination",
                "status": "confirmed",
            }
        )

        Appointment.objects.get_or_create(
            patient=p1, provider=pr1,
            defaults={
                "appointment_type": "Follow-up",
                "date": today + timedelta(days=1),
                "time": now,
                "reason": "Review blood work results",
                "status": "pending",
            }
        )

        Appointment.objects.get_or_create(
            patient=p2, provider=pr1,
            defaults={
                "appointment_type": "Consultation",
                "date": today + timedelta(days=2),
                "time": now,
                "reason": "Chest pain concern",
                "status": "pending",
            }
        )

        Appointment.objects.get_or_create(
            patient=p3, provider=pr1,
            defaults={
                "appointment_type": "General Checkup",
                "date": today - timedelta(days=1),
                "time": now,
                "reason": "New patient intake",
                "status": "cancelled",
            }
        )

        self.stdout.write(self.style.SUCCESS("Seed data inserted successfully!"))