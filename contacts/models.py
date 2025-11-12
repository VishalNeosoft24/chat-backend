from django.db import models
from users.models import User

class Contact(models.Model):
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='contacts'
    )
    name = models.CharField(max_length=100, blank=True, null=True, verbose_name="PhoneBook Name")
    phone_number = models.CharField(max_length=15)
    contact = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='in_contacts',
        help_text="Linked registered user if phone number exists in the system"
    )
    is_blocked = models.BooleanField(default=False)
    is_muted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('owner', 'phone_number')
        ordering = ['name', 'phone_number']

    def __str__(self):
        return f"{self.owner.username}'s contact: {self.name or self.phone_number}"

    @property
    def is_registered(self):
        """Check dynamically if the contact is registered."""
        return self.contact is not None
