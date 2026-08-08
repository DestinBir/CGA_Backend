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
    
    name = models.CharField(max_length=200, verbose_name='Nom')
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=50, choices=SERVICE_CATEGORIES)
    description = models.TextField(verbose_name='Description')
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
        ordering = ['order', 'name']
    
    def __str__(self):
        return self.name
    
    def get_name(self, language='fr'):
        return self.name
    
    def get_description(self, language='fr'):
        return self.description

    @property
    def name_fr(self):
        return self.name

    @property
    def name_en(self):
        return self.name

    @property
    def description_fr(self):
        return self.description

    @property
    def description_en(self):
        return self.description


class ServiceFeature(models.Model):
    """
    Caractéristiques d'un service
    """
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='features')
    feature = models.CharField(max_length=200)
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order']
    
    def __str__(self):
        return f"{self.service.name} - {self.feature}"

    @property
    def feature_fr(self):
        return self.feature

    @property
    def feature_en(self):
        return self.feature


class ServiceCarousel(models.Model):
    """
    Images du carrousel pour chaque service
    """
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='carousel_images')
    image = models.ImageField(upload_to='services/carousel/', verbose_name='Image')
    title = models.CharField(max_length=200, blank=True, verbose_name='Titre')
    description = models.TextField(blank=True, verbose_name='Description')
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
        return f"{self.service.name} - {self.title or 'Image ' + str(self.order)}"

    def get_title(self, language='fr'):
        return self.title

    def get_description(self, language='fr'):
        return self.description

    @property
    def title_fr(self):
        return self.title

    @property
    def title_en(self):
        return self.title

    @property
    def description_fr(self):
        return self.description

    @property
    def description_en(self):
        return self.description
