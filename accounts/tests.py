from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone

from hostel.models import (
    FeePayment,
    Room,
    RoomAllocation,
    Student,
    StudentMovement,
)


class ProductionAdminBootstrapTests(TestCase):
    command_environment = {
        "DJANGO_SUPERUSER_USERNAME": "production-admin",
        "DJANGO_SUPERUSER_EMAIL": "admin@example.com",
        "DJANGO_SUPERUSER_PASSWORD": "a-unique-test-password",
    }

    def run_command(self, environment=None):
        values = self.command_environment if environment is None else environment
        with patch.dict("os.environ", values, clear=True):
            call_command("bootstrap_production_admin")

    def test_creates_superuser_using_supplied_credentials(self):
        self.run_command()

        user = get_user_model().objects.get(username="production-admin")
        self.assertEqual(user.email, "admin@example.com")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password("a-unique-test-password"))

    def test_existing_superuser_is_left_unchanged(self):
        user = get_user_model().objects.create_superuser(
            username="production-admin",
            email="original@example.com",
            password="original-password",
        )

        self.run_command()

        user.refresh_from_db()
        self.assertEqual(user.email, "original@example.com")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("original-password"))

    def test_existing_normal_user_is_not_promoted(self):
        user = get_user_model().objects.create_user(
            username="production-admin",
            email="original@example.com",
            password="original-password",
        )

        with self.assertRaisesMessage(CommandError, "is not a superuser"):
            self.run_command()

        user.refresh_from_db()
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertEqual(user.email, "original@example.com")
        self.assertTrue(user.check_password("original-password"))

    def test_each_environment_variable_is_required(self):
        for missing_name in self.command_environment:
            with self.subTest(missing_name=missing_name):
                environment = dict(self.command_environment)
                del environment[missing_name]
                with self.assertRaisesMessage(CommandError, missing_name):
                    self.run_command(environment)

    def test_password_is_not_written_to_command_output(self):
        from io import StringIO

        output = StringIO()
        with patch.dict("os.environ", self.command_environment, clear=True):
            call_command("bootstrap_production_admin", stdout=output)

        self.assertNotIn(self.command_environment["DJANGO_SUPERUSER_PASSWORD"], output.getvalue())


class AuthenticationFlowTests(TestCase):
    def test_login_dashboard_and_logout_flow(self):
        get_user_model().objects.create_user(
            username="hostel-admin",
            password="test-password",
        )

        homepage = self.client.get("/")
        self.assertEqual(homepage.status_code, 200)

        dashboard = self.client.get("/dashboard/")
        self.assertRedirects(
            dashboard,
            "/login/?next=/dashboard/",
            fetch_redirect_response=False,
        )

        login = self.client.post(
            "/login/",
            {"username": "hostel-admin", "password": "test-password"},
        )
        self.assertRedirects(login, "/dashboard/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)

        logout = self.client.post("/logout/")
        self.assertRedirects(logout, "/", fetch_redirect_response=False)


class DashboardAnalyticsTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="dashboard-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)
        self.today = timezone.localdate()

    def create_student(self, student_id):
        return Student.objects.create(
            student_id=student_id,
            name=f"Student {student_id}",
            gender="Other",
            phone=f"555{student_id[-4:]}",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date=self.today,
        )

    def create_payment(self, student, amount, status, due_date, payment_date=None):
        return FeePayment.objects.create(
            student=student,
            amount=amount,
            due_date=due_date,
            payment_date=payment_date,
            payment_method="Cash",
            status=status,
        )

    def test_dashboard_summarizes_database_records_and_movement_events(self):
        students = [
            self.create_student(f"STU{i:03}")
            for i in range(1, 4)
        ]
        first_room = Room.objects.create(
            room_number="A-101",
            room_type="Standard",
            total_beds=4,
        )
        second_room = Room.objects.create(
            room_number="B-201",
            room_type="Standard",
            total_beds=3,
        )
        for student, room, bed_number in (
            (students[0], first_room, 1),
            (students[1], first_room, 2),
            (students[2], second_room, 1),
        ):
            RoomAllocation.objects.create(
                student=student,
                room=room,
                bed_number=bed_number,
                allocation_date=self.today,
                status="Active",
            )

        self.create_payment(
            students[0],
            Decimal("100.00"),
            "Paid",
            self.today,
            self.today,
        )
        self.create_payment(
            students[1],
            Decimal("20.00"),
            "Pending",
            self.today + timedelta(days=7),
        )
        self.create_payment(
            students[1],
            Decimal("30.00"),
            "Pending",
            self.today - timedelta(days=1),
        )
        self.create_payment(
            students[2],
            Decimal("40.00"),
            "Overdue",
            self.today - timedelta(days=2),
        )
        self.create_payment(
            students[2],
            Decimal("80.00"),
            "Failed",
            self.today - timedelta(days=1),
        )

        today_checkout = timezone.make_aware(
            datetime.combine(self.today, time(hour=9))
        )
        yesterday_checkout = timezone.make_aware(
            datetime.combine(self.today - timedelta(days=1), time(hour=22))
        )
        today_checkin = timezone.make_aware(
            datetime.combine(self.today, time(hour=7))
        )
        StudentMovement.objects.create(
            student=students[0],
            movement_date=self.today,
            check_out_time=today_checkout,
            status="OUTSIDE",
        )
        StudentMovement.objects.create(
            student=students[1],
            movement_date=self.today - timedelta(days=1),
            check_out_time=yesterday_checkout,
            check_in_time=today_checkin,
            status="INSIDE",
        )
        StudentMovement.objects.create(
            student=students[2],
            movement_date=self.today - timedelta(days=1),
            check_out_time=yesterday_checkout,
            status="OUTSIDE",
        )

        response = self.client.get("/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_students"], 3)
        self.assertEqual(response.context["total_rooms"], 2)
        self.assertEqual(response.context["total_beds"], 7)
        self.assertEqual(response.context["occupied_beds"], 3)
        self.assertEqual(response.context["available_beds"], 4)
        self.assertEqual(response.context["occupancy_percentage"], 42.9)
        self.assertEqual(response.context["fees_collected"], Decimal("100.00"))
        self.assertEqual(response.context["pending_fee_amount"], Decimal("90.00"))
        self.assertEqual(response.context["overdue_fee_amount"], Decimal("70.00"))
        self.assertEqual(response.context["students_outside"], 2)
        self.assertEqual(response.context["check_ins_today"], 1)
        self.assertEqual(response.context["check_outs_today"], 1)
        self.assertEqual(response.context["movement_events_today"], 2)

    def test_dashboard_empty_analytics_use_zero_values(self):
        response = self.client.get("/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_students"], 0)
        self.assertEqual(response.context["total_rooms"], 0)
        self.assertEqual(response.context["total_beds"], 0)
        self.assertEqual(response.context["occupied_beds"], 0)
        self.assertEqual(response.context["available_beds"], 0)
        self.assertEqual(response.context["occupancy_percentage"], 0)
        self.assertEqual(response.context["fees_collected"], Decimal("0.00"))
        self.assertEqual(response.context["pending_fee_amount"], Decimal("0.00"))
        self.assertEqual(response.context["overdue_fee_amount"], Decimal("0.00"))
        self.assertEqual(response.context["students_outside"], 0)
        self.assertEqual(response.context["movement_events_today"], 0)
        self.assertContains(response, "No room capacity has been configured yet.")
        self.assertContains(response, "No fee records yet")
