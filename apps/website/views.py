from apps.products.models import Product
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import TemplateView, DetailView, FormView, ListView, View, CreateView
from django.contrib import messages
from django.urls import reverse_lazy
from django.http import Http404, JsonResponse
from django.core.mail import send_mail
from django.conf import settings
from django.conf import settings as django_settings
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
import logging

from apps.core.utils.ratelimit import rate_limit

logger = logging.getLogger(__name__)
from django.db.models import Avg, F
from django.db.models import Q
from django.utils import timezone
import logging
from apps.services.models import Service
from apps.projects.models import Project
from apps.website.models import (
    HomePage, Testimonial, TeamMember, Contact, Quote, SiteSettings, NewsletterSubscription,
    NewsletterUnsubscribe, Partner, LegalPage, Technology, PortfolioProject, Feedback,
    JobApplication, JobListing,
)
from apps.accounts.models import User
from apps.finance.models import Award
from .forms import ContactForm, NewsletterForm, QuoteForm, FeedbackForm, JobApplicationForm
from apps.core.notifications import (
    send_contact_form_confirmation,
    notify_contact_received,
    send_newsletter_confirmation,
    notify_newsletter_system,
)

logger = logging.getLogger(__name__)


def send_feedback_confirmation(feedback):
    """Envoyer un email de confirmation après soumission de feedback"""
    subject = 'Merci pour votre avis!'
    message = f"""
Bonjour {feedback.name},

Merci d'avoir partagé votre avis avec nous!
Nous l'examinons attentivement et nous vous tiendrons informé.

Vol avis:
{feedback.message}

Note: {'⭐' * feedback.rating}

Cordialement,
L'équipe CGA
    """
    try:
        from apps.core.notifications.email import send_email_async
        send_email_async(
            subject,
            [feedback.email],
            html_message=message.replace('\n', '<br>'),
            from_email=settings.DEFAULT_FROM_EMAIL,
        )
    except Exception as e:
        logger.error(f"Erreur lors de l'envoi du mail de confirmation feedback: {e}")


POLE_ICONS = {
    'codega': 'fa-solid fa-code',
    'cga-design': 'fa-solid fa-palette',
    'formation': 'fa-solid fa-graduation-cap',
    'cga-network': 'fa-solid fa-network-wired',
}

SERVICE_POLES = {
    'codega': {
        'slug': 'codega',
        'name': 'CODEGA: Développement & Ingénierie',
        'hero_title': 'CODEGA: Le cœur technique de CGA',
        'hero_subtitle': 'Des solutions logicielles sur mesure qui résolvent de vrais problèmes opérationnels',
        'stack': ['React', 'Django', 'Flutter', 'Python', 'Node.js', 'PostgreSQL', 'AI/ML'],
        'sections': [
            {
                'title': 'Développement Web & Mobile',
                'items': [
                    'Sites vitrines professionnels',
                    'Applications e-commerce',
                    'Applications métiers sur mesure',
                    'Applications mobiles (Android/iOS) avec Flutter',
                    'PWA (Progressive Web Apps)',
                    'Support mode offline (adapté réalités congolaises)',
                ],
            },
            {
                'title': 'Solutions de Gestion ERP/CRM',
                'items': [
                    'Automatisation facturation & comptabilité',
                    'Gestion de stock en temps réel',
                    'Gestion de la relation client (CRM)',
                    'Tableaux de bord & reporting',
                    'Gestion des ressources humaines',
                ],
            },
            {
                'title': 'Partenariat & Sous-traitance',
                'items': [
                    'Co-développement de projets d\'envergure',
                    'Frontend React / Backend Django',
                    'Revue de code & audit technique',
                    'Accompagnement technique de startups',
                ],
            },
        ],
        'references': ['Projet FISTULE (Hôpital de Panzi)', 'Projet DIGITM'],
        'categories': ['development', 'erp_crm'],
    },
    'cga-design': {
        'slug': 'cga-design',
        'name': 'CGA DESIGN: Création Graphique & Multimédia',
        'hero_title': 'CGA DESIGN: L\'image compte autant que la fonction',
        'hero_subtitle': 'Votre identité visuelle, pensée pour marquer les esprits et renforcer votre crédibilité',
        'stack': ['Branding', 'Motion', 'Photo/Video', 'Creative Suite'],
        'sections': [
            {
                'title': 'Identité Visuelle',
                'items': [
                    'Conception de logos professionnels',
                    'Chartes graphiques complètes',
                    'Design de cartes de visite & papeterie',
                    'Branding complet (couleurs, typo, ton)',
                    'Refonte d\'identité visuelle',
                ],
            },
            {
                'title': 'Production Multimédia',
                'items': [
                    'Vidéos promotionnelles & institutionnelles',
                    'Motion design & animations',
                    'Podcasts & contenus audio',
                    'Montage vidéo professionnel',
                    'Contenu pour réseaux sociaux',
                ],
            },
            {
                'title': 'Communication Digitale',
                'items': [
                    'Design de posts & stories réseaux sociaux',
                    'Newsletters & emailings graphiques',
                    'Bannières publicitaires digitales',
                    'Présentations PowerPoint professionnelles',
                    'Supports imprimés (flyers, affiches, roll-up)',
                ],
            },
        ],
        'references': ['Identités de marque locales', 'Kits communication entreprise'],
        'categories': ['design'],
    },
    'formation': {
        'slug': 'formation',
        'name': 'ÉDUCATION & FORMATION',
        'hero_title': 'Formation: Nourrir les esprits par le code',
        'hero_subtitle': 'Des formations pratiques pour maîtriser les compétences du futur',
        'stack': ['HTML/CSS/JS', 'React', 'Python', 'Pandas', 'Scikit-learn'],
        'audience': 'Entreprises · Équipes · Particuliers · Étudiants',
        'sections': [
            {
                'title': 'Développement Web',
                'items': [
                    'HTML, CSS, JavaScript fondamentaux',
                    'React.js (frontend moderne)',
                    'Node.js / Django (backend)',
                    'Bases de données (SQL & NoSQL)',
                    'Durée : flexible (sessions intensives ou progressives)',
                ],
            },
            {
                'title': 'Programmation Python & Algorithmes',
                'items': [
                    'Python fondamentaux',
                    'Structures de données & algorithmes',
                    'Automatisation & scripting',
                    'Projets pratiques',
                ],
            },
            {
                'title': 'Data Science & Machine Learning',
                'items': [
                    'Analyse de données avec Pandas/NumPy',
                    'Visualisation (Matplotlib, Seaborn)',
                    'Introduction au Machine Learning (Scikit-learn)',
                    'Projets data réels',
                ],
            },
            {
                'title': 'Logiciels de bureau & Numérique',
                'items': [
                    'Suite Microsoft Office avancée',
                    'Google Workspace',
                    'Outils de productivité',
                    'Sécurité informatique de base',
                ],
            },
        ],
        'references': ['Bootcamps étudiants', 'Formation intra-entreprise'],
        'formats': ['Présentiel à Bukavu', 'En ligne (à distance)', 'Formation intra-entreprise (sur site client)', 'Certifications à l\'issue'],
        'categories': ['training'],
    },
    'cga-network': {
        'slug': 'cga-network',
        'name': 'CGA NETWORK: Réseaux, Sécurité & Connectivité',
        'hero_title': 'CGA NETWORK: Votre infrastructure, notre priorité',
        'hero_subtitle': 'Connectivité stable, sécurité garantie pour maisons et bureaux',
        'stack': ['LAN/WLAN', 'VLAN', 'CCTV', 'Cloud', 'Infra IT'],
        'sections': [
            {
                'title': 'Réseaux LAN/WLAN',
                'items': [
                    'Installation de réseaux filaires (LAN) pour bureaux',
                    'Déploiement Wi-Fi professionnel (WLAN)',
                    'Configuration de routeurs, switches & access points',
                    'Réseaux sécurisés avec VLAN',
                    'Extension et optimisation de réseaux existants',
                ],
            },
            {
                'title': 'Vidéosurveillance (CCTV)',
                'items': [
                    'Installation de systèmes de caméras IP',
                    'Configuration de NVR/DVR',
                    'Accès à distance via smartphone',
                    'Câblage & installation complète',
                    'Maintenance & support',
                ],
            },
            {
                'title': 'Infrastructure IT',
                'items': [
                    'Configuration de serveurs locaux',
                    'Mise en place de solutions cloud',
                    'Maintenance matérielle (ordinateurs, périphériques)',
                    'Diagnostic & dépannage réseau',
                    'Audit d\'infrastructure existante',
                ],
            },
            {
                'title': 'Connectivité Internet',
                'items': [
                    'Distribution de connexion Internet',
                    'Partage de connexion sécurisé',
                    'Solutions pour zones avec connectivité limitée',
                    'Optimisation de bande passante',
                ],
            },
        ],
        'references': ['Installations LAN/WLAN', 'Déploiements CCTV et maintenance'],
        'categories': ['infrastructure'],
    },
}


class HomeView(TemplateView):
    template_name = 'website/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'CGA - Code, Growth Alive'
        context['homepage'] = HomePage.objects.filter(is_active=True).first()
        context['services'] = Service.objects.filter(is_active=True).order_by('order')[:6]
        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:3]
        context['recent_projects'] = Project.objects.filter(status='completed')[:3]
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        context['technologies'] = Technology.objects.filter(is_active=True).order_by('category', 'order', 'name')
        context['featured_portfolio'] = PortfolioProject.objects.filter(is_active=True, is_featured=True).order_by('order')[:6]
        if not context['featured_portfolio']:
            context['featured_portfolio'] = PortfolioProject.objects.filter(is_active=True).order_by('order', '-year')[:6]
        context['public_products'] = Product.objects.filter(is_public=True)
        context['open_jobs'] = JobListing.objects.filter(
            status='published',
        ).filter(Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())).order_by('-published_at')[:3]
        context['awards'] = Award.objects.filter(is_public=True).order_by('-award_date')[:3]

        site_settings = SiteSettings.get_settings().sync_public_statistics()
        context['site_settings'] = site_settings
        context['clients_count'] = site_settings.clients_count
        context['projects_count'] = site_settings.projects_completed
        context['team_count'] = site_settings.team_members_count
        context['years_experience'] = site_settings.years_experience

        poles_route_map = {
            'codega': 'website:service_codega',
            'cga-design': 'website:service_cga_design',
            'formation': 'website:service_formation',
            'cga-network': 'website:service_cga_network',
        }
        poles_summary_map = {
            'codega': 'Ingénierie logicielle pour applications web, mobiles et systèmes métier.',
            'cga-design': 'Identités visuelles, supports de communication et contenus multimédias.',
            'formation': 'Programmes de formation techniques et opérationnels pour les équipes.',
            'cga-network': 'Déploiement et sécurisation d\'infrastructures réseau et IT.',
        }
        poles_short_name = {
            'codega': 'CODEGA',
            'cga-design': 'CGA DESIGN',
            'formation': 'FORMATION',
            'cga-network': 'CGA NETWORK',
        }
        services_by_pole = []
        for pole in SERVICE_POLES.values():
            services_by_pole.append({
                'slug': pole['slug'],
                'name': pole['name'],
                'short_name': poles_short_name.get(pole['slug'], pole['name']),
                'summary': poles_summary_map.get(pole['slug'], pole['hero_subtitle']),
                'hero_subtitle': pole['hero_subtitle'],
                'stack': pole['stack'][:4],
                'icon_class': POLE_ICONS.get(pole['slug'], 'fa-solid fa-layer-group'),
                'url_name': poles_route_map.get(pole['slug']),
            })

        context['service_poles'] = services_by_pole
        return context


class AboutView(TemplateView):
    template_name = 'website/about.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'À Propos'
        context['team_members'] = TeamMember.objects.filter(is_active=True)
        context['core_team'] = User.objects.filter(is_core_team=True, is_active=True).order_by('display_order', 'first_name')
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        context['awards'] = Award.objects.filter(is_public=True).order_by('-award_date')

        from datetime import date

        from django.db.models import Q

        from apps.internships.models import Certificate, Intern
        interns = Intern.objects.filter(is_public=True).select_related('internship', 'mentor').order_by('full_name')
        context['interns'] = interns
        certificates = (
            Certificate.objects
            .filter(
                status='issued',
                intern__in=interns,
            )
            .filter(Q(intern__status='completed') | Q(intern__end_date__lte=date.today()))
            .select_related('intern')
        )
        context['certificates_by_intern'] = {cert.intern_id: cert for cert in certificates}
        context['interns_with_certificate'] = {cert.intern_id for cert in certificates}

        site_settings = SiteSettings.get_settings().sync_public_statistics()
        context['services_count'] = site_settings.services_count
        context['projects_count'] = site_settings.projects_completed
        context['clients_count'] = site_settings.clients_count
        context['years_experience'] = site_settings.years_experience
        return context


class ServicesView(TemplateView):
    template_name = 'website/services.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nos Services'
        services = Service.objects.filter(is_active=True).prefetch_related('features').order_by('order', 'name')
        context['services'] = services

        # Group by category for tab navigation
        from collections import defaultdict
        by_cat = defaultdict(list)
        for s in services:
            by_cat[s.get_category_display()].append(s)
        context['services_by_category'] = dict(by_cat)
        context['categories'] = list(by_cat.keys())

        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:2]
        poles_route_map = {
            'codega': 'website:service_codega',
            'cga-design': 'website:service_cga_design',
            'formation': 'website:service_formation',
            'cga-network': 'website:service_cga_network',
        }
        poles_summary_map = {
            'codega': 'Ingénierie logicielle pour applications web, mobiles et systèmes métier avec exigences de fiabilité et de performance.',
            'cga-design': 'Conception d’identités visuelles, supports de communication et contenus multimédias alignés aux objectifs de marque.',
            'formation': 'Programmes de formation structurés pour renforcer les compétences techniques et opérationnelles des équipes.',
            'cga-network': 'Déploiement et sécurisation d’infrastructures réseau pour garantir continuité de service et maîtrise des risques.',
        }

        services_by_pole = []
        covered_service_ids = set()

        for pole in SERVICE_POLES.values():
            pole_services = services.filter(category__in=pole.get('categories', []))
            covered_service_ids.update(pole_services.values_list('id', flat=True))
            services_by_pole.append({
                'slug': pole['slug'],
                'name': pole['name'],
                'hero_subtitle': pole['hero_subtitle'],
                'summary': poles_summary_map.get(pole['slug'], pole['hero_subtitle']),
                'stack': pole['stack'][:4],
                'icon_class': POLE_ICONS.get(pole['slug'], 'fa-solid fa-layer-group'),
                'url_name': poles_route_map.get(pole['slug']),
                'services': pole_services,
                'services_count': pole_services.count(),
            })

        context['service_poles'] = services_by_pole
        context['orphan_services'] = services.exclude(id__in=covered_service_ids)
        return context


class ServicePoleDetailView(TemplateView):
    template_name = 'website/service_pole_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        pole = kwargs.get('pole')
        if pole not in SERVICE_POLES:
            raise Http404('Pôle de service introuvable')

        pole_data = SERVICE_POLES[pole]
        context['pole_data'] = pole_data
        context['page_title'] = pole_data['name']
        
        # Add pole order for alternating layout
        pole_order = list(SERVICE_POLES.keys()).index(pole)
        context['pole_order'] = pole_order
        context['is_even_pole'] = pole_order % 2 == 0
        
        context['process_steps'] = [
            {'icon_class': 'fa-regular fa-clipboard', 'title': 'Consultation gratuite', 'description': 'Analyse de vos besoins'},
            {'icon_class': 'fa-solid fa-ruler-combined', 'title': 'Proposition & Devis', 'description': 'Solution adaptée + budget clair'},
            {'icon_class': 'fa-solid fa-gears', 'title': 'Réalisation', 'description': 'Développement/exécution avec suivi régulier'},
            {'icon_class': 'fa-solid fa-rocket', 'title': 'Livraison & Support', 'description': 'Mise en production + accompagnement post-livraison'},
        ]

        context['other_poles'] = [
            value for key, value in SERVICE_POLES.items() if key != pole
        ]

        context['model_services'] = Service.objects.filter(
            is_active=True,
            category__in=pole_data.get('categories', [])
        ).prefetch_related('features').order_by('order', 'name')

        context['featured_portfolio'] = PortfolioProject.objects.filter(
            is_active=True
        ).order_by('-is_featured', 'order', '-year')[:4]

        context['site_settings'] = SiteSettings.get_settings()
        return context


class ServiceDetailView(DetailView):
    model = Service
    template_name = 'website/service_detail.html'
    context_object_name = 'service'

    def get_queryset(self):
        return Service.objects.filter(is_active=True).prefetch_related('features')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        context['related_services'] = Service.objects.filter(
            is_active=True, category=self.object.category
        ).exclude(pk=self.object.pk)[:3]
        context['related_projects'] = PortfolioProject.objects.filter(
            is_active=True, service=self.object
        )[:4]
        return context


class PortfolioView(TemplateView):
    template_name = 'website/portfolio.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Portfolio: Nos Réalisations'
        category = self.request.GET.get('category', '')
        projects = PortfolioProject.objects.filter(is_active=True).prefetch_related('technologies', 'team_members')
        if category:
            projects = projects.filter(category=category)
        context['projects'] = projects.order_by('-is_featured', 'order', '-year')
        context['categories'] = PortfolioProject.CATEGORY_CHOICES
        context['active_category'] = category

        site_settings = SiteSettings.get_settings().sync_public_statistics()
        context['projects_count'] = site_settings.projects_completed
        context['clients_count'] = site_settings.clients_count
        return context


class PortfolioProjectDetailView(DetailView):
    model = PortfolioProject
    template_name = 'website/portfolio_detail.html'
    context_object_name = 'project'

    def get_queryset(self):
        return PortfolioProject.objects.filter(is_active=True).prefetch_related('technologies', 'team_members')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        context['related'] = PortfolioProject.objects.filter(
            is_active=True, category=self.object.category
        ).exclude(pk=self.object.pk)[:3]
        return context


class TeamMemberDetailView(DetailView):
    model = User
    template_name = 'website/team_member.html'
    context_object_name = 'member'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        return User.objects.filter(is_core_team=True, is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        member = self.object
        context['page_title'] = member.get_full_name() or member.username
        context['skills'] = member.get_skills_list()
        context['social_links'] = [
            {'label': 'LinkedIn', 'url': member.linkedin, 'icon': 'fa-brands fa-linkedin'},
            {'label': 'GitHub', 'url': member.github, 'icon': 'fa-brands fa-github'},
            {'label': 'Twitter', 'url': member.twitter, 'icon': 'fa-brands fa-x-twitter'},
            {'label': 'Instagram', 'url': member.instagram, 'icon': 'fa-brands fa-instagram'},
            {'label': 'Facebook', 'url': member.facebook, 'icon': 'fa-brands fa-facebook'},
            {'label': 'Site web', 'url': member.website_url, 'icon': 'fa-solid fa-globe'},
        ]
        context['member_projects'] = PortfolioProject.objects.filter(
            is_active=True, team_members=member
        ).order_by('-year')
        context['other_members'] = User.objects.filter(
            is_core_team=True, is_active=True
        ).exclude(pk=member.pk).order_by('display_order')[:4]
        return context


@method_decorator(rate_limit(key='contact', max_requests=5, period=60), name='post')
class ContactView(FormView):
    template_name = 'website/contact.html'
    form_class = ContactForm
    success_url = reverse_lazy('website:contact')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Contact'
        return context

    def form_valid(self, form):
        contact = form.save()
        
        try:
            # Send confirmation email to user
            send_contact_form_confirmation(contact)
            
            # Notify admin
            notify_contact_received(contact)
        except Exception as e:
            logger.error("Error sending contact email: %s", e)
        
        messages.success(self.request, 'Votre message a été enregistré avec succès. Notre équipe vous contactera bientôt.')
        return super().form_valid(form)


@method_decorator(rate_limit(key='quote', max_requests=5, period=60), name='post')
class QuoteView(FormView):
    template_name = 'website/quote.html'
    form_class = QuoteForm
    success_url = reverse_lazy('website:quote')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Demande de Devis'
        context['services'] = Service.objects.filter(is_active=True)
        return context

    def form_valid(self, form):
        quote = form.save()
        messages.success(self.request,
            'Votre demande de devis a été enregistrée avec succès. Nous vous contacterons dans les plus brefs délais.')
        return super().form_valid(form)


@method_decorator(rate_limit(key='job_apply', max_requests=5, period=60), name='post')
class JobApplicationView(FormView):
    template_name = 'website/job_application.html'
    form_class = JobApplicationForm
    success_url = reverse_lazy('website:job_application')

    def get_initial(self):
        initial = super().get_initial()
        application_type = self.kwargs.get('type') or self.request.GET.get('type')
        if application_type in {'job', 'internship'}:
            initial['application_type'] = application_type
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Candidature'
        context['applications_count'] = JobApplication.objects.count()
        return context

    def form_valid(self, form):
        application = form.save()
        label = 'stage' if application.is_internship else 'emploi'
        messages.success(
            self.request,
            f'Votre candidature {label} a été enregistrée avec succès. Notre équipe reviendra vers vous après analyse.'
        )
        return super().form_valid(form)


@method_decorator(rate_limit(key='newsletter', max_requests=5, period=60), name='post')
class NewsletterSubscribeView(FormView):
    template_name = 'website/newsletter.html'
    form_class = NewsletterForm
    success_url = reverse_lazy('website:newsletter')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Newsletter'
        context['subscriber_count'] = NewsletterSubscription.objects.filter(status='active').count()
        return context

    def form_valid(self, form):
        newsletter_subscription = NewsletterSubscription.subscribe(
            email=form.cleaned_data['email'],
            name=form.cleaned_data.get('name', ''),
            source='newsletter_form',
        )
        if newsletter_subscription.status == 'active':
            messages.info(self.request, 'Votre abonnement est déjà confirmé.')
            return super().form_valid(form)

        try:
            send_newsletter_confirmation(
                newsletter_subscription,
                confirm_url=self.request.build_absolute_uri(
                    newsletter_subscription.get_confirm_url()
                ),
            )
        except Exception:
            logger.exception("Error sending newsletter confirmation")
            messages.error(self.request, "Impossible d'envoyer l'email de confirmation. Veuillez réessayer.")
            return super().form_valid(form)

        try:
            notify_newsletter_system(
                newsletter_subscription.email,
                newsletter_subscription.name
            )
        except Exception:
            logger.exception("Error notifying newsletter system")

        messages.success(
            self.request,
            'Un email de confirmation vous a été envoyé. '
            'Veuillez cliquer sur le lien pour confirmer votre abonnement.'
        )
        return super().form_valid(form)


class NewsletterConfirmSubscribeView(View):
    """Confirme l'abonnement d'un visiteur via le lien reçu par email."""

    def get(self, request, token):
        sub = get_object_or_404(NewsletterSubscription, token=token)

        if sub.status == 'active':
            messages.info(request, 'Votre abonnement est déjà confirmé.')
        elif sub.status == 'unsubscribed':
            messages.warning(request, 'Cet abonnement a été désactivé.')
        else:
            sub.confirm()
            messages.success(request, 'Merci ! Votre abonnement est confirmé.')

        return redirect('website:newsletter')


class NewsletterUnsubscribeView(View):
    """Désabonne un visiteur via le lien présent en bas des newsletters."""

    def get(self, request, token):
        sub = get_object_or_404(NewsletterSubscription, token=token)

        if sub.status == 'unsubscribed':
            messages.info(request, 'Vous êtes déjà désabonné.')
            return redirect('website:newsletter')

        context = {
            'page_title': 'Se désabonner',
            'subscription': sub,
        }
        return render(request, 'website/newsletter_unsubscribe.html', context)

    def post(self, request, token):
        sub = get_object_or_404(NewsletterSubscription, token=token)
        reason = request.POST.get('reason', '').strip()

        sub.unsubscribe()

        NewsletterUnsubscribe.objects.create(
            subscription=sub,
            email=sub.email,
            reason=reason,
        )

        messages.success(request, 'Vous êtes désabonné. Vous ne recevrez plus nos communications.')
        return redirect('website:newsletter')


class LegalPageView(DetailView):
    model = LegalPage
    template_name = 'website/legal.html'
    context_object_name = 'page'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        return LegalPage.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


# ========== FEEDBACKS (Avis & Évaluations - Pages Publiques) ==========

class FeedbackListView(ListView):
    """Page publique pour voir les avis et évaluations approuvés"""
    model = Feedback
    template_name = 'website/feedbacks/list.html'
    context_object_name = 'feedbacks'
    paginate_by = 12
    
    def get_queryset(self):
        return Feedback.objects.filter(status='approved').order_by('-is_featured', '-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Avis et Évaluations'
        context['total_feedbacks'] = Feedback.objects.filter(status='approved').count()
        context['avg_rating'] = Feedback.objects.filter(status='approved').aggregate(avg=Avg('rating'))['avg'] or 0
        context['rating_distribution'] = {
            '5': Feedback.objects.filter(status='approved', rating=5).count(),
            '4': Feedback.objects.filter(status='approved', rating=4).count(),
            '3': Feedback.objects.filter(status='approved', rating=3).count(),
            '2': Feedback.objects.filter(status='approved', rating=2).count(),
            '1': Feedback.objects.filter(status='approved', rating=1).count(),
        }
        return context


@method_decorator(rate_limit(key='feedback', max_requests=5, period=60), name='post')
class FeedbackCreateView(CreateView):
    """Formulaire de soumission d'avis des visiteurs"""
    model = Feedback
    form_class = FeedbackForm
    template_name = 'website/feedbacks/form.html'
    success_url = reverse_lazy('website:feedback_list')
    
    def form_valid(self, form):
        # Envoyer email de confirmation
        try:
            send_feedback_confirmation(form.instance)
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi du mail de confirmation feedback: {e}")
        
        messages.success(self.request, 'Merci pour votre avis! Il sera examiné par notre équipe.')
        return super().form_valid(form)


class FeedbackDetailView(DetailView):
    """Détail d'un avis approuvé"""
    model = Feedback
    template_name = 'website/feedbacks/detail.html'
    context_object_name = 'feedback'
    
    def get_queryset(self):
        return Feedback.objects.filter(status='approved')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f"Avis de {self.object.name}"
        context['related_feedbacks'] = Feedback.objects.filter(
            status='approved',
            service=self.object.service
        ).exclude(pk=self.object.pk)[:5]
        return context


# ==================== JOB LISTINGS (PUBLIC) ====================

class JobListingsView(ListView):
    """Liste publique des offres d'emploi"""
    model = JobListing
    template_name = 'website/jobs/list.html'
    context_object_name = 'jobs'
    paginate_by = 12
    
    def get_queryset(self):
        queryset = JobListing.objects.filter(status='published').filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        ).order_by('-published_at')
        
        # Filter by job type
        job_type = self.request.GET.get('job_type')
        if job_type:
            queryset = queryset.filter(job_type=job_type)
        
        # Filter by experience level
        level = self.request.GET.get('level')
        if level:
            queryset = queryset.filter(experience_level__in=[level, 'all'])
        
        # Filter by location/remote
        is_remote = self.request.GET.get('remote')
        if is_remote == 'yes':
            queryset = queryset.filter(is_remote=True)
        elif is_remote == 'no':
            queryset = queryset.filter(is_remote=False)
        
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(service_pole__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Offres d\'Emploi'
        context['total_jobs'] = JobListing.objects.filter(status='published').filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        ).count()
        context['job_types'] = JobListing.JOB_TYPE_CHOICES
        context['experience_levels'] = JobListing.EXPERIENCE_LEVEL_CHOICES
        return context


class JobListingDetailView(DetailView):
    """Détail d'une offre d'emploi avec formulaire de candidature"""
    model = JobListing
    template_name = 'website/jobs/detail.html'
    context_object_name = 'job'
    slug_field = 'slug'
    
    def get_queryset(self):
        return JobListing.objects.filter(status='published').filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        )
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        
        # Use dynamic form with questions
        from apps.website.forms import create_application_form_with_questions
        application_type = 'internship' if self.object.job_type == 'stage' else 'job'
        context['application_form'] = create_application_form_with_questions(
            self.object,
            initial={
                'application_type': application_type,
                'desired_position': self.object.title,
            }
        )
        
        context['related_jobs'] = JobListing.objects.filter(
            status='published',
        ).filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate()),
            job_type=self.object.job_type
        ).exclude(pk=self.object.pk)[:4]
        
        # Count applications for this job
        context['application_count'] = JobApplication.objects.filter(
            desired_position__icontains=self.object.title,
            status__in=['new', 'screening', 'interview']
        ).count()
        
        return context
    
    def post(self, request, *args, **kwargs):
        """Handle inline application submission with custom questions"""
        from apps.website.forms import create_application_form_with_questions
        self.object = self.get_object()
        job = self.object
        application_type = 'internship' if job.job_type == 'stage' else 'job'

        if not job.is_open:
            messages.error(request, 'Cette offre n\'accepte plus de candidatures.')
            return redirect(self.request.path)

        post_data = request.POST.copy()
        post_data['application_type'] = application_type
        post_data['desired_position'] = job.title

        form = create_application_form_with_questions(job, post_data, request.FILES)
        
        if form.is_valid():
            application = form.save(commit=False)
            application.application_type = application_type
            application.desired_position = job.title
            if job.service_pole and not application.service_pole:
                application.service_pole = job.service_pole
            
            # Extract answers from form (question_* fields)
            answers = {}
            for field_name, field_value in form.cleaned_data.items():
                if field_name.startswith('question_'):
                    # question_q1 -> q1
                    question_id = field_name.replace('question_', '')
                    answers[question_id] = field_value
            
            application.answers = answers if answers else {}
            application.save()
            JobListing.objects.filter(pk=job.pk).update(application_count=F('application_count') + 1)
            
            # Subscribe to newsletter
            NewsletterSubscription.subscribe(
                email=application.email,
                name=application.full_name,
                phone=application.phone,
                source='job_application'
            )
            
            # Send confirmation email to applicant
            from apps.core.notifications.email import send_job_application_confirmation
            send_job_application_confirmation(application, job)
            
            messages.success(
                request,
                f'Candidature reçue! Nous examinons votre dossier. Un email de confirmation a été envoyé à {application.email}.'
            )
            return redirect(self.request.path)
        else:
            messages.error(request, 'Votre candidature n\'a pas pu être envoyée. Vérifiez les champs signalés ci-dessous.')
            # Re-render the template with form errors instead of redirecting
            context = self.get_context_data(**kwargs)
            context['application_form'] = form
            return self.render_to_response(context)


class InternshipListingsView(JobListingsView):
    """Liste des offres de stage"""
    template_name = 'website/careers/internships.html'
    
    def get_queryset(self):
        queryset = super().get_queryset()
        return queryset.filter(job_type='stage')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Offres de Stage'
        return context
