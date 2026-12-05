import calendar
from datetime import date
from decimal import Decimal

from django import forms
from django.utils import timezone

from hostel.models import FeePayment, Student
from .statuses import (
    OVERDUE_STATUS,
    PAID_STATUS,
    PAYMENT_STATUS_CHOICES,
    PENDING_STATUS,
)


def _add_calendar_months(value, months):
    month_index = value.year * 12 + value.month - 1 + months
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


class FeePaymentForm(forms.ModelForm):
    student = forms.ModelChoiceField(
        queryset=Student.objects.order_by("name", "student_id"),
        widget=forms.Select(attrs={"class": "fee-form-control"}),
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        error_messages={
            "min_value": "Amount must be greater than zero.",
        },
        widget=forms.NumberInput(
            attrs={
                "class": "fee-form-control",
                "min": "0.01",
                "step": "0.01",
            }
        ),
    )
    status = forms.ChoiceField(
        label="Payment status",
        initial=PENDING_STATUS,
        choices=[("", "Select status"), *PAYMENT_STATUS_CHOICES],
        widget=forms.Select(attrs={"class": "fee-form-control"}),
    )

    class Meta:
        model = FeePayment
        fields = [
            "student",
            "amount",
            "due_date",
            "payment_date",
            "payment_method",
            "transaction_id",
            "status",
        ]
        labels = {
            "student": "Student",
            "amount": "Amount",
            "due_date": "Due date",
            "payment_date": "Payment date",
            "payment_method": "Payment method",
            "transaction_id": "Transaction ID",
            "status": "Payment status",
        }
        widgets = {
            "due_date": forms.DateInput(
                attrs={"class": "fee-form-control", "type": "date"},
                format="%Y-%m-%d",
            ),
            "payment_date": forms.DateInput(
                attrs={"class": "fee-form-control", "type": "date"},
                format="%Y-%m-%d",
            ),
            "payment_method": forms.TextInput(
                attrs={"class": "fee-form-control"}
            ),
            "transaction_id": forms.TextInput(
                attrs={"class": "fee-form-control"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            current_status = self.instance.status
            known_statuses = {status for status, _label in PAYMENT_STATUS_CHOICES}
            if current_status and current_status not in known_statuses:
                self.fields["status"].choices = [
                    ("", "Select status"),
                    *PAYMENT_STATUS_CHOICES,
                    (current_status, f"{current_status} (existing value)"),
                ]

    def clean(self):
        cleaned_data = super().clean()
        due_date = cleaned_data.get("due_date")
        payment_date = cleaned_data.get("payment_date")
        status = cleaned_data.get("status")

        is_existing_payment = self.instance.pk is not None
        changed_fields = set(self.changed_data)
        status_validation_needed = (
            not is_existing_payment
            or bool(changed_fields & {"status", "payment_date"})
        )
        date_validation_needed = (
            not is_existing_payment
            or bool(changed_fields & {"status", "payment_date", "due_date"})
        )

        if status_validation_needed:
            if status == PAID_STATUS and payment_date is None:
                self.add_error(
                    "payment_date",
                    "Please enter the payment date for a completed payment.",
                )
                return cleaned_data
            if status in (PENDING_STATUS, OVERDUE_STATUS) and payment_date is not None:
                self.add_error(
                    "payment_date",
                    "Payment date must be empty for pending payments.",
                )
                return cleaned_data

        if date_validation_needed and payment_date is not None:
            if payment_date > timezone.localdate():
                self.add_error(
                    "payment_date",
                    "Payment date cannot be in the future.",
                )
            elif due_date is not None:
                earliest_payment_date = _add_calendar_months(due_date, -2)
                latest_payment_date = _add_calendar_months(due_date, 2)
                if not earliest_payment_date <= payment_date <= latest_payment_date:
                    self.add_error(
                        "payment_date",
                        "Payment date must be within two months before or after the due date.",
                    )

        return cleaned_data
