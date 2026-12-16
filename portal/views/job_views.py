from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from portal.models import Application, Candidate, Company, Job, Skill
from portal.services.activity_log import log_activity
from portal.services.eligibility import evaluate_eligibility
from portal.views.common import generate_next_code, require_actor, save_job_from_post


@login_required
def job_list(request):
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    company_id = (request.GET.get('company_id') or '').strip()
    location = (request.GET.get('location') or '').strip()

    jobs = Job.objects.select_related('company').annotate(applicant_count=Count('applications'))
    if query:
        jobs = jobs.filter(
            Q(job_title__icontains=query)
            | Q(job_code__icontains=query)
            | Q(company__company_name__icontains=query)
            | Q(qualification_rule__icontains=query)
        )
    if status:
        jobs = jobs.filter(status=status)
    if company_id.isdigit():
        jobs = jobs.filter(company_id=int(company_id))
    if location:
        jobs = jobs.filter(location__icontains=location)

    companies = Company.objects.order_by('company_name')
    locations = Job.objects.values_list('location', flat=True).distinct().order_by('location')

    return render(request, 'jobs/list.html', {
        'page_title': 'Jobs',
        'active_nav': 'jobs',
        'jobs': jobs,
        'companies': companies,
        'locations': locations,
        'today': date.today(),
        'filters': {
            'q': query,
            'status': status,
            'company_id': company_id,
            'location': location,
        },
    })


def _job_form_context(job: Job | None = None, post_data=None):
    companies = Company.objects.filter(status='ACTIVE').order_by('company_name')
    if job and job.company and job.company.status != 'ACTIVE':
        companies = Company.objects.order_by('company_name')
    skills = Skill.objects.filter(is_active=True)
    selected_skill_ids = (
        set(map(int, post_data.getlist('skills')))
        if post_data is not None
        else (set(job.job_skills.values_list('skill_id', flat=True)) if job else set())
    )
    today = date.today()
    suggested_code = job.job_code if job else generate_next_code(Job, 'job_code', 'JOB-2026-', width=3)
    fields = [
        'job_code', 'company_id', 'job_title', 'employment_type', 'location',
        'openings', 'min_package_lpa', 'max_package_lpa', 'min_percentage',
        'max_backlogs', 'min_passing_year', 'max_passing_year',
        'posted_date', 'application_deadline', 'qualification_rule', 'status',
    ]
    defaults = {
        'job_code': suggested_code,
        'employment_type': 'FULL_TIME',
        'openings': '5',
        'min_package_lpa': '4.0',
        'max_package_lpa': '6.0',
        'min_percentage': '60',
        'max_backlogs': '0',
        'min_passing_year': '2024',
        'max_passing_year': '2027',
        'posted_date': today.isoformat(),
        'application_deadline': (today + timedelta(days=30)).isoformat(),
        'status': 'OPEN',
    }
    vals = {}
    for f in fields:
        if post_data is not None:
            vals[f] = post_data.get(f, '')
        elif job is not None:
            raw = getattr(job, f)
            if isinstance(raw, date):
                vals[f] = raw.isoformat()
            else:
                vals[f] = '' if raw is None else str(raw)
        else:
            vals[f] = defaults.get(f, '')

    return {
        'page_title': f'Edit {job.job_title}' if job else 'Post New Job',
        'active_nav': 'jobs',
        'job': job,
        'companies': companies,
        'skills': skills,
        'selected_skill_ids': selected_skill_ids,
        'vals': vals,
    }


@login_required
def job_create(request):
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            job, _ = save_job_from_post(request.POST, actor=actor)
            log_activity(
                module_name='JOB',
                action_name='CREATE',
                record_id=job.job_code,
                description=f'Job created: {job.job_title} @ {job.company.company_name}',
                actor=actor,
            )
            messages.success(request, f'Job {job.job_code} ({job.job_title}) created.')
            return redirect('job_detail', job_id=job.job_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'jobs/form.html', _job_form_context(None, request.POST))

    return render(request, 'jobs/form.html', _job_form_context())


@login_required
def job_edit(request, job_id: int):
    job = get_object_or_404(Job.objects.select_related('company'), job_id=job_id)
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            job, _ = save_job_from_post(request.POST, actor=actor, existing=job)
            log_activity(
                module_name='JOB',
                action_name='UPDATE',
                record_id=job.job_code,
                description=f'Job updated: {job.job_title}',
                actor=actor,
            )
            messages.success(request, f'Job {job.job_code} updated.')
            return redirect('job_detail', job_id=job.job_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'jobs/form.html', _job_form_context(job, request.POST))

    return render(request, 'jobs/form.html', _job_form_context(job))


@login_required
def job_detail(request, job_id: int):
    job = get_object_or_404(Job.objects.select_related('company', 'created_by'), job_id=job_id)
    job_skills = job.job_skills.select_related('skill').all()
    applications = Application.objects.select_related('candidate').filter(job=job).order_by('-applied_at')

    eligible_matches = []
    for cand in Candidate.objects.filter(profile_status='ACTIVE', placement_status='NOT_PLACED')[:25]:
        res = evaluate_eligibility(cand, job)
        if res.eligible:
            eligible_matches.append({'candidate': cand, 'matched_skills': res.skill_summary['matched']})

    return render(request, 'jobs/detail.html', {
        'page_title': job.job_title,
        'active_nav': 'jobs',
        'job': job,
        'job_skills': job_skills,
        'applications': applications,
        'eligible_matches': eligible_matches,
        'today': date.today(),
    })


@login_required
def job_toggle_status(request, job_id: int):
    if request.method != 'POST':
        return redirect('job_detail', job_id=job_id)
    job = get_object_or_404(Job, job_id=job_id)
    try:
        actor = require_actor(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('job_detail', job_id=job.job_id)
    new_status = 'CLOSED' if job.status == 'OPEN' else 'OPEN'
    job.status = new_status
    job.save(update_fields=['status'])
    log_activity(
        module_name='JOB',
        action_name='CLOSE' if new_status == 'CLOSED' else 'REOPEN',
        record_id=job.job_code,
        description=f'{job.job_code} marked {new_status}',
        actor=actor,
    )
    messages.success(request, f'Job {job.job_code} marked {new_status}.')
    return redirect('job_detail', job_id=job.job_id)
