from django import forms
from django.db.models import Count, F, Q

from hostel.models import Room, RoomAllocation, Student

ACTIVE_ALLOCATION_STATUS = "Active"
VACATED_ALLOCATION_STATUS = "Vacated"


class RoomForm(forms.ModelForm):
    total_beds = forms.IntegerField(
        label="Total Beds",
        min_value=1,
        error_messages={"min_value": "Total beds must be a positive number."},
        widget=forms.NumberInput(
            attrs={
                "class": "room-form-control",
                "min": 1,
                "placeholder": "Enter total beds",
            }
        ),
    )

    class Meta:
        model = Room
        fields = ["room_number", "room_type", "total_beds"]
        labels = {
            "room_number": "Room Number",
            "room_type": "Room Type",
            "total_beds": "Total Beds",
        }
        error_messages = {
            "room_number": {
                "unique": "A room with this room number already exists.",
            },
        }
        widgets = {
            "room_number": forms.TextInput(
                attrs={
                    "class": "room-form-control",
                    "placeholder": "For example, A-101",
                }
            ),
            "room_type": forms.TextInput(
                attrs={
                    "class": "room-form-control",
                    "placeholder": "For example, Standard",
                }
            ),
        }

    def clean_total_beds(self):
        total_beds = self.cleaned_data["total_beds"]
        if self.instance.pk:
            active_allocations = self.instance.roomallocation_set.filter(
                status="Active"
            ).count()
            if total_beds < active_allocations:
                raise forms.ValidationError(
                    "Capacity cannot be lower than the number of active allocations "
                    f"({active_allocations})."
                )
        return total_beds


class StudentChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, student):
        return f"{student.name} ({student.student_id})"


class RoomChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, room):
        available_beds = max(room.total_beds - room.occupied_beds, 0)
        return (
            f"{room.room_number} ({room.room_type}) - "
            f"{room.total_beds} total, {room.occupied_beds} occupied, "
            f"{available_beds} available"
        )


class RoomAllocationForm(forms.ModelForm):
    student = StudentChoiceField(
        label="Student",
        queryset=Student.objects.none(),
        error_messages={"invalid_choice": "Select an existing student."},
        widget=forms.Select(attrs={"class": "allocation-form-control"}),
    )
    room = RoomChoiceField(
        label="Room",
        queryset=Room.objects.none(),
        error_messages={
            "invalid_choice": "This room is no longer available. Select another room."
        },
        help_text="Room options show total, occupied, and available bed counts.",
        widget=forms.Select(attrs={"class": "allocation-form-control"}),
    )
    bed_number = forms.IntegerField(
        label="Bed Number",
        min_value=1,
        error_messages={"min_value": "Bed number must be a positive number."},
        widget=forms.NumberInput(
            attrs={
                "class": "allocation-form-control",
                "min": 1,
                "placeholder": "Enter bed number",
            }
        ),
    )
    allocation_date = forms.DateField(
        label="Allocation Date",
        widget=forms.DateInput(
            attrs={
                "class": "allocation-form-control",
                "type": "date",
            }
        )
    )

    class Meta:
        model = RoomAllocation
        fields = ["student", "room", "bed_number", "allocation_date"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.order_by("name", "student_id")
        self.fields["room"].queryset = (
            Room.objects.annotate(
                occupied_beds=Count(
                    "roomallocation",
                    filter=Q(roomallocation__status=ACTIVE_ALLOCATION_STATUS),
                )
            )
            .filter(occupied_beds__lt=F("total_beds"))
            .order_by("room_number")
        )

    def clean(self):
        cleaned_data = super().clean()
        student = cleaned_data.get("student")
        room = cleaned_data.get("room")
        bed_number = cleaned_data.get("bed_number")

        if student and RoomAllocation.objects.filter(
            student=student,
            status=ACTIVE_ALLOCATION_STATUS,
        ).exists():
            self.add_error(
                "student",
                "This student already has an active room allocation.",
            )

        if room:
            active_allocations = RoomAllocation.objects.filter(
                room=room,
                status=ACTIVE_ALLOCATION_STATUS,
            )
            occupied_beds = active_allocations.count()

            if occupied_beds >= room.total_beds:
                self.add_error(
                    "room",
                    "This room no longer has available bed capacity.",
                )

            if bed_number is not None:
                if bed_number > room.total_beds:
                    self.add_error(
                        "bed_number",
                        "Bed number cannot exceed this room's total beds.",
                    )
                elif active_allocations.filter(bed_number=bed_number).exists():
                    self.add_error(
                        "bed_number",
                        "This bed already has an active allocation in the selected room.",
                    )

        return cleaned_data
