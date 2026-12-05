from django.db.models import Case, CharField, F, Q, Value, When

PAID_STATUS = "Paid"
PENDING_STATUS = "Pending"
OVERDUE_STATUS = "Overdue"

PAYMENT_STATUS_CHOICES = (
    (PAID_STATUS, PAID_STATUS),
    (PENDING_STATUS, PENDING_STATUS),
    (OVERDUE_STATUS, OVERDUE_STATUS),
)


def effective_status_expression(today):
    return Case(
        When(
            Q(status__iexact=PENDING_STATUS) & Q(due_date__lt=today),
            then=Value(OVERDUE_STATUS),
        ),
        default=F("status"),
        output_field=CharField(max_length=20),
    )
