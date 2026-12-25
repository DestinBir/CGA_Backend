from django.apps import AppConfig


class CrmConfig(AppConfig):
    name = 'apps.crm'
    label = 'crm'
    verbose_name = 'Relation client'

    def ready(self):
        from . import signals  # noqa: F401
