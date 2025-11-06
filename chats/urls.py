from django.urls import path
from .views import ChatListCreateView, ChatDetailView, MessageListCreateView, MessageStatusListView, UserPresenceView

urlpatterns = [
    path('', ChatListCreateView.as_view(), name='chat-list'),
    path('<int:pk>/', ChatDetailView.as_view(), name='chat-detail'),
    path('<int:chat_id>/messages/', MessageListCreateView.as_view(), name='chat-messages'),
    path('presence/<int:user_id>/', UserPresenceView.as_view(), name='user-presence'),
    path('message-status/<int:message_id>/', MessageStatusListView.as_view(), name='message-status'),

]
