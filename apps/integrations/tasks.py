from celery import shared_task

from . import services


@shared_task
def deliver_webhook(pk):
    return services.deliver(pk)


@shared_task
def deliver_due_webhooks():
    return len(services.deliver_due())


@shared_task
def check_integrations():
    return services.check_all()


@shared_task
def purge_api_logs():
    return services.purge_logs()
