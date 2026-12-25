from django.apps import AppConfig


class AccessConfig(AppConfig):
    name = 'apps.access'
    label = 'access'
    verbose_name = "Contrôle d'accès"

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals  # noqa: F401
        from .catalog import sync_after_migrate

        post_migrate.connect(sync_after_migrate, sender=self, dispatch_uid='access.sync_catalog')
