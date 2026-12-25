import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def reconcile_ledger():
    """Nightly: post anything a failed posting left behind and warn if gaps remain."""
    from apps.notifications.models import Category
    from apps.notifications.services import notify, users_allowed

    from . import documents
    written, errors = documents.sync_all()
    gaps = documents.discrepancies()
    if gaps:
        notify(users_allowed('accounting.approve_entry'), 'Écarts avec le grand livre',
               f'{len(gaps)} document(s) à vérifier.', category=Category.APPROVAL,
               link='/erp/reports/ledger-reconciliation/')
    logger.info('Ledger reconciliation: %s written, %s errors, %s gaps', written, len(errors), len(gaps))
    return len(gaps)
