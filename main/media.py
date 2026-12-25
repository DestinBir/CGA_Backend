"""Uploaded files. Public site imagery is open; everything else needs a permission.

An upload folder that is not listed here is refused, so a new private
FileField can never become public by omission.
"""
import posixpath

from django.apps import apps
from django.conf import settings
from django.http import Http404
from django.views.static import serve

from apps.access.services import authorize, can
from apps.erp.views import serve_field_file

PUBLIC = (
    'avatars/', 'services/', 'homepage/', 'testimonials/', 'team/', 'partners/', 'technologies/', 'portfolio/',
    'startups/logos/', 'internships/covers/', 'internships/interns/photos/', 'internships/interns/banners/',
    'products/logos/',
)

# prefix -> (model, field, permission, attribute path of the owning user)
PRIVATE = {
    'careers/photos/': ('website.JobApplication', 'photo', 'crm.manage_crm', 'applicant_id'),
    'careers/cv/': ('website.JobApplication', 'cv', 'crm.manage_crm', 'applicant_id'),
    'careers/cover_letters/': ('website.JobApplication', 'cover_letter_file', 'crm.manage_crm', 'applicant_id'),
    'careers/transcripts/': ('website.JobApplication', 'transcript', 'crm.manage_crm', 'applicant_id'),
    'careers/additional/': ('website.JobApplication', 'additional_files', 'crm.manage_crm', 'applicant_id'),
    'client_documents/': ('clients.ClientDocument', 'document', 'crm.manage_crm', None),
    'project_documents/': ('projects.ProjectDocument', 'document', 'projects.manage_projects', None),
    'receipts/': ('finance.Expense', 'receipt', 'finance.manage_finance', None),
    'financial_reports/': ('finance.FinancialReport', 'report_file', 'finance.manage_finance', None),
    'documents/proformas/': ('finance.Proforma', 'pdf_file', 'finance.manage_finance', None),
    'internships/certificates/': ('internships.Certificate', 'pdf', 'internships.manage_internships', 'intern.user_id'),
}
# Folders whose files are no longer tied to one field; staff permission only.
PRIVATE_FOLDERS = {'internships/applications/': 'internships.manage_internships', 'quotes/': 'crm.manage_crm'}


def media(request, path):
    path = posixpath.normpath(path).lstrip('/')
    if path.startswith('..'):
        raise Http404
    if path.startswith(PUBLIC):
        response = serve(request, path, document_root=settings.MEDIA_ROOT)
        response['X-Content-Type-Options'] = 'nosniff'
        if path.lower().endswith(('.svg', '.html', '.htm', '.xml')):
            response['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        return response
    if path.startswith('awards/'):
        award = apps.get_model('finance.Award').objects.filter(certificate=path).first()
        if award is None:
            raise Http404
        if not award.is_public:
            authorize(request.user, 'finance.manage_finance', award)
        return serve_field_file(award.certificate)
    if not request.user.is_authenticated:
        raise Http404
    for prefix, (label, field, permission, owner) in PRIVATE.items():
        if path.startswith(prefix):
            record = apps.get_model(label).objects.filter(**{field: path}).first()
            if record is None:
                raise Http404
            if owner and not can(request.user, permission, record):
                value = record
                for part in owner.split('.'):
                    value = getattr(value, part, None)
                if value is not None and value == request.user.pk:
                    return serve_field_file(getattr(record, field))
            authorize(request.user, permission, record)
            return serve_field_file(getattr(record, field))
    for prefix, permission in PRIVATE_FOLDERS.items():
        if path.startswith(prefix):
            authorize(request.user, permission)
            response = serve(request, path, document_root=settings.MEDIA_ROOT)
            response['X-Content-Type-Options'] = 'nosniff'
            response['Cache-Control'] = 'private, no-store'
            return response
    raise Http404
