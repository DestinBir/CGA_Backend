from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core'
    label = 'core'
    verbose_name = 'Core Infrastructure'

    def ready(self):
        """Import signals when app is ready"""
        import apps.core.status.signals  # noqa
        import apps.core.notifications.handlers  # noqa
