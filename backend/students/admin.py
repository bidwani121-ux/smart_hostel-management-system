from django.contrib import admin
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'student_id',
        'name',
        'gender',
        'phone',
        'email',
        'guardian_contact',
        'admission_date',
    )

    search_fields = ('name', 'email', 'phone')
    list_filter = ('gender', 'admission_date')
    ordering = ('student_id',)
