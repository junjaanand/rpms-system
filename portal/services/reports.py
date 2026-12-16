from datetime import date
from django.db.models import Avg, Count, Max, Q, Sum

from portal.models import (
    ActivityLog,
    Application,
    Candidate,
    Company,
    InterviewRound,
    Job,
    Offer,
    Placement,
)


def candidates_by_technology() -> list[dict]:
    rows = (
        Candidate.objects.values('primary_technology')
        .annotate(
            total=Count('candidate_id'),
            placed=Count('candidate_id', filter=Q(placement_status='PLACED')),
        )
        .order_by('-total', 'primary_technology')
    )
    return [
        {
            'technology': row['primary_technology'] or 'Unspecified',
            'total': row['total'],
            'placed': row['placed'],
            'unplaced': row['total'] - row['placed'],
        }
        for row in rows
    ]


def open_jobs_report() -> list[dict]:
    jobs = (
        Job.objects.select_related('company')
        .filter(status='OPEN')
        .annotate(applicant_count=Count('applications'))
        .order_by('application_deadline', 'job_id')
    )
    today = date.today()
    return [
        {
            'job': job,
            'is_expired': bool(job.application_deadline and job.application_deadline < today),
            'applicant_count': job.applicant_count,
        }
        for job in jobs
    ]


def applications_by_status() -> tuple[dict[str, int], list[dict]]:
    rows = (
        Application.objects.values('application_status')
        .annotate(total=Count('application_id'))
        .order_by('-total', 'application_status')
    )
    counts_dict: dict[str, int] = {row['application_status']: row['total'] for row in rows}
    grand_total = sum(counts_dict.values()) or 1
    items = [
        {
            'status': row['application_status'],
            'total': row['total'],
            'pct': round((row['total'] / grand_total) * 100, 1),
        }
        for row in rows
    ]
    return counts_dict, items


def company_wise_placements() -> list[dict]:
    rows = (
        Placement.objects.filter(placement_status='ACTIVE', joining_status='JOINED')
        .values('company__company_id', 'company__company_code', 'company__company_name', 'company__location')
        .annotate(
            placed_count=Count('placement_id'),
            avg_package=Avg('final_package_lpa'),
            max_package=Max('final_package_lpa'),
        )
        .order_by('-placed_count', 'company__company_name')
    )
    return [
        {
            'company_id': row['company__company_id'],
            'company_code': row['company__company_code'],
            'company_name': row['company__company_name'],
            'location': row['company__location'] or '—',
            'placed_count': row['placed_count'],
            'avg_package': round(float(row['avg_package'] or 0), 2),
            'max_package': round(float(row['max_package'] or 0), 2),
        }
        for row in rows
    ]


def placed_candidates_report():
    return (
        Placement.objects.select_related('candidate', 'company', 'job', 'offer')
        .filter(placement_status='ACTIVE')
        .order_by('-actual_joining_date', '-placement_id')
    )


def unplaced_candidates_report():
    return Candidate.objects.filter(placement_status='NOT_PLACED').order_by(
        '-percentage', 'full_name'
    )


def get_dashboard_summary() -> dict:
    total_candidates = Candidate.objects.count()
    active_candidates = Candidate.objects.filter(profile_status='ACTIVE').count()
    placed_candidates = Candidate.objects.filter(placement_status='PLACED').count()
    active_companies = Company.objects.filter(status='ACTIVE').count()

    open_jobs_qs = Job.objects.filter(status='OPEN')
    open_jobs_count = open_jobs_qs.count()
    total_openings = open_jobs_qs.aggregate(total=Sum('openings'))['total'] or 0

    total_applications = Application.objects.count()
    eligible_applications = Application.objects.filter(eligibility_status='ELIGIBLE').count()
    pending_offers = Offer.objects.filter(offer_status='OFFERED').count()

    joined_stats = Placement.objects.filter(
        placement_status='ACTIVE', joining_status='JOINED'
    ).aggregate(
        total=Count('placement_id'),
        avg_lpa=Avg('final_package_lpa'),
        max_lpa=Max('final_package_lpa'),
    )

    _, status_breakdown = applications_by_status()
    tech_breakdown = candidates_by_technology()

    upcoming_interviews = (
        InterviewRound.objects.select_related(
            'application', 'application__candidate', 'application__job', 'application__job__company'
        )
        .filter(status__in=['SCHEDULED', 'RESCHEDULED'])
        .order_by('scheduled_date', 'scheduled_time')[:6]
    )
    recent_logs = ActivityLog.objects.select_related('user').order_by('-logged_at', '-log_id')[:8]

    return {
        'kpis': {
            'total_candidates': total_candidates,
            'active_candidates': active_candidates,
            'placed_candidates': placed_candidates,
            'active_companies': active_companies,
            'open_jobs_count': open_jobs_count,
            'total_openings': total_openings,
            'total_applications': total_applications,
            'eligible_applications': eligible_applications,
            'pending_offers': pending_offers,
            'joined_count': joined_stats['total'] or 0,
            'avg_lpa': round(float(joined_stats['avg_lpa'] or 0), 2),
            'max_lpa': round(float(joined_stats['max_lpa'] or 0), 2),
        },
        'status_breakdown': status_breakdown,
        'tech_breakdown': tech_breakdown,
        'upcoming_interviews': upcoming_interviews,
        'recent_logs': recent_logs,
    }
