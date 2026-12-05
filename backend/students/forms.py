from django import forms
from .models import Student


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            'name',
            'gender',
            'phone',
            'email',
            'guardian_contact',
            'admission_date',
        ]
