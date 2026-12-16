from django import template

register = template.Library()

BADGE_MAP = {
    'ACTIVE': 'badge-success',
    'OPEN': 'badge-success',
    'ELIGIBLE': 'badge-success',
    'SELECTED': 'badge-success',
    'ACCEPTED': 'badge-success',
    'JOINED': 'badge-success',
    'PLACED': 'badge-success',
    'COMPLETED': 'badge-success',
    'SHORTLISTED': 'badge-info',
    'ELIGIBILITY_VERIFIED': 'badge-info',
    'OFFERED': 'badge-primary',
    'APPLIED': 'badge-neutral',
    'DRAFT': 'badge-neutral',
    'NOT_PLACED': 'badge-neutral',
    'PENDING': 'badge-warning',
    'ON_HOLD': 'badge-warning',
    'INTERVIEW_SCHEDULED': 'badge-warning',
    'INTERVIEWED': 'badge-info',
    'SCHEDULED': 'badge-warning',
    'RESCHEDULED': 'badge-warning',
    'NEXT_ROUND': 'badge-info',
    'DEFERRED': 'badge-warning',
    'INACTIVE': 'badge-neutral',
    'CLOSED': 'badge-neutral',
    'EXPIRED': 'badge-neutral',
    'NOT_ELIGIBLE': 'badge-danger',
    'REJECTED': 'badge-danger',
    'CANCELLED': 'badge-danger',
    'WITHDRAWN': 'badge-danger',
    'BLACKLISTED': 'badge-danger',
    'NO_SHOW': 'badge-danger',
    'NOT_JOINED': 'badge-danger',
}


@register.filter
def status_badge(value: str) -> str:
    if not value:
        return 'badge-neutral'
    return BADGE_MAP.get(str(value).upper(), 'badge-neutral')


@register.filter
def labelize(value: str) -> str:
    if not value:
        return ''
    return str(value).replace('_', ' ').title()


@register.filter
def get_item(mapping, key):
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None
