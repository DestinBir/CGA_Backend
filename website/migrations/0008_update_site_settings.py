# Generated manually to update SiteSettings with new contact information

from django.db import migrations, models


def update_site_settings(apps, schema_editor):
    """
    Met à jour ou crée les paramètres du site avec les nouvelles informations de contact
    """
    SiteSettings = apps.get_model('website', 'SiteSettings')
    
    # Obtenir ou créer les paramètres
    settings_obj, created = SiteSettings.objects.get_or_create(
        is_active=True,
        defaults={
            'clients_count': 500,
            'projects_completed': 50,
            'years_experience': 5,
            'team_members_count': 15,
            'services_count': 10,
        }
    )
    
    # Mettre à jour les informations de contact
    settings_obj.phone_number = '+243 893 027 075 / +243 970 075 385 / +243 894 097 071'
    settings_obj.email_address = 'info@codegrowthalive.com'
    settings_obj.address_fr = 'Bukavu, RD Congo'
    settings_obj.working_hours_fr = 'Lundi - Samedi: 8h00 - 18h00'
    
    # Meta descriptions
    settings_obj.meta_description_fr = 'Code, Growth Alive (CGA) - Solutions numériques innovantes à Bukavu, RDC. Développement web & mobile, IA, transformation digitale. Plus de 500 clients satisfaits.'
    settings_obj.meta_description_en = 'Code, Growth Alive (CGA) - Innovative digital solutions in Bukavu, DRC. Web & mobile development, AI, digital transformation. Over 500 satisfied clients.'
    settings_obj.meta_keywords = 'CGA, Code Growth Alive, développement web Bukavu, développement mobile RDC, intelligence artificielle, transformation digitale, solutions numériques Congo, software development, ERP, CRM, codegrowthalive'
    
    settings_obj.save()
    
    action = "Created" if created else "Updated"
    print(f"✓ {action} SiteSettings with new contact information")
    print(f"  - Email: {settings_obj.email_address}")
    print(f"  - Phone: {settings_obj.phone_number}")
    print(f"  - Address: {settings_obj.address_fr}")


def reverse_site_settings(apps, schema_editor):
    """
    Fonction de rollback (optionnelle)
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0007_update_contact_info'),
    ]

    operations = [
        migrations.AlterField(
            model_name='sitesettings',
            name='phone_number',
            field=models.CharField(blank=True, max_length=100, verbose_name='Téléphone'),
        ),
        migrations.RunPython(update_site_settings, reverse_site_settings),
    ]
