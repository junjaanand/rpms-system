import csv
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from portal.models import ActivityLog
from portal.services.reports import (
    applications_by_status,
    candidates_by_technology,
    company_wise_placements,
    open_jobs_report,
    placed_candidates_report,
    unplaced_candidates_report,
)


@login_required
def reports_dashboard(request):
    tech_rows = candidates_by_technology()
    open_jobs = open_jobs_report()
    status_dict, status_rows = applications_by_status()
    company_placements = company_wise_placements()
    placed_candidates = placed_candidates_report()
    unplaced_candidates = unplaced_candidates_report()
    logs = ActivityLog.objects.select_related('user').order_by('-logged_at', '-log_id')[:25]

    return render(request, 'reports/index.html', {
        'page_title': 'Reports & Analytics',
        'active_nav': 'reports',
        'tech_rows': tech_rows,
        'open_jobs': open_jobs,
        'status_dict': status_dict,
        'status_rows': status_rows,
        'company_placements': company_placements,
        'placed_candidates': placed_candidates,
        'unplaced_candidates': unplaced_candidates,
        'logs': logs,
    })


@login_required
def report_export_csv(request, report_key: str):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="rpms_{report_key}.csv"'
    writer = csv.writer(response)

    if report_key == 'candidates_by_tech':
        writer.writerow(['Technology', 'Total Candidates', 'Placed', 'Unplaced'])
        for row in candidates_by_technology():
            writer.writerow([row['technology'], row['total'], row['placed'], row['unplaced']])
    elif report_key == 'open_jobs':
        writer.writerow(['Job Code', 'Company', 'Title', 'Location', 'Openings', 'Deadline', 'Applicants'])
        for item in open_jobs_report():
            j = item['job']
            writer.writerow([j.job_code, j.company.company_name, j.job_title, j.location, j.openings, j.application_deadline, item['applicant_count']])
    elif report_key == 'applications_by_status':
        writer.writerow(['Status', 'Count', 'Share (%)'])
        _, rows = applications_by_status()
        for row in rows:
            writer.writerow([row['status'], row['total'], row['pct']])
    elif report_key == 'company_placements':
        writer.writerow(['Company Code', 'Company Name', 'Location', 'Placed Count', 'Avg Package (LPA)', 'Max Package (LPA)'])
        for row in company_wise_placements():
            writer.writerow([row['company_code'], row['company_name'], row['location'], row['placed_count'], row['avg_package'], row['max_package']])
    elif report_key == 'placed_candidates':
        writer.writerow(['Candidate Code', 'Candidate Name', 'Company', 'Designation', 'Final LPA', 'Joining Date', 'Joining Status'])
        for p in placed_candidates_report():
            writer.writerow([p.candidate.candidate_code, p.candidate.full_name, p.company.company_name, p.designation, p.final_package_lpa, p.actual_joining_date or p.expected_joining_date or '', p.joining_status])
    elif report_key == 'unplaced_candidates':
        writer.writerow(['Candidate Code', 'Full Name', 'Qualification', 'Passing Year', 'Percentage', 'Backlogs', 'Technology', 'Profile Status'])
        for c in unplaced_candidates_report():
            writer.writerow([c.candidate_code, c.full_name, c.qualification, c.passing_year, c.percentage, c.backlog_count, c.primary_technology or '', c.profile_status])
    else:
        return HttpResponse('Unknown report key', status=404)

    return response
