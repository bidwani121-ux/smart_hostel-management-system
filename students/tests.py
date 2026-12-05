from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from hostel.models import Attendance, Student


class StudentCreateViewTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="student-manager",
            password="test-password",
        )
        self.client.force_login(user)

    def student_data(self, **overrides):
        data = {
            "student_id": "STU100",
            "name": "Alex Student",
            "gender": "Other",
            "phone": "5550100",
            "email": "alex@example.com",
            "guardian_contact": "5550101",
            "admission_date": "2026-01-15",
        }
        data.update(overrides)
        return data

    def test_get_displays_empty_student_form(self):
        response = self.client.get(reverse("students:student_create"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="student_id"')
        self.assertContains(response, 'name="admission_date"')

    def test_valid_post_saves_student_and_shows_success_message(self):
        response = self.client.post(
            reverse("students:student_create"),
            self.student_data(),
            follow=True,
        )

        self.assertRedirects(response, reverse("students:student_list"))
        self.assertTrue(
            Student.objects.filter(student_id="STU100", name="Alex Student").exists()
        )
        self.assertContains(response, "Alex Student was added successfully.")

    def test_duplicate_student_id_displays_validation_error(self):
        Student.objects.create(
            student_id="STU100",
            name="Existing Student",
            gender="Other",
            phone="5550102",
            email="existing@example.com",
            guardian_contact="5550103",
            admission_date="2025-01-15",
        )

        response = self.client.post(
            reverse("students:student_create"),
            self.student_data(email="another@example.com"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("student_id", response.context["form"].errors)
        self.assertEqual(Student.objects.filter(student_id="STU100").count(), 1)


class StudentDetailAndEditViewTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="student-editor",
            password="test-password",
        )
        self.client.force_login(user)
        self.student = Student.objects.create(
            student_id="STU300",
            name="Taylor Student",
            gender="Other",
            phone="5550300",
            email="taylor@example.com",
            guardian_contact="5550301",
            admission_date="2026-03-15",
        )

    def student_data(self, **overrides):
        data = {
            "student_id": self.student.student_id,
            "name": self.student.name,
            "gender": self.student.gender,
            "phone": self.student.phone,
            "email": self.student.email,
            "guardian_contact": self.student.guardian_contact,
            "admission_date": "2026-03-15",
        }
        data.update(overrides)
        return data

    def test_detail_displays_student_information_and_actions(self):
        response = self.client.get(
            reverse("students:student_detail", args=[self.student.pk])
        )

        self.assertEqual(response.status_code, 200)
        for value in (
            "STU300",
            "Taylor Student",
            "Other",
            "5550300",
            "taylor@example.com",
            "5550301",
            "Mar 15, 2026",
            reverse("students:student_edit", args=[self.student.pk]),
            reverse("students:student_list"),
        ):
            self.assertContains(response, value)

    def test_detail_returns_404_for_missing_student(self):
        response = self.client.get(
            reverse("students:student_detail", args=[99999])
        )

        self.assertEqual(response.status_code, 404)

    def test_detail_handles_empty_contact_fields(self):
        self.student.phone = ""
        self.student.email = ""
        self.student.guardian_contact = ""
        self.student.save()

        response = self.client.get(
            reverse("students:student_detail", args=[self.student.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Not provided")

    def test_edit_get_prefills_existing_student_data(self):
        response = self.client.get(
            reverse("students:student_edit", args=[self.student.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Student")
        self.assertContains(response, 'value="Taylor Student"')
        self.assertEqual(response.context["form"].instance, self.student)

    def test_valid_edit_updates_student_and_shows_success_message(self):
        response = self.client.post(
            reverse("students:student_edit", args=[self.student.pk]),
            self.student_data(name="Taylor Updated"),
            follow=True,
        )

        self.assertRedirects(response, reverse("students:student_list"))
        self.student.refresh_from_db()
        self.assertEqual(self.student.name, "Taylor Updated")
        self.assertContains(response, "Taylor Updated was updated successfully.")

    def test_invalid_edit_shows_errors_without_updating_student(self):
        response = self.client.post(
            reverse("students:student_edit", args=[self.student.pk]),
            self.student_data(name=""),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("name", response.context["form"].errors)
        self.student.refresh_from_db()
        self.assertEqual(self.student.name, "Taylor Student")

    def test_student_list_links_to_detail_and_edit(self):
        response = self.client.get(reverse("students:student_list"))

        self.assertContains(
            response,
            reverse("students:student_detail", args=[self.student.pk]),
        )
        self.assertContains(
            response,
            reverse("students:student_edit", args=[self.student.pk]),
        )


class StudentDeleteViewTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="student-manager",
            password="test-password",
        )
        self.client.force_login(user)
        self.student = Student.objects.create(
            student_id="STU200",
            name="Jordan Student",
            gender="Other",
            phone="5550200",
            email="jordan@example.com",
            guardian_contact="5550201",
            admission_date="2026-02-15",
        )

    def test_get_displays_confirmation_without_deleting_student(self):
        response = self.client.get(
            reverse("students:student_delete", args=[self.student.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Jordan Student")
        self.assertContains(response, "STU200")
        self.assertTrue(Student.objects.filter(pk=self.student.pk).exists())

    def test_missing_student_returns_404(self):
        response = self.client.get(
            reverse("students:student_delete", args=[99999])
        )

        self.assertEqual(response.status_code, 404)

    def test_post_deletes_student_and_shows_success_message(self):
        response = self.client.post(
            reverse("students:student_delete", args=[self.student.pk]),
            follow=True,
        )

        self.assertRedirects(response, reverse("students:student_list"))
        self.assertFalse(Student.objects.filter(pk=self.student.pk).exists())
        self.assertContains(response, "Jordan Student was deleted successfully.")

    def test_protected_student_is_kept_and_helpful_error_is_shown(self):
        attendance = Attendance.objects.create(
            student=self.student,
            attendance_date="2026-02-15",
        )

        response = self.client.post(
            reverse("students:student_delete", args=[self.student.pk]),
            follow=True,
        )

        self.assertRedirects(response, reverse("students:student_list"))
        self.assertTrue(Student.objects.filter(pk=self.student.pk).exists())
        self.assertTrue(Attendance.objects.filter(pk=attendance.pk).exists())
        self.assertContains(
            response,
            "Jordan Student cannot be deleted because related records reference this student.",
        )
