from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from ..contact.models import Contact

@receiver(post_save, sender=Contact)
def create_contact_notification(sender, instance, created, **kwargs):
    if created:
        # Notifier tous les admins/gestionnaires
        admins = User.objects.filter(is_staff=True)
        
        from shop.models import Notification
        
        for admin in admins:
            Notification.objects.create(
                user=admin,
                message=f"Nouveau message de contact de {instance.name} : {instance.subject}",
                is_read=False
            )