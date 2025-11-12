from django.urls import path
from .views import ContactListView, ContactDetailView, AddContactView, UpdateContactByUserView

urlpatterns = [
    path('', ContactListView.as_view(), name='contact-list'),
    path('add/', AddContactView.as_view(), name='contact-add'),
    path('<int:pk>/', ContactDetailView.as_view(), name='contact-detail'),
    path('update-by-user/<int:user_id>/', UpdateContactByUserView.as_view(), name='contact-update-by-user'),

]
