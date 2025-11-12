from rest_framework import serializers
from .models import Chat, Message
from users.models import User
from chats.models import MessageStatus
from contacts.models import Contact

# class UserMiniSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = User
#         fields = ['id', 'username', 'profile_picture_url']

# class ChatSerializer(serializers.ModelSerializer):
#     participants = UserMiniSerializer(many=True, read_only=True)
#     participant_ids = serializers.PrimaryKeyRelatedField(
#         many=True, queryset=User.objects.all(), write_only=True, source="participants"
#     )

#     class Meta:
#         model = Chat
#         fields = ['id', 'name', 'chat_type', 'participants', 'participant_ids', 'created_at']

class UserMiniSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'profile_picture_url', 'display_name', 'phone_number']

    def get_display_name(self, obj: User):
        """
        Return display name visible to the requesting user:
        - Saved contact name if viewer saved this user
        - Else phone number
        - Else username
        """
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return obj.phone_number or obj.username

        viewer = request.user

        # Try to match by 'contact' first (most accurate)
        contact = Contact.objects.filter(owner=viewer, contact=obj).first()
        if contact:
            return contact.name or (obj.phone_number or obj.username)

        # If contact not linked by FK, try matching by number
        contact_by_number = None
        if obj.phone_number:
            contact_by_number = Contact.objects.filter(
                owner=viewer, phone_number=obj.phone_number
            ).first()

        if contact_by_number:
            return contact_by_number.name or (obj.phone_number or obj.username)

        # No contact saved
        return obj.phone_number or obj.username


class ChatSerializer(serializers.ModelSerializer):
    participants = UserMiniSerializer(many=True, read_only=True)
    participant_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        write_only=True,
        source='participants'
    )
    chat_display_name = serializers.SerializerMethodField()

    class Meta:
        model = Chat
        fields = ['id', 'name', 'chat_type', 'chat_display_name', 'participants', 'participant_ids', 'created_at']

    def get_chat_display_name(self, obj: Chat):
        """
        For private chats: show the other participant's display name (as resolved by UserMiniSerializer).
        For group chats: show chat.name (group name) or fallback to 'Group'.
        """
        request = self.context.get('request')
        if obj.chat_type != 'private':
            return obj.name or "Group"

        if not request or not request.user.is_authenticated:
            # Without request, fallback to chat.name or participants[0] username
            return obj.name or (obj.participants.first().username if obj.participants.exists() else "Chat")

        # find other participant
        other = obj.participants.exclude(id=request.user.id).first()
        if not other:
            # single participant? fallback
            return obj.name or request.user.username

        # reuse UserMiniSerializer to get display_name logic (ensure serializer gets same request context)
        serializer = UserMiniSerializer(other, context={'request': request})
        return serializer.data.get('display_name') or other.username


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
