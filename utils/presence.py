# utils/presence.py

from datetime import datetime
from time import time
from django.conf import settings
import redis

redis_conn = redis.Redis.from_url("redis://127.0.0.1:6379/0")

def mark_user_online(user_id):
    redis_conn.set(f"user:{user_id}:online", "1", ex=60)
    redis_conn.set(f"user_last_seen:{user_id}", time())


def mark_user_offline(user_id):
    redis_conn.delete(f"user:{user_id}:online")
    redis_conn.set(f"user_last_seen:{user_id}", time())

def is_user_online(user_id):
    return redis_conn.exists(f"user:{user_id}:online") == 1

async def get_user_last_seen(user_id):
    timestamp = redis_conn.get(f"user_last_seen:{user_id}")
    if timestamp:
        return datetime.fromtimestamp(float(timestamp))
    return None
