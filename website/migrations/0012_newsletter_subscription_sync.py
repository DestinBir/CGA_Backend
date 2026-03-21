from django.db import migrations, models


def sync_existing_subscribers(apps, schema_editor):
    NewsletterSubscription = apps.get_model('website', 'NewsletterSubscription')
    Contact = apps.get_model('website', 'Contact')
    Quote = apps.get_model('website', 'Quote')
    Client = apps.get_model('clients', 'Client')

    def subscribe(email, name='', phone='', source='manual'):
        cleaned_email = (email or '').strip().lower()
        if not cleaned_email:
            return
        subscription, created = NewsletterSubscription.objects.get_or_create(
            email=cleaned_email,
            defaults={
                'name': name or '',
                'phone': phone or '',
                'source': source,
                'is_active': True,
            },
        )
        if not created:
            updated = False
            if name and not subscription.name:
                subscription.name = name
                updated = True
            if phone and not subscription.phone:
                subscription.phone = phone
                updated = True
            if subscription.source == 'manual' and source != 'manual':
                subscription.source = source
                updated = True
            if not subscription.is_active:
                subscription.is_active = True
                updated = True
            if updated:
                subscription.save()

    for contact in Contact.objects.all():
        subscribe(contact.email, contact.name, contact.phone, 'website_contact')

    for quote in Quote.objects.all():
        subscribe(quote.email, quote.contact_name, quote.phone, 'quote_request')

    for client in Client.objects.all():
        subscribe(client.email, client.contact_person or client.name, client.phone, 'client_record')


class Migration(migrations.Migration):

    dependencies = [
        ('clients', '0001_initial'),
        ('website', '0011_feedback'),
    ]

    operations = [
        migrations.AddField(
            model_name='newslettersubscription',
            name='phone',
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name='newslettersubscription',
            name='source',
            field=models.CharField(
                choices=[
                    ('manual', 'Inscription manuelle'),
                    ('newsletter_form', 'Formulaire newsletter'),
                    ('website_contact', 'Formulaire de contact'),
                    ('quote_request', 'Demande de devis'),
                    ('client_record', 'Fiche client'),
                ],
                default='manual',
                max_length=30,
            ),
        ),
        migrations.RunPython(sync_existing_subscribers, migrations.RunPython.noop),
    ]
