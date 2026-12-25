from django.apps import AppConfig


class AccountingConfig(AppConfig):
    name = 'apps.accounting'
    label = 'accounting'
    verbose_name = 'Comptabilité'

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals  # noqa: F401

        post_migrate.connect(_open_chart, sender=self, dispatch_uid='accounting.chart')


def _open_chart(sender, using='default', **kwargs):
    from django.db import connections

    from .chart import ensure_chart
    from .models import Account
    if using == 'default' and Account._meta.db_table in connections[using].introspection.table_names():
        ensure_chart()
