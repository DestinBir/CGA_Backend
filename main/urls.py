from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from django.shortcuts import render
from django.http import HttpResponse


# Media directories that are safe to expose publicly (website imagery, public
# intern directory pictures, public user avatars, ...). Everything else is
# treated as private (client/project/finance/HR documents) and requires an
# authenticated staff account.
PUBLIC_MEDIA_PREFIXES = (
    'homepage/', 'partners/', 'portfolio/', 'technologies/', 'testimonials/',
    'team/', 'blog/', 'services/', 'avatars/', 'internships/covers/',
    'internships/interns/photos/', 'internships/interns/banners/',
)
MEDIA_STAFF_ROLES = (
    'admin', 'direction', 'project_manager', 'finance', 'marketing', 'employee',
)


def media_serve(request, path):
    """Serve uploaded media, restricting private documents to staff members."""
    normalized = path.lstrip('/')
    is_public = any(normalized.startswith(prefix) for prefix in PUBLIC_MEDIA_PREFIXES)
    if not is_public:
        user = request.user
        if not user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not (user.is_staff or user.role in MEDIA_STAFF_ROLES):
            return render(request, '403.html', status=403)
    return serve(request, path, document_root=settings.MEDIA_ROOT)


def handler403(request, exception=None):
    return render(request, '403.html', status=403)


def handler404(request, exception=None):
    return render(request, '404.html', status=404)


def handler500(request):
    return render(request, '500.html', status=500)


urlpatterns = [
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
    re_path(r'^media/(?P<path>.*)$', media_serve, name='protected_media'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'static')
