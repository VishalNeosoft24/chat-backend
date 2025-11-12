from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('id', 'username', 'email', 'display_name', 'phone_number', 'is_active', 'last_seen', 'profile_picture_url')
    list_filter = ('is_active', 'is_staff')
    search_fields = ('username', 'email')
