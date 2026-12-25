from django.contrib.auth import get_user_model
from django.contrib.sitemaps import Sitemap
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.internships.models import Internship
from apps.services.models import Service
from apps.website.models import JobListing, LegalPage, PortfolioProject


class StaticPageSitemap(Sitemap):
    def items(self):
        return [
            'website:home', 'website:about', 'website:services',
            'website:service_codega', 'website:service_cga_design',
            'website:service_formation', 'website:service_cga_network',
            'website:portfolio', 'website:contact', 'website:job_listings',
            'internships:list', 'internships:intern_directory', 'website:feedback_list',
        ]

    def location(self, item):
        return reverse(item)


class ServiceSitemap(Sitemap):
    def items(self):
        return Service.objects.filter(is_active=True)

    def location(self, item):
        return reverse('website:service_detail', kwargs={'slug': item.slug})

    def lastmod(self, item):
        return item.updated_at


class PortfolioSitemap(Sitemap):
    def items(self):
        return PortfolioProject.objects.filter(is_active=True)

    def location(self, item):
        return reverse('website:portfolio_detail', kwargs={'slug': item.slug})


class JobSitemap(Sitemap):
    def items(self):
        return JobListing.objects.filter(status='published').filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        )

    def lastmod(self, item):
        return item.updated_at


class InternshipSitemap(Sitemap):
    def items(self):
        return Internship.objects.filter(status='published')

    def lastmod(self, item):
        return item.updated_at


class TeamSitemap(Sitemap):
    def items(self):
        return get_user_model().objects.filter(is_core_team=True, is_active=True).exclude(slug='')

    def location(self, item):
        return reverse('website:team_member', kwargs={'slug': item.slug})


class LegalSitemap(Sitemap):
    def items(self):
        return LegalPage.objects.filter(is_active=True)

    def location(self, item):
        return reverse('website:legal_page', kwargs={'slug': item.slug})

    def lastmod(self, item):
        return item.updated_at


sitemaps = {
    'pages': StaticPageSitemap,
    'services': ServiceSitemap,
    'portfolio': PortfolioSitemap,
    'jobs': JobSitemap,
    'internships': InternshipSitemap,
    'team': TeamSitemap,
    'legal': LegalSitemap,
}
