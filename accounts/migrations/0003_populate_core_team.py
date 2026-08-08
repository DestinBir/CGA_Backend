# Generated manually for CGA Backend

import secrets

from django.db import migrations
from django.contrib.auth.hashers import make_password


def create_core_team_members(apps, schema_editor):
    """
    Crée les comptes des membres de l'équipe principale (Core Team) de CGA.
    Each user receives a random temporary password and must change it on first login.
    """
    User = apps.get_model('accounts', 'User')
    
    # Generate a random 16-char alphanumeric password (never used — user must reset)
    temporary_password = secrets.token_urlsafe(16)
    default_password = make_password(temporary_password)
    
    core_team_members = [
        {
            'username': 'destin.biringanine',
            'email': 'destin@cga-group.com',
            'first_name': 'Destin',
            'last_name': 'BIRINGANINE',
            'role': 'direction',
            'is_core_team': True,
            'is_staff': True,
            'is_active': True,
            'position_fr': 'Directeur Général (CEO)',
            'position_en': 'Chief Executive Officer (CEO)',
            'bio_fr': 'Visionnaire et fondateur de CGA, Destin BIRINGANINE dirige l\'entreprise avec une passion pour l\'innovation technologique et l\'impact social. Fort d\'une expérience en développement logiciel et gestion d\'entreprise, il oriente la stratégie globale de CGA vers l\'excellence et la croissance durable.',
            'bio_en': 'Visionary and founder of CGA, Destin BIRINGANINE leads the company with a passion for technological innovation and social impact. With experience in software development and business management, he steers CGA\'s overall strategy toward excellence and sustainable growth.',
            'display_order': 1,
            'phone': '+243 900 000 001',
        },
        {
            'username': 'benedict.lubembela',
            'email': 'benedict@cga-group.com',
            'first_name': 'Benedict',
            'last_name': 'LUBEMBELA',
            'role': 'direction',
            'is_core_team': True,
            'is_staff': True,
            'is_active': True,
            'position_fr': 'Directeur Technique (CTO)',
            'position_en': 'Chief Technology Officer (CTO)',
            'bio_fr': 'Expert en architecture logicielle et nouvelles technologies, Benedict LUBEMBELA supervise l\'ensemble des projets techniques de CGA. Son expertise en développement full-stack et son souci du détail garantissent la qualité de nos solutions.',
            'bio_en': 'Expert in software architecture and emerging technologies, Benedict LUBEMBELA oversees all of CGA\'s technical projects. His full-stack development expertise and attention to detail ensure the quality of our solutions.',
            'display_order': 2,
            'phone': '+243 900 000 002',
        },
        {
            'username': 'delphin.birindwa',
            'email': 'delphin@cga-group.com',
            'first_name': 'Delphin',
            'last_name': 'BIRINDWA',
            'role': 'finance',
            'is_core_team': True,
            'is_staff': True,
            'is_active': True,
            'position_fr': 'Directeur Financier (CFO)',
            'position_en': 'Chief Financial Officer (CFO)',
            'bio_fr': 'Responsable de la santé financière de CGA, Delphin BIRINDWA gère les budgets, les investissements et assure la transparence financière. Son expertise comptable et son sens stratégique contribuent à la stabilité et à la croissance de l\'entreprise.',
            'bio_en': 'Responsible for CGA\'s financial health, Delphin BIRINDWA manages budgets, investments and ensures financial transparency. His accounting expertise and strategic sense contribute to the company\'s stability and growth.',
            'display_order': 3,
            'phone': '+243 900 000 003',
        },
        {
            'username': 'akonkwa.isaac',
            'email': 'akonkwa@cga-group.com',
            'first_name': 'Akonkwa',
            'last_name': 'ISAAC',
            'role': 'marketing',
            'is_core_team': True,
            'is_staff': True,
            'is_active': True,
            'position_fr': 'Responsable Marketing & Ventes',
            'position_en': 'Marketing & Sales Manager',
            'bio_fr': 'Spécialiste en stratégies marketing et développement commercial, Akonkwa ISAAC pilote la stratégie de communication de CGA et développe notre portefeuille clients. Son approche créative et orientée résultats booste notre visibilité.',
            'bio_en': 'Specialist in marketing strategies and business development, Akonkwa ISAAC leads CGA\'s communication strategy and develops our client portfolio. His creative, results-oriented approach boosts our visibility.',
            'display_order': 4,
            'phone': '+243 900 000 004',
        },
        {
            'username': 'elie.amani',
            'email': 'elie@cga-group.com',
            'first_name': 'Elie',
            'last_name': 'AMANI',
            'role': 'marketing',
            'is_core_team': True,
            'is_staff': True,
            'is_active': True,
            'position_fr': 'Responsable Prospection & Relation Client',
            'position_en': 'Business Development & Client Relations Manager',
            'bio_fr': 'Expert en prospection commerciale et gestion de la relation client, Elie AMANI assure un suivi personnalisé de chaque client et identifie de nouvelles opportunités d\'affaires. Son sens du service et sa réactivité font de lui un atout précieux.',
            'bio_en': 'Expert in business prospecting and customer relationship management, Elie AMANI provides personalized follow-up for each client and identifies new business opportunities. His service mindset and responsiveness make him a valuable asset.',
            'display_order': 5,
            'phone': '+243 900 000 005',
        },
        {
            'username': 'jibu.maroyi',
            'email': 'jibu@cga-group.com',
            'first_name': 'Jibu',
            'last_name': 'MAROYI Benjamin',
            'role': 'employee',
            'is_core_team': True,
            'is_staff': False,
            'is_active': True,
            'position_fr': 'Directeur CGA DESIGN',
            'position_en': 'CGA DESIGN Director',
            'bio_fr': 'Créatif talentueux et directeur du pôle CGA DESIGN, Jibu MAROYI Benjamin est responsable de toutes nos créations graphiques, visuelles et multimédias. Son œil artistique et sa maîtrise des outils de design donnent vie à l\'identité visuelle de nos clients.',
            'bio_en': 'Talented creative and director of the CGA DESIGN division, Jibu MAROYI Benjamin is responsible for all our graphic, visual and multimedia creations. His artistic eye and mastery of design tools bring our clients\' visual identity to life.',
            'display_order': 6,
            'phone': '+243 900 000 006',
        },
    ]
    
    for member_data in core_team_members:
        # Only create if doesn't already exist
        if not User.objects.filter(username=member_data['username']).exists():
            # Add hashed password to the data
            member_data['password'] = default_password
            user = User.objects.create(**member_data)
            print(f"✓ Created Core Team member: {member_data['first_name']} {member_data['last_name']}")
        else:
            print(f"✗ Skipped (already exists): {member_data['first_name']} {member_data['last_name']}")


def remove_core_team_members(apps, schema_editor):
    """
    Supprime les comptes créés (rollback)
    """
    User = apps.get_model('accounts', 'User')
    
    usernames = [
        'destin.biringanine',
        'benedict.lubembela',
        'delphin.birindwa',
        'akonkwa.isaac',
        'elie.amani',
        'jibu.maroyi',
    ]
    
    User.objects.filter(username__in=usernames, is_core_team=True).delete()
    print(f"✓ Removed {len(usernames)} Core Team members")


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_user_bio_en_user_bio_fr_user_display_order_and_more'),
    ]

    operations = [
        migrations.RunPython(create_core_team_members, remove_core_team_members),
    ]
