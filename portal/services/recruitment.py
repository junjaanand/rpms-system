import uuid
from datetime import date, datetime
from decimal import Decimal
from django.db import transaction
from django.db.models import Max

from portal.exceptions import (
    ApplicationNotFoundError,
    BusinessValidationError,
    CandidateNotEligibleError,
    CandidateNotFoundError,
    DuplicateApplicationError,
    JobNotFoundError,
)
from portal.models import (
    Application,
    ApplicationHistory,
    Candidate,
    InterviewFeedback,
    InterviewRound,
    Job,
    Offer,
    Placement,
    PortalUser,
)
from portal.services.activity_log import log_activity
from portal.services.eligibility import evaluate_eligibility
from portal.services.workflow import transition_application


@transaction.atomic
def apply_for_job(
    candidate_id: int,
    job_id: int,
    actor: PortalUser,
    source: str = 'Portal',
) -> Application:
    candidate = Candidate.objects.filter(candidate_id=candidate_id).first()
    if not candidate:
        raise CandidateNotFoundError(f'Candidate ID {candidate_id} not found.')

    job = Job.objects.select_related('company').filter(job_id=job_id).first()
    if not job:
        raise JobNotFoundError(f'Job ID {job_id} not found.')

    if Application.objects.filter(candidate=candidate, job=job).exists():
        raise DuplicateApplicationError(
            f'{candidate.full_name} has already applied for {job.job_title}.'
        )

    result = evaluate_eligibility(candidate, job)
    if not result.eligible:
        raise CandidateNotEligibleError('; '.join(result.reasons))

    app_code = f'APP-{datetime.now().year}-{uuid.uuid4().hex[:6].upper()}'
    application = Application.objects.create(
        application_code=app_code,
        candidate=candidate,
        job=job,
        applied_at=datetime.now(),
        eligibility_status='ELIGIBLE',
        eligibility_reason='Meets eligibility criteria',
        application_status='APPLIED',
        source=source or 'Portal',
        assigned_recruiter=actor,
    )

    ApplicationHistory.objects.create(
        application=application,
        old_status=None,
        new_status='APPLIED',
        remarks='Application submitted after eligibility check',
        changed_by=actor,
        changed_at=datetime.now(),
    )

    log_activity(
        module_name='APPLICATION',
        action_name='APPLY',
        record_id=application.application_code,
        description=f'{candidate.candidate_code} applied to {job.job_code}',
        actor=actor,
    )
    return application


@transaction.atomic
def schedule_interview(
    application_id: int,
    round_type: str,
    scheduled_date: date,
    scheduled_time,
    mode: str,
    interviewer_name: str,
    meeting_or_location: str,
    actor: PortalUser,
) -> InterviewRound:
    application = Application.objects.select_related('candidate', 'job').filter(
        application_id=application_id
    ).first()
    if not application:
        raise ApplicationNotFoundError('Application not found.')

    if application.application_status not in ('SHORTLISTED', 'INTERVIEWED'):
        raise BusinessValidationError(
            f'Cannot schedule interview while application is in {application.application_status}. '
            'Shortlist the candidate (or complete the previous round) first.'
        )

    last_round = (
        InterviewRound.objects.filter(application=application).aggregate(Max('round_number'))[
            'round_number__max'
        ]
        or 0
    )
    interview = InterviewRound.objects.create(
        application=application,
        round_number=last_round + 1,
        round_type=round_type,
        scheduled_date=scheduled_date,
        scheduled_time=scheduled_time,
        mode=mode,
        interviewer_name=interviewer_name,
        meeting_or_location=meeting_or_location,
        status='SCHEDULED',
        created_at=datetime.now(),
    )

    transition_application(
        application,
        'INTERVIEW_SCHEDULED',
        actor=actor,
        remarks=f'Round {interview.round_number} ({round_type}) scheduled for {scheduled_date}',
    )

    log_activity(
        module_name='INTERVIEW',
        action_name='SCHEDULE',
        record_id=interview.interview_id,
        description=f'Round {interview.round_number} ({round_type}) for {application.application_code}',
        actor=actor,
    )
    return interview


@transaction.atomic
def submit_interview_feedback(
    interview_id: int,
    technical_rating: Decimal,
    communication_rating: Decimal,
    problem_solving_rating: Decimal,
    recommendation: str,
    remarks: str,
    actor: PortalUser,
) -> InterviewFeedback:
    interview = (
        InterviewRound.objects.select_related('application', 'application__candidate')
        .filter(interview_id=interview_id)
        .first()
    )
    if not interview:
        raise BusinessValidationError('Interview round not found.')

    if hasattr(interview, 'feedback'):
        raise BusinessValidationError('Feedback has already been submitted for this interview round.')

    overall = (
        (technical_rating + communication_rating + problem_solving_rating) / Decimal('3')
    ).quantize(Decimal('0.1'))

    feedback = InterviewFeedback.objects.create(
        interview=interview,
        technical_rating=technical_rating,
        communication_rating=communication_rating,
        problem_solving_rating=problem_solving_rating,
        overall_rating=overall,
        recommendation=recommendation,
        remarks=remarks,
        submitted_by=actor,
        submitted_at=datetime.now(),
    )

    interview.status = 'COMPLETED'
    interview.save(update_fields=['status'])

    app = interview.application
    if app.application_status == 'INTERVIEW_SCHEDULED':
        transition_application(
            app,
            'INTERVIEWED',
            actor=actor,
            remarks=f'Round {interview.round_number} completed ({recommendation})',
        )

    if recommendation == 'SELECTED' and app.application_status == 'INTERVIEWED':
        transition_application(
            app,
            'SELECTED',
            actor=actor,
            remarks=f'Selected after Round {interview.round_number} interview feedback',
        )
    elif recommendation == 'REJECTED' and app.application_status in ('INTERVIEWED', 'INTERVIEW_SCHEDULED'):
        transition_application(
            app,
            'REJECTED',
            actor=actor,
            remarks=f'Rejected after Round {interview.round_number} interview feedback',
        )

    log_activity(
        module_name='INTERVIEW',
        action_name='FEEDBACK',
        record_id=feedback.feedback_id,
        description=f'{app.application_code} R{interview.round_number}: {recommendation} ({overall}/5)',
        actor=actor,
    )
    return feedback


@transaction.atomic
def create_offer(
    application_id: int,
    designation: str,
    offered_package_lpa: Decimal,
    offer_date: date,
    expected_joining_date: date | None,
    remarks: str,
    actor: PortalUser,
) -> Offer:
    application = Application.objects.select_related('candidate', 'job').filter(
        application_id=application_id
    ).first()
    if not application:
        raise ApplicationNotFoundError('Application not found.')

    if application.application_status != 'SELECTED':
        raise BusinessValidationError(
            f'Offers can only be issued for SELECTED applications (current: {application.application_status}).'
        )
    if Offer.objects.filter(application=application).exists():
        raise BusinessValidationError('An offer already exists for this application.')

    offer_code = f'OFF-{datetime.now().year}-{uuid.uuid4().hex[:5].upper()}'
    offer = Offer.objects.create(
        offer_code=offer_code,
        application=application,
        designation=designation,
        offered_package_lpa=offered_package_lpa,
        offer_date=offer_date,
        expected_joining_date=expected_joining_date,
        offer_status='OFFERED',
        remarks=remarks,
        created_at=datetime.now(),
    )

    transition_application(
        application,
        'OFFERED',
        actor=actor,
        remarks=f'Offer {offer_code} issued for {designation} ({offered_package_lpa} LPA)',
    )

    log_activity(
        module_name='OFFER',
        action_name='CREATE',
        record_id=offer.offer_code,
        description=f'{offer.offer_code} issued to {application.candidate.full_name}',
        actor=actor,
    )
    return offer


@transaction.atomic
def update_offer_status(
    offer_id: int,
    new_status: str,
    actor: PortalUser,
    remarks: str = '',
) -> Offer:
    offer = Offer.objects.select_related('application', 'application__candidate').filter(
        offer_id=offer_id
    ).first()
    if not offer:
        raise BusinessValidationError('Offer not found.')

    valid_statuses = {'OFFERED', 'ACCEPTED', 'REJECTED', 'EXPIRED', 'WITHDRAWN'}
    if new_status not in valid_statuses:
        raise BusinessValidationError('Invalid offer status.')

    if offer.offer_status == new_status:
        return offer

    offer.offer_status = new_status
    if remarks:
        offer.remarks = remarks
    offer.save(update_fields=['offer_status', 'remarks'])

    app = offer.application
    if new_status in ('REJECTED', 'EXPIRED') and app.application_status == 'OFFERED':
        transition_application(
            app,
            'REJECTED',
            actor=actor,
            remarks=f'Offer {offer.offer_code} marked {new_status}',
        )
    elif new_status == 'WITHDRAWN' and app.application_status == 'OFFERED':
        transition_application(
            app,
            'WITHDRAWN',
            actor=actor,
            remarks=f'Offer {offer.offer_code} withdrawn',
        )

    log_activity(
        module_name='OFFER',
        action_name=f'STATUS_{new_status}',
        record_id=offer.offer_code,
        description=f'{offer.offer_code} marked {new_status}',
        actor=actor,
    )
    return offer


@transaction.atomic
def confirm_placement(
    offer_id: int,
    final_package_lpa: Decimal,
    actual_joining_date: date | None,
    joining_status: str,
    actor: PortalUser,
) -> Placement:
    offer = Offer.objects.select_related(
        'application',
        'application__candidate',
        'application__job',
        'application__job__company',
    ).filter(offer_id=offer_id).first()
    if not offer:
        raise BusinessValidationError('Offer not found.')

    if offer.offer_status != 'ACCEPTED':
        raise BusinessValidationError(
            f'Placement requires an ACCEPTED offer (current status: {offer.offer_status}).'
        )
    if Placement.objects.filter(offer=offer).exists():
        raise BusinessValidationError('A placement record already exists for this offer.')

    app = offer.application
    candidate = app.candidate
    job = app.job
    company = job.company

    if joining_status == 'JOINED' and actual_joining_date is None:
        actual_joining_date = date.today()

    placement = Placement.objects.create(
        candidate=candidate,
        company=company,
        job=job,
        offer=offer,
        designation=offer.designation,
        final_package_lpa=final_package_lpa,
        expected_joining_date=offer.expected_joining_date,
        actual_joining_date=actual_joining_date,
        joining_status=joining_status,
        placement_status='ACTIVE',
        created_at=datetime.now(),
    )

    if joining_status == 'JOINED':
        candidate.placement_status = 'PLACED'
        candidate.save(update_fields=['placement_status', 'updated_at'])
        if app.application_status == 'OFFERED':
            transition_application(
                app,
                'JOINED',
                actor=actor,
                remarks=f'Joined {company.company_name} on {actual_joining_date}',
            )

    log_activity(
        module_name='PLACEMENT',
        action_name='CREATE',
        record_id=placement.placement_id,
        description=f'{candidate.candidate_code} placed at {company.company_name} ({joining_status})',
        actor=actor,
    )
    return placement


@transaction.atomic
def update_placement_joining(
    placement_id: int,
    joining_status: str,
    actual_joining_date: date | None,
    placement_status: str,
    actor: PortalUser,
) -> Placement:
    valid_joining = {'PENDING', 'JOINED', 'NOT_JOINED', 'DEFERRED', 'NO_SHOW'}
    valid_placement = {'ACTIVE', 'CANCELLED'}
    if joining_status not in valid_joining:
        raise BusinessValidationError('Invalid joining status.')
    if placement_status not in valid_placement:
        raise BusinessValidationError('Invalid placement status.')

    placement = Placement.objects.select_related(
        'candidate', 'company', 'offer', 'offer__application'
    ).filter(placement_id=placement_id).first()
    if not placement:
        raise BusinessValidationError('Placement record not found.')

    if joining_status == 'JOINED' and actual_joining_date is None:
        actual_joining_date = date.today()

    placement.joining_status = joining_status
    placement.actual_joining_date = actual_joining_date
    placement.placement_status = placement_status
    placement.save(update_fields=['joining_status', 'actual_joining_date', 'placement_status'])

    candidate = placement.candidate
    app = placement.offer.application
    if joining_status == 'JOINED' and placement_status == 'ACTIVE':
        candidate.placement_status = 'PLACED'
        candidate.save(update_fields=['placement_status', 'updated_at'])
        if app.application_status == 'OFFERED':
            transition_application(
                app,
                'JOINED',
                actor=actor,
                remarks=f'Confirmed joining at {placement.company.company_name}',
            )
    else:
        has_other_joined = Placement.objects.filter(
            candidate=candidate, joining_status='JOINED', placement_status='ACTIVE'
        ).exclude(placement_id=placement.placement_id).exists()
        if not has_other_joined and candidate.placement_status != 'NOT_PLACED':
            candidate.placement_status = 'NOT_PLACED'
            candidate.save(update_fields=['placement_status', 'updated_at'])

    log_activity(
        module_name='PLACEMENT',
        action_name='UPDATE',
        record_id=placement.placement_id,
        description=f'Placement #{placement.placement_id} updated: {joining_status} / {placement_status}',
        actor=actor,
    )
    return placement
