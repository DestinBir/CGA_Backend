from django import template

from ..services import can

register = template.Library()


@register.filter
def allows(user, codename):
    """{% if request.user|allows:'hr.view_employee' %}"""
    return can(user, codename)
