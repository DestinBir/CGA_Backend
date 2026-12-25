from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_user_portfolio_bio_en_user_portfolio_bio_fr_and_more'),
    ]

    operations = [
        migrations.RenameField(
            model_name='user',
            old_name='position_fr',
            new_name='position',
        ),
        migrations.RenameField(
            model_name='user',
            old_name='bio_fr',
            new_name='bio',
        ),
        migrations.RenameField(
            model_name='user',
            old_name='portfolio_bio_fr',
            new_name='portfolio_bio',
        ),
        migrations.RemoveField(
            model_name='user',
            name='position_en',
        ),
        migrations.RemoveField(
            model_name='user',
            name='bio_en',
        ),
        migrations.RemoveField(
            model_name='user',
            name='portfolio_bio_en',
        ),
    ]
