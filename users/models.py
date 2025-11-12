# users/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    profile_picture_url = models.URLField(blank=True, null=True)
    about_status = models.TextField(blank=True, null=True)
    last_seen = models.DateTimeField(blank=True, null=True)
    phone_number = models.CharField(max_length=15, unique=True)
    is_online = models.BooleanField(default=False)
    display_name = models.CharField(max_length=100, blank=True, null=True)
    
    def __str__(self):
        return self.username or self.phone_number
