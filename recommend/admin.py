from django.contrib import admin

from .models import RecommendationLog


@admin.register(RecommendationLog)
class RecommendationLogAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "algorithm", "score", "reason", "created_at")
    list_filter = ("algorithm",)
    search_fields = ("user__username", "book__title")
