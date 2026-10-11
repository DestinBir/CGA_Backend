"""
Management command to populate test data for hiring system
Usage: python manage.py populate_hiring_test_data
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from website.models import JobListing, JobApplication
import json


class Command(BaseCommand):
    help = 'Populate test data for hiring system with custom questions'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🚀 Creating test data for hiring system...'))

        # Define custom questions for different job types
        dev_questions = {
            "questions": [
                {
                    "id": "q1",
                    "text": "Expliquez brièvement votre expérience avec Django",
                    "type": "textarea",
                    "required": True,
                    "options": []
                },
                {
                    "id": "q2",
                    "text": "Quels frameworks frontend avez-vous utilisés?",
                    "type": "multiple_choice",
                    "required": True,
                    "options": ["React", "Vue.js", "Angular", "Svelte", "Autre"]
                },
                {
                    "id": "q3",
                    "text": "Quel est votre niveau de français?",
                    "type": "choice",
                    "required": False,
                    "options": ["Débutant", "Intermédiaire", "Avancé", "Bilingue"]
                },
                {
                    "id": "q4",
                    "text": "Avez-vous une expérience avec Docker?",
                    "type": "text",
                    "required": False,
                    "options": []
                }
            ]
        }

        design_questions = {
            "questions": [
                {
                    "id": "q1",
                    "text": "Décrivez votre processus de design UX/UI",
                    "type": "textarea",
                    "required": True,
                    "options": []
                },
                {
                    "id": "q2",
                    "text": "Quels outils de design maîtrisez-vous?",
                    "type": "multiple_choice",
                    "required": True,
                    "options": ["Figma", "Adobe XD", "Sketch", "InVision", "Autre"]
                },
                {
                    "id": "q3",
                    "text": "Avez-vous une expérience avec le design système?",
                    "type": "choice",
                    "required": True,
                    "options": ["Oui", "Non", "Un peu"]
                },
                {
                    "id": "q4",
                    "text": "Lien vers votre portfolio",
                    "type": "text",
                    "required": True,
                    "options": []
                }
            ]
        }

        # Create test job listings
        job_data = [
            {
                'title': 'Développeur Django Senior',
                'slug': 'developpeur-django-senior',
                'description': 'Rejoignez notre équipe CODEGA en tant que développeur Django expérimenté. Vous travaillerez sur des projets modernes avec une équipe talentueuse.',
                'short_description': 'Développeur Django avec 5+ ans d\'expérience',
                'category': 'full_time',
                'experience_level': 'senior',
                'required_skills': 'Django, Python, PostgreSQL, REST API, Docker',
                'service_pole': 'CODEGA',
                'team_size': '8-10 personnes',
                'reporting_to': 'CTO',
                'salary_min': 2500,
                'salary_max': 4500,
                'salary_currency': 'USD',
                'benefits': 'Télétravail, Assurance santé, Formation continue, Bonus annuel',
                'location': 'Bukavu, RDC',
                'is_remote': True,
                'status': 'published',
                'contact_email': 'hr@cga-group.com',
                'contact_person': 'Marie Dubois',
                'deadline': None,
                'questions': dev_questions,
            },
            {
                'title': 'Designer UX/UI Junior',
                'slug': 'designer-uxui-junior',
                'description': 'Nous cherchons un jeune designer UX/UI passionné pour rejoindre notre équipe CGA DESIGN. C\'est une belle opportunité pour débuter votre carrière.',
                'short_description': 'Designer UX/UI pour rejoindre notre équipe créative',
                'category': 'full_time',
                'experience_level': 'junior',
                'required_skills': 'Figma, Adobe XD, Design Thinking, Prototypage',
                'service_pole': 'CGA DESIGN',
                'team_size': '5-6 personnes',
                'reporting_to': 'Lead Designer',
                'salary_min': 800,
                'salary_max': 1500,
                'salary_currency': 'USD',
                'benefits': 'Environnement créatif, Matériel fourni, Projets variés',
                'location': 'Bukavu, RDC',
                'is_remote': True,
                'status': 'published',
                'contact_email': 'design@cga-group.com',
                'contact_person': 'Pierre Martin',
                'deadline': None,
                'questions': design_questions,
            },
            {
                'title': 'Technicien Réseau & Sécurité',
                'slug': 'technicien-reseau-securite',
                'description': 'Postulez pour rejoindre l\'équipe CGA NETWORK. Vous serez responsable de la gestion et la sécurité de nos infrastructures.',
                'short_description': 'Spécialiste en réseaux et sécurité informatique',
                'category': 'full_time',
                'experience_level': 'mid',
                'required_skills': 'Cisco, Linux, Firewall, VPN, AWS',
                'service_pole': 'CGA NETWORK',
                'team_size': '4-5 personnes',
                'reporting_to': 'Network Manager',
                'salary_min': 1800,
                'salary_max': 3000,
                'salary_currency': 'USD',
                'benefits': 'Certifications payées, On-call allowance, Équipement de pointe',
                'location': 'Bukavu, RDC',
                'is_remote': False,
                'status': 'published',
                'contact_email': 'network@cga-group.com',
                'contact_person': 'Jean Dupont',
                'deadline': None,
                'questions': {
                    "questions": [
                        {
                            "id": "q1",
                            "text": "Décrivez votre expérience en gestion de réseaux",
                            "type": "textarea",
                            "required": True,
                            "options": []
                        },
                        {
                            "id": "q2",
                            "text": "Certifications obtenues",
                            "type": "text",
                            "required": False,
                            "options": []
                        }
                    ]
                },
            },
        ]

        # Create job listings
        jobs = []
        for job_info in job_data:
            job, created = JobListing.objects.update_or_create(
                slug=job_info['slug'],
                defaults=job_info
            )
            jobs.append(job)
            status_msg = "créée" if created else "mise à jour"
            self.stdout.write(self.style.SUCCESS(f'✓ Offre "{job.title}" {status_msg}'))

        # Create test applications with answers
        applicants_data = [
            {
                'job': jobs[0],
                'full_name': 'Alain Kalala',
                'email': 'alain.kalala@example.com',
                'phone': '+243 97 123 4567',
                'desired_position': 'Développeur Django Senior',
                'service_pole': 'CODEGA',
                'experience_level': 'senior',
                'availability_date': timezone.now().date(),
                'portfolio_url': 'https://github.com/alainkalala',
                'linkedin_url': 'https://linkedin.com/in/alainkalala',
                'cover_letter': 'Je suis passionné par Django et j\'aime créer des applications robustes et scalables. Avec 7 ans d\'expérience en développement web, je suis prêt à rejoindre une équipe dynamique.',
                'cv': None,
                'application_type': 'job',
                'status': 'new',
                'answers': {
                    'q1': 'J\'utilise Django depuis 7 ans. J\'ai une solide expérience avec les ORM, les signals, le middleware et les decorateurs.',
                    'q2': ['React', 'Vue.js'],
                    'q3': 'Avancé',
                    'q4': 'Oui, j\'utilise Docker dans tous mes projets pour l\'isolation et le déploiement.'
                }
            },
            {
                'job': jobs[0],
                'full_name': 'Sophie Mwamba',
                'email': 'sophie.mwamba@example.com',
                'phone': '+243 97 789 0123',
                'desired_position': 'Développeur Django Senior',
                'service_pole': 'CODEGA',
                'experience_level': 'senior',
                'availability_date': timezone.now().date(),
                'portfolio_url': 'https://github.com/sophiemwamba',
                'linkedin_url': 'https://linkedin.com/in/sophiemwamba',
                'cover_letter': 'Développeuse fullstack avec une expertise particulière en Django et React. J\'aime les défis techniques et les projets impactants.',
                'cv': None,
                'application_type': 'job',
                'status': 'screening',
                'answers': {
                    'q1': 'Mon expérience Django couvre les APIs REST, les websockets, et l\'optimisation des performances. J\'aime aussi contribuer à l\'architecture système.',
                    'q2': ['React'],
                    'q3': 'Intermédiaire',
                    'q4': 'Oui, j\'utilise Docker et Kubernetes pour l\'orchestration.'
                }
            },
            {
                'job': jobs[1],
                'full_name': 'Marc Nsengiyumva',
                'email': 'marc.nsengiyumva@example.com',
                'phone': '+243 97 456 7890',
                'desired_position': 'Designer UX/UI Junior',
                'service_pole': 'CGA DESIGN',
                'experience_level': 'junior',
                'availability_date': timezone.now().date(),
                'portfolio_url': 'https://dribbble.com/marcns',
                'linkedin_url': 'https://linkedin.com/in/marcnsengiyumva',
                'cover_letter': 'Designer passionné par l\'UX/UI avec une formation en design digital. Enthousiaste à l\'idée de rejoindre une équipe créative et de contribuer à des projets innovants.',
                'cv': None,
                'application_type': 'job',
                'status': 'interview',
                'answers': {
                    'q1': 'Je commence par comprendre les utilisateurs via des interviews et des personas. Ensuite, je crée des wireframes et des prototypes interactifs pour valider mes hypothèses.',
                    'q2': ['Figma', 'Adobe XD'],
                    'q3': 'Oui',
                    'q4': 'https://dribbble.com/marcns'
                }
            },
            {
                'job': jobs[1],
                'full_name': 'Priscille Kasereka',
                'email': 'priscille.kasereka@example.com',
                'phone': '+243 97 234 5678',
                'desired_position': 'Designer UX/UI Junior',
                'service_pole': 'CGA DESIGN',
                'experience_level': 'junior',
                'availability_date': timezone.now().date(),
                'portfolio_url': 'https://dribbble.com/priscillek',
                'linkedin_url': 'https://linkedin.com/in/priscillekasereka',
                'cover_letter': 'Designer junior avec une passion pour créer des interfaces accessibles et intuitives. Je m\'intéresse particulièrement au design inclusif.',
                'cv': None,
                'application_type': 'job',
                'status': 'accepted',
                'answers': {
                    'q1': 'Mon approche UX est centrée sur l\'utilisateur. J\'utilise Figma pour prototyper et tester rapidement avec les utilisateurs.',
                    'q2': ['Figma'],
                    'q3': 'Oui',
                    'q4': 'https://dribbble.com/priscillek'
                }
            },
        ]

        # Create applications
        for app_data in applicants_data:
            job = app_data.pop('job')
            app, created = JobApplication.objects.update_or_create(
                email=app_data['email'],
                desired_position=app_data['desired_position'],
                defaults={**app_data}
            )
            status_msg = "créée" if created else "mise à jour"
            self.stdout.write(self.style.SUCCESS(f'✓ Candidature de {app.full_name} ({app.status}) {status_msg}'))

        self.stdout.write(self.style.SUCCESS('\n✅ Test data population terminée!'))
        self.stdout.write(f'\n📊 Résumé:')
        self.stdout.write(f'   • {len(jobs)} offres d\'emploi')
        self.stdout.write(f'   • {len(applicants_data)} candidatures')
