from django.contrib import admin
from .models import Chat, Message, MessageStatus

@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ('id', 'chat_type', 'name', 'created_at')
    list_filter = ('chat_type', 'created_at')
    search_fields = ('name',)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'content', 'chat', 'sender', 'message_type', 'created_at')
    list_filter = ('message_type', 'created_at')
    search_fields = ('sender__username', 'chat__name', 'content')

@admin.register(MessageStatus)
class MessageStatusAdmin(admin.ModelAdmin):
    list_display = ('id', 'message', 'user', 'status', 'updated_at')
    list_filter = ('status',)
    search_fields = ('user__username', 'message__content')
