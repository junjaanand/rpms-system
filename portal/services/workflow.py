from datetime import datetime
from django.db import transaction

from portal.exceptions import InvalidStatusTransitionError
from portal.models import Application, ApplicationHistory, PortalUser
from portal.services.activity_log import log_activity


ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    'APPLIED': ['ELIGIBILITY_VERIFIED', 'SHORTLISTED', 'REJECTED', 'WITHDRAWN'],
    'ELIGIBILITY_VERIFIED': ['SHORTLISTED', 'REJECTED', 'WITHDRAWN'],
    'SHORTLISTED': ['INTERVIEW_SCHEDULED', 'REJECTED', 'WITHDRAWN'],
    'INTERVIEW_SCHEDULED': ['INTERVIEWED', 'REJECTED', 'WITHDRAWN'],
    'INTERVIEWED': ['SELECTED', 'INTERVIEW_SCHEDULED', 'REJECTED', 'WITHDRAWN'],
    'SELECTED': ['OFFERED', 'REJECTED', 'WITHDRAWN'],
    'OFFERED': ['JOINED', 'REJECTED', 'WITHDRAWN'],
    'JOINED': [],
    'REJECTED': [],
    'WITHDRAWN': [],
}

PIPELINE_STEPS = [
    ('APPLIED', 'Applied'),
    ('SHORTLISTED', 'Shortlisted'),
    ('INTERVIEW_SCHEDULED', 'Interview'),
    ('SELECTED', 'Selected'),
    ('OFFERED', 'Offered'),
    ('JOINED', 'Joined'),
]


def get_allowed_next_statuses(current_status: str) -> list[str]:
    return list(ALLOWED_TRANSITIONS.get(current_status, []))


@transaction.atomic
def transition_application(
    application: Application,
    new_status: str,
    actor: PortalUser,
    remarks: str = '',
) -> Application:
    old_status = application.application_status
    if new_status == old_status:
        return application

    allowed = ALLOWED_TRANSITIONS.get(old_status, [])
    if new_status not in allowed:
        raise InvalidStatusTransitionError(
            f'Invalid workflow transition from {old_status} to {new_status}. '
            f'Allowed next stages: {", ".join(allowed) if allowed else "None (terminal state)"}.'
        )

    application.application_status = new_status
    application.save(update_fields=['application_status', 'updated_at'])

    ApplicationHistory.objects.create(
        application=application,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks or f'Status updated from {old_status} to {new_status}',
        changed_by=actor,
        changed_at=datetime.now(),
    )

    log_activity(
        module_name='APPLICATION',
        action_name=f'STATUS_{new_status}',
        record_id=application.application_code,
        description=f'{application.application_code}: {old_status} -> {new_status}. {remarks}'.strip(),
        actor=actor,
    )
    return application
