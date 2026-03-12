from django.db import migrations


SERVICES = [
    {
        "name_fr": "Développement Web & Mobile",
        "name_en": "Web & Mobile Development",
        "slug": "developpement-web-mobile",
        "category": "development",
        "icon": "fas fa-code",
        "order": 1,
        "description_fr": (
            "Nous concevons et développons des applications web et mobiles sur mesure, "
            "performantes et évolutives. De la landing page élégante à la plateforme SaaS complexe, "
            "notre équipe maîtrise React, Vue.js, Django, Node.js, Flutter et Swift pour livrer des "
            "expériences numériques exceptionnelles qui convertissent et fidélisent vos utilisateurs."
        ),
        "description_en": (
            "We design and develop custom web and mobile applications, performant and scalable. "
            "From elegant landing pages to complex SaaS platforms, our team masters React, Vue.js, "
            "Django, Node.js, Flutter and Swift to deliver exceptional digital experiences."
        ),
        "features": [
            "Applications web React / Vue.js / Next.js",
            "Applications mobiles iOS & Android (Flutter, Swift, Kotlin)",
            "Progressive Web Apps (PWA)",
            "API REST & GraphQL",
            "Intégration de paiements en ligne",
            "Optimisation SEO & performances",
            "Tests automatisés & CI/CD",
            "Maintenance & évolution continue",
        ],
    },
    {
        "name_fr": "Intelligence Artificielle & Data",
        "name_en": "Artificial Intelligence & Data",
        "slug": "intelligence-artificielle-data",
        "category": "ai",
        "icon": "fas fa-brain",
        "order": 2,
        "description_fr": (
            "Nous transformons vos données brutes en avantages concurrentiels grâce à l'IA et au Machine Learning. "
            "De la prédiction à la recommandation, de la vision par ordinateur au traitement du langage naturel (NLP), "
            "nos ingénieurs IA conçoivent des modèles sur mesure déployés en production et intégrés à vos systèmes existants."
        ),
        "description_en": (
            "We transform your raw data into competitive advantages through AI and Machine Learning. "
            "From prediction to recommendation, our AI engineers design custom models deployed in production."
        ),
        "features": [
            "Machine Learning & Deep Learning sur mesure",
            "Traitement du Langage Naturel (NLP / LLM)",
            "Vision par ordinateur & reconnaissance d'images",
            "Tableaux de bord analytiques & Business Intelligence",
            "Pipelines ETL & Data Engineering",
            "Automatisation intelligente des processus (RPA)",
            "Chatbots & assistants virtuels",
            "Déploiement de modèles en production (MLOps)",
        ],
    },
    {
        "name_fr": "ERP / CRM & Business Solutions",
        "name_en": "ERP / CRM & Business Solutions",
        "slug": "erp-crm-business",
        "category": "erp_crm",
        "icon": "fas fa-briefcase",
        "order": 3,
        "description_fr": (
            "Nous digitalisez vos processus métier avec des ERP et CRM adaptés à vos besoins. "
            "Gestion des stocks, facturation, RH, relation client, comptabilité — nous déployons Odoo, "
            "développons des solutions personnalisées et intégrons vos outils existants pour une vue "
            "unifiée de votre entreprise en temps réel."
        ),
        "description_en": (
            "We digitize your business processes with ERPs and CRMs tailored to your needs. "
            "Stock management, invoicing, HR, customer relations — we deploy Odoo and develop custom solutions."
        ),
        "features": [
            "Déploiement & personnalisation Odoo ERP",
            "CRM sur mesure (gestion pipeline, leads, clients)",
            "Système de facturation & comptabilité",
            "Gestion des ressources humaines (RH)",
            "Gestion de stock & logistique",
            "Tableaux de bord temps réel",
            "Intégration avec outils tiers (Stripe, Mpesa, etc.)",
            "Formation & accompagnement des équipes",
        ],
    },
    {
        "name_fr": "Infrastructure & Cloud",
        "name_en": "Infrastructure & Cloud",
        "slug": "infrastructure-cloud",
        "category": "infrastructure",
        "icon": "fas fa-cloud",
        "order": 4,
        "description_fr": (
            "Nous architecturons et opérons des infrastructures cloud robustes, sécurisées et rentables. "
            "AWS, GCP, Azure, OVH — nous choisissons la meilleure stack pour votre charge. "
            "Docker, Kubernetes, Terraform, GitHub Actions : notre équipe DevOps délivre des pipelines "
            "automatisés qui réduisent vos délais de mise en production de 80%."
        ),
        "description_en": (
            "We architect and operate robust, secure and cost-effective cloud infrastructures. "
            "AWS, GCP, Azure — our DevOps team delivers automated pipelines that reduce your time to market."
        ),
        "features": [
            "Architecture cloud AWS / GCP / Azure",
            "Conteneurisation Docker & orchestration Kubernetes",
            "Infrastructure as Code (Terraform, Ansible)",
            "CI/CD pipelines (GitHub Actions, GitLab CI)",
            "Monitoring & alerting (Prometheus, Grafana)",
            "Sauvegarde & reprise après sinistre (DRP)",
            "Optimisation des coûts cloud",
            "Migration de systèmes on-premise vers le cloud",
        ],
    },
    {
        "name_fr": "Cybersécurité",
        "name_en": "Cybersecurity",
        "slug": "cybersecurite",
        "category": "infrastructure",
        "icon": "fas fa-shield-alt",
        "order": 5,
        "description_fr": (
            "Protégez vos actifs numériques contre les menaces croissantes. "
            "Notre équipe réalise des audits de sécurité complets, des tests de pénétration, "
            "met en place des SIEM et des politiques de sécurité conformes aux normes internationales (ISO 27001, RGPD). "
            "Nous formons également vos équipes aux bonnes pratiques de cybersécurité."
        ),
        "description_en": (
            "Protect your digital assets against growing threats. "
            "Our team conducts full security audits, penetration tests, and implements SIEM systems."
        ),
        "features": [
            "Audit de sécurité & analyse des vulnérabilités",
            "Tests de pénétration (Pentest)",
            "Mise en conformité RGPD / ISO 27001",
            "Implémentation SIEM & SOC",
            "Sécurisation des APIs & applications web",
            "Formation sécurité pour équipes",
            "Politique de mots de passe & authentification MFA",
            "Plan de réponse aux incidents",
        ],
    },
    {
        "name_fr": "Design & Expérience Utilisateur",
        "name_en": "Design & User Experience",
        "slug": "design-experience-utilisateur",
        "category": "design",
        "icon": "fas fa-palette",
        "order": 6,
        "description_fr": (
            "Le design n'est pas une option, c'est un avantage concurrentiel. "
            "Notre équipe créative conçoit des identités visuelles mémorables, des interfaces utilisateur "
            "intuitives et des expériences numériques qui engagent. De la recherche UX au prototypage Figma, "
            "en passant par les design systems, nous faisons de votre produit une référence esthétique et fonctionnelle."
        ),
        "description_en": (
            "Design is not an option, it's a competitive advantage. "
            "Our creative team designs memorable visual identities, intuitive UIs and digital experiences that engage."
        ),
        "features": [
            "Recherche UX & audit d'utilisabilité",
            "Wireframes & prototypes interactifs Figma",
            "Design systems & composants réutilisables",
            "Identité visuelle & branding",
            "Design d'interfaces web & mobile (UI)",
            "Motion design & micro-interactions",
            "Tests utilisateurs & itérations",
            "Handoff développeurs (Zeplin, Storybook)",
        ],
    },
]


def populate_services(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    ServiceFeature = apps.get_model('services', 'ServiceFeature')

    for svc_data in SERVICES:
        features = svc_data.pop('features', [])
        svc, _ = Service.objects.get_or_create(
            slug=svc_data['slug'],
            defaults=svc_data,
        )
        # Update fields if already exists
        for k, v in svc_data.items():
            setattr(svc, k, v)
        svc.save()

        # Recreate features
        ServiceFeature.objects.filter(service=svc).delete()
        for i, feat in enumerate(features):
            ServiceFeature.objects.create(
                service=svc,
                feature_fr=feat,
                feature_en=feat,
                order=i,
            )


def remove_services(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    for svc_data in SERVICES:
        Service.objects.filter(slug=svc_data['slug']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('services', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(populate_services, remove_services),
    ]
