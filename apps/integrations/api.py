"""REST endpoints under /api/v1/. Rows are limited to the caller's product."""
import logging
import time

from django.core.exceptions import ValidationError as ModelValidationError
from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from apps.crm.models import Lead
from apps.products.models import Product, Release
from apps.subscriptions.models import Customer, Subscription, SubscriptionInvoice, UsageRecord
from apps.core.utils.ip import client_ip
from apps.projects.models import Project

from .models import ApiRequestLog

logger = logging.getLogger(__name__)


def handle_exception(exc, context):
    if isinstance(exc, ModelValidationError):
        exc = serializers.ValidationError(exc.message_dict if hasattr(exc, 'error_dict') else {'detail': exc.messages})
    response = exception_handler(exc, context)
    if response is not None:
        response.data = {'error': {'status': response.status_code, 'details': response.data}}
    return response


class Logged:
    """Rate headers and one metadata line per call."""
    scopes = {}

    def initial(self, request, *args, **kwargs):
        self._started = time.monotonic()
        super().initial(request, *args, **kwargs)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        rate = getattr(getattr(request, '_request', request), 'api_rate', None)
        if rate:
            response['X-RateLimit-Limit'], response['X-RateLimit-Remaining'] = rate
        response['Cache-Control'] = 'no-store'
        # The key was already checked in ``initial``: reading it again here must not repeat that work.
        authenticated = getattr(request, '_auth', None)
        started = getattr(self, '_started', time.monotonic())
        try:
            ApiRequestLog.objects.create(
                client=authenticated.client if authenticated else None, method=request.method[:8], path=request.path[:255],
                status=response.status_code, duration_ms=int((time.monotonic() - started) * 1000), ip_address=client_ip(request),
                error='' if response.status_code < 400 else response.reason_phrase)
        except Exception:
            logger.exception('API request could not be logged')
        return response


def of_product(queryset, request, lookup):
    product = request.user.product_id
    return queryset.filter(**{lookup: product}) if product else queryset


class ProductSerializer(serializers.ModelSerializer):
    current_version = serializers.CharField(source='current_version.version', default=None, read_only=True)

    class Meta:
        model = Product
        fields = ['id', 'slug', 'name', 'tagline', 'description', 'lifecycle', 'website', 'current_version']


class ReleaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Release
        fields = ['id', 'product', 'version', 'title', 'notes', 'released_at']


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ['id', 'product', 'name', 'email', 'phone', 'external_reference', 'created_at']
        read_only_fields = ['created_at']
        validators = []

    def validate(self, data):
        caller = self.context['request'].user
        if caller.product_id:
            data['product'] = caller.product
        instance = Customer(**{**({f: getattr(self.instance, f) for f in ('product', 'name', 'client')} if self.instance else {}), **data})
        instance.pk = self.instance.pk if self.instance else None
        instance.full_clean(exclude=['created_by'])
        return data

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if request is not None and getattr(request.user, 'product_id', None):
            fields['product'].required = False
        return fields


class SubscriptionSerializer(serializers.ModelSerializer):
    customer_reference = serializers.CharField(source='customer.external_reference', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)

    class Meta:
        model = Subscription
        fields = ['id', 'customer', 'customer_reference', 'plan', 'plan_name', 'status', 'quantity', 'period_start',
                  'period_end', 'auto_renew']


class InvoiceSerializer(serializers.ModelSerializer):
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = SubscriptionInvoice
        fields = ['id', 'number', 'subscription', 'period_start', 'period_end', 'amount', 'currency', 'outstanding',
                  'due_date', 'status']


class UsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsageRecord
        fields = ['id', 'subscription', 'date', 'quantity', 'note']

    def validate_subscription(self, value):
        caller = self.context['request'].user
        if caller.product_id and value.plan.product_id != caller.product_id:
            raise serializers.ValidationError('Abonnement inconnu.')
        if value.plan.billing_model != 'usage':
            raise serializers.ValidationError("Cet abonnement n'est pas facturé à la consommation.")
        return value


class LeadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lead
        fields = ['id', 'name', 'company', 'email', 'phone', 'interest', 'message']


class ProjectSerializer(serializers.ModelSerializer):
    client = serializers.CharField(source='client.name', read_only=True)

    class Meta:
        model = Project
        fields = ['id', 'project_code', 'name', 'client', 'status', 'priority', 'progress_percent', 'start_date', 'deadline']


class CertificateSerializer(serializers.Serializer):
    number = serializers.CharField()
    valid = serializers.BooleanField()
    status = serializers.CharField()
    title = serializers.CharField(allow_null=True)
    issued_on = serializers.DateField(allow_null=True)


class ProductList(Logged, generics.ListAPIView):
    scopes = {'GET': 'products:read'}
    serializer_class = ProductSerializer
    queryset = Product.objects.order_by('pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'pk')


class ReleaseList(Logged, generics.ListAPIView):
    scopes = {'GET': 'products:read'}
    serializer_class = ReleaseSerializer
    queryset = Release.objects.filter(status='released').order_by('-released_at', '-pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'product')


class CustomerList(Logged, generics.ListCreateAPIView):
    scopes = {'GET': 'customers:read', 'POST': 'customers:write'}
    serializer_class = CustomerSerializer
    queryset = Customer.objects.order_by('pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'product')


class CustomerDetail(Logged, generics.RetrieveUpdateAPIView):
    scopes = {'GET': 'customers:read', 'PATCH': 'customers:write', 'PUT': 'customers:write'}
    serializer_class = CustomerSerializer
    queryset = Customer.objects.order_by('pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'product')


class SubscriptionList(Logged, generics.ListAPIView):
    scopes = {'GET': 'subscriptions:read'}
    serializer_class = SubscriptionSerializer
    queryset = Subscription.objects.select_related('customer', 'plan').order_by('pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'plan__product')


class SubscriptionDetail(Logged, generics.RetrieveAPIView):
    scopes = {'GET': 'subscriptions:read'}
    serializer_class = SubscriptionSerializer
    queryset = Subscription.objects.select_related('customer', 'plan')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'plan__product')


class InvoiceList(Logged, generics.ListAPIView):
    scopes = {'GET': 'subscriptions:read'}
    serializer_class = InvoiceSerializer
    queryset = SubscriptionInvoice.objects.order_by('-pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'subscription__plan__product')


class UsageCreate(Logged, generics.CreateAPIView):
    scopes = {'POST': 'usage:write'}
    serializer_class = UsageSerializer
    queryset = UsageRecord.objects.none()


class LeadCreate(Logged, generics.CreateAPIView):
    scopes = {'POST': 'leads:write'}
    serializer_class = LeadSerializer
    queryset = Lead.objects.none()

    def perform_create(self, serializer):
        serializer.save(source='api', product=self.request.user.product)


class ProjectList(Logged, generics.ListAPIView):
    scopes = {'GET': 'projects:read'}
    serializer_class = ProjectSerializer
    queryset = Project.objects.select_related('client').order_by('pk')

    def get_queryset(self):
        return of_product(super().get_queryset(), self.request, 'products')


class BounceSerializer(serializers.Serializer):
    email = serializers.EmailField()
    reason = serializers.ChoiceField(choices=['bounce', 'complaint'], default='bounce')
    detail = serializers.CharField(max_length=255, required=False, default='')


class BounceCreate(Logged, APIView):
    """Called by the e-mail provider: the address stops receiving campaigns."""
    scopes = {'POST': 'bounces:write'}

    @extend_schema(request=BounceSerializer, responses={204: None})
    def post(self, request):
        from apps.communications.services import record_bounce
        serializer = BounceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record_bounce(**serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CertificateCheck(Logged, APIView):
    scopes = {'GET': 'certificates:read'}

    @extend_schema(responses=CertificateSerializer)
    def get(self, request, number):
        from apps.training.services import lookup
        found = lookup(number)
        if found is None:
            raise Http404
        return Response(CertificateSerializer(found).data, status=status.HTTP_200_OK)
