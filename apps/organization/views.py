from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.access.services import authorize
from apps.erp.resource import modules

from .services import department_tree


@login_required
def chart(request):
    authorize(request.user, 'organization.view_department')
    return render(request, 'erp/organization/chart.html', {
        'page_title': 'Organigramme', 'tree': department_tree(), 'module_info': modules['organization']})
