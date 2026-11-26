from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from .models import GuardianAlertLog, Student, StudentMovement


class HostelManagementTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(
            student_id="STU001",
            name="Test Student",
            gender="Other",
            phone="5550100",
            email="student@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )

    def test_staff_qr_scans_check_out_and_check_in(self):
        user = get_user_model().objects.create_user(
            username="gatekeeper",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

        checkout = self.client.post(
            "/hostel/scan-qr/", {"student_id": self.student.student_id}
        )

        self.assertEqual(checkout.status_code, 200)
        self.assertEqual(checkout.json()["action"], "CHECK-OUT")
        movement = StudentMovement.objects.get(student=self.student)
        self.assertEqual(movement.status, "OUTSIDE")

        checkin = self.client.post(
            "/hostel/scan-qr/", {"student_id": self.student.student_id}
        )

        self.assertEqual(checkin.status_code, 200)
        self.assertEqual(checkin.json()["action"], "CHECK-IN")
        movement.refresh_from_db()
        self.assertEqual(movement.status, "INSIDE")
        self.assertIsNotNone(movement.check_in_time)
        self.assertEqual(StudentMovement.objects.filter(student=self.student).count(), 1)

    def test_guardian_alert_command_does_not_create_duplicates(self):
        call_command("check_guardian_alerts", stdout=StringIO())
        call_command("check_guardian_alerts", stdout=StringIO())

        alert = GuardianAlertLog.objects.get(student=self.student)
        self.assertEqual(alert.status, "PENDING")
        self.assertEqual(GuardianAlertLog.objects.filter(student=self.student).count(), 1)
