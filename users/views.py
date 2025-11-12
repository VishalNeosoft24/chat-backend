import os
from rest_framework import generics, permissions, views, response, status
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from .serializers import RegisterSerializer
from django.contrib.auth import get_user_model
from .serializers import ProfileSerializer

User = get_user_model()

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user


class ProfilePictureView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return response.Response({'error': 'No file uploaded'}, status=400)

        fs = FileSystemStorage(location=f"{settings.MEDIA_ROOT}/profiles/")
        filename = fs.save(file.name, file)
        file_url = request.build_absolute_uri(f"{settings.MEDIA_URL}profiles/{filename}")

        user = request.user
        user.profile_picture_url = file_url
        user.save()

        return response.Response({'profile_picture_url': file_url, 'message': 'Profile picture updated successfully'})


    def delete(self, request):
        """Delete user's profile picture."""
        user = request.user
        if not user.profile_picture_url:
            return response.Response(
                {"error": "No profile picture found to delete."},
                status=status.HTTP_404_NOT_FOUND
            )

        file_path = self._get_local_path(request, user.profile_picture_url)
        if file_path and os.path.exists(file_path):
            os.remove(file_path)

        user.profile_picture_url = None
        user.save(update_fields=["profile_picture_url"])

        return response.Response(
            {"message": "Profile picture deleted successfully."},
            status=status.HTTP_200_OK
        )

    def _get_local_path(self, request, file_url: str):
        """
        Convert absolute URL to local MEDIA path if possible.
        """
        base_url = request.build_absolute_uri(settings.MEDIA_URL)
        if file_url.startswith(base_url):
            relative_path = file_url.replace(base_url, "")
            return os.path.join(settings.MEDIA_ROOT, relative_path)
        return None