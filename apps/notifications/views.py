from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import Category, NotificationPreference

HELP = {
    Category.APPROVAL: 'Demandes qui attendent votre décision.', Category.DEADLINE: 'Relances, contrats et documents à échéance.',
    Category.RECRUITMENT: 'Candidatures, entretiens et offres.', Category.PROJECT: 'Tâches, commentaires et livraisons.',
    Category.FINANCE: 'Factures, paiements et budgets.', Category.HR: 'Congés, contrats et évaluations.',
    Category.ANNOUNCEMENT: 'Messages de l’entreprise.', Category.GENERAL: 'Tout le reste.',
}


@login_required
def preferences(request):
    saved = {p.category: p for p in NotificationPreference.objects.filter(user=request.user)}
    if request.method == 'POST':
        for category in Category.values:
            NotificationPreference.objects.update_or_create(user=request.user, category=category, defaults={
                'in_app': f'{category}-in_app' in request.POST, 'email': f'{category}-email' in request.POST})
        messages.success(request, 'Préférences enregistrées.')
        return redirect('erp:notification_preferences')
    rows = [{'value': value, 'label': label, 'help': HELP[value],
             'in_app': saved[value].in_app if value in saved else True,
             'email': saved[value].email if value in saved else False} for value, label in Category.choices]
    return render(request, 'erp/preferences.html', {'page_title': 'Préférences de notification', 'rows': rows})
