from rest_framework import serializers

from utils.presence import get_user_last_seen, is_user_online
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
        fields = ['id', 'username', 'profile_picture_url', 'display_name', 'phone_number', 'is_online', 'last_seen']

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
    
    def get_is_online(self, obj):
        return is_user_online(obj.id)

    def get_last_seen(self, obj):
        last_seen_dt = get_user_last_seen(obj.id)
        if last_seen_dt:
            return last_seen_dt.isoformat()
        return None


class ChatSerializer(serializers.ModelSerializer):
    participants = UserMiniSerializer(many=True, read_only=True)
    participant_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        write_only=True,
        source='participants'
    )
    chat_display_name = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Chat
        fields = ['id', 'name', 'chat_type', 'chat_display_name', 'last_message', 'participants', 'participant_ids', 'created_at']

    # # Optimized way to get last messages
    # def get_last_message(self, obj):
    #     if hasattr(obj, 'last_message_id'):
    #         message = Message.objects.filter(id=obj.last_message_id).first()
    #         return LastMessageSerializer(message).data if message else None
    #     return None
    # #===============================================================================

    def get_last_message(self, obj):
        last_msg = obj.messages.order_by('-created_at').first()
        if last_msg:
            return LastMessageSerializer(last_msg).data
        return None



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

class MessageStatusSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField() 

    class Meta:
        model = MessageStatus
        fields = ['id', 'message', 'user', 'status', 'updated_at']


class MessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer(read_only=True)
    message_status = serializers.SerializerMethodField()

    def get_message_status(self, obj:Message):
        statuses = MessageStatus.objects.filter(message=obj)
        return MessageStatusSerializer(statuses, many=True).data


    class Meta:
        model = Message
        fields = ['id', 'sender', 'content', 'message_type', 'created_at', 'image', 'message_status']
        read_only_fields = ['id', 'chat', 'sender', 'created_at']


class LastMessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer()

    class Meta:
        model = Message
        fields = ['id', 'sender', 'content', 'message_type', 'created_at']

    def to_representation(self, instance):
        data = super().to_representation(instance)

        if instance.message_type == "image":
            data["content"] = "📷 Image"
            data["image_url"] = instance.image.url if instance.image else None

        return data
