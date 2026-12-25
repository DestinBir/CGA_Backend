from django.apps import AppConfig


class IntegrationsConfig(AppConfig):
    name = 'apps.integrations'
    label = 'api_management'
    verbose_name = 'API et intégrations'

    def ready(self):
        from . import schema, signals  # noqa: F401
