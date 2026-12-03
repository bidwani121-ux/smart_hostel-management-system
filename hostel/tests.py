from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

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
        self.assertEqual(checkout.json()["student"], self.student.name)
        self.assertEqual(checkout.json()["student_id"], self.student.student_id)
        self.assertTrue(checkout.json()["time"])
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

    def test_scanner_page_shows_camera_controls_and_manual_fallback(self):
        user = get_user_model().objects.create_user(
            username="scanner-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("scan_page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start Camera")
        self.assertContains(response, "Stop Camera")
        self.assertContains(response, 'name="student_id"')
        self.assertContains(response, "jsQR")
        self.assertContains(response, "cameraScanLocked = true")

    def test_non_staff_cannot_access_scanner_or_movement_endpoint(self):
        user = get_user_model().objects.create_user(
            username="regular-user",
            password="test-password",
            is_staff=False,
        )
        self.client.force_login(user)

        page_response = self.client.get(reverse("scan_page"))
        endpoint_response = self.client.post(
            reverse("scan_student_qr"),
            {"student_id": self.student.student_id},
        )

        self.assertNotEqual(page_response.status_code, 200)
        self.assertNotEqual(endpoint_response.status_code, 200)
        self.assertFalse(
            StudentMovement.objects.filter(student=self.student).exists()
        )

        self.client.logout()
        anonymous_page_response = self.client.get(reverse("scan_page"))
        anonymous_endpoint_response = self.client.post(
            reverse("scan_student_qr"),
            {"student_id": self.student.student_id},
        )

        self.assertNotEqual(anonymous_page_response.status_code, 200)
        self.assertNotEqual(anonymous_endpoint_response.status_code, 200)
        self.assertFalse(
            StudentMovement.objects.filter(student=self.student).exists()
        )

    def test_invalid_student_id_returns_not_found_without_movement(self):
        user = get_user_model().objects.create_user(
            username="invalid-scan-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("scan_student_qr"),
            {"student_id": "UNKNOWN-ID"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(StudentMovement.objects.exists())

    def test_missing_student_id_returns_bad_request(self):
        user = get_user_model().objects.create_user(
            username="empty-scan-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.post(reverse("scan_student_qr"), {})

        self.assertEqual(response.status_code, 400)
        self.assertFalse(StudentMovement.objects.exists())

    def test_guardian_alert_command_does_not_create_duplicates(self):
        call_command("check_guardian_alerts", stdout=StringIO())
        call_command("check_guardian_alerts", stdout=StringIO())

        alert = GuardianAlertLog.objects.get(student=self.student)
        self.assertEqual(alert.status, "PENDING")
        self.assertEqual(GuardianAlertLog.objects.filter(student=self.student).count(), 1)
