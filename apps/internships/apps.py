from django.apps import AppConfig


class InternshipsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'internships'
    verbose_name = 'Gestion des stages'

    def ready(self):
        import internships.signals  # noqa: F401
