from django.db import models
from django.utils.translation import gettext_lazy as _

class HomePage(models.Model):
    """
    Contenu de la page d'accueil (editable via admin)
    """
    hero_title_fr = models.CharField(max_length=200, default='Le Code pour une Croissance Vivante')
    hero_title_en = models.CharField(max_length=200, default='Code for Living Growth')
    hero_subtitle_fr = models.TextField()
    hero_subtitle_en = models.TextField()
    hero_image = models.ImageField(upload_to='homepage/', blank=True, null=True)
    
    about_title_fr = models.CharField(max_length=200, default='Qui sommes-nous?')
    about_title_en = models.CharField(max_length=200, default='About Us')
    about_text_fr = models.TextField()
    about_text_en = models.TextField()
    
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Page d\'accueil')
        verbose_name_plural = _('Pages d\'accueil')
    
    def __str__(self):
        return "Page d'accueil CGA"


class Testimonial(models.Model):
    """
    Témoignages clients
    """
    client_name = models.CharField(max_length=200)
    client_company = models.CharField(max_length=200, blank=True)
    client_position = models.CharField(max_length=100, blank=True)
    testimonial_fr = models.TextField()
    testimonial_en = models.TextField()
    photo = models.ImageField(upload_to='testimonials/', blank=True, null=True)
    rating = models.IntegerField(default=5, choices=[(i, i) for i in range(1, 6)])
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-is_featured', '-created_at']
    
    def __str__(self):
        return f"{self.client_name} - {self.client_company}"


class TeamMember(models.Model):
    """
    Membres de l'équipe CGA
    """
    name = models.CharField(max_length=200)
    position_fr = models.CharField(max_length=100)
    position_en = models.CharField(max_length=100)
    bio_fr = models.TextField(blank=True)
    bio_en = models.TextField(blank=True)
    photo = models.ImageField(upload_to='team/')
    email = models.EmailField(blank=True)
    linkedin = models.URLField(blank=True)
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.name} - {self.position_fr}"


class NewsletterSubscription(models.Model):
    """
    Abonnements à la newsletter
    """
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=200, blank=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return self.email
