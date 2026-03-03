#!/usr/bin/env python
"""
Script pour charger des données d'exemple pour CGA
"""
import os
import django
from datetime import datetime, timedelta
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from accounts.models import User
from services.models import Service, ServiceFeature
from clients.models import Client
from projects.models import Project, ProjectMilestone
from finance.models import Invoice
from website.models import HomePage, Testimonial, TeamMember

print("🔄 Chargement des données d'exemple...")

# 1. Home Page Content
print("\n📄 Création du contenu de la page d'accueil...")
if not HomePage.objects.exists():
    HomePage.objects.create(
        hero_title_fr="Code, Growth, Alive",
        hero_title_en="Code, Growth, Alive",
        hero_subtitle_fr="Votre partenaire tech à Bukavu pour transformer vos idées en solutions numériques innovantes",
        hero_subtitle_en="Your tech partner in Bukavu to transform your ideas into innovative digital solutions",
        about_title_fr="À propos de CGA",
        about_title_en="About CGA",
        about_text_fr="CGA (Code, Growth, Alive) est une startup technologique basée à Bukavu, RDC. Nous développons des solutions web et mobile sur mesure pour accompagner la transformation digitale des entreprises.",
        about_text_en="CGA (Code, Growth, Alive) is a technology startup based in Bukavu, DRC. We develop custom web and mobile solutions to support digital transformation for businesses.",
        is_active=True
    )
    print("  ✓ Page d'accueil créée")

# 2. Services
print("\n🛠️  Création des services...")
services_data = [
    {
        'name_fr': 'Développement Web',
        'name_en': 'Web Development',
        'slug': 'developpement-web',
        'category': 'development',
        'description_fr': 'Création de sites web et applications web professionnels, responsive et optimisés pour le SEO.',
        'description_en': 'Creation of professional, responsive and SEO-optimized websites and web applications.',
        'icon': 'fa-code',
        'base_price': Decimal('500.00'),
        'features': [
            {'text_fr': 'Design responsive', 'text_en': 'Responsive design'},
            {'text_fr': 'Optimisation SEO', 'text_en': 'SEO optimization'},
            {'text_fr': 'Backend robuste', 'text_en': 'Robust backend'},
        ]
    },
    {
        'name_fr': 'Applications Mobile',
        'name_en': 'Mobile Applications',
        'slug': 'applications-mobile',
        'category': 'development',
        'description_fr': 'Développement d\'applications mobiles natives et hybrides pour iOS et Android.',
        'description_en': 'Development of native and hybrid mobile applications for iOS and Android.',
        'icon': 'fa-mobile-alt',
        'base_price': Decimal('800.00'),
        'features': [
            {'text_fr': 'iOS & Android', 'text_en': 'iOS & Android'},
            {'text_fr': 'Interface moderne', 'text_en': 'Modern interface'},
            {'text_fr': 'Performance optimale', 'text_en': 'Optimal performance'},
        ]
    },
    {
        'name_fr': 'Intelligence Artificielle',
        'name_en': 'Artificial Intelligence',
        'slug': 'intelligence-artificielle',
        'category': 'ai',
        'description_fr': 'Intégration de solutions IA pour l\'analyse de données, prédictions et automatisation.',
        'description_en': 'Integration of AI solutions for data analysis, predictions and automation.',
        'icon': 'fa-brain',
        'base_price': Decimal('1200.00'),
        'features': [
            {'text_fr': 'Machine Learning', 'text_en': 'Machine Learning'},
            {'text_fr': 'Analyse prédictive', 'text_en': 'Predictive analytics'},
            {'text_fr': 'Automatisation', 'text_en': 'Automation'},
        ]
    },
    {
        'name_fr': 'Consulting Digital',
        'name_en': 'Digital Consulting',
        'slug': 'consulting-digital',
        'category': 'training',
        'description_fr': 'Accompagnement stratégique pour votre transformation digitale et optimisation de vos processus.',
        'description_en': 'Strategic support for your digital transformation and process optimization.',
        'icon': 'fa-chart-line',
        'base_price': Decimal('300.00'),
        'features': [
            {'text_fr': 'Audit technique', 'text_en': 'Technical audit'},
            {'text_fr': 'Stratégie digitale', 'text_en': 'Digital strategy'},
            {'text_fr': 'Optimisation', 'text_en': 'Optimization'},
        ]
    },
]

for service_data in services_data:
    features = service_data.pop('features')
    service, created = Service.objects.get_or_create(
        slug=service_data['slug'],
        defaults=service_data
    )
    if created:
        for feature in features:
            ServiceFeature.objects.create(
                service=service,
                feature_fr=feature['text_fr'],
                feature_en=feature['text_en']
            )
        print(f"  ✓ Service créé: {service.name_fr}")

# 3. Team Members
print("\n👥 Création de l'équipe...")
# Note: TeamMember requires photo field, skipping for sample data

# 4. Testimonials
print("\n💬 Création des témoignages...")
testimonials_data = [
    {
        'client_name': 'Pierre Kasongo',
        'client_company': 'BeeTech SARL',
        'client_position': 'Directeur',
        'testimonial_fr': 'CGA a développé notre site e-commerce avec professionnalisme. L\'équipe est réactive et compétente.',
        'testimonial_en': 'CGA developed our e-commerce website professionally. The team is responsive and competent.',
        'rating': 5,
        'is_featured': True,
    },
    {
        'client_name': 'Espérance Mbuyi',
        'client_company': 'EduTech RDC',
        'client_position': 'Fondatrice',
        'testimonial_fr': 'Notre application mobile a été livrée dans les délais. Un travail de qualité!',
        'testimonial_en': 'Our mobile application was delivered on time. Quality work!',
        'rating': 5,
        'is_featured': True,
    },
]

for testimonial in testimonials_data:
    obj, created = Testimonial.objects.get_or_create(
        client_name=testimonial['client_name'],
        defaults=testimonial
    )
    if created:
        print(f"  ✓ Témoignage ajouté: {testimonial['client_name']}")

# 5. Clients
print("\n🏢 Création des clients...")
clients_data = [
    {
        'name': 'BeeTech SARL',
        'client_type': 'company',
        'email': 'info@beetech.cd',
        'phone': '+243 999 111 222',
        'address': 'Avenue Lumumba, Bukavu',
        'contact_person': 'Pierre Kasongo',
        'status': 'active',
    },
    {
        'name': 'EduTech RDC',
        'client_type': 'company',
        'email': 'contact@edutech.cd',
        'phone': '+243 888 333 444',
        'address': 'Quartier Kasali, Bukavu',
        'contact_person': 'Espérance Mbuyi',
        'status': 'active',
    },
    {
        'name': 'StartUp Hub Bukavu',
        'client_type': 'ngo',
        'email': 'hello@startuphub.cd',
        'phone': '+243 777 555 666',
        'address': 'Centre-ville, Bukavu',
        'contact_person': 'Amani Nkurunziza',
        'status': 'prospect',
    },
]

clients = []
for client_data in clients_data:
    client, created = Client.objects.get_or_create(
        email=client_data['email'],
        defaults=client_data
    )
    clients.append(client)
    if created:
        print(f"  ✓ Client créé: {client.name}")

# 6. Users (employees)
print("\n👤 Création des utilisateurs...")
admin = User.objects.get(username='admin')

employees_data = [
    {
        'username': 'marie_cto',
        'email': 'marie@cga.cd',
        'first_name': 'Marie',
        'last_name': 'Mukendi',
        'role': 'direction',
        'phone': '+243 999 888 777',
    },
    {
        'username': 'paul_pm',
        'email': 'paul@cga.cd',
        'first_name': 'Paul',
        'last_name': 'Bahizi',
        'role': 'project_manager',
        'phone': '+243 888 777 666',
    },
    {
        'username': 'alice_finance',
        'email': 'alice@cga.cd',
        'first_name': 'Alice',
        'last_name': 'Ntumba',
        'role': 'finance',
        'phone': '+243 777 666 555',
    },
]

employees = [admin]
for emp_data in employees_data:
    user, created = User.objects.get_or_create(
        username=emp_data['username'],
        defaults={**emp_data, 'password': 'password123'}
    )
    if created:
        user.set_password('password123')
        user.save()
    employees.append(user)
    if created:
        print(f"  ✓ Utilisateur créé: {user.get_full_name()}")

# 7. Projects
print("\n📊 Création des projets...")
web_dev = Service.objects.get(name_fr='Développement Web')
mobile_app = Service.objects.get(name_fr='Applications Mobile')
ai_service = Service.objects.get(name_fr='Intelligence Artificielle')

projects_data = [
    {
        'name': 'Site E-commerce BeeTech',
        'client': clients[0],
        'service': web_dev,
        'description': 'Développement d\'une plateforme e-commerce complète avec gestion des stocks.',
        'budget': Decimal('5000.00'),
        'total_expenses': Decimal('3200.00'),
        'status': 'in_progress',
        'priority': 'high',
        'start_date': datetime.now().date() - timedelta(days=30),
        'deadline': datetime.now().date() + timedelta(days=30),
        'project_manager': employees[2],
    },
    {
        'name': 'Application Mobile EduTech',
        'client': clients[1],
        'service': mobile_app,
        'description': 'Application mobile d\'apprentissage pour les étudiants.',
        'budget': Decimal('8000.00'),
        'total_expenses': Decimal('6500.00'),
        'status': 'completed',
        'priority': 'medium',
        'start_date': datetime.now().date() - timedelta(days=90),
        'deadline': datetime.now().date() - timedelta(days=10),
        'completion_date': datetime.now().date() - timedelta(days=5),
        'project_manager': employees[2],
    },
    {
        'name': 'Plateforme StartUp Hub',
        'client': clients[2],
        'service': ai_service,
        'description': 'Plateforme de matching entre startups et investisseurs avec IA.',
        'budget': Decimal('15000.00'),
        'total_expenses': Decimal('1500.00'),
        'status': 'planning',
        'priority': 'high',
        'start_date': datetime.now().date() + timedelta(days=15),
        'deadline': datetime.now().date() + timedelta(days=120),
        'project_manager': admin,
    },
]

for proj_data in projects_data:
    project, created = Project.objects.get_or_create(
        name=proj_data['name'],
        defaults=proj_data
    )
    if created:
        # Add team members
        project.team_members.add(employees[1], employees[2])
        
        # Create milestones
        if proj_data['status'] == 'in_progress':
            ProjectMilestone.objects.create(
                project=project,
                title='Phase 1: Design & Maquette',
                description='Conception UI/UX et validation client',
                due_date=project.start_date + timedelta(days=10),
                status='completed'
            )
            ProjectMilestone.objects.create(
                project=project,
                title='Phase 2: Développement Backend',
                description='API et base de données',
                due_date=project.start_date + timedelta(days=30),
                status='in_progress'
            )
        
        print(f"  ✓ Projet créé: {project.name}")

# 8. Invoices
print("\n💰 Création des factures...")
for i, project in enumerate(Project.objects.all()):
    invoice, created = Invoice.objects.get_or_create(
        invoice_number=f'FAC-2024-{str(i+1).zfill(3)}',
        defaults={
            'client': project.client,
            'project': project,
            'amount': project.budget * Decimal('0.5'),  # 50% acompte
            'tax': project.budget * Decimal('0.5') * Decimal('0.16'),  # 16% TVA
            'status': 'paid' if project.status == 'completed' else 'sent',
            'issue_date': project.start_date,
            'due_date': project.start_date + timedelta(days=30),
            'notes': 'Acompte 50% - Paiement avant démarrage',
        }
    )
    if created:
        print(f"  ✓ Facture créée: {invoice.invoice_number}")

print("\n✅ Données d'exemple chargées avec succès!")
print("\n📌 Informations de connexion:")
print("   Username: admin")
print("   Password: admin123")
print("\n🌐 Pour démarrer le serveur:")
print("   python manage.py runserver")
