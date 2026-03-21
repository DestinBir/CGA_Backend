from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0012_newsletter_subscription_sync'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='newslettersubscription',
            options={'ordering': ['-subscribed_at']},
        ),
    ]
