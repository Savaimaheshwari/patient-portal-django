from django.core.management.base import BaseCommand
from appointment_app.models import Patient, Provider


class Command(BaseCommand):

    def handle(self, *args, **kwargs):
        # 3 Patients
        p1, _ = Patient.objects.get_or_create(name="Savai Maheshwari", email="savai.maheshwari@example.com")
        p2, _ = Patient.objects.get_or_create(name="Mayur Gamit", email="mayur.gamit@example.com")
        p3, _ = Patient.objects.get_or_create(name="Jay Patel", email="jay.patel@example.com")

        # 2 Providers
        pr1, _ = Provider.objects.get_or_create(name="Dr. Rajesh Sharma", specialty="Cardiology")
        pr2, _ = Provider.objects.get_or_create(name="Dr. Priya Patel", specialty="General Practice")

        self.stdout.write(self.style.SUCCESS("Seed data inserted successfully!"))