from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView

from apps.access.services import authorize

from . import api

app_name = 'api'


class StaffOnly(LoginRequiredMixin):
    """The documentation describes every endpoint: it is for authorised staff."""
    authentication_classes = ()
    permission_classes = ()
    throttle_classes = ()

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            authorize(request.user, 'api_management.view_client')
        self.account = request.user
        return super().dispatch(request, *args, **kwargs)

    def initial(self, request, *args, **kwargs):
        # DRF replaces the user by "nobody" (no authenticator here); pages and middleware need the account.
        super().initial(request, *args, **kwargs)
        request.user = self.account


class Schema(StaffOnly, SpectacularAPIView):
    pass


class Docs(StaffOnly, SpectacularSwaggerSplitView):
    pass


V = 'v1/'
urlpatterns = [
    path('schema/', Schema.as_view(), name='schema'),
    path('docs/', Docs.as_view(url_name='api:schema'), name='docs'),
    path(V + 'products/', api.ProductList.as_view(), name='products'),
    path(V + 'releases/', api.ReleaseList.as_view(), name='releases'),
    path(V + 'customers/', api.CustomerList.as_view(), name='customers'),
    path(V + 'customers/<int:pk>/', api.CustomerDetail.as_view(), name='customer'),
    path(V + 'subscriptions/', api.SubscriptionList.as_view(), name='subscriptions'),
    path(V + 'subscriptions/<int:pk>/', api.SubscriptionDetail.as_view(), name='subscription'),
    path(V + 'invoices/', api.InvoiceList.as_view(), name='invoices'),
    path(V + 'usage/', api.UsageCreate.as_view(), name='usage'),
    path(V + 'leads/', api.LeadCreate.as_view(), name='leads'),
    path(V + 'bounces/', api.BounceCreate.as_view(), name='bounces'),
    path(V + 'projects/', api.ProjectList.as_view(), name='projects'),
    path(V + 'certificates/<str:number>/', api.CertificateCheck.as_view(), name='certificate'),
]
