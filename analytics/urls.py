from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/overview/", views.api_overview, name="api_overview"),
    path("api/categories/", views.api_categories, name="api_categories"),
    path("api/trend/", views.api_trend, name="api_trend"),
    path("api/hourly/", views.api_hourly, name="api_hourly"),
    path("api/completion/", views.api_completion, name="api_completion"),
    path("api/clusters/", views.api_clusters, name="api_clusters"),
]
