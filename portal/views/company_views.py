from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from portal.models import Company, Job, Placement
from portal.services.activity_log import log_activity
from portal.views.common import generate_next_code, require_actor, save_company_from_post


@login_required
def company_list(request):
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    company_type = (request.GET.get('company_type') or '').strip()

    companies = Company.objects.annotate(
        open_jobs_count=Count('jobs', filter=Q(jobs__status='OPEN')),
        total_placements=Count(
            'placements',
            filter=Q(placements__joining_status='JOINED', placements__placement_status='ACTIVE'),
        ),
    )
    if query:
        companies = companies.filter(
            Q(company_name__icontains=query)
            | Q(company_code__icontains=query)
            | Q(location__icontains=query)
            | Q(industry__icontains=query)
        )
    if status:
        companies = companies.filter(status=status)
    if company_type:
        companies = companies.filter(company_type=company_type)

    return render(request, 'companies/list.html', {
        'page_title': 'Companies',
        'active_nav': 'companies',
        'companies': companies,
        'filters': {'q': query, 'status': status, 'company_type': company_type},
    })


def _company_form_context(company: Company | None = None, post_data=None):
    suggested_code = (
        company.company_code
        if company
        else generate_next_code(Company, 'company_code', 'COM-', width=3)
    )
    fields = [
        'company_code', 'company_name', 'industry', 'company_type',
        'location', 'website', 'hr_name', 'hr_email', 'hr_mobile', 'status',
    ]
    defaults = {
        'company_code': suggested_code,
        'company_type': 'MID_SIZE',
        'status': 'ACTIVE',
    }
    vals = {}
    for f in fields:
        if post_data is not None:
            vals[f] = post_data.get(f, '')
        elif company is not None:
            raw = getattr(company, f)
            vals[f] = '' if raw is None else str(raw)
        else:
            vals[f] = defaults.get(f, '')

    return {
        'page_title': f'Edit {company.company_name}' if company else 'Add Company',
        'active_nav': 'companies',
        'company': company,
        'vals': vals,
    }


@login_required
def company_create(request):
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            company, _ = save_company_from_post(request.POST)
            log_activity(
                module_name='COMPANY',
                action_name='CREATE',
                record_id=company.company_code,
                description=f'Company created: {company.company_name}',
                actor=actor,
            )
            messages.success(request, f'Company {company.company_name} added.')
            return redirect('company_detail', company_id=company.company_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'companies/form.html', _company_form_context(None, request.POST))

    return render(request, 'companies/form.html', _company_form_context())


@login_required
def company_edit(request, company_id: int):
    company = get_object_or_404(Company, company_id=company_id)
    if request.method == 'POST':
        try:
            actor = require_actor(request)
            company, _ = save_company_from_post(request.POST, existing=company)
            log_activity(
                module_name='COMPANY',
                action_name='UPDATE',
                record_id=company.company_code,
                description=f'Company updated: {company.company_name}',
                actor=actor,
            )
            messages.success(request, f'Company {company.company_name} updated.')
            return redirect('company_detail', company_id=company.company_id)
        except ValueError as exc:
            messages.error(request, str(exc))
            return render(request, 'companies/form.html', _company_form_context(company, request.POST))

    return render(request, 'companies/form.html', _company_form_context(company))


@login_required
def company_detail(request, company_id: int):
    company = get_object_or_404(Company, company_id=company_id)
    jobs = Job.objects.filter(company=company).annotate(applicant_count=Count('applications')).order_by('-job_id')
    placements = Placement.objects.select_related('candidate', 'job').filter(
        company=company, placement_status='ACTIVE'
    )
    return render(request, 'companies/detail.html', {
        'page_title': company.company_name,
        'active_nav': 'companies',
        'company': company,
        'jobs': jobs,
        'placements': placements,
    })


@login_required
def company_toggle_status(request, company_id: int):
    if request.method != 'POST':
        return redirect('company_detail', company_id=company_id)
    company = get_object_or_404(Company, company_id=company_id)
    try:
        actor = require_actor(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('company_detail', company_id=company.company_id)
    new_status = 'INACTIVE' if company.status == 'ACTIVE' else 'ACTIVE'
    company.status = new_status
    company.save(update_fields=['status'])
    log_activity(
        module_name='COMPANY',
        action_name='DEACTIVATE' if new_status == 'INACTIVE' else 'ACTIVATE',
        record_id=company.company_code,
        description=f'{company.company_name} marked {new_status}',
        actor=actor,
    )
    messages.success(request, f'{company.company_name} marked {new_status}.')
    return redirect('company_detail', company_id=company.company_id)
