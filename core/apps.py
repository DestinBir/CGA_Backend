from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = 'Core Infrastructure'

    def ready(self):
        """Import signals when app is ready"""
        import core.status.signals  # noqa
        import core.notifications.handlers  # noqa
