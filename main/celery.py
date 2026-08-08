import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')

app = Celery('main')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_schedule = {
    'send-daily-team-report': {
        'task': 'core.tasks.send_daily_team_report_task',
        'schedule': crontab(hour=7, minute=0),
    },
    'send-weekly-team-report': {
        'task': 'core.tasks.send_weekly_team_report_task',
        'schedule': crontab(hour=7, minute=0, day_of_week=1),
    },
    'check-overdue-invoices': {
        'task': 'core.tasks.check_overdue_invoices_task',
        'schedule': crontab(hour='*/6', minute=15),
    },
    'send-due-newsletters': {
        'task': 'core.tasks.send_due_newsletters_task',
        'schedule': 600.0,
    },
}
