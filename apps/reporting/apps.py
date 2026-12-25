from django.apps import AppConfig


class ReportingConfig(AppConfig):
    name = 'apps.reporting'
    label = 'reporting'
    verbose_name = 'Rapports'

    def ready(self):
        from django.utils.module_loading import autodiscover_modules
        autodiscover_modules('reports')
