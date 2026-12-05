from django.contrib.auth.decorators import login_not_required
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone

from fees.analytics import get_payment_summary
from hostel.models import Room, Student, StudentMovement


@login_not_required
def homepage(request):
    return render(request, "home.html")


def dashboard(request):
    today = timezone.localdate()
    current_hour = timezone.localtime().hour
    if current_hour < 12:
        greeting = "Good morning"
    elif current_hour < 18:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    rooms = Room.objects.annotate(
        occupied_beds=Count(
            "roomallocation",
            filter=Q(roomallocation__status="Active"),
        )
    ).values_list("total_beds", "occupied_beds")

    total_rooms = 0
    total_beds = 0
    occupied_beds = 0
    available_beds = 0
    over_capacity_beds = 0
    over_capacity_rooms = 0

    for room_capacity, room_occupied in rooms:
        total_rooms += 1
        total_beds += room_capacity
        occupied_beds += room_occupied
        available_beds += max(room_capacity - room_occupied, 0)
        if room_occupied > room_capacity:
            over_capacity_rooms += 1
            over_capacity_beds += room_occupied - room_capacity

    occupancy_percentage = (
        round(occupied_beds / total_beds * 100, 1)
        if total_beds
        else 0
    )
    occupancy_chart_percentage = min(max(occupancy_percentage, 0), 100)

    payment_summary = get_payment_summary(today)
    fee_chart_values = [
        (
            "collected",
            "Collected",
            payment_summary["total_received"],
            payment_summary["successful_count"],
        ),
        (
            "pending",
            "Pending",
            payment_summary["pending_amount"],
            payment_summary["pending_count"],
        ),
        (
            "overdue",
            "Overdue",
            payment_summary["overdue_amount"],
            payment_summary["overdue_count"],
        ),
    ]
    max_fee_amount = max((item[2] for item in fee_chart_values), default=0)
    fee_chart_bars = [
        {
            "key": key,
            "label": label,
            "amount": amount,
            "count": count,
            "bar_width": round(float(amount / max_fee_amount * 100), 1)
            if max_fee_amount
            else 0,
        }
        for key, label, amount, count in fee_chart_values
    ]

    movement_counts = StudentMovement.objects.aggregate(
        check_ins_today=Count(
            "pk",
            filter=Q(check_in_time__date=today),
        ),
        check_outs_today=Count(
            "pk",
            filter=Q(check_out_time__date=today),
        ),
    )
    students_outside = (
        StudentMovement.objects.filter(
            status="OUTSIDE",
            check_out_time__isnull=False,
            check_in_time__isnull=True,
        )
        .values("student_id")
        .distinct()
        .count()
    )

    return render(
        request,
        "dashboard.html",
        {
            "greeting": greeting,
            "today": today,
            "total_students": Student.objects.count(),
            "total_rooms": total_rooms,
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
            "occupancy_percentage": occupancy_percentage,
            "occupancy_chart_percentage": occupancy_chart_percentage,
            "over_capacity_beds": over_capacity_beds,
            "over_capacity_rooms": over_capacity_rooms,
            "payment_summary": payment_summary,
            "fees_collected": payment_summary["total_received"],
            "pending_fee_amount": payment_summary["pending_amount"],
            "overdue_fee_amount": payment_summary["overdue_amount"],
            "fee_chart_bars": fee_chart_bars,
            "students_outside": students_outside,
            "check_ins_today": movement_counts["check_ins_today"],
            "check_outs_today": movement_counts["check_outs_today"],
            "movement_events_today": (
                movement_counts["check_ins_today"]
                + movement_counts["check_outs_today"]
            ),
        },
    )

# Create your views here.
