from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST

from hostel.models import Room, RoomAllocation, Student

from .forms import (
    ACTIVE_ALLOCATION_STATUS,
    VACATED_ALLOCATION_STATUS,
    RoomAllocationForm,
    RoomForm,
)


def _set_room_occupancy(room, occupied_beds):
    room.occupied_beds = occupied_beds
    room.available_beds = max(room.total_beds - occupied_beds, 0)
    room.occupancy_percentage = (
        round(occupied_beds / room.total_beds * 100)
        if room.total_beds
        else 0
    )
    if occupied_beds > room.total_beds:
        room.occupancy_status = "Over capacity"
    elif room.total_beds == 0:
        room.occupancy_status = "No capacity"
    elif occupied_beds == room.total_beds:
        room.occupancy_status = "Full"
    elif occupied_beds:
        room.occupancy_status = "Occupied"
    else:
        room.occupancy_status = "Available"


@staff_member_required
def room_list(request):
    rooms = list(
        Room.objects.annotate(
            occupied_beds=Count(
                "roomallocation",
                filter=Q(roomallocation__status="Active"),
            )
        ).order_by("room_number")
    )

    total_beds = 0
    total_occupied_beds = 0
    total_available_beds = 0

    for room in rooms:
        _set_room_occupancy(room, room.occupied_beds)

        total_beds += room.total_beds
        total_occupied_beds += room.occupied_beds
        total_available_beds += room.available_beds

    return render(
        request,
        "rooms.html",
        {
            "rooms": rooms,
            "total_rooms": len(rooms),
            "total_beds": total_beds,
            "total_occupied_beds": total_occupied_beds,
            "total_available_beds": total_available_beds,
        },
    )


@staff_member_required
def add_room(request):
    if request.method == "POST":
        form = RoomForm(request.POST)
        if form.is_valid():
            room = form.save()
            messages.success(
                request,
                f"Room {room.room_number} was added successfully.",
            )
            return redirect("room_list")
    else:
        form = RoomForm()

    return render(request, "add_room.html", {"form": form})


@staff_member_required
def edit_room(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            room = get_object_or_404(
                Room.objects.select_for_update(),
                pk=pk,
            )
            form = RoomForm(request.POST, instance=room)
            if form.is_valid():
                room = form.save()
                messages.success(
                    request,
                    f"Room {room.room_number} was updated successfully.",
                )
                return redirect("room_detail", pk=room.pk)
    else:
        room = get_object_or_404(Room, pk=pk)
        form = RoomForm(instance=room)

    return render(
        request,
        "edit_room.html",
        {
            "form": form,
            "room": room,
        },
    )


@staff_member_required
def room_detail(request, pk):
    room = get_object_or_404(Room, pk=pk)
    allocations = list(
        RoomAllocation.objects.filter(room=room, status="Active")
        .select_related("student")
        .order_by("bed_number", "allocation_date")
    )
    allocation_history = list(
        RoomAllocation.objects.filter(room=room)
        .exclude(status=ACTIVE_ALLOCATION_STATUS)
        .select_related("student", "room")
        .order_by("-vacate_date", "-allocation_date", "student__name")
    )
    _set_room_occupancy(room, len(allocations))

    return render(
        request,
        "room_detail.html",
        {
            "room": room,
            "allocations": allocations,
            "allocation_history": allocation_history,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def delete_room(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            room = get_object_or_404(
                Room.objects.select_for_update(),
                pk=pk,
            )
            if RoomAllocation.objects.filter(room=room).exists():
                messages.error(
                    request,
                    f"Room {room.room_number} cannot be deleted because allocation history exists.",
                )
                return redirect("room_detail", pk=room.pk)

            room_number = room.room_number
            room.delete()

        messages.success(
            request,
            f"Room {room_number} was deleted successfully.",
        )
        return redirect("room_list")

    room = get_object_or_404(Room, pk=pk)
    has_allocations = RoomAllocation.objects.filter(room=room).exists()
    return render(
        request,
        "delete_room.html",
        {
            "room": room,
            "has_allocations": has_allocations,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def allocate_student(request):
    if request.method == "POST":
        with transaction.atomic():
            room_id = request.POST.get("room", "")
            if room_id.isdecimal():
                Room.objects.select_for_update().filter(pk=int(room_id)).first()

            student_id = request.POST.get("student", "")
            if student_id.isdecimal():
                Student.objects.select_for_update().filter(
                    pk=int(student_id)
                ).first()

            form = RoomAllocationForm(request.POST)
            if form.is_valid():
                allocation = form.save(commit=False)
                allocation.status = ACTIVE_ALLOCATION_STATUS
                allocation.save()
                messages.success(
                    request,
                    f"{allocation.student.name} was allocated to room "
                    f"{allocation.room.room_number}, bed {allocation.bed_number}.",
                )
                return redirect("room_detail", pk=allocation.room_id)
    else:
        initial = {}
        selected_room_id = request.GET.get("room")
        if selected_room_id:
            initial["room"] = selected_room_id
        form = RoomAllocationForm(initial=initial)

    return render(
        request,
        "allocate_student.html",
        {
            "form": form,
            "has_available_rooms": form.fields["room"].queryset.exists(),
            "has_students": form.fields["student"].queryset.exists(),
        },
    )


@staff_member_required
@require_POST
def vacate_student(request, pk):
    with transaction.atomic():
        allocation = get_object_or_404(
            RoomAllocation.objects.select_for_update().select_related("room", "student"),
            pk=pk,
        )
        if allocation.status != ACTIVE_ALLOCATION_STATUS:
            messages.error(
                request,
                f"{allocation.student.name} is not currently actively allocated "
                "and cannot be vacated again.",
            )
            return redirect("room_detail", pk=allocation.room_id)

        allocation.status = VACATED_ALLOCATION_STATUS
        allocation.vacate_date = timezone.localdate()
        allocation.save(update_fields=["status", "vacate_date"])
        room_id = allocation.room_id
        student_name = allocation.student.name

    messages.success(
        request,
        f"{student_name} was vacated from the room successfully.",
    )
    return redirect("room_detail", pk=room_id)
