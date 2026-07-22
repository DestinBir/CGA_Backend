from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from django.shortcuts import render


def handler403(request, exception=None):
    return render(request, '403.html', status=403)


def handler404(request, exception=None):
    return render(request, '404.html', status=404)


def handler500(request):
    return render(request, '500.html', status=500)


urlpatterns = [
    path('admin/', admin.site.urls),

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

# In production, configure your web server (Apache/nginx) to serve /media/
# directly from MEDIA_ROOT for better performance.
# For now, Django serves media in all environments since cPanel/Passenger
# does not alias /media/ to the media directory by default.
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'static')
