"""
Base model classes with common fields and methods.
"""

from django.db import models


class TimestampedModel(models.Model):
    """Abstract model with created_at and updated_at timestamps"""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Updated at')

    class Meta:
        abstract = True


class BaseModel(TimestampedModel):
    """Base model with common fields and methods"""
    is_active = models.BooleanField(default=True, verbose_name='Active')

    class Meta:
        abstract = True
