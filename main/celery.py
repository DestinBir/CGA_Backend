import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')

app = Celery('main')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_schedule = {
    'send-daily-team-report': {
        'task': 'apps.core.tasks.send_daily_team_report_task',
        'schedule': crontab(hour=7, minute=0),
    },
    'send-weekly-team-report': {
        'task': 'apps.core.tasks.send_weekly_team_report_task',
        'schedule': crontab(hour=7, minute=0, day_of_week=1),
    },
    'check-overdue-invoices': {
        'task': 'apps.core.tasks.check_overdue_invoices_task',
        'schedule': crontab(hour='*/6', minute=15),
    },
    'send-due-newsletters': {
        'task': 'apps.core.tasks.send_due_newsletters_task',
        'schedule': 600.0,
    },
    'close-expired-records': {
        'task': 'apps.notifications.tasks.close_expired',
        'schedule': crontab(hour=1, minute=0),
    },
    'reconcile-ledger': {
        'task': 'apps.accounting.tasks.reconcile_ledger',
        'schedule': crontab(hour=1, minute=30),
    },
    'process-subscriptions': {
        'task': 'apps.subscriptions.tasks.process_subscriptions',
        'schedule': crontab(hour=2, minute=0),
    },
    'purge-api-logs': {
        'task': 'apps.integrations.tasks.purge_api_logs',
        'schedule': crontab(hour=3, minute=0),
    },
    'send-deadline-reminders': {
        'task': 'apps.notifications.tasks.send_deadline_reminders',
        'schedule': crontab(hour=6, minute=30),
    },
    'deliver-webhooks': {
        'task': 'apps.integrations.tasks.deliver_due_webhooks',
        'schedule': 60.0,
    },
    'check-integrations': {
        'task': 'apps.integrations.tasks.check_integrations',
        'schedule': 900.0,
    },
}
