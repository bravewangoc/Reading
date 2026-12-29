from django.urls import path

from . import views

app_name = "library"

urlpatterns = [
    path("", views.home, name="home"),
    path("books/", views.book_list, name="book_list"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/open/", views.book_open, name="book_open"),
    path("books/<int:pk>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("books/<int:pk>/rate/", views.rate_book, name="rate_book"),
    path("books/<int:pk>/read/", views.read_book, name="read_book"),
    path("shelf/", views.my_shelf, name="shelf"),
    path("recommendations/", views.recommendations, name="recommendations"),
]
