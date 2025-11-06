# chats/middleware.py

from urllib.parse import parse_qs
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken
from channels.db import database_sync_to_async
from users.models import User
import logging

logger = logging.getLogger(__name__)

class JWTAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode()
        query_params = parse_qs(query_string)
        token = query_params.get("token", [None])[0]

        logger.info("🔹 Incoming WebSocket connection")
        logger.info(f"🔹 Query params: {query_params}")

        scope["user"] = await self.get_user(token)
        logger.info(f"✅ Scope user: {scope['user']}")

        return await self.app(scope, receive, send)

    @database_sync_to_async
    def get_user(self, token):
        try:
            if not token:
                logger.warning("⚠️ No token provided")
                return AnonymousUser()

            access_token = AccessToken(token)
            user_id = access_token["user_id"]
            user = User.objects.get(id=user_id)
            logger.info(f"✅ Authenticated user: {user.username}")
            return user
        except Exception as e:
            logger.error(f"❌ Token authentication failed: {e}")
            return AnonymousUser()
