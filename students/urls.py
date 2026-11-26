from django.urls import path
from django.views.generic import RedirectView

urlpatterns = [
    path(
        "",
        RedirectView.as_view(url="/admin/hostel/student/", permanent=False),
        name="index",
    ),
]