from django.core.exceptions import ValidationError
from django.utils import timezone


def publish_release(release, user):
    release.status, release.released_at, release.released_by = 'released', timezone.now(), user
    release.save()
    release.product.environments.filter(kind='production').update(release=release)
    if release.product.lifecycle in ('idea', 'research', 'development', 'testing'):
        release.product.lifecycle = 'production'
        release.product.launched_on = release.product.launched_on or timezone.localdate()
        release.product.save()
    return f'Version {release.version} publiée.'


def start_testing(release, user):
    release.status = 'testing'
    release.save()
    return 'Version en test.'


def withdraw_release(release, user, reason):
    previous = release.product.releases.filter(status='released').exclude(pk=release.pk).first()
    release.status = 'withdrawn'
    release.notes = f'{release.notes}\n\nRetirée : {reason}'.strip()
    release.save()
    release.environments.update(release=previous)
    return 'Version retirée' + (f', retour à {previous.version}.' if previous else '.')


def check_environment(environment, user=None):
    from apps.integrations.http import probe
    if not environment.url:
        raise ValidationError('Renseignez l’adresse à vérifier.')
    environment.health, detail = probe(environment.url)
    environment.checked_at = timezone.now()
    environment.save()
    return f'{environment.get_health_display()} : {detail}'
