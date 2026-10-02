from datetime import date, time

from django.test import TestCase
from django.urls import reverse

from .models import Appointment, AppointmentHistory, Patient, Provider


class StaleAppointmentActionTests(TestCase):
    def setUp(self):
        self.patient = Patient.objects.create(name="Savai", email="savai@example.com")
        self.provider = Provider.objects.create(name="Dr. Sharma", specialty="Cardiology")
        self.appointment = Appointment.objects.create(
            patient=self.patient,
            provider=self.provider,
            appointment_type="Checkup",
            date=date(2026, 8, 26),
            time=time(14, 0),
            status="pending",
            version=1,
        )

    def _reschedule_to_4pm(self):
        url = reverse(
            "provider_reschedule",
            args=[self.provider.id, self.appointment.id],
        )
        return self.client.post(url, {
            "date": "2026-08-26",
            "time": "16:00",
            "version": "1",
        })

    def test_provider_reschedule_is_saved(self):
        response = self._reschedule_to_4pm()
        self.assertRedirects(
            response,
            reverse("provider_list", args=[self.provider.id]),
        )
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.time, time(16, 0))
        self.assertEqual(self.appointment.status, "pending")
        self.assertEqual(self.appointment.version, 2)

    def test_stale_patient_cancel_does_not_cancel_new_time(self):
        self._reschedule_to_4pm()
        url = reverse(
            "patient_cancel",
            args=[self.patient.id, self.appointment.id],
        )
        response = self.client.post(url, {"version": "1"}, follow=True)

        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.time, time(16, 0))
        self.assertEqual(self.appointment.status, "pending")
        self.assertEqual(self.appointment.version, 2)
        self.assertContains(response, "not applied")
        self.assertContains(response, "4:00")

    def test_stale_patient_confirm_does_not_confirm_old_slot(self):
        self._reschedule_to_4pm()
        url = reverse(
            "patient_confirm",
            args=[self.patient.id, self.appointment.id],
        )
        response = self.client.post(url, {"version": "1"}, follow=True)

        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.time, time(16, 0))
        self.assertEqual(self.appointment.status, "pending")
        self.assertEqual(self.appointment.version, 2)
        self.assertContains(response, "not applied")

    def test_patient_cancel_after_refresh_cancels_new_time(self):
        self._reschedule_to_4pm()
        url = reverse(
            "patient_cancel",
            args=[self.patient.id, self.appointment.id],
        )
        self.client.post(url, {"version": "2"})

        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, "cancelled")
        self.assertEqual(self.appointment.time, time(16, 0))
        self.assertEqual(self.appointment.version, 3)

    def test_patient_confirm_after_refresh_confirms_new_time(self):
        self._reschedule_to_4pm()
        url = reverse(
            "patient_confirm",
            args=[self.patient.id, self.appointment.id],
        )
        self.client.post(url, {"version": "2"})

        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, "confirmed")
        self.assertEqual(self.appointment.time, time(16, 0))

    def test_provider_reschedule_rejected_if_patient_already_cancelled(self):
        cancel_url = reverse(
            "patient_cancel",
            args=[self.patient.id, self.appointment.id],
        )
        self.client.post(cancel_url, {"version": "1"})

        response = self._reschedule_to_4pm()
        self.assertRedirects(
            response,
            reverse("provider_list", args=[self.provider.id]),
        )
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, "cancelled")
        self.assertEqual(self.appointment.time, time(14, 0))
        self.assertEqual(self.appointment.version, 2)

    def test_fresh_patient_confirm_writes_history(self):
        url = reverse(
            "patient_confirm",
            args=[self.patient.id, self.appointment.id],
        )
        self.client.post(url, {"version": "1"})
        self.assertTrue(
            AppointmentHistory.objects.filter(
                appointment=self.appointment,
                new_status="confirmed",
            ).exists()
        )
