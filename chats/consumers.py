# chats/consumers.py

import json
import base64
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from django.utils import timezone

from users.models import User
from .models import Chat, Message, MessageStatus
from utils.presence import get_user_last_seen, mark_user_online, mark_user_offline


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.chat_group_name = f'chat_{self.chat_id}'

        if self.scope["user"].is_anonymous:
            await self.close()
        else:
            await self.channel_layer.group_add(self.chat_group_name, self.channel_name)
            await self.accept()
            await self.set_user_online(self.scope["user"].id)

            user = self.scope["user"]

            # fetch all user chats
            self.user_chats = await database_sync_to_async(
                lambda: list(Chat.objects.filter(participants=user).values_list("id", flat=True))
            )()

            # add user to all chat groups
            for chat_id in self.user_chats:
                await self.channel_layer.group_add(f"chat_{chat_id}", self.channel_name)

            await self.broadcast_presence(is_online=True)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.chat_group_name, self.channel_name)
        await database_sync_to_async(mark_user_offline)(self.scope["user"].id)
        await self.broadcast_presence(False)
        self.set_user_offline(user_id=self.scope["user"].id)


    async def receive(self, text_data):
        data = json.loads(text_data)
        print('data: ', data)
        message_type = data.get('message_type')
        user = self.scope["user"]

        if message_type == "read":
            message_id = data.get('message_id')
            if message_id:
                info = await self.mark_message_as_read(message_id, user)
                # print('info: ', info)

                # Notify all users in the group
                await self.channel_layer.group_send(
                    self.chat_group_name,
                    {
                        'type': 'message_read',
                        'message_id': info["message_id"],
                        'user_id': info["reader_id"],
                        'sender_id': info["sender_id"]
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

                msg_obj = await self.create_message(user, caption, "image", image_url=image_file)

                await self.channel_layer.group_send(
                    self.chat_group_name,
                    {
                        'type': 'chat_message',
                        'message': msg_obj
                    }
                )


        elif message_type == "text":
            message = data.get('message')
            temp_id = data.get('temp_id')

            msg_obj = await self.create_message(user, message, message_type)
            msg_obj['temp_id'] = temp_id
            
            # print('msg_obj: ', msg_obj)

            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': msg_obj
                }
            )

        elif message_type == "ping":
            await self.set_user_online(user.id)
            await self.broadcast_presence(is_online=True)


    async def chat_message(self, event):
        message_data = event.get('message')
        if not message_data:
            return

        await self.send(text_data=json.dumps({
            "type": "chat.message",  # frontend expects this type
            "message": message_data
        }))

        # delivery logic
        message_id = message_data.get('id')
        user = self.scope["user"]

        if message_id and user.id != message_data.get("sender_id"):
            await self.mark_message_as_delivered(message_id, user)
            # await self.channel_layer.group_send(
            #     self.chat_group_name,
            #     {
            #         "type": "delivery_update",
            #         "message_id": message_id,
            #         "user_id": user.id,
            #         "username": user.username,
            #         "status": "delivered",
            #     }
            # )
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    "type": "delivery_update",
                    "message_id": message_id,
                    "message_status": [
                        {
                            "user": user.username,
                            "status": "delivered",
                            "updated_at": timezone.now().isoformat(),
                        }
                    ]
                }
            )


    async def delivery_update(self, event):
        print('event: ', event)
        # await self.send(text_data=json.dumps({
        #     "type": "delivery_status",
        #     "message_id": event["message_id"],
        #     "user_id": event["user_id"],
        #     "username": event["username"],
        #     "status": event["status"],
        # }))
        await self.send(text_data=json.dumps({
            "type": "delivery_status",
            "message_id": event["message_id"],
            "message_status": event["message_status"]
        }))


    async def message_read(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_read',
            'message_id': event['message_id'],
            'user_id': event['user_id'],
            'sender_id': event['sender_id']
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

    # @database_sync_to_async
    # def create_message(self, user, message, message_type, image_url=None):
    #     chat = Chat.objects.get(id=self.chat_id)
    #     msg = Message.objects.create(
    #         chat=chat,
    #         sender=user,
    #         content=message,
    #         message_type=message_type,
    #         image=image_url,
    #     )
    #     message_status = MessageStatus.objects.create(message=msg, user=user, status='sent')
    #     return {
    #         'id': msg.id,
    #         'message': msg.content,
    #         'sender_id': msg.sender.id,
    #         'sender_username': msg.sender.username,
    #         'message_type': msg.message_type,
    #         'chat_id': msg.chat.id,
    #         'image': msg.image.url if msg.image else None,
    #         'created_at': msg.created_at.strftime('%Y-%m-%d %H:%M:%S'),
    #         'status': message_status.status
    #     }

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

        # Create initial status for sender
        sender_status = MessageStatus.objects.create(
            message=msg,
            user=user,
            status='sent'
        )

        # Format and return as consistent structure
        return {
            'id': msg.id,
            'message': msg.content,
            'sender_id': msg.sender.id,
            'sender_username': msg.sender.username,
            'message_type': msg.message_type,
            'chat_id': msg.chat.id,
            'image': msg.image.url if msg.image else None,
            # Always return ISO 8601
            'created_at': msg.created_at.isoformat(),
            # Return list, not single status
            'message_status': [
                {
                    "id": sender_status.id,
                    "user": user.username,
                    "status": sender_status.status,
                    "updated_at": sender_status.updated_at.isoformat()
                }
            ]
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

        # DB update only if user was offline
        User.objects.filter(id=user_id, is_online=False).update(
            is_online=True,
            last_seen=None
        )
    

    @database_sync_to_async
    def set_user_offline(self, user_id):
        # mark_user_offline(user_id)

        # Always update DB when offline
        User.objects.filter(id=user_id).update(
            is_online=False,
            last_seen=timezone.now()
        )

    async def broadcast(self, event_type, payload):
        await self.channel_layer.group_send(
            self.chat_group_name,
            {"type": "chat_event", "event_type": event_type, "payload": payload}
        )

    async def chat_event(self, event):
        # await self.send_json({"type": event["event_type"], **event["payload"]})
        try:
            await self.send_json({"type": event["event_type"], **event["payload"]})
        except RuntimeError as e:
            # WebSocket is already closed, ignore
            # print(e)
            return

    # async def broadcast_presence(self, is_online: bool):
    #     user = self.scope["user"]

    #     last_seen_dt = None if is_online else await get_user_last_seen(user.id)
    #     last_seen = last_seen_dt.isoformat() if last_seen_dt else None
    #     await self.broadcast(
    #         "presence_update",
    #         {"user_id": user.id, "username":user.username, "is_online": is_online, "last_seen": last_seen},
    #     )

    async def broadcast_presence(self, is_online: bool):
        user = self.scope["user"]

        last_seen_dt = None if is_online else await get_user_last_seen(user.id)
        last_seen = last_seen_dt.isoformat() if last_seen_dt else None

        payload = {
            "user_id": user.id,
            "username": user.username,
            "is_online": is_online,
            "last_seen": last_seen
        }

        # broadcast to all chats where this user is a participant
        for chat_id in self.user_chats:
            await self.channel_layer.group_send(
                f"chat_{chat_id}",
                {
                    "type": "chat_event",
                    "event_type": "presence_update",
                    "payload": payload
                }
            )

