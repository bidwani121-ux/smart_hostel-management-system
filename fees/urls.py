from django.urls import path

from . import views

app_name = "fees"

urlpatterns = [
    path("", views.fee_list, name="fee_list"),
    path("add/", views.add_fee_payment, name="add_fee_payment"),
    path("<int:pk>/edit/", views.fee_edit, name="fee_edit"),
    path("<int:pk>/delete/", views.fee_delete, name="fee_delete"),
    path("<int:pk>/", views.fee_detail, name="fee_detail"),
]