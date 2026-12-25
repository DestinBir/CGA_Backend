from django.db.models import Q
from django.utils import timezone


class FilterMixin:
    filter_fields = {}
    search_fields = []
    date_field = None

    def get_queryset(self):
        queryset = super().get_queryset()
        params = {}

        for field_name, lookup in self.filter_fields.items():
            value = self.request.GET.get(field_name)
            if value:
                if isinstance(lookup, dict):
                    filter_key = lookup.get('filter_key', field_name)
                    if lookup.get('coerce') == 'int':
                        try:
                            int(value)
                        except (ValueError, TypeError):
                            continue
                    if lookup.get('method'):
                        queryset = lookup['method'](queryset, value, field_name)
                        continue
                    params[filter_key] = value
                else:
                    params[lookup] = value

        if params:
            queryset = queryset.filter(**params)

        search = self.request.GET.get('search', '').strip()
        if search and self.search_fields:
            query = Q()
            for field in self.search_fields:
                query |= Q(**{f'{field}__icontains': search})
            queryset = queryset.filter(query)

        date_from = self.request.GET.get('date_from')
        date_to = self.request.GET.get('date_to')
        if self.date_field:
            date_filter = {}
            if date_from:
                date_filter[f'{self.date_field}__gte'] = date_from
            if date_to:
                date_filter[f'{self.date_field}__lte'] = date_to
            if date_filter:
                queryset = queryset.filter(**date_filter)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_filters'] = {
            k: v for k, v in self.request.GET.items() if v
        }
        for field_name in self.filter_fields:
            val = self.request.GET.get(field_name)
            context[f'active_{field_name}'] = val or ''
        context['active_search'] = self.request.GET.get('search', '')
        context['active_date_from'] = self.request.GET.get('date_from', '')
        context['active_date_to'] = self.request.GET.get('date_to', '')
        return context


class BulkActionMixin:
    bulk_action_field = 'selected_ids'

    def get_bulk_actions(self):
        return []

    def get_bulk_queryset(self, ids):
        return self.model.objects.filter(pk__in=ids)
