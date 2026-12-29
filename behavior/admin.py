from django.contrib import admin

from .models import Favorite, Rating, ReadingEvent, ReadingSession


@admin.register(ReadingEvent)
class ReadingEventAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "event_type", "duration_seconds", "progress", "created_at")
    list_filter = ("event_type",)
    search_fields = ("user__username", "book__title")
    date_hierarchy = "created_at"


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "score", "updated_at")
    list_filter = ("score",)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "created_at")


@admin.register(ReadingSession)
class ReadingSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "duration_seconds", "progress", "finished", "last_active")
    list_filter = ("finished",)
