"""Daily reminders: a week before, the day before (or same day), then once when late."""
from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .services import notify, once, users_allowed

LATE_DAYS = 30      # older items are left alone, so a first run does not flood everyone
STAGES = {'week': 'à échéance dans la semaine', 'day': "à échéance aujourd'hui ou demain", 'late': 'en retard'}


def stage_of(on, today):
    days = (on - today).days
    return 'late' if days < 0 else 'day' if days <= 1 else 'week'


@transaction.atomic
def run(today=None):
    """One message per person, subject and urgency, however many records it covers."""
    from apps.erp.agenda import deadlines

    today = today or timezone.localdate()
    holders, people, batches = {}, {}, defaultdict(list)
    for item in deadlines(today - timedelta(days=LATE_DAYS), today + timedelta(days=7)):
        source, stage = item.source, stage_of(item.on, today)
        recipients = {p for p in source.people(item.object) if p is not None}
        if source.permission:
            if source.permission not in holders:
                holders[source.permission] = users_allowed(source.permission)
            recipients |= set(holders[source.permission])
        if recipients and once(f'{source.resource[0]}.{source.resource[1]}:{item.object.pk}:{item.on}:{stage}'):
            for person in recipients:
                people[person.pk] = person
                batches[person.pk, source.label, stage].append(item)
    for (pk, label, stage), items in batches.items():
        first = items[0]
        if len(items) == 1:
            title, link = f'{label} {STAGES[stage]}', first.url
        else:
            title, link = f'{label} : {len(items)} éléments {STAGES[stage]}', reverse('erp:agenda')
        lines = [f'{i.object} — {i.on:%d/%m/%Y}' for i in items[:8]] + ([f'et {len(items) - 8} de plus'] if len(items) > 8 else [])
        notify([people[pk]], title, '\n'.join(lines), category=first.source.category, link=link)
    return len(batches)
