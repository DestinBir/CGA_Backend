from datetime import timedelta
from xml.etree import ElementTree

from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.services.models import Service
from apps.website.models import JobListing


class SitemapTests(TestCase):
    def test_public_layout_has_accessible_navigation_on_multiple_pages(self):
        for name in ('website:home', 'website:services', 'website:contact'):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, 'href="#public-main"')
                self.assertContains(response, 'id="public-main"')
                self.assertContains(response, 'aria-controls="mobileMenu"')
                self.assertContains(response, 'aria-hidden="true" inert')
                self.assertContains(response, reverse('website:quote'))

    def test_public_pages_with_compact_headers_clear_the_fixed_navigation(self):
        for name in ('website:feedback_list', 'website:feedback_create',
                     'internships:intern_directory', 'internships:certificate_verify'):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, 'public-page-start')

    def test_feedback_form_has_accessible_field_labels_and_rating_group(self):
        response = self.client.get(reverse('website:feedback_create'))
        for field in ('name', 'email', 'subject', 'service', 'message'):
            with self.subTest(field=field):
                self.assertContains(response, f'<label for="id_{field}"')
        self.assertContains(response, '<fieldset>')
        self.assertContains(response, '<legend')
        self.assertContains(response, 'name="rating"', count=5)

    def test_error_pages_keep_their_messages_and_home_link(self):
        for code, heading in (('403', 'Accès refusé'), ('404', 'Page introuvable'),
                              ('500', 'Erreur serveur')):
            with self.subTest(code=code):
                html = render_to_string(f'{code}.html', {'reason': 'Détail du refus'})
                self.assertIn(heading, html)
                self.assertIn('href="/"', html)
                if code == '403':
                    self.assertIn('Détail du refus', html)

    def test_sitemap_includes_only_public_pages(self):
        Service.objects.create(name='Visible', slug='visible', category='development', description='Visible')
        Service.objects.create(name='Hidden', slug='hidden', category='development', description='Hidden', is_active=False)
        common = dict(
            description='Job', job_type='cdi', required_skills='Python',
            location='Bukavu', contact_email='jobs@example.com',
        )
        JobListing.objects.create(title='Open', slug='open', status='published', **common)
        JobListing.objects.create(
            title='Expired', slug='expired', status='published',
            deadline=timezone.localdate() - timedelta(days=1), **common,
        )
        JobListing.objects.create(title='Draft', slug='draft', status='draft', **common)

        response = self.client.get(reverse('sitemap'))
        self.assertEqual(response.status_code, 200)
        root = ElementTree.fromstring(response.content)
        locations = [node.text for node in root.findall('{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertIn('http://testserver/service/visible/', locations)
        self.assertIn('http://testserver/careers/jobs/open/', locations)
        self.assertNotIn('http://testserver/service/hidden/', locations)
        self.assertNotIn('http://testserver/careers/jobs/expired/', locations)
        self.assertNotIn('http://testserver/careers/jobs/draft/', locations)

    def test_robots_references_sitemap(self):
        response = self.client.get(reverse('robots_txt'))
        self.assertContains(response, 'Sitemap: http://testserver/sitemap.xml')
        self.assertContains(response, 'Disallow: /dashboard/')

    def test_service_metadata_describes_the_specific_service(self):
        Service.objects.create(
            name='SEO service', slug='seo-service', category='development',
            description='Distinctive service description',
        )
        response = self.client.get(reverse('website:service_detail', kwargs={'slug': 'seo-service'}))
        self.assertContains(response, '<meta property="og:description" content="Distinctive service description">', html=True)
        self.assertContains(response, '<meta name="twitter:description" content="Distinctive service description">', html=True)
