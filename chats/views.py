from rest_framework import generics, permissions
from .models import Chat, Message
from .serializers import ChatSerializer, MessageSerializer
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from users.models import User
from utils.presence import get_user_last_seen, is_user_online
from rest_framework.permissions import IsAuthenticated
from chats.models import MessageStatus
from chats.serializers import MessageStatusSerializer
from django.db.models import OuterRef, Subquery



# class ChatListCreateView(generics.ListCreateAPIView):
#     serializer_class = ChatSerializer
#     permission_classes = [permissions.IsAuthenticated]

#     def get_queryset(self):
#         return Chat.objects.filter(participants=self.request.user)

#     def perform_create(self, serializer):
#         chat = serializer.save()
#         chat.participants.add(self.request.user)

class ChatListCreateView(generics.ListCreateAPIView):
    serializer_class = ChatSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        latest_message = Message.objects.filter(
            chat=OuterRef('pk')
        ).order_by('-created_at')

        return (
            Chat.objects
            .filter(participants=self.request.user)
            .annotate(last_message_id=Subquery(latest_message.values('id')[:1]))
        )

    def get_serializer_context(self):
        # IMPORTANT: pass request to serializer so UserMiniSerializer can access it
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context

    def perform_create(self, serializer):
        chat = serializer.save()
        # ensure creator is participant
        chat.participants.add(self.request.user)


class ChatDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ChatSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Chat.objects.filter(participants=self.request.user)

class MessageListCreateView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Message.objects.filter(chat_id=self.kwargs['chat_id']).order_by('created_at')

    def perform_create(self, serializer):
        message = serializer.save(
            sender=self.request.user,
            chat_id=self.kwargs['chat_id']
        )
        
        MessageStatus.objects.create(
            message=message,
            user=self.request.user,
            status="sent"
        )

        # ✅ Broadcast message via WebSocket
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"chat_{self.kwargs['chat_id']}",
            {
                "type": "chat.message",  # handled by method chat_message in consumer
                "message": MessageSerializer(message).data
            }
        )

class MessageStatusListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, message_id):
        statuses = MessageStatus.objects.filter(message_id=message_id)
        print("Statuses:", statuses)

        serializer = MessageStatusSerializer(statuses, many=True)
        return Response(serializer.data)



class UserPresenceView(APIView):
    """
    GET /api/presence/<user_id>/
    """

    def get(self, request, user_id):
            try:
                user = User.objects.get(id=user_id)
                online = is_user_online(user.id)
                last_seen = get_user_last_seen(user.id)

                return Response({
                    "user_id": user.id,
                    "username": user.username,
                    "online": online,
                    "last_seen": last_seen.strftime('%Y-%m-%d %H:%M:%S') if last_seen else None
                }, status=status.HTTP_200_OK)

            except User.DoesNotExist:
                return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
