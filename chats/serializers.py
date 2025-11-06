from rest_framework import serializers
from .models import Chat, Message
from users.models import User
from chats.models import MessageStatus

class UserMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'profile_picture_url']

class ChatSerializer(serializers.ModelSerializer):
    participants = UserMiniSerializer(many=True, read_only=True)
    participant_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=User.objects.all(), write_only=True, source="participants"
    )

    class Meta:
        model = Chat
        fields = ['id', 'name', 'type', 'participants', 'participant_ids', 'created_at']

class MessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer(read_only=True)

    class Meta:
        model = Message
        fields = ['id', 'sender', 'content', 'message_type', 'created_at', 'image']
        read_only_fields = ['id', 'chat', 'sender', 'created_at']


class MessageStatusSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField()

    class Meta:
        model = MessageStatus
        fields = ['id', 'message', 'user', 'status', 'updated_at']
