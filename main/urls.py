from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import render
from django.http import HttpResponse
from django.contrib.sitemaps.views import sitemap
from django.urls import reverse
from apps.erp.health import health
from main.media import media
from apps.notifications.views import service_worker
from apps.website.sitemaps import sitemaps


def handler403(request, exception=None):
    return render(request, '403.html', status=403)


def handler404(request, exception=None):
    return render(request, '404.html', status=404)


def handler500(request):
    return render(request, '500.html', status=500)


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('sitemap'))
    return HttpResponse(
        f'User-agent: *\nDisallow: /dashboard/\nDisallow: /accounts/\n'
        f'Disallow: /my/\nDisallow: /erp/\nDisallow: /api/\nSitemap: {sitemap_url}\n',
        content_type='text/plain; charset=utf-8',
    )


urlpatterns = [
    path('robots.txt', robots_txt, name='robots_txt'),
    path('health/', health, name='health'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='sitemap'),
    path('sw.js', service_worker, name='service_worker'),

    # Internship management portal (public pages and internship dashboards)
    path('', include('apps.internships.urls')),
    
    # Website pages (site institutionnel)
    path('', include('apps.website.urls')),
    
    # Authentication
    path('accounts/', include('apps.accounts.urls')),
    
    # Internal dashboard (système de gestion)
    path('dashboard/', include('apps.dashboard.urls')),
    
    # Finance module (proformas and other finance models)
    path('finance/', include('apps.finance.urls')),

    # CRM - Clients module
    path('clients/', include('apps.clients.urls')),

    # Projects module
    path('projects/', include('apps.projects.urls')),
    path('dashboard/startups/', include('apps.startups.urls')),
    path('erp/access/', include('apps.access.urls')),
    path('erp/organization/', include('apps.organization.urls')),
    path('careers/offers/', include('apps.recruitment.urls')),
    path('api/', include('apps.integrations.urls')),
    path('', include('apps.training.urls')),
    path('erp/reports/', include('apps.reporting.urls')),
    path('erp/', include('apps.erp.urls')),

]

urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', media, name='media'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'static')
