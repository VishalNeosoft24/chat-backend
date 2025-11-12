from rest_framework import generics, permissions, status
from .models import Contact
from .serializers import ContactSerializer
from rest_framework.response import Response
from rest_framework.views import APIView
from users.models import User

class ContactListView(generics.ListCreateAPIView): 
    serializer_class = ContactSerializer 
    permission_classes = [permissions.IsAuthenticated] 
    
    def get_queryset(self): 
        return Contact.objects.filter(owner=self.request.user) 
    def perform_create(self, serializer): 
        serializer.save(owner=self.request.user) 

class AddContactView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        """
        Add a new contact using phone number.
        """
        name = request.data.get("name")
        phone_number = request.data.get("phone_number")

        if not phone_number:
            return Response(
                {"detail": "Phone number is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Try to find if that phone number belongs to a registered user
        try:
            contact_user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            contact_user = None

        # Prevent adding yourself
        if contact_user == request.user:
            return Response(
                {"detail": "You cannot add yourself as a contact."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create or get contact
        contact, created = Contact.objects.get_or_create(
            owner=request.user,
            phone_number=phone_number,
            defaults={
                "contact": contact_user,
                "name": name,
            }
        )

        if not created:
            return Response(
                {"detail": "This contact already exists."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = ContactSerializer(contact)
        return Response(
            {
                "message": (
                    f"{contact.name or contact.phone_number} added successfully."
                    if contact.is_registered
                    else f"{phone_number} added to your phone book (not registered)."
                ),
                "contact": serializer.data
            },
            status=status.HTTP_201_CREATED
        )


class ContactDetailView(generics.RetrieveAPIView):
    serializer_class = ContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Contact.objects.filter(owner=self.request.user)

class UpdateContactByUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, user_id):
        contact = Contact.objects.filter(owner=request.user, contact__id=user_id).first()
        if not contact:
            return Response({'detail': 'No contact found for this user.'}, status=status.HTTP_404_NOT_FOUND)

        name = request.data.get('name')
        if name:
            contact.name = name
            contact.save()

        serializer = ContactSerializer(contact)
        return Response(serializer.data, status=status.HTTP_200_OK)
