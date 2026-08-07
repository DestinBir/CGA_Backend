from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.models import MODULES, AuditLog, Permission, Role

from .forms import CompanySettingsForm, RoleForm
from .models import CompanySettings


@login_required
def company_settings_view(request):
    obj = CompanySettings.get()
    form = CompanySettingsForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        AuditLog.objects.create(
            user=request.user, action='update', app_label='settings', model_name='CompanySettings',
            message='Mise à jour des paramètres de l’entreprise',
        )
        messages.success(request, 'Paramètres enregistrés.')
        return redirect('settings:company')
    return render(request, 'settings/company.html', {'form': form})


@login_required
def roles_list(request):
    Permission.ensure()
    roles = Role.objects.prefetch_related('permissions').all()
    return render(request, 'settings/roles.html', {'roles': roles, 'modules': MODULES})


@login_required
def role_create(request):
    form = RoleForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        role = form.save()
        messages.success(request, f'Rôle {role.name} créé.')
        return redirect('settings:roles')
    return render(request, 'settings/role_form.html', {'form': form, 'title': 'Nouveau rôle'})


@login_required
def role_update(request, pk):
    role = get_object_or_404(Role, pk=pk)
    form = RoleForm(request.POST or None, instance=role)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Rôle {role.name} mis à jour.')
        return redirect('settings:roles')
    return render(request, 'settings/role_form.html', {'form': form, 'title': 'Modifier le rôle'})


@login_required
def role_delete(request, pk):
    role = get_object_or_404(Role, pk=pk)
    if role.is_system:
        messages.error(request, 'Ce rôle système ne peut pas être supprimé.')
        return redirect('settings:roles')
    if request.method == 'POST':
        role.delete()
        messages.success(request, 'Rôle supprimé.')
        return redirect('settings:roles')
    return render(request, 'settings/role_confirm_delete.html', {'role': role})
