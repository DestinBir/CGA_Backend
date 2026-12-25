from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class ErpConfig(AppConfig):
    name = 'apps.erp'
    label = 'erp'
    verbose_name = 'CGA Enterprise'

    def ready(self):
        autodiscover_modules('resources')
