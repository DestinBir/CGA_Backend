from django.db import models
from django.utils import timezone


class CompanySettings(models.Model):
    company_name = models.CharField('Nom', max_length=100, default='JPS Printing')
    slogan = models.CharField('Slogan', max_length=255, blank=True, default='Impression et communication visuelle')
    logo = models.ImageField('Logo', upload_to='company/', blank=True, null=True)
    address = models.CharField('Adresse', max_length=255, blank=True)
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    email = models.EmailField('E-mail', blank=True)
    website = models.URLField('Site web', blank=True)
    currency = models.CharField('Monnaie', max_length=10, default='USD')
    currency_symbol = models.CharField('Symbole', max_length=5, default='$')
    tva_rate = models.DecimalField('Taux TVA (%)', max_digits=5, decimal_places=2, default=0)
    footer_text = models.CharField('Pied de page documents', max_length=255, blank=True)
    legal_info = models.TextField('Informations légales', blank=True)
    quote_prefix = models.CharField(max_length=10, default='DEV')
    proforma_prefix = models.CharField(max_length=10, default='PRO')
    order_prefix = models.CharField(max_length=10, default='CMD')
    invoice_prefix = models.CharField(max_length=10, default='FAC')
    payment_prefix = models.CharField(max_length=10, default='PAY')
    delivery_prefix = models.CharField(max_length=10, default='LIV')

    class Meta:
        verbose_name = 'Paramètres de l’entreprise'
        verbose_name_plural = 'Paramètres de l’entreprise'

    def __str__(self):
        return self.company_name

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class NumberSequence(models.Model):
    key = models.CharField(max_length=50, unique=True)
    prefix = models.CharField(max_length=10, default='')
    value = models.IntegerField(default=0)

    def __str__(self):
        return f'{self.key}: {self.value}'

    @classmethod
    def next(cls, key, prefix):
        seq, _ = cls.objects.get_or_create(key=key, defaults={'prefix': prefix})
        seq.value += 1
        seq.save(update_fields=['value'])
        year = timezone.now().year
        return f'{seq.prefix or prefix}-{year}-{seq.value:04d}'
