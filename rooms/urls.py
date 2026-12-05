from django.urls import path

from . import views

urlpatterns = [
    path("add/", views.add_room, name="add_room"),
    path("allocate/", views.allocate_student, name="allocate_student"),
    path("<int:pk>/edit/", views.edit_room, name="edit_room"),
    path("<int:pk>/delete/", views.delete_room, name="delete_room"),
    path("allocations/<int:pk>/vacate/", views.vacate_student, name="vacate_student"),
    path("<int:pk>/", views.room_detail, name="room_detail"),
    path("", views.room_list, name="room_list"),
]