import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from users.models import User
from contacts.models import Contact

logger = logging.getLogger(__name__)

@receiver(post_save, sender=User)
def link_existing_contacts(sender, instance, created, **kwargs):
    """
    Whenever a new user registers, link them to any Contact entries
    that were added before registration using the same phone number.
    """
    if not created:
        return

    try:
        updated = Contact.objects.filter(
            phone_number=instance.phone_number,
            contact__isnull=True
        ).update(contact=instance)

        if updated:
            logger.info(f"[Signal] Linked {updated} contacts to {instance.phone_number}")

    except Exception as e:
        logger.error(f"[Signal] Auto-link failed for {instance.phone_number}: {e}")
        # Call fallback if signal fails
        from users.tasks import fallback_link_contacts
        fallback_link_contacts(instance.phone_number, instance.id)
