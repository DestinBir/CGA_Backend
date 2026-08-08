from django.db import migrations


def replace_legacy_contact_emails(apps, schema_editor):
    LegalPage = apps.get_model('website', 'LegalPage')
    SiteSettings = apps.get_model('website', 'SiteSettings')
    target_email = 'info@codegrowthalive.com'
    legacy_patterns = [
        'contact@cga.cd',
        'contact@cga.com',
        'contact@codegrowthalive.com',
    ]

    for page in LegalPage.objects.order_by():
        content = page.content or ''
        updated = content
        for legacy in legacy_patterns:
            updated = updated.replace(legacy, target_email)
        if updated != content:
            page.content = updated
            page.save(update_fields=['content'])

    SiteSettings.objects.exclude(email_address='').update(email_address=target_email)


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0013_alter_newslettersubscription_options'),
    ]

    operations = [
        migrations.RenameField(
            model_name='homepage',
            old_name='hero_title_fr',
            new_name='hero_title',
        ),
        migrations.RenameField(
            model_name='homepage',
            old_name='hero_subtitle_fr',
            new_name='hero_subtitle',
        ),
        migrations.RenameField(
            model_name='homepage',
            old_name='about_title_fr',
            new_name='about_title',
        ),
        migrations.RenameField(
            model_name='homepage',
            old_name='about_text_fr',
            new_name='about_text',
        ),
        migrations.RenameField(
            model_name='testimonial',
            old_name='testimonial_fr',
            new_name='testimonial',
        ),
        migrations.RenameField(
            model_name='teammember',
            old_name='position_fr',
            new_name='position',
        ),
        migrations.RenameField(
            model_name='teammember',
            old_name='bio_fr',
            new_name='bio',
        ),
        migrations.RenameField(
            model_name='sitesettings',
            old_name='address_fr',
            new_name='address',
        ),
        migrations.RenameField(
            model_name='sitesettings',
            old_name='working_hours_fr',
            new_name='working_hours',
        ),
        migrations.RenameField(
            model_name='sitesettings',
            old_name='newsletter_description_fr',
            new_name='newsletter_description',
        ),
        migrations.RenameField(
            model_name='sitesettings',
            old_name='meta_description_fr',
            new_name='meta_description',
        ),
        migrations.RenameField(
            model_name='partner',
            old_name='description_fr',
            new_name='description',
        ),
        migrations.RenameField(
            model_name='portfolioproject',
            old_name='title_fr',
            new_name='title',
        ),
        migrations.RenameField(
            model_name='portfolioproject',
            old_name='description_fr',
            new_name='description',
        ),
        migrations.RenameField(
            model_name='legalpage',
            old_name='title_fr',
            new_name='title',
        ),
        migrations.RenameField(
            model_name='legalpage',
            old_name='content_fr',
            new_name='content',
        ),
        migrations.RemoveField(
            model_name='homepage',
            name='hero_title_en',
        ),
        migrations.RemoveField(
            model_name='homepage',
            name='hero_subtitle_en',
        ),
        migrations.RemoveField(
            model_name='homepage',
            name='about_title_en',
        ),
        migrations.RemoveField(
            model_name='homepage',
            name='about_text_en',
        ),
        migrations.RemoveField(
            model_name='testimonial',
            name='testimonial_en',
        ),
        migrations.RemoveField(
            model_name='teammember',
            name='position_en',
        ),
        migrations.RemoveField(
            model_name='teammember',
            name='bio_en',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='address_en',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='working_hours_en',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='newsletter_description_en',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='meta_description_en',
        ),
        migrations.RemoveField(
            model_name='partner',
            name='description_en',
        ),
        migrations.RemoveField(
            model_name='portfolioproject',
            name='title_en',
        ),
        migrations.RemoveField(
            model_name='portfolioproject',
            name='description_en',
        ),
        migrations.RemoveField(
            model_name='legalpage',
            name='title_en',
        ),
        migrations.RemoveField(
            model_name='legalpage',
            name='content_en',
        ),
        migrations.RunPython(replace_legacy_contact_emails, migrations.RunPython.noop),
    ]
