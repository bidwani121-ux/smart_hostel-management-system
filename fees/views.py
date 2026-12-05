from decimal import Decimal

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q, Sum
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from hostel.models import FeePayment
from .analytics import get_payment_summary
from .forms import FeePaymentForm
from .statuses import (
    OVERDUE_STATUS,
    PAID_STATUS,
    PAYMENT_STATUS_CHOICES,
    PENDING_STATUS,
    effective_status_expression,
)


def fee_list(request):
    today = timezone.localdate()
    payment_summary = get_payment_summary(today)

    fee_payments = FeePayment.objects.select_related("student").annotate(
        effective_status=effective_status_expression(today)
    )
    query = request.GET.get("q", "").strip()

    if query:
        fee_payments = fee_payments.filter(
            Q(student__name__icontains=query)
            | Q(student__student_id__icontains=query)
            | Q(student__email__icontains=query)
            | Q(student__phone__icontains=query)
            | Q(transaction_id__icontains=query)
        )

    status_choices = [
        status for status, _label in PAYMENT_STATUS_CHOICES
    ]
    existing_statuses = (
        FeePayment.objects.order_by()
        .values_list("status", flat=True)
        .distinct()
        .order_by("status")
    )
    for existing_status in existing_statuses:
        if existing_status and all(
            existing_status.casefold() != status.casefold()
            for status in status_choices
        ):
            status_choices.append(existing_status)

    requested_status = request.GET.get("status", "").strip()
    status_lookup = {
        status.casefold(): status for status in status_choices
    }
    status_filter = status_lookup.get(requested_status.casefold(), "")
    if status_filter == PAID_STATUS:
        fee_payments = fee_payments.filter(status__iexact=PAID_STATUS)
    elif status_filter == PENDING_STATUS:
        fee_payments = fee_payments.filter(
            status__iexact=PENDING_STATUS,
            due_date__gte=today,
        )
    elif status_filter == OVERDUE_STATUS:
        fee_payments = fee_payments.filter(
            Q(status__iexact=OVERDUE_STATUS)
            | Q(status__iexact=PENDING_STATUS, due_date__lt=today)
        )
    elif status_filter:
        fee_payments = fee_payments.filter(status__iexact=status_filter)
    else:
        status_filter = ""

    fee_payments = fee_payments.order_by(
        "due_date",
        "student__name",
        "pk",
    )

    return render(
        request,
        "fees/fee_list.html",
        {
            "fee_payments": fee_payments,
            "query": query,
            "status_choices": status_choices,
            "status_filter": status_filter,
            "payment_summary": payment_summary,
        },
    )


@staff_member_required
def fee_detail(request, pk):
    today = timezone.localdate()
    fee_payment = get_object_or_404(
        FeePayment.objects.select_related("student").annotate(
            effective_status=effective_status_expression(today)
        ),
        pk=pk,
    )
    student_payments = FeePayment.objects.filter(student=fee_payment.student)
    payment_history = (
        student_payments.exclude(pk=fee_payment.pk)
        .annotate(effective_status=effective_status_expression(today))
        .order_by("-payment_date", "-created_at", "-pk")
    )
    total_paid = (
        student_payments.filter(
            status__iexact=PAID_STATUS
        ).aggregate(
            total=Sum("amount")
        )["total"]
        or Decimal("0.00")
    )

    return render(
        request,
        "fees/fee_detail.html",
        {
            "fee_payment": fee_payment,
            "payment_history": payment_history,
            "total_paid": total_paid,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def add_fee_payment(request):
    if request.method == "POST":
        form = FeePaymentForm(request.POST)
        if form.is_valid():
            fee_payment = form.save()
            messages.success(
                request,
                f"Fee payment for {fee_payment.student.name} was added successfully.",
            )
            return redirect("fees:fee_list")
    else:
        form = FeePaymentForm()

    return render(
        request,
        "fees/fee_form.html",
        {
            "form": form,
            "is_edit": False,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def fee_edit(request, pk):
    fee_payment = get_object_or_404(FeePayment, pk=pk)

    if request.method == "POST":
        form = FeePaymentForm(request.POST, instance=fee_payment)
        if form.is_valid():
            fee_payment = form.save()
            messages.success(
                request,
                f"Fee payment for {fee_payment.student.name} was updated successfully.",
            )
            return redirect("fees:fee_list")
    else:
        form = FeePaymentForm(instance=fee_payment)

    return render(
        request,
        "fees/fee_form.html",
        {
            "form": form,
            "fee_payment": fee_payment,
            "is_edit": True,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def fee_delete(request, pk):
    fee_payment = get_object_or_404(
        FeePayment.objects.select_related("student"),
        pk=pk,
    )

    if request.method == "POST":
        try:
            fee_payment.delete()
        except ProtectedError:
            messages.error(
                request,
                "This payment cannot be deleted because related records, "
                "such as fee reminders, reference it. No records were deleted.",
            )
            return redirect("fees:fee_list")

        messages.success(
            request,
            f"Fee payment for {fee_payment.student.name} was deleted successfully.",
        )
        return redirect("fees:fee_list")

    return render(
        request,
        "fees/fee_confirm_delete.html",
        {"fee_payment": fee_payment},
    )
