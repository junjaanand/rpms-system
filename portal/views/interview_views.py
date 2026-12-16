from datetime import date, time
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from portal.exceptions import ApplicationNotFoundError, BusinessValidationError, InvalidStatusTransitionError
from portal.models import Application, InterviewRound
from portal.services.activity_log import log_activity
from portal.services.recruitment import schedule_interview, submit_interview_feedback
from portal.validators import parse_date_value, parse_decimal, parse_int
from portal.views.common import require_actor


@login_required
def interview_list(request):
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    mode = (request.GET.get('mode') or '').strip()

    interviews = InterviewRound.objects.select_related(
        'application',
        'application__candidate',
        'application__job',
        'application__job__company',
        'feedback',
    )
    if query:
        interviews = interviews.filter(
            Q(application__application_code__icontains=query)
            | Q(application__candidate__full_name__icontains=query)
            | Q(application__job__job_title__icontains=query)
            | Q(interviewer_name__icontains=query)
        )
    if status:
        interviews = interviews.filter(status=status)
    if mode:
        interviews = interviews.filter(mode=mode)

    return render(request, 'interviews/list.html', {
        'page_title': 'Interviews',
        'active_nav': 'interviews',
        'interviews': interviews,
        'filters': {'q': query, 'status': status, 'mode': mode},
    })


@login_required
def interview_schedule(request):
    eligible_apps = (
        Application.objects.select_related('candidate', 'job', 'job__company')
        .filter(application_status__in=['SHORTLISTED', 'INTERVIEWED'])
        .order_by('-application_id')
    )
    preselected_app_id = request.GET.get('application_id') or request.POST.get('application_id') or ''

    if request.method == 'POST':
        try:
            actor = require_actor(request)
            app_id = parse_int(preselected_app_id, 'Application', min_val=1, required=True)
            round_type = (request.POST.get('round_type') or 'TECHNICAL').strip().upper()
            scheduled_date = parse_date_value(request.POST.get('scheduled_date'), 'Scheduled Date', required=True)

            raw_time = (request.POST.get('scheduled_time') or '').strip()
            scheduled_time = time.fromisoformat(raw_time) if raw_time else None

            mode = (request.POST.get('mode') or 'ONLINE').strip().upper()
            interviewer_name = (request.POST.get('interviewer_name') or '').strip()
            meeting_or_location = (request.POST.get('meeting_or_location') or '').strip()

            interview = schedule_interview(
                application_id=app_id,
                round_type=round_type,
                scheduled_date=scheduled_date,
                scheduled_time=scheduled_time,
                mode=mode,
                interviewer_name=interviewer_name,
                meeting_or_location=meeting_or_location,
                actor=actor,
            )
            messages.success(
                request,
                f'Round {interview.round_number} ({interview.round_type}) scheduled for {interview.application.candidate.full_name}.',
            )
            return redirect('application_detail', application_id=interview.application_id)
        except (ValueError, ApplicationNotFoundError, BusinessValidationError, InvalidStatusTransitionError) as exc:
            messages.error(request, str(exc))

    return render(request, 'interviews/schedule.html', {
        'page_title': 'Schedule Interview',
        'active_nav': 'interviews',
        'eligible_apps': eligible_apps,
        'selected_app_id': str(preselected_app_id),
        'default_date': date.today().isoformat(),
        'form_data': request.POST if request.method == 'POST' else None,
    })


@login_required
def interview_update_status(request, interview_id: int):
    if request.method != 'POST':
        return redirect('interview_list')
    interview = get_object_or_404(InterviewRound, interview_id=interview_id)
    new_status = (request.POST.get('status') or '').strip().upper()
    if new_status in {'SCHEDULED', 'COMPLETED', 'RESCHEDULED', 'CANCELLED', 'NO_SHOW'}:
        try:
            actor = require_actor(request)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect(request.POST.get('next') or 'interview_list')
        interview.status = new_status
        interview.save(update_fields=['status'])
        log_activity(
            module_name='INTERVIEW',
            action_name=f'STATUS_{new_status}',
            record_id=interview.interview_id,
            description=f'Interview #{interview.interview_id} marked {new_status}',
            actor=actor,
        )
        messages.success(request, f'Interview round marked {new_status}.')
    else:
        messages.error(request, 'Invalid interview status.')
    return redirect(request.POST.get('next') or 'interview_list')


@login_required
def interview_feedback(request, interview_id: int):
    interview = get_object_or_404(
        InterviewRound.objects.select_related(
            'application',
            'application__candidate',
            'application__job',
            'application__job__company',
        ),
        interview_id=interview_id,
    )
    existing_feedback = getattr(interview, 'feedback', None)

    if request.method == 'POST':
        try:
            actor = require_actor(request)
            tech = parse_decimal(request.POST.get('technical_rating'), 'Technical Rating', min_val=0, max_val=5, required=True)
            comm = parse_decimal(request.POST.get('communication_rating'), 'Communication Rating', min_val=0, max_val=5, required=True)
            ps = parse_decimal(request.POST.get('problem_solving_rating'), 'Problem Solving Rating', min_val=0, max_val=5, required=True)
            recommendation = (request.POST.get('recommendation') or '').strip().upper()
            if recommendation not in {'NEXT_ROUND', 'SELECTED', 'REJECTED', 'ON_HOLD'}:
                raise ValueError('Please select a valid recommendation.')
            remarks = (request.POST.get('remarks') or '').strip()

            submit_interview_feedback(
                interview_id=interview.interview_id,
                technical_rating=tech,
                communication_rating=comm,
                problem_solving_rating=ps,
                recommendation=recommendation,
                remarks=remarks,
                actor=actor,
            )
            messages.success(request, f'Feedback submitted ({recommendation}).')
            return redirect('application_detail', application_id=interview.application_id)
        except (ValueError, BusinessValidationError, InvalidStatusTransitionError) as exc:
            messages.error(request, str(exc))

    return render(request, 'interviews/feedback.html', {
        'page_title': f'Feedback - Round {interview.round_number}',
        'active_nav': 'interviews',
        'interview': interview,
        'existing_feedback': existing_feedback,
    })
