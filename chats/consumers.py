# chats/consumers.py

import json
import base64
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from django.utils import timezone
from .models import Chat, Message, MessageStatus
from utils.presence import mark_user_online, mark_user_offline


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.chat_group_name = f'chat_{self.chat_id}'

        if self.scope["user"].is_anonymous:
            await self.close()
        else:
            await self.set_user_online(self.scope["user"].id)
            await self.channel_layer.group_add(self.chat_group_name, self.channel_name)
            await self.accept()
            await database_sync_to_async(mark_user_online)(self.scope["user"].id)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.chat_group_name, self.channel_name)
        await database_sync_to_async(mark_user_offline)(self.scope["user"].id)

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('message_type')
        user = self.scope["user"]

        if message_type == "read":
            message_id = data.get('message_id')
            if message_id:
                info = await self.mark_message_as_read(message_id, user)

                # Notify all users in the group
                await self.channel_layer.group_send(
                    self.chat_group_name,
                    {
                        'type': 'message_read',
                        'message_id': info["message_id"],
                        'user_id': info["reader_id"],
                    }
                )

                # Notify sender privately
                if info["sender_id"] != user.id:
                    sender_channel = f"user_{info['sender_id']}"
                    await self.channel_layer.group_send(
                        sender_channel,
                        {
                            'type': 'message_read_notification',
                            'message_id': info["message_id"],
                            'reader_id': info["reader_id"],
                            'chat_id': info["chat_id"],
                        }
                    )

        elif message_type == "typing":
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'typing_notification',
                    'user_id': user.id,
                    'username': user.username,
                    'is_typing': data.get("is_typing", False),
                }
            )

        elif message_type == "image":
            image_base64 = data.get("image")
            caption = data.get("message", "")
            if image_base64:
                image_data = base64.b64decode(image_base64.split(",")[-1])
                file_name = f"{user.username}_{timezone.now().strftime('%Y%m%d%H%M%S')}.jpg"
                image_file = ContentFile(image_data, name=file_name)

                chat = await database_sync_to_async(Chat.objects.get)(id=self.chat_id)
                msg = await database_sync_to_async(Message.objects.create)(
                    chat=chat,
                    sender=user,
                    content=caption,
                    message_type="image",
                    image=image_file
                )

                # Save sender's status as 'sent'
                await database_sync_to_async(MessageStatus.objects.create)(
                    message=msg,
                    user=user,
                    status='sent'
                )

                client_id = data.get('client_id')  # read client_id from incoming payload (may be None)
                msg_obj = await self.create_message(user, message, message_type)  # creates Message and returns dict

                await self.channel_layer.group_send(
                    self.chat_group_name,
                    {
                        'type': 'chat_message',
                        'id': msg_obj['id'],
                        'message': msg_obj['content'],
                        'sender_id': msg_obj['sender_id'],
                        'sender_name': msg_obj.get('sender_username', ''),
                        'message_type': msg_obj['message_type'],
                        'chat_id': msg_obj['chat_id'],
                        'created_at': msg_obj['created_at'],
                        'client_id': client_id,   # echo back to clients
                    }
                )


                # await self.channel_layer.group_send(
                #     self.chat_group_name,
                #     {
                #         'type': 'chat_message',
                #         'id': msg.id,
                #         'message': msg.content,
                #         'sender_id': msg.sender.id,
                #         'sender_username': msg.sender.username,
                #         'message_type': msg.message_type,
                #         'chat_id': msg.chat.id,
                #         'image': msg.image.url if msg.image else None,
                #         'created_at': msg.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                #     }
                # )

        elif message_type == "text":
            message = data.get('message')
            msg_obj = await self.create_message(user, message, message_type)

            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    **msg_obj
                }
            )

        elif message_type == "ping":
            await self.set_user_online(user.id)

    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event))

        message_id = event.get('id')
        user = self.scope["user"]

        if message_id and user.id != event.get("sender_id"):
            await self.mark_message_as_delivered(message_id, user)
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    "type": "delivery_update",
                    "message_id": message_id,
                    "user_id": user.id,
                    "username": user.username,
                    "status": "delivered",
                }
            )

    async def delivery_update(self, event):
        await self.send(text_data=json.dumps({
            "type": "delivery_status",
            "message_id": event["message_id"],
            "user_id": event["user_id"],
            "username": event["username"],
            "status": event["status"],
        }))

    async def message_read(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_read',
            'message_id': event['message_id'],
            'user_id': event['user_id'],
        }))

    async def message_read_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'read_notification',
            'message_id': event['message_id'],
            'reader_id': event['reader_id'],
            'chat_id': event['chat_id'],
        }))

    async def typing_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'user_id': event['user_id'],
            'username': event['username'],
            'is_typing': event['is_typing'],
        }))

    @database_sync_to_async
    def create_message(self, user, message, message_type, image_url=None):
        chat = Chat.objects.get(id=self.chat_id)
        msg = Message.objects.create(
            chat=chat,
            sender=user,
            content=message,
            message_type=message_type,
            image=image_url,
        )
        MessageStatus.objects.create(message=msg, user=user, status='sent')
        return {
            'id': msg.id,
            'message': msg.content,
            'sender_id': msg.sender.id,
            'sender_username': msg.sender.username,
            'message_type': msg.message_type,
            'chat_id': msg.chat.id,
            'image': msg.image.url if msg.image else None,
            'created_at': msg.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        }

    @database_sync_to_async
    def mark_message_as_delivered(self, message_id, user):
        obj, created = MessageStatus.objects.get_or_create(
            message_id=message_id,
            user=user,
            defaults={'status': 'delivered'}
        )
        if not created and obj.status == 'sent':
            obj.status = 'delivered'
            obj.save()
        return obj.message_id

    @database_sync_to_async
    def mark_message_as_read(self, message_id, user):
        obj, created = MessageStatus.objects.get_or_create(
            message_id=message_id,
            user=user,
            defaults={'status': 'read'}
        )
        if not created and obj.status != 'read':
            obj.status = 'read'
            obj.updated_at = timezone.now()
            obj.save()
        message = obj.message
        return {
            "message_id": message.id,
            "chat_id": message.chat.id,
            "reader_id": user.id,
            "sender_id": message.sender.id,
        }

    @database_sync_to_async
    def set_user_online(self, user_id):
        mark_user_online(user_id)
