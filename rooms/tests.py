from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from hostel.models import Room, RoomAllocation, Student


class RoomListTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="room-manager",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

    def create_student(self, student_id):
        return Student.objects.create(
            student_id=student_id,
            name=f"Student {student_id}",
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )

    def allocate(self, room, student_id, status="Active"):
        RoomAllocation.objects.create(
            student=self.create_student(student_id),
            room=room,
            bed_number=1,
            allocation_date="2026-01-01",
            status=status,
        )

    def test_room_list_displays_rooms_and_calculated_summary(self):
        room_one = Room.objects.create(
            room_number="A-101",
            room_type="Standard",
            total_beds=4,
        )
        room_two = Room.objects.create(
            room_number="B-201",
            room_type="Single",
            total_beds=3,
        )
        self.allocate(room_one, "STU001")
        self.allocate(room_one, "STU002")
        self.allocate(room_one, "STU003", status="Vacated")
        self.allocate(room_two, "STU004")

        response = self.client.get(reverse("room_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_rooms"], 2)
        self.assertEqual(response.context["total_beds"], 7)
        self.assertEqual(response.context["total_occupied_beds"], 3)
        self.assertEqual(response.context["total_available_beds"], 4)
        first_room, second_room = response.context["rooms"]
        self.assertEqual(
            (
                first_room.occupied_beds,
                first_room.available_beds,
                first_room.occupancy_percentage,
                first_room.occupancy_status,
            ),
            (2, 2, 50, "Occupied"),
        )
        self.assertEqual(
            (
                second_room.occupied_beds,
                second_room.available_beds,
                second_room.occupancy_percentage,
                second_room.occupancy_status,
            ),
            (1, 2, 33, "Occupied"),
        )
        self.assertContains(response, "A-101")
        self.assertContains(response, "B-201")
        self.assertContains(response, "Add room")
        self.assertNotContains(response, "Alex Morgan")
        self.assertContains(response, reverse("room_detail", args=[room_one.pk]))
        self.assertContains(response, reverse("delete_room", args=[room_one.pk]))

    def test_room_list_shows_empty_state_when_no_rooms_exist(self):
        response = self.client.get(reverse("room_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No rooms yet")
        self.assertEqual(response.context["total_rooms"], 0)
        self.assertEqual(response.context["total_beds"], 0)
        self.assertEqual(response.context["total_occupied_beds"], 0)
        self.assertEqual(response.context["total_available_beds"], 0)

    def test_room_list_never_shows_negative_available_beds(self):
        room = Room.objects.create(
            room_number="A-102",
            room_type="Standard",
            total_beds=1,
        )
        self.allocate(room, "STU005")
        self.allocate(room, "STU006")

        response = self.client.get(reverse("room_list"))

        listed_room = response.context["rooms"][0]
        self.assertEqual(listed_room.available_beds, 0)
        self.assertEqual(listed_room.occupancy_status, "Over capacity")
        self.assertEqual(response.context["total_available_beds"], 0)

    def test_room_summary_refreshes_after_room_and_allocation_changes(self):
        response = self.client.post(
            reverse("add_room"),
            {
                "room_number": "A-103",
                "room_type": "Standard",
                "total_beds": "4",
            },
            follow=True,
        )
        self.assertEqual(response.context["total_rooms"], 1)
        self.assertEqual(response.context["total_beds"], 4)
        self.assertEqual(response.context["total_occupied_beds"], 0)
        self.assertEqual(response.context["total_available_beds"], 4)
        room = Room.objects.get(room_number="A-103")

        self.client.post(
            reverse("edit_room", args=[room.pk]),
            {
                "room_number": room.room_number,
                "room_type": room.room_type,
                "total_beds": "5",
            },
        )
        student = self.create_student("STU007")
        response = self.client.get(reverse("room_list"))
        self.assertEqual(response.context["total_beds"], 5)

        self.client.post(
            reverse("allocate_student"),
            {
                "student": student.pk,
                "room": room.pk,
                "bed_number": "1",
                "allocation_date": "2026-03-01",
            },
        )
        response = self.client.get(reverse("room_list"))
        self.assertEqual(response.context["total_occupied_beds"], 1)
        self.assertEqual(response.context["total_available_beds"], 4)

        allocation = RoomAllocation.objects.get(student=student, room=room)
        self.client.post(reverse("vacate_student", args=[allocation.pk]))
        response = self.client.get(reverse("room_list"))
        self.assertEqual(response.context["total_occupied_beds"], 0)
        self.assertEqual(response.context["total_available_beds"], 5)

    def test_room_list_requires_staff_authentication(self):
        self.client.logout()
        anonymous_response = self.client.get(reverse("room_list"))
        self.assertEqual(anonymous_response.status_code, 302)

        user = get_user_model().objects.create_user(
            username="room-viewer",
            password="test-password",
        )
        self.client.force_login(user)
        non_staff_response = self.client.get(reverse("room_list"))
        self.assertEqual(non_staff_response.status_code, 302)


class AddRoomTests(TestCase):
    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="room-creator",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.staff_user)

    def room_data(self, **overrides):
        data = {
            "room_number": "C-301",
            "room_type": "Standard",
            "total_beds": "4",
        }
        data.update(overrides)
        return data

    def test_staff_can_access_add_room_form(self):
        response = self.client.get(reverse("add_room"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Room Number")
        self.assertContains(response, "Room Type")
        self.assertContains(response, "Total Beds")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_non_staff_user_cannot_add_room(self):
        user = get_user_model().objects.create_user(
            username="room-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        get_response = self.client.get(reverse("add_room"))
        post_response = self.client.post(reverse("add_room"), self.room_data())

        self.assertEqual(get_response.status_code, 302)
        self.assertEqual(post_response.status_code, 302)
        self.assertFalse(Room.objects.filter(room_number="C-301").exists())

    def test_valid_room_is_saved_and_redirects_to_room_list(self):
        response = self.client.post(
            reverse("add_room"),
            self.room_data(),
            follow=True,
        )

        self.assertRedirects(response, reverse("room_list"))
        room = Room.objects.get(room_number="C-301")
        self.assertEqual(room.room_type, "Standard")
        self.assertEqual(room.total_beds, 4)
        self.assertContains(response, "Room C-301 was added successfully.")

    def test_duplicate_room_number_is_rejected(self):
        Room.objects.create(
            room_number="C-301",
            room_type="Existing",
            total_beds=2,
        )

        response = self.client.post(reverse("add_room"), self.room_data())

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "A room with this room number already exists.",
        )
        self.assertEqual(Room.objects.filter(room_number="C-301").count(), 1)

    def test_required_fields_cannot_be_empty(self):
        response = self.client.post(reverse("add_room"), {})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.context["form"].errors),
            {"room_number", "room_type", "total_beds"},
        )

    def test_non_positive_bed_capacity_is_rejected(self):
        for bed_count in ("0", "-1"):
            with self.subTest(bed_count=bed_count):
                room_number = f"C-{bed_count}"
                response = self.client.post(
                    reverse("add_room"),
                    self.room_data(room_number=room_number, total_beds=bed_count),
                )

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Total beds must be a positive number.")
                self.assertFalse(Room.objects.filter(room_number=room_number).exists())


class RoomDetailTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="room-detail-manager",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)
        self.room = Room.objects.create(
            room_number="D-401",
            room_type="Deluxe",
            total_beds=4,
        )

    def create_allocation(self, student_id, name, bed_number, status="Active"):
        student = Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )
        return RoomAllocation.objects.create(
            student=student,
            room=self.room,
            bed_number=bed_number,
            allocation_date="2026-01-08",
            status=status,
        )

    def test_staff_can_access_existing_room_details(self):
        response = self.client.get(
            reverse("room_detail", args=[self.room.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "D-401")
        self.assertContains(response, "Deluxe")
        self.assertContains(response, "Total Beds")
        self.assertContains(response, "Back to Rooms")
        self.assertContains(response, reverse("delete_room", args=[self.room.pk]))

    def test_non_staff_user_cannot_access_room_details(self):
        user = get_user_model().objects.create_user(
            username="room-detail-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get(
            reverse("room_detail", args=[self.room.pk])
        )

        self.assertEqual(response.status_code, 302)

    def test_invalid_room_id_returns_404(self):
        response = self.client.get(reverse("room_detail", args=[99999]))

        self.assertEqual(response.status_code, 404)

    def test_occupied_and_available_bed_counts_use_active_allocations(self):
        self.create_allocation("STU101", "Active Student", 1)
        self.create_allocation(
            "STU102",
            "Former Student",
            2,
            status="Vacated",
        )

        response = self.client.get(
            reverse("room_detail", args=[self.room.pk])
        )

        self.assertEqual(response.status_code, 200)
        room = response.context["room"]
        self.assertEqual(room.occupied_beds, 1)
        self.assertEqual(room.available_beds, 3)
        self.assertEqual(room.occupancy_percentage, 25)
        self.assertEqual(room.occupancy_status, "Occupied")
        self.assertContains(response, "Occupied Beds")
        self.assertContains(response, "Available Beds")
        self.assertContains(response, "25%")

    def test_active_allocation_displays_student_and_bed_information(self):
        active_allocation = self.create_allocation("STU201", "Current Student", 3)
        self.create_allocation(
            "STU202",
            "Former Student",
            4,
            status="Vacated",
        )

        response = self.client.get(
            reverse("room_detail", args=[self.room.pk])
        )

        self.assertContains(response, "Current Student")
        self.assertContains(response, "STU201")
        self.assertContains(response, "<td>3</td>", html=True)
        self.assertContains(
            response,
            reverse("vacate_student", args=[active_allocation.pk]),
        )
        self.assertContains(response, "confirm('Vacate this student from the room?');")
        self.assertContains(response, "Jan 8, 2026")
        self.assertContains(response, "Former Student")
        self.assertContains(response, "Allocation History")
        self.assertEqual(len(response.context["allocation_history"]), 1)

    def test_empty_state_shows_when_room_has_no_active_allocations(self):
        self.create_allocation(
            "STU301",
            "Former Student",
            1,
            status="Vacated",
        )

        response = self.client.get(
            reverse("room_detail", args=[self.room.pk])
        )

        self.assertContains(
            response,
            "No students are currently allocated to this room.",
        )
        self.assertContains(response, "Former Student")
        self.assertEqual(response.context["allocations"], [])
        self.assertEqual(len(response.context["allocation_history"]), 1)
        self.assertEqual(response.context["room"].occupied_beds, 0)


class EditRoomTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="room-editor",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)
        self.room = Room.objects.create(
            room_number="E-501",
            room_type="Standard",
            total_beds=4,
        )

    def room_data(self, **overrides):
        data = {
            "room_number": self.room.room_number,
            "room_type": self.room.room_type,
            "total_beds": str(self.room.total_beds),
        }
        data.update(overrides)
        return data

    def create_allocation(self, student_id, status="Active"):
        student = Student.objects.create(
            student_id=student_id,
            name=f"Student {student_id}",
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )
        return RoomAllocation.objects.create(
            student=student,
            room=self.room,
            bed_number=1,
            allocation_date="2026-01-01",
            status=status,
        )

    def test_staff_can_access_edit_page_with_current_values_prefilled(self):
        response = self.client.get(reverse("edit_room", args=[self.room.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="E-501"')
        self.assertContains(response, 'value="Standard"')
        self.assertContains(response, 'value="4"')
        self.assertContains(response, "Cancel")

    def test_non_staff_user_cannot_edit_room(self):
        user = get_user_model().objects.create_user(
            username="room-editor-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        get_response = self.client.get(reverse("edit_room", args=[self.room.pk]))
        post_response = self.client.post(
            reverse("edit_room", args=[self.room.pk]),
            self.room_data(room_number="E-Updated"),
        )

        self.assertEqual(get_response.status_code, 302)
        self.assertEqual(post_response.status_code, 302)
        self.room.refresh_from_db()
        self.assertEqual(self.room.room_number, "E-501")

    def test_valid_edit_updates_existing_room_and_redirects_to_details(self):
        response = self.client.post(
            reverse("edit_room", args=[self.room.pk]),
            self.room_data(
                room_number="E-Updated",
                room_type="Deluxe",
                total_beds="5",
            ),
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("room_detail", args=[self.room.pk]),
        )
        self.room.refresh_from_db()
        self.assertEqual(self.room.room_number, "E-Updated")
        self.assertEqual(self.room.room_type, "Deluxe")
        self.assertEqual(self.room.total_beds, 5)
        self.assertContains(response, "Room E-Updated was updated successfully.")

    def test_duplicate_room_number_is_rejected(self):
        Room.objects.create(
            room_number="E-502",
            room_type="Single",
            total_beds=1,
        )

        response = self.client.post(
            reverse("edit_room", args=[self.room.pk]),
            self.room_data(room_number="E-502"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A room with this room number already exists.")
        self.room.refresh_from_db()
        self.assertEqual(self.room.room_number, "E-501")

    def test_zero_and_negative_bed_capacity_are_rejected(self):
        for bed_count in ("0", "-1"):
            with self.subTest(bed_count=bed_count):
                response = self.client.post(
                    reverse("edit_room", args=[self.room.pk]),
                    self.room_data(total_beds=bed_count),
                )

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Total beds must be a positive number.")
                self.room.refresh_from_db()
                self.assertEqual(self.room.total_beds, 4)

    def test_capacity_cannot_be_reduced_below_active_allocations(self):
        self.create_allocation("STU401")
        self.create_allocation("STU402")
        self.create_allocation("STU403", status="Vacated")

        response = self.client.post(
            reverse("edit_room", args=[self.room.pk]),
            self.room_data(total_beds="1"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Capacity cannot be lower than the number of active allocations (2).",
        )
        self.room.refresh_from_db()
        self.assertEqual(self.room.total_beds, 4)

    def test_edit_preserves_existing_allocations(self):
        self.create_allocation("STU501")
        self.create_allocation("STU502", status="Vacated")
        allocations_before = list(
            RoomAllocation.objects.filter(room=self.room)
            .order_by("pk")
            .values_list(
                "pk",
                "student_id",
                "room_id",
                "bed_number",
                "allocation_date",
                "vacate_date",
                "status",
            )
        )

        response = self.client.post(
            reverse("edit_room", args=[self.room.pk]),
            self.room_data(
                room_number="E-Updated",
                room_type="Deluxe",
                total_beds="5",
            ),
        )

        self.assertEqual(response.status_code, 302)
        allocations_after = list(
            RoomAllocation.objects.filter(room=self.room)
            .order_by("pk")
            .values_list(
                "pk",
                "student_id",
                "room_id",
                "bed_number",
                "allocation_date",
                "vacate_date",
                "status",
            )
        )
        self.assertEqual(allocations_after, allocations_before)
        self.assertEqual(Room.objects.get(pk=self.room.pk).room_number, "E-Updated")

    def test_invalid_room_id_returns_404(self):
        response = self.client.get(reverse("edit_room", args=[99999]))

        self.assertEqual(response.status_code, 404)


class DeleteRoomTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="room-deleter",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)
        self.room = Room.objects.create(
            room_number="F-601",
            room_type="Standard",
            total_beds=4,
        )

    def delete_url(self, room=None):
        return reverse("delete_room", args=[(room or self.room).pk])

    def create_allocation(self, student_id, status):
        student = Student.objects.create(
            student_id=student_id,
            name=f"Student {student_id}",
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )
        return RoomAllocation.objects.create(
            student=student,
            room=self.room,
            bed_number=1,
            allocation_date="2026-01-01",
            vacate_date="2026-02-01" if status != "Active" else None,
            status=status,
        )

    def test_staff_can_access_confirmation_page(self):
        response = self.client.get(self.delete_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "F-601")
        self.assertContains(response, "Standard")
        self.assertContains(response, "4")
        self.assertContains(response, "Deletion is permanent")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_non_staff_user_cannot_delete_room(self):
        user = get_user_model().objects.create_user(
            username="room-delete-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        get_response = self.client.get(self.delete_url())
        post_response = self.client.post(self.delete_url())

        self.assertEqual(get_response.status_code, 302)
        self.assertEqual(post_response.status_code, 302)
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_get_request_displays_confirmation_without_deleting_room(self):
        response = self.client.get(self.delete_url())

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_post_deletes_room_without_allocations(self):
        response = self.client.post(self.delete_url(), follow=True)

        self.assertRedirects(response, reverse("room_list"))
        self.assertFalse(Room.objects.filter(pk=self.room.pk).exists())
        self.assertContains(response, "Room F-601 was deleted successfully.")

    def test_active_allocation_blocks_deletion_and_preserves_records(self):
        allocation = self.create_allocation("STU601", "Active")

        response = self.client.post(self.delete_url(), follow=True)

        self.assertRedirects(
            response,
            reverse("room_detail", args=[self.room.pk]),
        )
        self.assertContains(
            response,
            "Room F-601 cannot be deleted because allocation history exists.",
        )
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())
        self.assertTrue(RoomAllocation.objects.filter(pk=allocation.pk).exists())

    def test_historical_allocation_blocks_deletion_and_preserves_records(self):
        allocations = [
            self.create_allocation("STU602", "Vacated"),
            self.create_allocation("STU603", "Inactive"),
        ]
        original_allocations = list(
            RoomAllocation.objects.filter(room=self.room)
            .order_by("pk")
            .values_list("pk", "student_id", "room_id", "status")
        )

        response = self.client.post(self.delete_url(), follow=True)

        self.assertRedirects(
            response,
            reverse("room_detail", args=[self.room.pk]),
        )
        self.assertContains(
            response,
            "Room F-601 cannot be deleted because allocation history exists.",
        )
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())
        self.assertEqual(
            RoomAllocation.objects.filter(pk__in=[item.pk for item in allocations]).count(),
            2,
        )
        self.assertEqual(
            list(
                RoomAllocation.objects.filter(room=self.room)
                .order_by("pk")
                .values_list("pk", "student_id", "room_id", "status")
            ),
            original_allocations,
        )

    def test_invalid_room_id_returns_404(self):
        self.assertEqual(
            self.client.get(reverse("delete_room", args=[99999])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("delete_room", args=[99999])).status_code,
            404,
        )


class AllocateStudentTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="allocation-manager",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)

    def create_room(self, room_number="A-701", total_beds=2):
        return Room.objects.create(
            room_number=room_number,
            room_type="Standard",
            total_beds=total_beds,
        )

    def create_student(self, student_id="STU701", name="Taylor Student"):
        return Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )

    def create_allocation(self, student, room, bed_number, status="Active"):
        return RoomAllocation.objects.create(
            student=student,
            room=room,
            bed_number=bed_number,
            allocation_date="2026-01-01",
            status=status,
        )

    def allocation_data(self, student_obj, room_obj, bed_number=1, **overrides):
        data = {
            "student": str(student_obj.pk),
            "room": str(room_obj.pk),
            "bed_number": str(bed_number),
            "allocation_date": "2026-03-10",
        }
        data.update(overrides)
        return data

    def test_staff_can_access_form_with_existing_students_and_available_rooms(self):
        student = self.create_student()
        room = self.create_room()

        response = self.client.get(reverse("allocate_student"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["has_available_rooms"])
        self.assertTrue(response.context["has_students"])
        self.assertContains(response, f"{student.name} ({student.student_id})")
        self.assertContains(
            response,
            f"{room.room_number} ({room.room_type}) - 2 total, 0 occupied, 2 available",
        )
        self.assertContains(response, "Allocation Date")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_non_staff_users_cannot_allocate_students(self):
        student = self.create_student()
        room = self.create_room()
        user = get_user_model().objects.create_user(
            username="allocation-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        get_response = self.client.get(reverse("allocate_student"))
        post_response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(student, room),
        )

        self.assertEqual(get_response.status_code, 302)
        self.assertEqual(post_response.status_code, 302)
        self.assertEqual(RoomAllocation.objects.count(), 0)

    def test_valid_allocation_is_saved_and_updates_room_counts(self):
        student = self.create_student()
        room = self.create_room()

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(student, room, bed_number=2),
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("room_detail", args=[room.pk]),
        )
        allocation = RoomAllocation.objects.get()
        self.assertEqual(allocation.student, student)
        self.assertEqual(allocation.room, room)
        self.assertEqual(allocation.bed_number, 2)
        self.assertEqual(str(allocation.allocation_date), "2026-03-10")
        self.assertEqual(allocation.status, "Active")
        self.assertContains(response, "Taylor Student was allocated to room A-701, bed 2.")
        self.assertEqual(response.context["room"].occupied_beds, 1)
        self.assertEqual(response.context["room"].available_beds, 1)

    def test_bed_number_outside_room_capacity_is_rejected(self):
        student = self.create_student()
        room = self.create_room(total_beds=2)

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(student, room, bed_number=3),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Bed number cannot exceed this room's total beds.",
            response.context["form"].errors["bed_number"],
        )
        self.assertEqual(RoomAllocation.objects.count(), 0)

    def test_already_occupied_bed_is_rejected(self):
        existing_student = self.create_student("STU702", "Existing Student")
        new_student = self.create_student("STU703", "New Student")
        room = self.create_room()
        self.create_allocation(existing_student, room, bed_number=1)

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(new_student, room, bed_number=1),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This bed already has an active allocation in the selected room.",
        )
        self.assertEqual(RoomAllocation.objects.count(), 1)

    def test_student_with_existing_active_allocation_is_rejected(self):
        student = self.create_student("STU704", "Already Housed")
        first_room = self.create_room()
        second_room = self.create_room("B-701")
        self.create_allocation(student, first_room, bed_number=1)

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(student, second_room),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This student already has an active room allocation.",
        )
        self.assertEqual(RoomAllocation.objects.count(), 1)

    def test_room_capacity_cannot_be_exceeded(self):
        existing_student = self.create_student("STU705", "Existing Resident")
        new_student = self.create_student("STU706", "New Resident")
        room = self.create_room(total_beds=1)
        self.create_allocation(existing_student, room, bed_number=1)

        response = self.client.get(reverse("allocate_student"))
        self.assertFalse(response.context["has_available_rooms"])

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(new_student, room, bed_number=1),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This room is no longer available. Select another room.",
        )
        self.assertEqual(RoomAllocation.objects.count(), 1)

    def test_invalid_student_and_room_ids_are_rejected_without_saving(self):
        student = self.create_student()
        room = self.create_room()

        invalid_submissions = (
            (self.allocation_data(student, room, student="99999"), "student"),
            (self.allocation_data(student, room, room="99999"), "room"),
        )
        for data, field in invalid_submissions:
            with self.subTest(data=data):
                response = self.client.post(reverse("allocate_student"), data)

                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(RoomAllocation.objects.count(), 0)

    def test_failed_allocation_does_not_create_a_record(self):
        student = self.create_student()
        room = self.create_room()

        response = self.client.post(
            reverse("allocate_student"),
            self.allocation_data(student, room, allocation_date=""),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("allocation_date", response.context["form"].errors)
        self.assertEqual(RoomAllocation.objects.count(), 0)


class VacateStudentTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="vacate-manager",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(user)
        self.room = Room.objects.create(
            room_number="V-801",
            room_type="Standard",
            total_beds=3,
        )

    def create_allocation(self, student_id, name, bed_number, status="Active"):
        student = Student.objects.create(
            student_id=student_id,
            name=name,
            gender="Other",
            phone="5550100",
            email=f"{student_id.lower()}@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )
        return RoomAllocation.objects.create(
            student=student,
            room=self.room,
            bed_number=bed_number,
            allocation_date="2026-02-10",
            vacate_date="2026-03-01" if status != "Active" else None,
            status=status,
        )

    def vacate_url(self, allocation):
        return reverse("vacate_student", args=[allocation.pk])

    def test_staff_can_vacate_an_active_allocation(self):
        allocation = self.create_allocation("STU801", "Current Resident", 1)

        response = self.client.post(self.vacate_url(allocation), follow=True)

        self.assertRedirects(
            response,
            reverse("room_detail", args=[self.room.pk]),
        )
        allocation.refresh_from_db()
        self.assertEqual(allocation.status, "Vacated")
        self.assertEqual(allocation.vacate_date, timezone.localdate())
        self.assertContains(response, "Current Resident was vacated from the room successfully.")

    def test_non_staff_users_cannot_vacate_allocations(self):
        allocation = self.create_allocation("STU802", "Protected Resident", 1)
        user = get_user_model().objects.create_user(
            username="vacate-viewer",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.post(self.vacate_url(allocation))

        self.assertEqual(response.status_code, 302)
        allocation.refresh_from_db()
        self.assertEqual(allocation.status, "Active")
        self.assertIsNone(allocation.vacate_date)

    def test_get_request_does_not_change_allocation_status(self):
        allocation = self.create_allocation("STU803", "GET Resident", 1)

        response = self.client.get(self.vacate_url(allocation))

        self.assertEqual(response.status_code, 405)
        allocation.refresh_from_db()
        self.assertEqual(allocation.status, "Active")
        self.assertIsNone(allocation.vacate_date)

    def test_vacating_preserves_student_room_bed_and_allocation_date(self):
        allocation = self.create_allocation("STU804", "Preserved Resident", 2)
        allocation.refresh_from_db()
        original_values = (
            allocation.student_id,
            allocation.room_id,
            allocation.bed_number,
            allocation.allocation_date,
        )

        self.client.post(self.vacate_url(allocation))

        allocation.refresh_from_db()
        self.assertEqual(
            (
                allocation.student_id,
                allocation.room_id,
                allocation.bed_number,
                allocation.allocation_date,
            ),
            original_values,
        )
        self.assertEqual(allocation.status, "Vacated")
        self.assertEqual(allocation.vacate_date, timezone.localdate())

    def test_vacated_allocation_remains_visible_in_room_history(self):
        allocation = self.create_allocation("STU805", "History Resident", 1)
        self.client.post(self.vacate_url(allocation))

        response = self.client.get(reverse("room_detail", args=[self.room.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["allocations"], [])
        self.assertEqual(len(response.context["allocation_history"]), 1)
        self.assertContains(response, "History Resident")
        self.assertContains(response, "V-801")
        self.assertContains(response, "Vacated")
        self.assertContains(response, timezone.localdate().strftime("%b"))

    def test_already_vacated_allocation_cannot_be_vacated_again(self):
        allocation = self.create_allocation(
            "STU806",
            "Former Resident",
            1,
            status="Vacated",
        )
        allocation.refresh_from_db()
        original_vacate_date = allocation.vacate_date

        response = self.client.post(
            self.vacate_url(allocation),
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("room_detail", args=[self.room.pk]),
        )
        self.assertContains(
            response,
            "Former Resident is not currently actively allocated and cannot be vacated again.",
        )
        allocation.refresh_from_db()
        self.assertEqual(allocation.status, "Vacated")
        self.assertEqual(allocation.vacate_date, original_vacate_date)

    def test_vacating_one_allocation_preserves_others_and_increases_availability(self):
        first = self.create_allocation("STU807", "Leaving Resident", 1)
        second = self.create_allocation("STU808", "Remaining Resident", 2)

        response = self.client.post(
            self.vacate_url(first),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["room"].occupied_beds, 1)
        self.assertEqual(response.context["room"].available_beds, 2)
        self.assertEqual(response.context["allocations"], [second])
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.status, "Vacated")
        self.assertEqual(second.status, "Active")
        self.assertIsNone(second.vacate_date)

    def test_invalid_allocation_id_returns_404(self):
        response = self.client.post(
            reverse("vacate_student", args=[99999])
        )

        self.assertEqual(response.status_code, 404)


class RoomCsrfTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="csrf-room-manager",
            password="test-password",
            is_staff=True,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(user)
        self.room = Room.objects.create(
            room_number="CSRF-1",
            room_type="Standard",
            total_beds=2,
        )
        self.student = Student.objects.create(
            student_id="CSRF001",
            name="CSRF Student",
            gender="Other",
            phone="5550100",
            email="csrf001@example.com",
            guardian_contact="5550101",
            admission_date="2026-01-01",
        )
        self.allocation = RoomAllocation.objects.create(
            student=self.student,
            room=self.room,
            bed_number=1,
            allocation_date="2026-01-01",
            status="Active",
        )

    def test_csrf_rejects_all_room_mutations_without_a_token(self):
        requests = (
            (
                reverse("add_room"),
                {
                    "room_number": "CSRF-2",
                    "room_type": "Standard",
                    "total_beds": "2",
                },
            ),
            (
                reverse("edit_room", args=[self.room.pk]),
                {
                    "room_number": self.room.room_number,
                    "room_type": self.room.room_type,
                    "total_beds": "3",
                },
            ),
            (reverse("delete_room", args=[self.room.pk]), {}),
            (
                reverse("allocate_student"),
                {
                    "student": self.student.pk,
                    "room": self.room.pk,
                    "bed_number": "2",
                    "allocation_date": "2026-03-01",
                },
            ),
            (reverse("vacate_student", args=[self.allocation.pk]), {}),
        )

        for url, data in requests:
            with self.subTest(url=url):
                response = self.client.post(url, data)
                self.assertEqual(response.status_code, 403)

        self.room.refresh_from_db()
        self.allocation.refresh_from_db()
        self.assertEqual(self.room.total_beds, 2)
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())
        self.assertEqual(RoomAllocation.objects.count(), 1)
        self.assertEqual(self.allocation.status, "Active")
