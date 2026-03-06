# Generated manually to update contact information

from django.db import migrations


def update_contact_info(apps, schema_editor):
    """
    Met à jour les informations de contact dans les pages légales existantes
    """
    LegalPage = apps.get_model('website', 'LegalPage')
    
    # Nouvelles informations
    new_email = 'contact@codegrowthalive.com'
    new_website = 'www.codegrowthalive.com'
    new_phones = '+243 983 728 624 / +243 970 075 385 / +243 894 097 071'
    new_headquarters = 'Bukavu, RD Congo'
    
    # Mettre à jour la page Mentions Légales
    try:
        mentions_legales = LegalPage.objects.get(slug='mentions-legales')
        
        # Remplacer les anciennes infos dans le contenu français
        mentions_legales.content_fr = mentions_legales.content_fr.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        ).replace(
            '+243 905 250 715', new_phones
        ).replace(
            '14, Avenue Mulendema, Cahi District, Ibanda Commune, Bukavu, South Kivu, DRC',
            new_headquarters
        ).replace(
            '14, Avenue Mulendema, Quartier Cahi, Commune d\'Ibanda, Bukavu, Sud-Kivu, RDC',
            new_headquarters
        )
        
        # Remplacer les anciennes infos dans le contenu anglais
        mentions_legales.content_en = mentions_legales.content_en.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        ).replace(
            '+243 905 250 715', new_phones
        ).replace(
            '14, Avenue Mulendema, Cahi District, Ibanda Commune, Bukavu, South Kivu, DRC',
            new_headquarters
        )
        
        # Mettre à jour les champs directs
        mentions_legales.headquarters_address = new_headquarters
        mentions_legales.save()
        
        print(f"✓ Updated Mentions Légales with new contact info")
    except LegalPage.DoesNotExist:
        print("⚠ Mentions Légales page not found")
    
    # Mettre à jour la page Politique de Confidentialité
    try:
        privacy = LegalPage.objects.get(slug='politique-confidentialite')
        privacy.content_fr = privacy.content_fr.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        )
        privacy.content_en = privacy.content_en.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        )
        privacy.save()
        print(f"✓ Updated Privacy Policy with new contact info")
    except LegalPage.DoesNotExist:
        print("⚠ Privacy Policy page not found")
    
    # Mettre à jour la page Conditions d'Utilisation
    try:
        terms = LegalPage.objects.get(slug='conditions-utilisation')
        terms.content_fr = terms.content_fr.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        )
        terms.content_en = terms.content_en.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        )
        terms.save()
        print(f"✓ Updated Terms of Use with new contact info")
    except LegalPage.DoesNotExist:
        print("⚠ Terms of Use page not found")
    
    # Mettre à jour la page Statuts
    try:
        statuts = LegalPage.objects.get(slug='statuts')
        statuts.content_fr = statuts.content_fr.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        ).replace(
            '14, Avenue Mulendema, Quartier Cahi, Commune d\'Ibanda, Bukavu, Sud-Kivu, RDC',
            new_headquarters
        )
        statuts.content_en = statuts.content_en.replace(
            'contact@cga.cd', new_email
        ).replace(
            'www.cga.cd', new_website
        ).replace(
            '14, Avenue Mulendema, Cahi District, Ibanda Commune, Bukavu, South Kivu, DRC',
            new_headquarters
        )
        statuts.headquarters_address = new_headquarters
        statuts.save()
        print(f"✓ Updated Statuts with new contact info")
    except LegalPage.DoesNotExist:
        print("⚠ Statuts page not found")


def reverse_contact_info(apps, schema_editor):
    """
    Fonction de rollback (optionnelle)
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0006_populate_legal_pages'),
    ]

    operations = [
        migrations.RunPython(update_contact_info, reverse_contact_info),
    ]
