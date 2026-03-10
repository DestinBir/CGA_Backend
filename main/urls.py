from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from main.translation_views import TranslateTextView, TranslateBatchView, SupportedLanguagesView

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Translation API endpoints
    path('api/translate/', TranslateTextView.as_view(), name='translate_text'),
    path('api/translate/batch/', TranslateBatchView.as_view(), name='translate_batch'),
    path('api/translate/languages/', SupportedLanguagesView.as_view(), name='supported_languages'),
    
    # Website pages (site institutionnel)
    path('', include('website.urls')),
    
    # Authentication
    path('accounts/', include('accounts.urls')),
    
    # Internal dashboard (système de gestion)
    path('dashboard/', include('dashboard.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)