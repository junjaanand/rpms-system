from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from portal.exceptions import (
    BusinessValidationError,
    CandidateNotEligibleError,
    CandidateNotFoundError,
    DuplicateApplicationError,
    InvalidStatusTransitionError,
    JobNotFoundError,
)
from portal.models import Application, Candidate, Job
from portal.services.eligibility import evaluate_eligibility
from portal.services.recruitment import apply_for_job
from portal.services.workflow import (
    PIPELINE_STEPS,
    get_allowed_next_statuses,
    transition_application,
)
from portal.validators import parse_int
from portal.views.common import require_actor


@login_required
def application_list(request):
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    eligibility = (request.GET.get('eligibility') or '').strip()

    apps = Application.objects.select_related('candidate', 'job', 'job__company')
    if query:
        apps = apps.filter(
            Q(application_code__icontains=query)
            | Q(candidate__full_name__icontains=query)
            | Q(candidate__candidate_code__icontains=query)
            | Q(job__job_title__icontains=query)
            | Q(job__company__company_name__icontains=query)
        )
    if status:
        apps = apps.filter(application_status=status)
    if eligibility:
        apps = apps.filter(eligibility_status=eligibility)

    return render(request, 'applications/list.html', {
        'page_title': 'Applications',
        'active_nav': 'applications',
        'applications': apps,
        'status_choices': Application.APPLICATION_STATUS_CHOICES,
        'filters': {'q': query, 'status': status, 'eligibility': eligibility},
    })


@login_required
def application_apply(request):
    candidates = Candidate.objects.order_by('full_name')
    jobs = Job.objects.select_related('company').order_by('-status', 'job_title')
    selected_candidate_id = request.GET.get('candidate_id') or request.POST.get('candidate_id') or ''
    selected_job_id = request.GET.get('job_id') or request.POST.get('job_id') or ''
    selected_source = request.POST.get('source') or 'Portal'

    preview_result = None
    if str(selected_candidate_id).isdigit() and str(selected_job_id).isdigit():
        cand = Candidate.objects.filter(candidate_id=int(selected_candidate_id)).first()
        job = Job.objects.select_related('company').filter(job_id=int(selected_job_id)).first()
        if cand and job:
            preview_result = evaluate_eligibility(cand, job)

    if request.method == 'POST':
        try:
            actor = require_actor(request)
            candidate_id = parse_int(selected_candidate_id, 'Candidate', min_val=1, required=True)
            job_id = parse_int(selected_job_id, 'Job', min_val=1, required=True)
            application = apply_for_job(candidate_id, job_id, actor=actor, source=selected_source)
            messages.success(
                request,
                f'Application {application.application_code} submitted cleanly (ELIGIBLE).',
            )
            return redirect('application_detail', application_id=application.application_id)
        except (
            ValueError,
            CandidateNotFoundError,
            JobNotFoundError,
            DuplicateApplicationError,
            CandidateNotEligibleError,
        ) as exc:
            messages.error(request, str(exc))

    return render(request, 'applications/apply.html', {
        'page_title': 'Eligibility Check & Apply',
        'active_nav': 'applications',
        'candidates': candidates,
        'jobs': jobs,
        'selected_candidate_id': str(selected_candidate_id),
        'selected_job_id': str(selected_job_id),
        'selected_source': selected_source,
        'preview_result': preview_result,
    })


@login_required
def api_check_eligibility(request):
    candidate_id = request.GET.get('candidate_id', '')
    job_id = request.GET.get('job_id', '')
    if not candidate_id.isdigit() or not job_id.isdigit():
        return JsonResponse({'error': 'Please select both a candidate and a job.'}, status=400)

    candidate = Candidate.objects.filter(candidate_id=int(candidate_id)).first()
    job = Job.objects.select_related('company').filter(job_id=int(job_id)).first()
    if not candidate or not job:
        return JsonResponse({'error': 'Candidate or job not found.'}, status=404)

    result = evaluate_eligibility(candidate, job)
    return JsonResponse({
        'eligible': result.eligible,
        'status': 'ELIGIBLE' if result.eligible else 'NOT_ELIGIBLE',
        'reasons': result.reasons,
        'checks': result.checks,
        'skill_summary': result.skill_summary,
        'candidate': {
            'code': candidate.candidate_code,
            'name': candidate.full_name,
            'percentage': float(candidate.percentage or 0),
            'passing_year': candidate.passing_year,
            'backlogs': candidate.backlog_count,
            'technology': candidate.primary_technology or '—',
        },
        'job': {
            'code': job.job_code,
            'title': job.job_title,
            'company': job.company.company_name,
            'min_percentage': float(job.min_percentage or 0),
            'deadline': str(job.application_deadline),
        },
    })


def _build_stepper(current_status: str) -> list[dict]:
    normalized = 'INTERVIEW_SCHEDULED' if current_status == 'INTERVIEWED' else current_status
    if normalized == 'ELIGIBILITY_VERIFIED':
        normalized = 'APPLIED'

    stage_keys = [key for key, _ in PIPELINE_STEPS]
    is_terminal_fail = current_status in ('REJECTED', 'WITHDRAWN')
    current_idx = stage_keys.index(normalized) if normalized in stage_keys else -1

    steps = []
    for idx, (key, label) in enumerate(PIPELINE_STEPS):
        if is_terminal_fail:
            state = 'muted'
        elif idx < current_idx or (current_status == 'JOINED' and key == 'JOINED'):
            state = 'done'
        elif idx == current_idx:
            state = 'current'
        else:
            state = 'upcoming'
        steps.append({'key': key, 'label': label, 'state': state})
    return steps


@login_required
def application_detail(request, application_id: int):
    application = get_object_or_404(
        Application.objects.select_related('candidate', 'job', 'job__company', 'assigned_recruiter'),
        application_id=application_id,
    )
    history = application.history.select_related('changed_by').all()
    interviews = application.interviews.select_related('feedback').order_by('round_number')
    offer = getattr(application, 'offer', None)
    placement = getattr(offer, 'placement', None) if offer else None
    allowed_next = get_allowed_next_statuses(application.application_status)

    return render(request, 'applications/detail.html', {
        'page_title': application.application_code,
        'active_nav': 'applications',
        'application': application,
        'history': history,
        'interviews': interviews,
        'offer': offer,
        'placement': placement,
        'allowed_next': allowed_next,
        'stepper': _build_stepper(application.application_status),
    })


@login_required
def application_transition(request, application_id: int):
    if request.method != 'POST':
        return redirect('application_detail', application_id=application_id)

    application = get_object_or_404(Application, application_id=application_id)
    new_status = (request.POST.get('new_status') or '').strip().upper()
    remarks = (request.POST.get('remarks') or '').strip()

    try:
        actor = require_actor(request)
        transition_application(application, new_status, actor=actor, remarks=remarks)
        messages.success(request, f'{application.application_code} moved to {new_status}.')
    except (InvalidStatusTransitionError, BusinessValidationError, ValueError) as exc:
        messages.error(request, str(exc))

    return redirect('application_detail', application_id=application_id)
