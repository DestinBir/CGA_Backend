"""Records what the demonstration command creates, and takes exactly that away again."""

from collections import defaultdict
from contextlib import contextmanager

from django.apps import apps
from django.core.files.storage import default_storage
from django.core.mail import EmailMessage
from django.db import connection, models, transaction

from .models import DemoRecord

IGNORED = {'sessions', 'contenttypes', 'auth', 'admin'}
GENERIC = (('content_type', 'object_id'), ('source_type', 'source_id'))  # links without a foreign key
KEPT = {'access.AuditLog'}  # what people did stays on record, even about a record that is gone
BATCH = 400


class LinkedRecords(Exception):
    """Rows created since by people or by daily tasks lean on the demonstration rows."""

    def __init__(self, linked):
        self.linked = linked
        super().__init__(', '.join(f'{label} ({len(pks)})' for label, pks in sorted(linked.items())))


def tables():
    return [
        m
        for m in apps.get_models(include_auto_created=True)
        if m._meta.managed and not m._meta.proxy and m._meta.app_label not in IGNORED and m is not DemoRecord
    ]


def snapshot():
    return {m: set(m._base_manager.values_list('pk', flat=True)) for m in tables()}


def remember(before):
    """Keep the keys of every row that appeared since ``before``."""
    rows = [
        DemoRecord(model=m._meta.label, object_pk=str(pk)) for m, pks in snapshot().items() for pk in pks - before[m]
    ]
    DemoRecord.objects.bulk_create(rows, ignore_conflicts=True, batch_size=BATCH)
    return len(rows)


@contextmanager
def silence():
    """No e-mail, webhook, device alert or "new client" notice leaves meanwhile, and a failure leaves no file."""
    from celery import current_app

    from apps.clients import models as clients
    from apps.finance import models as finance
    from apps.integrations import signals
    from apps.notifications import services as alerts
    from apps.projects import models as projects
    from apps.website.models import NewsletterSubscription

    notices = [
        (clients, 'emit_new_client_event'),
        (projects, 'emit_new_project_event'),
        (finance, 'emit_new_invoice_event'),
        (NewsletterSubscription, 'subscribe'),
        (alerts, 'push'),
    ]
    announce = [vars(module)[name] for module, name in notices]
    for module, name in notices:
        setattr(module, name, lambda *args, **kwargs: None)
    send, emit, eager = EmailMessage.send, signals.emit, current_app.conf.task_always_eager
    EmailMessage.send = lambda self, fail_silently=False: 0
    signals.emit = lambda *args, **kwargs: None
    current_app.conf.task_always_eager = True
    save, written = default_storage.save, []

    def record(*args, **kwargs):
        written.append(save(*args, **kwargs))
        return written[-1]

    default_storage.save = record
    try:
        yield
    except BaseException:
        for name in written:
            default_storage.delete(name)
        raise
    finally:
        default_storage.save = save
        for (module, name), function in zip(notices, announce):
            setattr(module, name, function)
        EmailMessage.send, signals.emit, current_app.conf.task_always_eager = send, emit, eager


def _parts(values):
    values = list(values)
    return (values[i : i + BATCH] for i in range(0, len(values), BATCH))


def _referrers(doomed):
    """Rows that point to doomed ones: {(model, field): pks}."""
    from django.contrib.contenttypes.models import ContentType

    found = defaultdict(set)
    for model in tables():
        for field in model._meta.concrete_fields:
            target = field.related_model if field.is_relation else None
            if target in doomed:
                for part in _parts(doomed[target]):
                    found[model, field].update(
                        model._base_manager.filter(**{f'{field.name}__in': part}).values_list('pk', flat=True)
                    )
        names = {f.name for f in model._meta.concrete_fields}
        for kind, key in GENERIC:
            if {kind, key} <= names and model._meta.label not in KEPT:
                for target, pks in list(doomed.items()):
                    if isinstance(target._meta.pk, (models.AutoField, models.IntegerField)):
                        content = ContentType.objects.get_for_model(target)
                        for part in _parts(pks):
                            found[model, None].update(
                                model._base_manager.filter(**{kind: content, f'{key}__in': part}).values_list(
                                    'pk', flat=True
                                )
                            )
    return found


@transaction.atomic
def remove(include_linked=False):
    """Delete the recorded rows. Refuses when later rows depend on them, unless told otherwise."""
    doomed = defaultdict(set)
    for label, pk in DemoRecord.objects.values_list('model', 'object_pk'):
        try:
            model = apps.get_model(label)
        except LookupError:
            continue
        doomed[model].add(model._meta.pk.to_python(pk))
    recorded = {m: set(pks) for m, pks in doomed.items()}
    detach, linked = {}, defaultdict(set)
    while True:
        grown = False
        for (model, field), pks in _referrers(doomed).items():
            new = pks - doomed.get(model, set())
            if not new:
                continue
            if field is not None and field.null and field.remote_field.on_delete is models.SET_NULL:
                detach.setdefault((model, field), set()).update(new)
                continue
            doomed[model] |= new
            linked[model._meta.label] |= new
            grown = True
        if not grown:
            break
    if linked and not include_linked:
        raise LinkedRecords(linked)

    _keep_used_sequences(doomed)
    files = []
    for model, pks in doomed.items():
        for field in model._meta.concrete_fields:
            if isinstance(field, models.FileField):
                for part in _parts(pks):
                    files += [
                        n for n in model._base_manager.filter(pk__in=part).values_list(field.name, flat=True) if n
                    ]
    count = 0
    # Ledger and history rows refuse an ordinary delete: they go straight through, and the
    # database checks every link before the transaction is accepted.
    with connection.constraint_checks_disabled():
        for (model, field), pks in detach.items():
            for part in _parts(pks - doomed.get(model, set())):
                models.QuerySet(model).filter(pk__in=part).update(**{field.name: None})
        for model, pks in doomed.items():
            for part in _parts(pks):
                count += models.QuerySet(model).filter(pk__in=part)._raw_delete(connection.alias)
    DemoRecord.objects.all().delete()
    connection.check_constraints()
    transaction.on_commit(lambda: [default_storage.delete(name) for name in files])
    return count, {m._meta.label: len(pks) for m, pks in recorded.items()}


def _keep_used_sequences(doomed):
    """A counter still used by real entries stays, or the next number would exist twice."""
    from apps.accounting.models import JournalEntry, Sequence
    from apps.subscriptions.models import SubscriptionInvoice

    for pk in list(doomed.get(Sequence, ())):
        key = Sequence.objects.filter(pk=pk).values_list('key', flat=True).first()
        used = any(
            m._base_manager.filter(number__startswith=f'{key}-').exclude(pk__in=doomed.get(m, ())).exists()
            for m in (JournalEntry, SubscriptionInvoice)
        )
        if key and used:
            doomed[Sequence].discard(pk)
