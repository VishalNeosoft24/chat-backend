from django.core.management.base import BaseCommand
from contacts.models import Contact
from users.models import User

class Command(BaseCommand):
    help = "Sync contacts that are registered but not linked yet."

    def handle(self, *args, **kwargs):
        unlinked = Contact.objects.filter(contact__isnull=True)
        count = 0
        for contact in unlinked:
            try:
                user = User.objects.get(phone_number=contact.phone_number)
                contact.contact = user
                contact.save()
                count += 1
                self.stdout.write(self.style.SUCCESS(f"Linked {contact.phone_number}"))
            except User.DoesNotExist:
                pass
        self.stdout.write(self.style.SUCCESS(f"✅ {count} contacts linked successfully."))
