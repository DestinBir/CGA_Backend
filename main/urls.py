from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
import sys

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
]

if settings.DEBUG or 'runserver' in sys.argv:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / 'static')
