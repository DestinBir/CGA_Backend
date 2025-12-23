from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from ..contact.models import Contact
from models import Message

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

@receiver(post_save, sender=Message)
def create_message_notification(sender, instance, created, **kwargs):
    if created:
        from shop.models import Notification

        admins = User.objects.filter(is_staff=True)
        for admin in admins:
            Notification.objects.create(
                user=admin,
                message=f"Nouveau message de {instance.user.username} : {instance.content[:50]}...",
                is_read=False
            )
        # Notifier l'utilisateur que son message a été reçu
        Notification.objects.create(
            user=instance.user,
            message="Votre message a été reçu. Nous vous répondrons sous peu.",
            is_read=False
        )