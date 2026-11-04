from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0014_award'),
    ]

    operations = [
        migrations.AddField(
            model_name='award',
            name='is_public',
            field=models.BooleanField(default=True, verbose_name='Publier sur le site'),
        ),
    ]
