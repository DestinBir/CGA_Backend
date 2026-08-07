from django.db import models


class Customer(models.Model):
    name = models.CharField('Nom', max_length=150)
    company = models.CharField('Société', max_length=150, blank=True)
    address = models.CharField('Adresse', max_length=255, blank=True)
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    email = models.EmailField('E-mail', blank=True)
    fiscal_number = models.CharField('Numéro fiscal', max_length=50, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='created_customers'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'

    def __str__(self):
        return self.company or self.name

    @property
    def display_name(self):
        return self.company or self.name

    @property
    def total_orders(self):
        return self.orders.count()

    @property
    def total_invoiced(self):
        return sum(i.total for i in self.invoices.filter(status__in=['sent', 'paid']))

    @property
    def balance(self):
        return sum(i.balance for i in self.invoices.filter(status__in=['sent', 'paid']))
