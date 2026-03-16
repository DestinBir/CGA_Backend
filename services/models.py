from django.db import models

class Service(models.Model):
    """
    Modèle pour les services offerts par CGA
    """
    SERVICE_CATEGORIES = [
        ('development', 'Développement Web & Mobile'),
        ('erp_crm', 'ERP / CRM'),
        ('infrastructure', 'Infrastructure & Réseaux'),
        ('design', 'Design & Multimédia'),
        ('training', 'Formation'),
        ('ai', 'Intelligence Artificielle'),
    ]
    
    name_fr = models.CharField(max_length=200, verbose_name='Nom (FR)')
    name_en = models.CharField(max_length=200, verbose_name='Nom (EN)')
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=50, choices=SERVICE_CATEGORIES)
    description_fr = models.TextField(verbose_name='Description (FR)')
    description_en = models.TextField(verbose_name='Description (EN)')
    icon = models.CharField(max_length=100, blank=True, help_text='Icône FontAwesome ou classe CSS')
    image = models.ImageField(upload_to='services/', blank=True, null=True)
    base_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Prix indicatif')
    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0, help_text='Ordre d\'affichage')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Service'
        verbose_name_plural = 'Services'
        ordering = ['order', 'name_fr']
    
    def __str__(self):
        return self.name_fr
    
    def get_name(self, language='fr'):
        return self.name_fr if language == 'fr' else self.name_en
    
    def get_description(self, language='fr'):
        return self.description_fr if language == 'fr' else self.description_en


class ServiceFeature(models.Model):
    """
    Caractéristiques d'un service
    """
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='features')
    feature_fr = models.CharField(max_length=200)
    feature_en = models.CharField(max_length=200)
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order']
    
    def __str__(self):
        return f"{self.service.name_fr} - {self.feature_fr}"


class ServiceCarousel(models.Model):
    """
    Images du carrousel pour chaque service
    """
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='carousel_images')
    image = models.ImageField(upload_to='services/carousel/', verbose_name='Image')
    title_fr = models.CharField(max_length=200, blank=True, verbose_name='Titre (FR)')
    title_en = models.CharField(max_length=200, blank=True, verbose_name='Titre (EN)')
    description_fr = models.TextField(blank=True, verbose_name='Description (FR)')
    description_en = models.TextField(blank=True, verbose_name='Description (EN)')
    link = models.URLField(blank=True, verbose_name='Lien (optionnel)')
    order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    is_active = models.BooleanField(default=True, verbose_name='Actif')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Image Carrousel'
        verbose_name_plural = 'Images Carrousel'
        ordering = ['order', 'created_at']

    def __str__(self):
        return f"{self.service.name_fr} - {self.title_fr or 'Image ' + str(self.order)}"

    def get_title(self, language='fr'):
        return self.title_fr if language == 'fr' else self.title_en

    def get_description(self, language='fr'):
        return self.description_fr if language == 'fr' else self.description_en
