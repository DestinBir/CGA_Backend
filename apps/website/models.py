from django.db import models


class Service(models.Model):
    name = models.CharField('Nom', max_length=100)
    icon = models.CharField('Icône (bootstrap)', max_length=50, default='printer')
    description = models.TextField('Description', blank=True)
    order = models.PositiveIntegerField('Ordre', default=0)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class PortfolioItem(models.Model):
    title = models.CharField('Titre', max_length=150)
    category = models.CharField('Catégorie', max_length=100, blank=True)
    image = models.ImageField('Image', upload_to='portfolio/', blank=True, null=True)
    description = models.TextField('Description', blank=True)
    order = models.PositiveIntegerField('Ordre', default=0)
    is_active = models.BooleanField('Actif', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', '-created_at']

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    name = models.CharField('Nom', max_length=150)
    email = models.EmailField('E-mail')
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    subject = models.CharField('Sujet', max_length=200, blank=True)
    message = models.TextField('Message')
    is_read = models.BooleanField('Lu', default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} — {self.subject or self.message[:40]}'
