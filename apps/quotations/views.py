from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.models import AuditLog
from apps.core.pdf import render_pdf
from apps.settings.models import CompanySettings

from .forms import QuotationFileForm, QuotationForm, QuotationItemFormSet
from .models import Quotation, QuotationFile, QuotationItem


class QuotationListView(LoginRequiredMixin, ListView):
    model = Quotation
    template_name = 'quotations/list.html'
    context_object_name = 'quotations'
    paginate_by = 20

    def get_queryset(self):
        qs = Quotation.objects.select_related('customer')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(customer__name__icontains=q) | qs.filter(
                customer__company__icontains=q
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = Quotation.STATUS_CHOICES
        ctx['status_value'] = self.request.GET.get('status', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class QuotationCreateView(LoginRequiredMixin, CreateView):
    model = Quotation
    form_class = QuotationForm
    template_name = 'quotations/form.html'

    def get(self, request, *args, **kwargs):
        self.object = None
        form = QuotationForm()
        formset = QuotationItemFormSet(prefix="items")
        return self.render_to_response(self.get_context_data(form=form, formset=formset))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = QuotationForm(request.POST)
        formset = QuotationItemFormSet(request.POST, prefix="items")
        if form.is_valid() and formset.is_valid():
            quotation = form.save(commit=False)
            quotation.created_by = request.user
            quotation.save()
            formset.instance = quotation
            formset.save()
            AuditLog.objects.create(
                user=request.user, action='create', app_label='quotations', model_name='Quotation',
                object_id=quotation.pk, message=f'Devis créé : {quotation.number}',
            )
            messages.success(request, f'Devis {quotation.number} créé.')
            return redirect('quotations:detail', pk=quotation.pk)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Nouveau devis'
        return ctx


class QuotationUpdateView(LoginRequiredMixin, UpdateView):
    model = Quotation
    form_class = QuotationForm
    template_name = 'quotations/form.html'
    context_object_name = 'quotation'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx['formset'] = QuotationItemFormSet(self.request.POST, prefix="items", instance=self.object)
        else:
            ctx['formset'] = QuotationItemFormSet(instance=self.object, prefix="items")
        ctx['title'] = f'Modifier {self.object.number}'
        return ctx

    def form_valid(self, form):
        ctx = self.get_context_data(form=form)
        formset = ctx['formset']
        if not formset.is_valid():
            return self.render_to_response(ctx)
        self.object = form.save()
        formset.instance = self.object
        formset.save()
        AuditLog.objects.create(
            user=self.request.user, action='update', app_label='quotations', model_name='Quotation',
            object_id=self.object.pk, message=f'Devis modifié : {self.object.number}',
        )
        messages.success(self.request, 'Devis mis à jour.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse('quotations:detail', kwargs={'pk': self.object.pk})


class QuotationDetailView(LoginRequiredMixin, DetailView):
    model = Quotation
    template_name = 'quotations/detail.html'
    context_object_name = 'quotation'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['file_form'] = QuotationFileForm()
        return ctx


class QuotationDeleteView(LoginRequiredMixin, DeleteView):
    model = Quotation
    template_name = 'quotations/confirm_delete.html'
    success_url = reverse_lazy('quotations:list')
    context_object_name = 'quotation'


@login_required
def quotation_add_file(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if request.method == 'POST':
        form = QuotationFileForm(request.POST, request.FILES)
        if form.is_valid():
            form.instance.quotation = quotation
            form.save()
            messages.success(request, 'Fichier ajouté.')
    return redirect('quotations:detail', pk=pk)


@login_required
def quotation_action(request, pk, action):
    quotation = get_object_or_404(Quotation, pk=pk)
    valid_actions = {
        'send': 'sent',
        'accept': 'accepted',
        'refuse': 'refused',
        'expire': 'expired',
        'back_to_draft': 'draft',
    }
    if action in valid_actions:
        quotation.status = valid_actions[action]
        quotation.save(update_fields=['status'])
        AuditLog.objects.create(
            user=request.user, action='update', app_label='quotations', model_name='Quotation',
            object_id=quotation.pk, message=f'Devis {quotation.number} -> {quotation.get_status_display()}',
        )
        messages.success(request, f'Devis marqué « {quotation.get_status_display()} ».')
    return redirect('quotations:detail', pk=pk)


@login_required
def quotation_duplicate(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    copy = Quotation.objects.get(pk=pk)
    copy.pk = None
    copy.number = ''
    copy.status = 'draft'
    copy.created_by = request.user
    copy.save()
    for item in quotation.items.all():
        QuotationItem.objects.create(
            quotation=copy, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    for f in quotation.files.all():
        QuotationFile.objects.create(quotation=copy, file=f.file, name=f.name)
    messages.success(request, f'Devis dupliqué : {copy.number}')
    return redirect('quotations:detail', pk=copy.pk)


@login_required
def quotation_convert(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    from apps.proformas.models import Proforma, ProformaItem

    proforma = Proforma.objects.create(
        customer=quotation.customer,
        quotation=quotation,
        status='draft',
        discount=quotation.discount,
        notes=quotation.notes,
        created_by=request.user,
    )
    for item in quotation.items.all():
        ProformaItem.objects.create(
            proforma=proforma, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    quotation.status = 'converted'
    quotation.save(update_fields=['status'])
    AuditLog.objects.create(
        user=request.user, action='action', app_label='quotations', model_name='Quotation',
        object_id=quotation.pk, message=f'Devis {quotation.number} converti en proforma {proforma.number}',
    )
    messages.success(request, f'Proforma {proforma.number} créée depuis le devis.')
    return redirect('proformas:detail', pk=proforma.pk)


@login_required
def quotation_pdf(request, pk):
    quotation = get_object_or_404(Quotation.objects.prefetch_related('items', 'files'), pk=pk)
    context = {'doc': quotation, 'company': CompanySettings.get(), 'title': 'Devis'}
    return render_pdf(request, 'docs/pdf.html', context, f'{quotation.number}.pdf')
