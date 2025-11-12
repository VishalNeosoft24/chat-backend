from rest_framework import serializers
from .models import Contact
from users.models import User

class UserMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'profile_picture_url', 'about_status', 'phone_number']

class ContactSerializer(serializers.ModelSerializer):
    contact = UserMiniSerializer(read_only=True)

    class Meta:
        model = Contact
        fields = [
            'id', 'contact', 'phone_number', 'name', 
            'is_registered', 'is_blocked', 'is_muted', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
