"""Reusable view mixins shared by the dashboard apps."""
from django.contrib import messages
from django.db.models import ProtectedError
from django.http import HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme


class SafeDeleteMixin:
    """DeleteView mixin that never loses linked business history.

    * The success message is shown only once the object is really deleted.
    * When related records are protected (invoices, payments, projects...),
      the deletion is refused with an explanation instead of a 500 error.
    """

    success_message = 'Élément supprimé avec succès.'
    protected_message = (
        "Suppression impossible : « {object} » est lié à {related}. "
        "Archivez-le plutôt (changez son statut) pour conserver l'historique."
    )

    def get_protected_redirect_url(self):
        referer = self.request.META.get('HTTP_REFERER', '')
        if referer and url_has_allowed_host_and_scheme(
            referer, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure(),
        ):
            return referer
        return self.get_success_url()

    def form_valid(self, form):
        success_url = self.get_success_url()
        try:
            self.object.delete()
        except ProtectedError as exc:
            related = sorted({
                str(obj._meta.verbose_name_plural) for obj in exc.protected_objects
            })
            messages.error(
                self.request,
                self.protected_message.format(object=self.object, related=', '.join(related)),
            )
            return HttpResponseRedirect(self.get_protected_redirect_url())
        messages.success(self.request, self.success_message)
        return HttpResponseRedirect(success_url)
