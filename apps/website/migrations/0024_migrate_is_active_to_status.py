from django.db import migrations
from django.utils import timezone


def migrate_status(apps, schema_editor):
    NewsletterSubscription = apps.get_model('website', 'NewsletterSubscription')
    db_alias = schema_editor.connection.alias

    for sub in NewsletterSubscription.objects.using(db_alias).iterator():
        sub.status = 'active' if sub.is_active else 'unsubscribed'
        if sub.status == 'active' and not sub.confirmed_at:
            sub.confirmed_at = sub.subscribed_at or timezone.now()
        if not sub.token:
            import uuid
            sub.token = uuid.uuid4()
        sub.save()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0023_alter_newsletterlog_options_and_more"),
    ]

    operations = [
        migrations.RunPython(migrate_status, migrations.RunPython.noop),
    ]
