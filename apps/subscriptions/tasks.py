from celery import shared_task


@shared_task
def process_subscriptions():
    from .services import process_due
    return process_due()
