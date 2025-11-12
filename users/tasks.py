import logging
from contacts.models import Contact
from users.models import User

logger = logging.getLogger(__name__)

def fallback_link_contacts(phone_number: str, user_id: int):
    """
    Fallback linking for cases where signal fails.
    Can later be converted into a Celery task.
    """
    try:
        user = User.objects.get(id=user_id)
        contacts = Contact.objects.filter(phone_number=phone_number, contact__isnull=True)
        for contact in contacts:
            contact.contact = user
            contact.save()
        logger.info(f"[Fallback] Linked {contacts.count()} contacts for {phone_number}")
    except Exception as e:
        logger.error(f"[Fallback] Linking failed for {phone_number}: {e}")
