from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from portal.models import Application, Candidate, Qualification, Skill
from portal.services.activity_log import log_activity
from portal.views.common import generate_next_code, require_actor, save_candidate_from_post


@login_required
def candidate_list(request):
    query = (request.GET.get('q') or '').strip()
    tech = (request.GET.get('tech') or '').strip()
    profile_status = (request.GET.get('profile_status') or '').strip()
    placement_status = (request.GET.get('placement_status') or '').strip()

    candidates = Candidate.objects.all()
    if query:
        candidates = candidates.filter(
            Q(full_name__icontains=query)
            | Q(candidate_code__icontains=query)
            | Q(email__icontains=query)
            | Q(mobile__icontains=query)
            | Q(college__icontains=query)
        )
    if tech:
        candidates = candidates.filter(primary_technology__iexact=tech)
    if profile_status:
        candidates = candidates.filter(profile_status=profile_status)
    if placement_status:
        candidates = candidates.filter(placement_status=placement_status)

    technologies = (
        Candidate.objects.exclude(primary_technology__isnull=True)
        .exclude(primary_technology='')
        .values_list('primary_technology', flat=True)
        .distinct()
        .order_by('primary_technology')
    )

    return render(request, 'candidates/list.html', {
        'page_title': 'Candidates',
        'active_nav': 'candidates',
        'candidates': candidates,
        'technologies': technologies,
        'filters': {
            'q': query,
            'tech': tech,
            'profile_status': profile_status,
            'placement_status': placement_status,
        },
        'total_count': candidates.count(),
    })


def _candidate_form_context(candidate: Candidate | None = None, post_data=None):
    qualifications = Qualification.objects.filter(is_active=True)
    skills = Skill.objects.filter(is_active=True)
    selected_skill_ids = (
        set(map(int, post_data.getlist('skills')))
        if post_data is not None
        else (set(candidate.candidate_skills.values_list('skill_id', flat=True)) if candidate else set())
    )
    suggested_code = (
        candidate.candidate_code
        if candidate
        else generate_next_code(Candidate, 'candidate_code', 'CAN-2026-', width=4)
    )
    fields = [
        'candidate_code', 'full_name', 'email', 'mobile', 'qualification',
        'passing_year', 'percentage', 'backlog_count', 'primary_technology',
        'college', 'current_location', 'preferred_location', 'profile_status',
    ]
    defaults = {
        'candidate_code': suggested_code,
        'passing_year': '2026',
        'backlog_count': '0',
        'profile_status': 'ACTIVE',
    }
    vals = {}
    for f in fields:
        if post_data is not None:
            vals[f] = post_data.get(f, '')
        elif candidate is not None:
            raw = getattr(candidate, f)
            vals[f] = '' if raw is None else str(raw)
        else:
            vals[f] = defaults.get(f, '')

    return {
        'page_title': f'Edit {candidate.full_name}' if candidate else 'Add Candidate',
        'active_nav': 'candidates',
        'candidate': candidate,
        'qualifications': qualifications,
        'skills': skills,
        'selected_skill_ids': selected_skill_ids,
        'vals': vals,
    }


@login_required
def candidate_create(request):
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            candidate, _ = save_candidate_from_post(request.POST)
            log_activity(
                module_name='CANDIDATE',
                action_name='CREATE',
                record_id=candidate.candidate_code,
                description=f'Candidate created: {candidate.full_name} ({candidate.candidate_code})',
                actor=actor,
            )
            messages.success(request, f'Candidate {candidate.full_name} ({candidate.candidate_code}) created.')
            return redirect('candidate_detail', candidate_id=candidate.candidate_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'candidates/form.html', _candidate_form_context(None, request.POST))

    return render(request, 'candidates/form.html', _candidate_form_context())


@login_required
def candidate_edit(request, candidate_id: int):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            candidate, _ = save_candidate_from_post(request.POST, existing=candidate)
            log_activity(
                module_name='CANDIDATE',
                action_name='UPDATE',
                record_id=candidate.candidate_code,
                description=f'Candidate updated: {candidate.full_name} ({candidate.candidate_code})',
                actor=actor,
            )
            messages.success(request, f'Candidate {candidate.full_name} updated.')
            return redirect('candidate_detail', candidate_id=candidate.candidate_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'candidates/form.html', _candidate_form_context(candidate, request.POST))

    return render(request, 'candidates/form.html', _candidate_form_context(candidate))


@login_required
def candidate_detail(request, candidate_id: int):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    candidate_skills = candidate.candidate_skills.select_related('skill').all()
    applications = (
        Application.objects.select_related('job', 'job__company')
        .filter(candidate=candidate)
        .order_by('-applied_at')
    )
    placements = candidate.placements.select_related('company', 'job', 'offer').all()
    return render(request, 'candidates/detail.html', {
        'page_title': candidate.full_name,
        'active_nav': 'candidates',
        'candidate': candidate,
        'candidate_skills': candidate_skills,
        'applications': applications,
        'placements': placements,
    })


@login_required
def candidate_toggle_status(request, candidate_id: int):
    if request.method != 'POST':
        return redirect('candidate_detail', candidate_id=candidate_id)
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    try:
        actor = require_actor(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('candidate_detail', candidate_id=candidate.candidate_id)
    new_status = 'INACTIVE' if candidate.profile_status == 'ACTIVE' else 'ACTIVE'
    candidate.profile_status = new_status
    candidate.save(update_fields=['profile_status', 'updated_at'])
    log_activity(
        module_name='CANDIDATE',
        action_name='DEACTIVATE' if new_status == 'INACTIVE' else 'ACTIVATE',
        record_id=candidate.candidate_code,
        description=f'{candidate.candidate_code} profile marked {new_status}',
        actor=actor,
    )
    messages.success(request, f'{candidate.full_name} profile marked {new_status}.')
    return redirect(request.POST.get('next') or 'candidate_detail', candidate_id=candidate.candidate_id)
