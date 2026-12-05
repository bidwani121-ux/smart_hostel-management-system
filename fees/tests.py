from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils.dateformat import format as format_date
from django.utils import timezone

from hostel.models import FeePayment, FeeReminder, Student

from .forms import FeePaymentForm
from .statuses import PAYMENT_STATUS_CHOICES


class FeePaymentFormTests(TestCase):
    def setUp(self):
        self.student = self.create_student("STU101", "Jordan Student")

    def create_student(self, student_id, name):
        return Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone="5550101",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550102",
            admission_date="2026-01-15",
        )

    def fee_payment_data(self, **overrides):
        data = {
            "student": self.student.pk,
            "amount": "125.50",
            "due_date": "2026-04-15",
            "payment_date": "2026-04-20",
            "payment_method": "Bank transfer",
            "transaction_id": "TXN-101",
            "status": "Paid",
        }
        data.update(overrides)
        return data

    def test_form_uses_existing_students_and_excludes_generated_fields(self):
        form = FeePaymentForm()

        self.assertIn("student", form.fields)
        self.assertEqual(form.fields["student"].queryset.model, Student)
        self.assertIn(self.student, form.fields["student"].queryset)
        self.assertEqual(
            list(form.fields),
            [
                "student",
                "amount",
                "due_date",
                "payment_date",
                "payment_method",
                "transaction_id",
                "status",
            ],
        )
        self.assertNotIn("created_at", form.fields)

    def test_form_rejects_zero_and_negative_amounts(self):
        for amount in ("0", "-1.00"):
            with self.subTest(amount=amount):
                form = FeePaymentForm(
                    data=self.fee_payment_data(amount=amount)
                )

                self.assertFalse(form.is_valid())
                self.assertIn("amount", form.errors)

    def test_due_date_accepts_past_today_and_future(self):
        today = timezone.localdate()
        for due_date in (
            (today - timedelta(days=365)).isoformat(),
            today.isoformat(),
            (today + timedelta(days=365)).isoformat(),
        ):
            with self.subTest(due_date=due_date):
                form = FeePaymentForm(
                    data=self.fee_payment_data(
                        due_date=due_date,
                        payment_date="",
                        status="Pending",
                    )
                )

                self.assertTrue(form.is_valid(), form.errors)

    def test_payment_date_allows_inclusive_two_calendar_month_window(self):
        due_date = "2025-12-12"
        for payment_date in (
            "2025-10-12",
            "2025-11-12",
            "2025-12-12",
            "2025-12-13",
            "2026-01-12",
            "2026-02-12",
        ):
            with self.subTest(payment_date=payment_date):
                form = FeePaymentForm(
                    data=self.fee_payment_data(
                        due_date=due_date,
                        payment_date=payment_date,
                    )
                )

                self.assertTrue(form.is_valid(), form.errors)

    def test_payment_date_rejects_dates_outside_two_calendar_month_window(self):
        expected_error = (
            "Payment date must be within two months before or after the due date."
        )
        for payment_date in ("2025-10-11", "2026-02-13"):
            with self.subTest(payment_date=payment_date):
                form = FeePaymentForm(
                    data=self.fee_payment_data(
                        due_date="2025-12-12",
                        payment_date=payment_date,
                    )
                )

                self.assertFalse(form.is_valid())
                self.assertIn(
                    expected_error,
                    form.errors["payment_date"],
                )

    def test_calendar_month_boundaries_handle_month_end_and_leap_years(self):
        valid_dates = (
            ("2025-12-31", "2026-02-28"),
            ("2023-12-31", "2024-02-29"),
            ("2024-04-30", "2024-02-29"),
        )
        for due_date, payment_date in valid_dates:
            with self.subTest(due_date=due_date, payment_date=payment_date):
                form = FeePaymentForm(
                    data=self.fee_payment_data(
                        due_date=due_date,
                        payment_date=payment_date,
                    )
                )

                self.assertTrue(form.is_valid(), form.errors)

        invalid_form = FeePaymentForm(
            data=self.fee_payment_data(
                due_date="2025-12-31",
                payment_date="2026-03-01",
            )
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn("payment_date", invalid_form.errors)

    def test_future_payment_date_is_rejected(self):
        today = timezone.localdate()
        future_date = today + timedelta(days=1)
        form = FeePaymentForm(
            data=self.fee_payment_data(
                due_date=future_date.isoformat(),
                payment_date=future_date.isoformat(),
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "Payment date cannot be in the future.",
            form.errors["payment_date"],
        )

    def test_payment_date_is_required_for_paid_and_empty_for_pending(self):
        paid_form = FeePaymentForm(
            data=self.fee_payment_data(payment_date="")
        )
        pending_form = FeePaymentForm(
            data=self.fee_payment_data(status="Pending")
        )

        self.assertFalse(paid_form.is_valid())
        self.assertIn(
            "Please enter the payment date for a completed payment.",
            paid_form.errors["payment_date"],
        )
        self.assertFalse(pending_form.is_valid())
        self.assertIn(
            "Payment date must be empty for pending payments.",
            pending_form.errors["payment_date"],
        )

    def test_form_saves_existing_status_and_payment_method(self):
        form = FeePaymentForm(data=self.fee_payment_data())

        self.assertTrue(form.is_valid(), form.errors)
        fee_payment = form.save()

        self.assertEqual(fee_payment.student, self.student)
        self.assertEqual(str(fee_payment.amount), "125.50")
        self.assertEqual(fee_payment.status, "Paid")
        self.assertEqual(fee_payment.payment_method, "Bank transfer")

    def test_status_is_limited_to_supported_choices(self):
        form = FeePaymentForm()

        self.assertEqual(
            [
                status
                for status, _label in form.fields["status"].choices
                if status
            ],
            [status for status, _label in PAYMENT_STATUS_CHOICES],
        )
        for invalid_status in ("Failed", "Partial", "Custom status"):
            with self.subTest(status=invalid_status):
                invalid_form = FeePaymentForm(
                    data=self.fee_payment_data(status=invalid_status)
                )

                self.assertFalse(invalid_form.is_valid())
                self.assertIn("status", invalid_form.errors)

    def test_existing_unrecognized_status_remains_available_for_legacy_record(self):
        payment = FeePayment.objects.create(
            student=self.student,
            amount="100.00",
            due_date="2026-04-15",
            status="Collected",
        )

        form = FeePaymentForm(instance=payment)

        self.assertIn(
            ("Collected", "Collected (existing value)"),
            form.fields["status"].choices,
        )
        self.assertEqual(form["status"].value(), "Collected")

    def test_editing_unrelated_fields_preserves_existing_legacy_payment_dates(self):
        payment = FeePayment.objects.create(
            student=self.student,
            amount="100.00",
            due_date="2025-01-01",
            payment_date="2025-05-01",
            payment_method="Bank transfer",
            transaction_id="TXN-LEGACY-DATE",
            status="Paid",
        )
        payment.refresh_from_db()
        form = FeePaymentForm(
            data=self.fee_payment_data(
                amount="150.00",
                due_date="2025-01-01",
                payment_date="2025-05-01",
                payment_method="Bank transfer",
                transaction_id="TXN-LEGACY-DATE",
                status="Paid",
            ),
            instance=payment,
        )

        self.assertTrue(form.is_valid(), form.errors)
        updated_payment = form.save()
        self.assertEqual(updated_payment.pk, payment.pk)
        self.assertEqual(updated_payment.amount, Decimal("150.00"))
        self.assertEqual(updated_payment.payment_date.isoformat(), "2025-05-01")


class FeePaymentListViewTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="fee-manager",
            password="test-password",
        )
        self.client.force_login(user)
        self.student = self.create_student("STU201", "Alex Student")

    def create_student(self, student_id, name):
        return Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone=f"5550{student_id[-3:]}",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550202",
            admission_date="2026-02-15",
        )

    def create_fee_payment(
        self,
        student=None,
        *,
        amount="250.75",
        due_date="2026-05-01",
        status="Pending",
        transaction_id="TXN-201",
        payment_date=None,
    ):
        return FeePayment.objects.create(
            student=student or self.student,
            amount=amount,
            due_date=due_date,
            payment_date=payment_date,
            payment_method="Cash",
            transaction_id=transaction_id,
            status=status,
        )

    def test_list_displays_payment_details_and_existing_student_link(self):
        payment = self.create_fee_payment(
            status="Paid",
            payment_date="2026-04-20",
        )

        response = self.client.get(reverse("fees:fee_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alex Student")
        self.assertContains(response, "250.75")
        self.assertContains(response, "May 1, 2026")
        self.assertContains(response, "Apr 20, 2026")
        self.assertContains(response, "Cash")
        self.assertContains(response, "Paid")
        self.assertContains(
            response,
            reverse("students:student_detail", args=[self.student.pk]),
        )
        self.assertContains(
            response,
            reverse("fees:fee_detail", args=[payment.pk]),
        )
        self.assertContains(
            response,
            reverse("fees:fee_edit", args=[payment.pk]),
        )
        self.assertContains(
            response,
            reverse("fees:fee_delete", args=[payment.pk]),
        )

    def test_list_has_empty_state_and_add_payment_link(self):
        response = self.client.get(reverse("fees:fee_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No fee payments yet")
        self.assertContains(
            response,
            reverse("fees:add_fee_payment"),
        )
        self.assertEqual(response.context["payment_summary"]["total_records"], 0)
        self.assertEqual(
            response.context["payment_summary"]["total_received"],
            Decimal("0.00"),
        )
        self.assertEqual(
            response.context["payment_summary"]["pending_amount"],
            Decimal("0.00"),
        )
        self.assertEqual(
            response.context["payment_summary"]["overdue_amount"],
            Decimal("0.00"),
        )
        self.assertEqual(response.context["payment_summary"]["successful_count"], 0)
        self.assertEqual(response.context["payment_summary"]["pending_count"], 0)
        self.assertEqual(response.context["payment_summary"]["overdue_count"], 0)
        self.assertContains(response, "0.00")

    def test_summary_counts_records_and_excludes_non_paid_amounts(self):
        self.create_fee_payment(
            amount="100.00",
            status="Paid",
            transaction_id="TXN-210",
        )
        self.create_fee_payment(
            amount="25.00",
            status="paid",
            transaction_id="TXN-211",
        )
        self.create_fee_payment(
            amount="50.00",
            status="Pending",
            transaction_id="TXN-212",
        )
        self.create_fee_payment(
            amount="200.00",
            status="Failed",
            transaction_id="TXN-213",
        )

        response = self.client.get(reverse("fees:fee_list"))
        summary = response.context["payment_summary"]

        self.assertEqual(summary["total_records"], 4)
        self.assertEqual(summary["successful_count"], 2)
        self.assertEqual(summary["pending_count"], 1)
        self.assertEqual(summary["overdue_count"], 1)
        self.assertEqual(summary["total_received"], Decimal("125.00"))
        self.assertEqual(summary["pending_amount"], Decimal("50.00"))
        self.assertEqual(summary["overdue_amount"], Decimal("50.00"))

    def test_effective_status_handles_past_due_and_future_dates(self):
        today = timezone.localdate()
        past_due = self.create_fee_payment(
            due_date=(today - timedelta(days=1)).isoformat(),
            status="Pending",
            transaction_id="TXN-216",
        )
        future_pending = self.create_fee_payment(
            due_date=(today + timedelta(days=1)).isoformat(),
            status="Pending",
            transaction_id="TXN-217",
        )
        past_due_paid = self.create_fee_payment(
            due_date=(today - timedelta(days=1)).isoformat(),
            status="Paid",
            transaction_id="TXN-218",
        )

        response = self.client.get(reverse("fees:fee_list"))
        displayed_payments = {
            payment.pk: payment for payment in response.context["fee_payments"]
        }

        self.assertEqual(displayed_payments[past_due.pk].effective_status, "Overdue")
        self.assertEqual(displayed_payments[future_pending.pk].effective_status, "Pending")
        self.assertEqual(displayed_payments[past_due_paid.pk].effective_status, "Paid")
        past_due.refresh_from_db()
        self.assertEqual(past_due.status, "Pending")
        self.assertContains(response, "fee-status--overdue")

    def test_pending_summary_includes_overdue_and_filter_uses_effective_status(self):
        today = timezone.localdate()
        overdue_pending = self.create_fee_payment(
            amount="50.00",
            due_date=(today - timedelta(days=1)).isoformat(),
            status="Pending",
            transaction_id="TXN-219",
        )
        future_pending = self.create_fee_payment(
            amount="25.00",
            due_date=(today + timedelta(days=1)).isoformat(),
            status="Pending",
            transaction_id="TXN-220",
        )
        stored_overdue = self.create_fee_payment(
            amount="40.00",
            due_date=(today + timedelta(days=1)).isoformat(),
            status="Overdue",
            transaction_id="TXN-221",
        )
        paid_payment = self.create_fee_payment(
            amount="100.00",
            due_date=(today - timedelta(days=1)).isoformat(),
            status="Paid",
            transaction_id="TXN-222",
        )

        response = self.client.get(reverse("fees:fee_list"))
        summary = response.context["payment_summary"]

        self.assertEqual(summary["total_received"], Decimal("100.00"))
        self.assertEqual(summary["successful_count"], 1)
        self.assertEqual(summary["pending_count"], 3)
        self.assertEqual(summary["overdue_count"], 2)
        self.assertEqual(summary["pending_amount"], Decimal("115.00"))
        self.assertEqual(summary["overdue_amount"], Decimal("90.00"))

        overdue_response = self.client.get(
            reverse("fees:fee_list"),
            {"status": "Overdue"},
        )
        self.assertEqual(
            set(overdue_response.context["fee_payments"]),
            {overdue_pending, stored_overdue},
        )

        pending_response = self.client.get(
            reverse("fees:fee_list"),
            {"status": "Pending"},
        )
        self.assertEqual(
            list(pending_response.context["fee_payments"]),
            [future_pending],
        )
        self.assertNotIn(paid_payment, overdue_response.context["fee_payments"])

    def test_search_and_status_filters_do_not_restrict_summary(self):
        paid_payment = self.create_fee_payment(
            amount="100.00",
            status="Paid",
            transaction_id="TXN-214",
        )
        self.create_fee_payment(
            amount="50.00",
            status="Pending",
            transaction_id="TXN-215",
        )

        response = self.client.get(
            reverse("fees:fee_list"),
            {"q": "TXN-214", "status": "Paid"},
        )

        self.assertEqual(
            list(response.context["fee_payments"]),
            [paid_payment],
        )
        self.assertEqual(
            response.context["payment_summary"]["total_records"],
            2,
        )
        self.assertEqual(
            response.context["payment_summary"]["pending_count"],
            1,
        )
        self.assertEqual(
            response.context["payment_summary"]["pending_amount"],
            Decimal("50.00"),
        )


    def test_search_filters_by_student_information_and_transaction_id(self):
        payment = self.create_fee_payment()
        second_student = self.create_student("STU202", "Taylor Student")
        second_payment = self.create_fee_payment(
            student=second_student,
            transaction_id="TXN-202",
        )

        for query, expected_payment in (
            ("Alex", payment),
            ("STU201", payment),
            ("stu201@example.com", payment),
            ("5550201", payment),
            ("TXN-202", second_payment),
        ):
            with self.subTest(query=query):
                response = self.client.get(
                    reverse("fees:fee_list"),
                    {"q": query},
                )

                self.assertEqual(
                    list(response.context["fee_payments"]),
                    [expected_payment],
                )

    def test_status_filter_uses_existing_status_values(self):
        paid_payment = self.create_fee_payment(
            status="Paid",
            transaction_id="TXN-203",
        )
        self.create_fee_payment(transaction_id="TXN-204")

        response = self.client.get(
            reverse("fees:fee_list"),
            {"status": "Paid"},
        )

        self.assertEqual(list(response.context["fee_payments"]), [paid_payment])
        self.assertEqual(response.context["status_filter"], "Paid")
        self.assertEqual(
            response.context["status_choices"],
            ["Paid", "Pending", "Overdue"],
        )
        self.assertNotContains(response, "Partial")

    def test_search_and_status_filters_can_be_combined(self):
        matching_payment = self.create_fee_payment(
            status="Paid",
            transaction_id="TXN-205",
        )
        self.create_fee_payment(
            status="Pending",
            transaction_id="TXN-206",
        )

        response = self.client.get(
            reverse("fees:fee_list"),
            {"q": "STU201", "status": "Paid"},
        )

        self.assertEqual(
            list(response.context["fee_payments"]),
            [matching_payment],
        )
        self.assertEqual(response.context["query"], "STU201")
        self.assertEqual(response.context["status_filter"], "Paid")

    def test_list_requires_authentication(self):
        self.client.logout()

        response = self.client.get(reverse("fees:fee_list"))

        self.assertEqual(response.status_code, 302)


class AddFeePaymentViewTests(TestCase):
    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="fee-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.staff_user)
        self.student = Student.objects.create(
            student_id="STU301",
            name="Riley Student",
            gender="Other",
            phone="5550301",
            email="stu301@example.com",
            guardian_contact="5550302",
            admission_date="2026-03-15",
        )

    def fee_payment_data(self, **overrides):
        data = {
            "student": self.student.pk,
            "amount": "375.25",
            "due_date": "2026-06-01",
            "payment_date": "2026-05-20",
            "payment_method": "Cash",
            "transaction_id": "TXN-301",
            "status": "Paid",
        }
        data.update(overrides)
        return data

    def test_staff_can_access_add_form_with_existing_students(self):
        response = self.client.get(reverse("fees:add_fee_payment"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Riley Student")
        self.assertContains(response, "Payment status")
        self.assertContains(response, "Due date")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, reverse("fees:fee_list"))
        self.assertEqual(response.context["form"].fields["status"].initial, "Pending")

    def test_non_staff_users_cannot_access_or_submit_payments(self):
        self.client.logout()
        anonymous_get_response = self.client.get(
            reverse("fees:add_fee_payment")
        )
        anonymous_post_response = self.client.post(
            reverse("fees:add_fee_payment"),
            self.fee_payment_data(),
        )

        non_staff_user = get_user_model().objects.create_user(
            username="fee-viewer",
            password="test-password",
        )
        self.client.force_login(non_staff_user)

        get_response = self.client.get(reverse("fees:add_fee_payment"))
        post_response = self.client.post(
            reverse("fees:add_fee_payment"),
            self.fee_payment_data(),
        )

        self.assertEqual(anonymous_get_response.status_code, 302)
        self.assertEqual(anonymous_post_response.status_code, 302)
        self.assertEqual(get_response.status_code, 302)
        self.assertEqual(post_response.status_code, 302)
        self.assertEqual(FeePayment.objects.count(), 0)

    def test_valid_payment_is_saved_and_redirects_with_success_message(self):
        response = self.client.post(
            reverse("fees:add_fee_payment"),
            self.fee_payment_data(),
            follow=True,
        )

        self.assertRedirects(response, reverse("fees:fee_list"))
        payment = FeePayment.objects.get()
        self.assertEqual(payment.student, self.student)
        self.assertEqual(str(payment.amount), "375.25")
        self.assertEqual(payment.due_date.isoformat(), "2026-06-01")
        self.assertEqual(payment.payment_date.isoformat(), "2026-05-20")
        self.assertEqual(payment.payment_method, "Cash")
        self.assertEqual(payment.transaction_id, "TXN-301")
        self.assertEqual(payment.status, "Paid")
        self.assertContains(
            response,
            "Fee payment for Riley Student was added successfully.",
        )

    def test_invalid_amount_and_required_fields_do_not_save(self):
        invalid_amount_response = self.client.post(
            reverse("fees:add_fee_payment"),
            self.fee_payment_data(amount="0"),
        )

        self.assertEqual(invalid_amount_response.status_code, 200)
        self.assertIn("amount", invalid_amount_response.context["form"].errors)
        self.assertEqual(FeePayment.objects.count(), 0)

        missing_fields_response = self.client.post(
            reverse("fees:add_fee_payment"),
            {},
        )

        self.assertEqual(missing_fields_response.status_code, 200)
        self.assertIn("student", missing_fields_response.context["form"].errors)
        self.assertIn("amount", missing_fields_response.context["form"].errors)
        self.assertIn("due_date", missing_fields_response.context["form"].errors)
        self.assertIn("status", missing_fields_response.context["form"].errors)
        self.assertEqual(FeePayment.objects.count(), 0)

    def test_csrf_protects_payment_submission(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff_user)

        response = csrf_client.post(
            reverse("fees:add_fee_payment"),
            self.fee_payment_data(),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FeePayment.objects.count(), 0)


class FeePaymentDetailViewTests(TestCase):
    def setUp(self):
        staff_user = get_user_model().objects.create_user(
            username="fee-detail-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        self.student = self.create_student("STU401", "Morgan Student")

    def create_student(self, student_id, name):
        return Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone=f"5550{student_id[-3:]}",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550402",
            admission_date="2026-04-15",
        )

    def create_payment(
        self,
        student=None,
        *,
        amount="125.00",
        due_date="2026-05-01",
        status="Pending",
        transaction_id="TXN-401",
        payment_date="2026-04-20",
    ):
        return FeePayment.objects.create(
            student=student or self.student,
            amount=amount,
            due_date=due_date,
            payment_date=payment_date,
            payment_method="Bank transfer",
            transaction_id=transaction_id,
            status=status,
        )

    def test_staff_can_view_payment_details_and_back_link(self):
        payment = self.create_payment(
            amount="425.75",
            status="Paid",
        )

        response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Morgan Student")
        self.assertContains(response, "STU401")
        self.assertContains(response, "425.75")
        self.assertContains(response, "May 1, 2026")
        self.assertContains(response, "Apr 20, 2026")
        self.assertContains(response, "Bank transfer")
        self.assertContains(response, "Paid")
        self.assertContains(response, "Stored payment status")
        self.assertContains(response, "TXN-401")
        self.assertContains(
            response,
            format_date(timezone.localtime(payment.created_at), "M j, Y, g:i a"),
        )
        self.assertContains(response, reverse("fees:fee_list"))
        self.assertContains(
            response,
            reverse("fees:fee_edit", args=[payment.pk]),
        )
        self.assertContains(response, "Delete Payment")
        self.assertContains(
            response,
            reverse("fees:fee_delete", args=[payment.pk]),
        )

    def test_non_staff_and_anonymous_users_cannot_view_payment_details(self):
        payment = self.create_payment()
        self.client.logout()

        anonymous_response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )
        non_staff_user = get_user_model().objects.create_user(
            username="fee-detail-viewer",
            password="test-password",
        )
        self.client.force_login(non_staff_user)
        non_staff_response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )

        self.assertEqual(anonymous_response.status_code, 302)
        self.assertEqual(non_staff_response.status_code, 302)

    def test_invalid_payment_id_returns_404(self):
        response = self.client.get(reverse("fees:fee_detail", args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_history_contains_only_other_payments_for_selected_student(self):
        current_payment = self.create_payment(
            transaction_id="TXN-402",
        )
        history_payment = self.create_payment(
            amount="50.00",
            status="Paid",
            transaction_id="TXN-403",
            payment_date="2026-03-20",
        )
        other_student = self.create_student("STU402", "Casey Student")
        other_student_payment = self.create_payment(
            student=other_student,
            transaction_id="TXN-404",
        )

        response = self.client.get(
            reverse("fees:fee_detail", args=[current_payment.pk])
        )

        self.assertEqual(
            list(response.context["payment_history"]),
            [history_payment],
        )
        self.assertNotContains(response, "Casey Student")
        self.assertNotIn(
            other_student_payment,
            response.context["payment_history"],
        )

    def test_total_paid_counts_only_records_marked_paid(self):
        current_payment = self.create_payment(
            amount="100.00",
            status="Paid",
            transaction_id="TXN-405",
        )
        self.create_payment(
            amount="50.00",
            status="paid",
            transaction_id="TXN-406",
        )
        self.create_payment(
            amount="300.00",
            status="Pending",
            transaction_id="TXN-407",
        )
        self.create_payment(
            amount="400.00",
            status="Completed",
            transaction_id="TXN-408",
        )

        response = self.client.get(
            reverse("fees:fee_detail", args=[current_payment.pk])
        )

        self.assertEqual(
            response.context["total_paid"],
            Decimal("150.00"),
        )
        self.assertContains(response, "150.00")

    def test_details_show_effective_overdue_status_without_saving_it(self):
        today = timezone.localdate()
        payment = self.create_payment(
            due_date=(today - timedelta(days=1)).isoformat(),
            status="Pending",
        )

        response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["fee_payment"].effective_status, "Overdue")
        self.assertContains(response, "Effective payment status")
        self.assertContains(response, "fee-detail-status--overdue")
        payment.refresh_from_db()
        self.assertEqual(payment.status, "Pending")

    def test_empty_additional_payment_history_has_empty_state(self):
        payment = self.create_payment()

        response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["payment_history"]), [])
        self.assertContains(
            response,
            "No additional payment history is available for this student.",
        )


class FeePaymentEditViewTests(TestCase):
    def setUp(self):
        staff_user = get_user_model().objects.create_user(
            username="fee-editor",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        self.student = self.create_student("STU501", "Jamie Student")
        self.other_student = self.create_student("STU502", "Robin Student")

    def create_student(self, student_id, name):
        return Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone=f"5550{student_id[-3:]}",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550502",
            admission_date="2026-05-15",
        )

    def create_payment(
        self,
        student=None,
        *,
        amount="125.00",
        due_date="2026-07-01",
        payment_date="2026-06-20",
        payment_method="Cash",
        transaction_id="TXN-501",
        status="Pending",
    ):
        return FeePayment.objects.create(
            student=student or self.student,
            amount=amount,
            due_date=due_date,
            payment_date=payment_date,
            payment_method=payment_method,
            transaction_id=transaction_id,
            status=status,
        )

    def edit_data(self, **overrides):
        data = {
            "student": self.student.pk,
            "amount": "625.50",
            "due_date": "2026-08-01",
            "payment_date": "2026-07-20",
            "payment_method": "Bank transfer",
            "transaction_id": "TXN-501-EDIT",
            "status": "Paid",
        }
        data.update(overrides)
        return data

    def test_staff_can_access_edit_page_with_existing_values(self):
        payment = self.create_payment()

        response = self.client.get(
            reverse("fees:fee_edit", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_edit"])
        self.assertEqual(
            response.context["form"]["student"].value(),
            self.student.pk,
        )
        self.assertEqual(response.context["form"]["amount"].value(), Decimal("125.00"))
        self.assertEqual(
            response.context["form"]["due_date"].value().isoformat(),
            "2026-07-01",
        )
        self.assertEqual(
            response.context["form"]["payment_date"].value().isoformat(),
            "2026-06-20",
        )
        self.assertEqual(
            response.context["form"]["payment_method"].value(),
            "Cash",
        )
        self.assertEqual(response.context["form"]["transaction_id"].value(), "TXN-501")
        self.assertEqual(response.context["form"]["status"].value(), "Pending")
        self.assertContains(response, "Update payment")
        self.assertContains(response, "Previous field values are not stored")
        self.assertContains(
            response,
            reverse("fees:fee_detail", args=[payment.pk]),
        )

    def test_valid_edit_updates_only_the_selected_payment(self):
        payment = self.create_payment()
        other_payment = self.create_payment(
            student=self.other_student,
            amount="350.00",
            transaction_id="TXN-502",
            status="Paid",
        )
        payment_pk = payment.pk

        response = self.client.post(
            reverse("fees:fee_edit", args=[payment_pk]),
            self.edit_data(),
            follow=True,
        )

        self.assertRedirects(response, reverse("fees:fee_list"))
        payment.refresh_from_db()
        other_payment.refresh_from_db()
        self.assertEqual(FeePayment.objects.count(), 2)
        self.assertEqual(payment.pk, payment_pk)
        self.assertEqual(payment.student, self.student)
        self.assertEqual(payment.amount, Decimal("625.50"))
        self.assertEqual(payment.due_date.isoformat(), "2026-08-01")
        self.assertEqual(payment.payment_date.isoformat(), "2026-07-20")
        self.assertEqual(payment.payment_method, "Bank transfer")
        self.assertEqual(payment.transaction_id, "TXN-501-EDIT")
        self.assertEqual(payment.status, "Paid")
        self.assertEqual(other_payment.student, self.other_student)
        self.assertEqual(other_payment.amount, Decimal("350.00"))
        self.assertEqual(other_payment.transaction_id, "TXN-502")
        self.assertContains(
            response,
            "Fee payment for Jamie Student was updated successfully.",
        )

        detail_response = self.client.get(
            reverse("fees:fee_detail", args=[payment.pk])
        )
        self.assertContains(detail_response, "625.50")
        self.assertContains(detail_response, "TXN-501-EDIT")

    def test_invalid_amount_is_rejected_without_changing_payment(self):
        payment = self.create_payment()

        response = self.client.post(
            reverse("fees:fee_edit", args=[payment.pk]),
            self.edit_data(amount="0"),
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertIn("amount", response.context["form"].errors)
        self.assertEqual(payment.amount, Decimal("125.00"))
        self.assertEqual(payment.transaction_id, "TXN-501")

    def test_invalid_payment_date_edit_is_rejected_without_changing_payment(self):
        payment = self.create_payment(
            due_date="2025-12-12",
            payment_date="2025-10-12",
            status="Paid",
        )

        response = self.client.post(
            reverse("fees:fee_edit", args=[payment.pk]),
            self.edit_data(
                due_date="2025-12-12",
                payment_date="2025-10-11",
            ),
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Payment date must be within two months before or after the due date.",
            response.context["form"].errors["payment_date"],
        )
        self.assertEqual(payment.payment_date.isoformat(), "2025-10-12")
        self.assertEqual(payment.amount, Decimal("125.00"))

    def test_invalid_student_id_is_rejected_without_changing_payment(self):
        payment = self.create_payment()

        response = self.client.post(
            reverse("fees:fee_edit", args=[payment.pk]),
            self.edit_data(student="999999"),
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertIn("student", response.context["form"].errors)
        self.assertEqual(payment.student, self.student)
        self.assertEqual(payment.amount, Decimal("125.00"))

    def test_invalid_payment_id_returns_404(self):
        response = self.client.get(reverse("fees:fee_edit", args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_get_request_does_not_modify_payment(self):
        payment = self.create_payment()
        payment.refresh_from_db()
        original_values = (
            payment.student_id,
            payment.amount,
            payment.due_date,
            payment.payment_date,
            payment.payment_method,
            payment.transaction_id,
            payment.status,
        )

        response = self.client.get(
            reverse("fees:fee_edit", args=[payment.pk])
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            (
                payment.student_id,
                payment.amount,
                payment.due_date,
                payment.payment_date,
                payment.payment_method,
                payment.transaction_id,
                payment.status,
            ),
            original_values,
        )

    def test_non_staff_and_anonymous_users_cannot_edit_payment(self):
        payment = self.create_payment()
        self.client.logout()

        anonymous_response = self.client.get(
            reverse("fees:fee_edit", args=[payment.pk])
        )
        non_staff_user = get_user_model().objects.create_user(
            username="fee-edit-viewer",
            password="test-password",
        )
        self.client.force_login(non_staff_user)
        non_staff_response = self.client.post(
            reverse("fees:fee_edit", args=[payment.pk]),
            self.edit_data(amount="999.00"),
        )

        payment.refresh_from_db()
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertEqual(non_staff_response.status_code, 302)
        self.assertEqual(payment.amount, Decimal("125.00"))

    def test_csrf_protects_edit_submission(self):
        payment = self.create_payment()
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(get_user_model().objects.get(username="fee-editor"))

        response = csrf_client.post(
            reverse("fees:fee_edit", args=[payment.pk]),
            self.edit_data(),
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(payment.amount, Decimal("125.00"))


class FeePaymentDeleteViewTests(TestCase):
    def setUp(self):
        staff_user = get_user_model().objects.create_user(
            username="fee-delete-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        self.student = Student.objects.create(
            student_id="STU601",
            name="Avery Student",
            gender="Other",
            phone="5550601",
            email="stu601@example.com",
            guardian_contact="5550602",
            admission_date="2026-06-15",
        )

    def create_payment(self):
        return FeePayment.objects.create(
            student=self.student,
            amount="275.50",
            due_date="2026-08-01",
            payment_date="2026-07-20",
            payment_method="Cash",
            transaction_id="TXN-601",
            status="Paid",
        )

    def test_get_displays_confirmation_without_deleting(self):
        payment = self.create_payment()

        response = self.client.get(
            reverse("fees:fee_delete", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Avery Student")
        self.assertContains(response, "275.50")
        self.assertContains(response, "Aug 1, 2026")
        self.assertContains(response, "TXN-601")
        self.assertContains(response, "Confirm Delete")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertTrue(FeePayment.objects.filter(pk=payment.pk).exists())

    def test_post_deletes_unprotected_payment_and_shows_success(self):
        payment = self.create_payment()

        response = self.client.post(
            reverse("fees:fee_delete", args=[payment.pk]),
            follow=True,
        )

        self.assertRedirects(response, reverse("fees:fee_list"))
        self.assertFalse(FeePayment.objects.filter(pk=payment.pk).exists())
        self.assertContains(
            response,
            "Fee payment for Avery Student was deleted successfully.",
        )

    def test_protected_payment_and_reminder_are_preserved(self):
        payment = self.create_payment()
        reminder = FeeReminder.objects.create(
            student=self.student,
            fee_payment=payment,
            message="Fee reminder must remain attached.",
        )
        reminder_values = (
            reminder.student_id,
            reminder.fee_payment_id,
            reminder.message,
            reminder.is_sent,
        )

        response = self.client.post(
            reverse("fees:fee_delete", args=[payment.pk]),
            follow=True,
        )

        self.assertRedirects(response, reverse("fees:fee_list"))
        self.assertTrue(FeePayment.objects.filter(pk=payment.pk).exists())
        self.assertTrue(FeeReminder.objects.filter(pk=reminder.pk).exists())
        reminder.refresh_from_db()
        self.assertEqual(
            (
                reminder.student_id,
                reminder.fee_payment_id,
                reminder.message,
                reminder.is_sent,
            ),
            reminder_values,
        )
        self.assertContains(
            response,
            "This payment cannot be deleted because related records, "
            "such as fee reminders, reference it. No records were deleted.",
        )

    def test_invalid_payment_id_returns_404_for_get_and_post(self):
        payment_url = reverse("fees:fee_delete", args=[999999])

        self.assertEqual(self.client.get(payment_url).status_code, 404)
        self.assertEqual(self.client.post(payment_url).status_code, 404)

    def test_unauthenticated_and_non_staff_users_cannot_delete(self):
        payment = self.create_payment()
        self.client.logout()

        anonymous_get = self.client.get(
            reverse("fees:fee_delete", args=[payment.pk])
        )
        anonymous_post = self.client.post(
            reverse("fees:fee_delete", args=[payment.pk])
        )

        non_staff_user = get_user_model().objects.create_user(
            username="fee-delete-viewer",
            password="test-password",
        )
        self.client.force_login(non_staff_user)
        non_staff_post = self.client.post(
            reverse("fees:fee_delete", args=[payment.pk])
        )

        self.assertEqual(anonymous_get.status_code, 302)
        self.assertEqual(anonymous_post.status_code, 302)
        self.assertEqual(non_staff_post.status_code, 302)
        self.assertTrue(FeePayment.objects.filter(pk=payment.pk).exists())

    def test_csrf_protects_delete_submission(self):
        payment = self.create_payment()
        csrf_client = Client(enforce_csrf_checks=True)
        staff_user = get_user_model().objects.get(username="fee-delete-staff")
        csrf_client.force_login(staff_user)

        response = csrf_client.post(
            reverse("fees:fee_delete", args=[payment.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(FeePayment.objects.filter(pk=payment.pk).exists())
