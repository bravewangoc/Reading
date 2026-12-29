from django.urls import path

from . import views

app_name = "behavior"

urlpatterns = [
    path("api/reading/progress/", views.api_reading_progress, name="api_reading_progress"),
    path("api/event/", views.api_event, name="api_event"),
]
