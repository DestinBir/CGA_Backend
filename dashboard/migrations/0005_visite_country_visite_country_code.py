from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0004_visite'),
    ]

    operations = [
        migrations.AddField(
            model_name='visite',
            name='country',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
        migrations.AddField(
            model_name='visite',
            name='country_code',
            field=models.CharField(blank=True, default='', max_length=3),
        ),
    ]
