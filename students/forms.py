from django import forms

from hostel.models import Student


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            "student_id",
            "name",
            "gender",
            "phone",
            "email",
            "guardian_contact",
            "admission_date",
        ]
        widgets = {
            "student_id": forms.TextInput(
                attrs={
                    "class": "student-form-control",
                    "placeholder": "Enter student ID",
                }
            ),
            "name": forms.TextInput(
                attrs={
                    "class": "student-form-control",
                    "autocomplete": "name",
                }
            ),
            "gender": forms.TextInput(
                attrs={
                    "class": "student-form-control",
                    "placeholder": "Enter gender",
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": "student-form-control",
                    "type": "tel",
                    "autocomplete": "tel",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "student-form-control",
                    "autocomplete": "email",
                }
            ),
            "guardian_contact": forms.TextInput(
                attrs={
                    "class": "student-form-control",
                    "type": "tel",
                }
            ),
            "admission_date": forms.DateInput(
                attrs={
                    "class": "student-form-control",
                    "type": "date",
                },
                format="%Y-%m-%d",
            ),
        }
