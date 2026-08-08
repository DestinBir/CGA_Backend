from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('services', '0003_add_servicecarousel'),
    ]

    operations = [
        migrations.RenameField(
            model_name='service',
            old_name='name_fr',
            new_name='name',
        ),
        migrations.RenameField(
            model_name='service',
            old_name='description_fr',
            new_name='description',
        ),
        migrations.RenameField(
            model_name='servicefeature',
            old_name='feature_fr',
            new_name='feature',
        ),
        migrations.RenameField(
            model_name='servicecarousel',
            old_name='title_fr',
            new_name='title',
        ),
        migrations.RenameField(
            model_name='servicecarousel',
            old_name='description_fr',
            new_name='description',
        ),
        migrations.RemoveField(
            model_name='service',
            name='name_en',
        ),
        migrations.RemoveField(
            model_name='service',
            name='description_en',
        ),
        migrations.RemoveField(
            model_name='servicefeature',
            name='feature_en',
        ),
        migrations.RemoveField(
            model_name='servicecarousel',
            name='title_en',
        ),
        migrations.RemoveField(
            model_name='servicecarousel',
            name='description_en',
        ),
    ]
