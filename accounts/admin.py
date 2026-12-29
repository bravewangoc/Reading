from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "nickname", "role", "is_staff", "is_active", "date_joined")
    list_filter = ("role", "is_staff", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("阅读画像", {"fields": ("role", "nickname", "preferred_categories")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("阅读画像", {"fields": ("role", "nickname")}),
    )
