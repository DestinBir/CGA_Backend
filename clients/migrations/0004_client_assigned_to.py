from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('clients', '0003_alter_clientdocument_document'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='client',
            name='assigned_to',
            field=models.ForeignKey(
                blank=True,
                limit_choices_to={'is_core_team': True},
                null=True,
                on_delete=models.deletion.SET_NULL,
                related_name='supervised_clients',
                to=settings.AUTH_USER_MODEL,
                verbose_name='Assigné à',
            ),
        ),
    ]