"""Fingerprint of a database: row counts and column totals of every table, to compare two copies."""
from decimal import Decimal

from django.apps import apps
from django.db import connections, models

SKIP = {'django_migrations', 'django_session'}


def tables(using='default'):
    """Every managed model, link tables included, in a stable order."""
    seen = {}
    for model in apps.get_models(include_auto_created=True):
        if model._meta.managed and not model._meta.proxy and model._meta.db_table not in SKIP:
            seen.setdefault(model._meta.db_table, model)
    present = set(connections[using].introspection.table_names())
    return {name: model for name, model in sorted(seen.items()) if name in present}


def snapshot(using='default'):
    result = {}
    connection = connections[using]
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        for name, model in tables(using).items():
            columns = {c.name for c in connection.introspection.get_table_description(cursor, name)}
            cursor.execute(f'SELECT COUNT(*) FROM {quote(name)}')
            entry = {'rows': cursor.fetchone()[0]}
            for field in model._meta.local_concrete_fields:
                if field.column not in columns:
                    continue
                if isinstance(field, models.DecimalField):
                    cursor.execute(f'SELECT {quote(field.column)} FROM {quote(name)} WHERE {quote(field.column)} IS NOT NULL')
                    total = sum((Decimal(str(row[0])) for row in cursor.fetchall()), Decimal(0))
                    entry[f'sum {field.column}'] = str(total.quantize(Decimal(1).scaleb(-field.decimal_places)))
                elif field.primary_key and isinstance(field, (models.AutoField, models.IntegerField)):
                    cursor.execute(f'SELECT COALESCE(SUM({quote(field.column)}), 0) FROM {quote(name)}')
                    entry[f'sum {field.column}'] = str(int(cursor.fetchone()[0]))
            result[name] = entry
    return result


def compare(old, new):
    """What the old copy holds and the new one does not match. Rows added since are not a loss."""
    problems, grown = [], []
    for name, entry in old.items():
        if name not in new:
            problems.append(f'{name}: table missing')
        elif new[name]['rows'] < entry['rows']:
            problems.append(f"{name}: {entry['rows']} rows before, {new[name]['rows']} now")
        elif new[name]['rows'] > entry['rows']:
            grown.append(f"{name}: {entry['rows']} -> {new[name]['rows']} rows")
        else:
            problems += [f'{name}, {key}: {value} before, {new[name].get(key)} now'
                         for key, value in entry.items() if key in new[name] and new[name][key] != value]
    return problems, grown
