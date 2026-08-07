from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.authentication.urls')),
    path('dashboard/', include('apps.dashboard.urls')),
    path('customers/', include('apps.customers.urls')),
    path('quotations/', include('apps.quotations.urls')),
    path('proformas/', include('apps.proformas.urls')),
    path('orders/', include('apps.orders.urls')),
    path('production/', include('apps.production.urls')),
    path('inventory/', include('apps.inventory.urls')),
    path('invoices/', include('apps.invoices.urls')),
    path('payments/', include('apps.payments.urls')),
    path('deliveries/', include('apps.deliveries.urls')),
    path('reports/', include('apps.reports.urls')),
    path('settings/', include('apps.settings.urls')),
    path('', include('apps.website.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
