import base64
import logging
from io import BytesIO

import qrcode
from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from hostel.models import Student

from .forms import StudentForm


logger = logging.getLogger(__name__)


def student_list(request):
    query = request.GET.get("q", "").strip()
    students = Student.objects.all()

    if query:
        students = students.filter(
            Q(name__icontains=query)
            | Q(student_id__icontains=query)
            | Q(phone__icontains=query)
        )

    students = students.order_by("name", "student_id")

    return render(
        request,
        "students/student_list.html",
        {
            "students": students,
            "query": query,
        },
    )


def student_create(request):
    if request.method == "POST":
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            messages.success(request, f"{student.name} was added successfully.")
            return redirect("students:student_list")
    else:
        form = StudentForm()

    return render(
        request,
        "students/student_form.html",
        {"form": form, "is_edit": False},
    )


def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    qr_data_uri = None

    try:
        qr_image = qrcode.make(student.student_id)
        image_buffer = BytesIO()
        qr_image.save(image_buffer, format="PNG")
        encoded_image = base64.b64encode(image_buffer.getvalue()).decode("ascii")
        qr_data_uri = f"data:image/png;base64,{encoded_image}"
    except (OSError, ValueError, qrcode.exceptions.DataOverflowError):
        logger.exception(
            "Unable to generate a QR code for student record %s",
            student.pk,
        )

    return render(
        request,
        "students/student_detail.html",
        {
            "student": student,
            "qr_data_uri": qr_data_uri,
        },
    )


@require_http_methods(["GET", "POST"])
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == "POST":
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            student = form.save()
            messages.success(request, f"{student.name} was updated successfully.")
            return redirect("students:student_list")
    else:
        form = StudentForm(instance=student)

    return render(
        request,
        "students/student_form.html",
        {"form": form, "is_edit": True},
    )


@require_http_methods(["GET", "POST"])
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == "POST":
        student_name = student.name
        try:
            student.delete()
        except ProtectedError:
            messages.error(
                request,
                f"{student_name} cannot be deleted because related records reference this student.",
            )
        else:
            messages.success(request, f"{student_name} was deleted successfully.")

        return redirect("students:student_list")

    return render(
        request,
        "students/student_confirm_delete.html",
        {"student": student},
    )
