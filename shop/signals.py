from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from contact.models import Contact
from shop.models import Message, Notification

@receiver(post_save, sender=Contact)
def create_contact_notification(sender, instance, created, **kwargs):
    if created:
        # Notifier tous les admins/gestionnaires
        admins = User.objects.filter(is_staff=True)
        
        for admin in admins:
            Notification.objects.create(
                user=admin,
                message=f"Nouveau message de contact de {instance.name} : {instance.subject}",
                is_read=False
            )

"""@receiver(post_save, sender=CartItem)
def notify_cart_item_added(sender, instance, created, **kwargs):
    if created:
        # Notifier les gestionnaires quand un produit est ajouté au panier
        managers = User.objects.filter(is_staff=True)
        
        user_info = instance.cart.user.username if instance.cart.user else 'Client anonyme'
        
        for manager in managers:
            Notification.objects.create(
                user=manager,
                message=f"{user_info} a ajouté {instance.product.name} au panier",
                cart=instance.cart,
                is_read=False
            )"""

@receiver(post_save, sender=Message)
def notify_new_message(sender, instance, created, **kwargs):
    if created:
        # Notifier les gestionnaires pour chaque nouveau message
        managers = User.objects.filter(is_staff=True)
        
        for manager in managers:
            Notification.objects.create(
                user=manager,
                message=f"Nouveau message de {instance.sender.username} sur le panier #{instance.cart.id}",
                cart=instance.cart,
                is_read=False
            )