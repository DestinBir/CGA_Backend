from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import View
from django.db import transaction
from django.contrib.auth import get_user_model

from dashboard.models import Notification, Conversation
from dashboard.views import CRMAccessMixin, UserManagementMixin
from website.models import Contact

User = get_user_model()


class BulkDeleteView(LoginRequiredMixin, View):
    model = None
    success_url = None
    success_message = '{count} élément(s) supprimé(s) avec succès.'

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucun élément sélectionné.')
            return redirect(self.get_success_url())
        count, _ = self.model.objects.filter(pk__in=ids).delete()
        messages.success(request, self.success_message.format(count=count))
        return redirect(self.get_success_url())

    def get_success_url(self):
        return str(self.success_url) if self.success_url else reverse_lazy('dashboard:home')


class BulkStatusUpdateView(LoginRequiredMixin, View):
    model = None
    status_field = 'status'
    success_url = None
    success_message = '{count} élément(s) mis à jour avec succès.'

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        new_status = request.POST.get('new_status')
        if not ids:
            messages.warning(request, 'Aucun élément sélectionné.')
            return redirect(self.get_success_url())
        if not new_status:
            messages.error(request, 'Aucun statut sélectionné.')
            return redirect(self.get_success_url())
        count = self.model.objects.filter(pk__in=ids).update(**{self.status_field: new_status})
        messages.success(request, self.success_message.format(count=count))
        return redirect(self.get_success_url())

    def get_success_url(self):
        return str(self.success_url) if self.success_url else reverse_lazy('dashboard:home')


class BulkAssignView(LoginRequiredMixin, View):
    model = None
    assign_field = 'assigned_to'
    success_url = None
    success_message = '{count} élément(s) assigné(s) avec succès.'

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        assign_to_id = request.POST.get('assign_to')
        if not ids:
            messages.warning(request, 'Aucun élément sélectionné.')
            return redirect(self.get_success_url())
        if not assign_to_id:
            messages.error(request, 'Aucun utilisateur sélectionné.')
            return redirect(self.get_success_url())
        count = self.model.objects.filter(pk__in=ids).update(**{self.assign_field_id: assign_to_id})
        messages.success(request, self.success_message.format(count=count))
        return redirect(self.get_success_url())

    def get_success_url(self):
        return str(self.success_url) if self.success_url else reverse_lazy('dashboard:home')


class NotificationBulkDeleteView(BulkDeleteView):
    model = Notification
    success_url = reverse_lazy('dashboard:notifications')
    success_message = '{count} notification(s) supprimée(s) avec succès.'

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucune notification sélectionnée.')
            return redirect(self.success_url)
        count, _ = Notification.objects.filter(pk__in=ids, user=request.user).delete()
        messages.success(request, self.success_message.format(count=count))
        return redirect(self.success_url)


class NotificationBulkMarkReadView(LoginRequiredMixin, View):
    success_url = reverse_lazy('dashboard:notifications')

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucune notification sélectionnée.')
            return redirect(self.success_url)
        count = Notification.objects.filter(pk__in=ids, user=request.user).update(is_read=True)
        messages.success(request, f'{count} notification(s) marquée(s) comme lue(s).')
        return redirect(self.success_url)


class ContactBulkDeleteView(CRMAccessMixin, BulkDeleteView):
    model = Contact
    success_url = reverse_lazy('dashboard:contact_list')
    success_message = '{count} contact(s) supprimé(s) avec succès.'


class ContactBulkStatusUpdateView(CRMAccessMixin, BulkStatusUpdateView):
    model = Contact
    success_url = reverse_lazy('dashboard:contact_list')
    success_message = '{count} contact(s) mis à jour avec succès.'


class ContactBulkAssignView(CRMAccessMixin, BulkAssignView):
    model = Contact
    assign_field_id = 'assigned_to'
    success_url = reverse_lazy('dashboard:contact_list')
    success_message = '{count} contact(s) assigné(s) avec succès.'


class ConversationBulkDeleteView(LoginRequiredMixin, View):
    success_url = reverse_lazy('dashboard:inbox')

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucune conversation sélectionnée.')
            return redirect(self.success_url)
        count = 0
        conversations = request.user.conversations.filter(pk__in=ids)
        for conv in conversations:
            conv.participants.remove(request.user)
            count += 1
        messages.success(request, f'{count} conversation(s) quittée(s) avec succès.')
        return redirect(self.success_url)


class UserBulkDeleteView(UserManagementMixin, BulkDeleteView):
    model = User
    success_url = reverse_lazy('dashboard:user_list')
    success_message = '{count} utilisateur(s) supprimé(s) avec succès.'

    def post(self, request):
        if request.user.role not in {'admin', 'direction'}:
            messages.error(request, 'Seuls les administrateurs et la direction peuvent supprimer des utilisateurs.')
            return redirect(self.success_url)
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucun utilisateur sélectionné.')
            return redirect(self.success_url)
        ids = [pk for pk in ids if str(pk) != str(request.user.pk)]
        if not ids:
            messages.warning(request, 'Vous ne pouvez pas supprimer votre propre compte.')
            return redirect(self.success_url)
        count, _ = User.objects.filter(pk__in=ids).delete()
        messages.success(request, self.success_message.format(count=count))
        return redirect(self.success_url)


class UserBulkStatusUpdateView(UserManagementMixin, View):
    success_url = reverse_lazy('dashboard:user_list')

    def post(self, request):
        if request.user.role not in {'admin', 'direction'}:
            messages.error(request, 'Seuls les administrateurs et la direction peuvent modifier le statut des utilisateurs.')
            return redirect(self.success_url)
        ids = request.POST.getlist('selected_ids')
        action = request.POST.get('action')
        if not ids:
            messages.warning(request, 'Aucun utilisateur sélectionné.')
            return redirect(self.success_url)
        if action not in {'activate', 'deactivate'}:
            messages.error(request, 'Aucune action sélectionnée.')
            return redirect(self.success_url)

        is_active = action == 'activate'
        ids = [pk for pk in ids if str(pk) != str(request.user.pk)]
        if not ids:
            messages.warning(request, 'Vous ne pouvez pas modifier votre propre compte.')
            return redirect(self.success_url)

        count = User.objects.filter(pk__in=ids).update(is_active=is_active)
        label = 'activé(s)' if is_active else 'désactivé(s)'
        messages.success(request, f'{count} utilisateur(s) {label} avec succès.')
        return redirect(self.success_url)
