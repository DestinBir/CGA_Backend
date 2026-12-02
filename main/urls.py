from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from django.shortcuts import render
from django.http import HttpResponse
from django.contrib.sitemaps.views import sitemap
from django.urls import reverse
from website.sitemaps import sitemaps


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
        f'Disallow: /my/\nSitemap: {sitemap_url}\n',
        content_type='text/plain; charset=utf-8',
    )


urlpatterns = [
    path('robots.txt', robots_txt, name='robots_txt'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='sitemap'),
    # Service worker (silent no-op)
    path('sw.js', lambda r: HttpResponse(status=204)),

    # Internship management portal (public pages and internship dashboards)
    path('', include('internships.urls')),
    
    # Website pages (site institutionnel)
    path('', include('website.urls')),
    
    # Authentication
    path('accounts/', include('accounts.urls')),
    
    # Internal dashboard (système de gestion)
    path('dashboard/', include('dashboard.urls')),
    
    # Finance module (proformas and other finance models)
    path('finance/', include('finance.urls')),

    # CRM - Clients module
    path('clients/', include('clients.urls')),

    # Projects module
    path('projects/', include('projects.urls')),

]

urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'static')
