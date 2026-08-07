from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    avatar = models.ImageField('Photo', upload_to='avatars/', blank=True, null=True)
    roles = models.ManyToManyField('core.Role', blank=True, related_name='users')
    must_change_password = models.BooleanField('Changer le mot de passe', default=False)

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['username']

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def role_names(self):
        if self.is_superuser:
            return ['Super Admin']
        return list(self.roles.values_list('name', flat=True))
