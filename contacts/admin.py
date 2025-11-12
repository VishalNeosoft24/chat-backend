from django.contrib import admin
from .models import Contact

@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('id', 'owner', 'name', 'phone_number', 'contact', 'is_blocked', 'is_muted', 'created_at')
    list_filter = ('is_blocked', 'is_muted', 'created_at', 'owner')
    search_fields = ('owner__username', 'contact__username')
