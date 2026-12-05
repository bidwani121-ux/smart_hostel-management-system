from decimal import Decimal

from django.db.models import Count, Q, Sum

from hostel.models import FeePayment

from .statuses import OVERDUE_STATUS, PAID_STATUS, PENDING_STATUS


def get_payment_summary(today):
    pending_statuses = Q(status__iexact=PENDING_STATUS) | Q(
        status__iexact=OVERDUE_STATUS
    )
    overdue_statuses = Q(status__iexact=OVERDUE_STATUS) | (
        Q(status__iexact=PENDING_STATUS) & Q(due_date__lt=today)
    )
    payment_summary = FeePayment.objects.aggregate(
        total_records=Count("pk"),
        total_received=Sum(
            "amount",
            filter=Q(status__iexact=PAID_STATUS),
        ),
        successful_count=Count(
            "pk",
            filter=Q(status__iexact=PAID_STATUS),
        ),
        pending_count=Count("pk", filter=pending_statuses),
        pending_amount=Sum("amount", filter=pending_statuses),
        overdue_count=Count(
            "pk",
            filter=overdue_statuses,
        ),
        overdue_amount=Sum("amount", filter=overdue_statuses),
    )
    for amount_key in ("total_received", "pending_amount", "overdue_amount"):
        payment_summary[amount_key] = (
            payment_summary[amount_key] or Decimal("0.00")
        )
    return payment_summary
