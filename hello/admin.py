from django.contrib import admin

from .models import AppUser


@admin.register(AppUser)
class AppUserAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "email", "is_active", "created_at")
    search_fields = ("username", "email")
