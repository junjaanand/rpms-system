from dataclasses import dataclass
from datetime import date

from portal.models import Application, Candidate, CandidateSkill, Job, JobSkill


@dataclass
class EligibilityResult:
    eligible: bool
    checks: list[dict]
    reasons: list[str]
    skill_summary: dict


def evaluate_eligibility(candidate: Candidate, job: Job) -> EligibilityResult:
    checks: list[dict] = []
    reasons: list[str] = []

    def add_check(label: str, passed: bool, detail: str, failure_reason: str):
        checks.append({'label': label, 'passed': passed, 'detail': detail})
        if not passed:
            reasons.append(failure_reason)

    # 1. Candidate active
    c_active = (candidate.profile_status or '').upper() == 'ACTIVE'
    add_check(
        'Candidate Profile Active',
        c_active,
        f'Status: {candidate.profile_status}',
        'Candidate profile is not ACTIVE',
    )

    # 2. Job & company open/active
    j_open = (job.status or '').upper() == 'OPEN' and (job.company.status or '').upper() == 'ACTIVE'
    add_check(
        'Job Open & Company Active',
        j_open,
        f'Job: {job.status}, Company: {job.company.status}',
        'Job is not OPEN (or Company is inactive)',
    )

    # 3. Deadline valid
    today = date.today()
    deadline_ok = bool(job.application_deadline and job.application_deadline >= today)
    add_check(
        'Application Deadline Valid',
        deadline_ok,
        f'Deadline: {job.application_deadline} (Today: {today})',
        'Application deadline has passed',
    )

    # 4. Not already applied
    already_applied = Application.objects.filter(candidate=candidate, job=job).exists()
    add_check(
        'No Duplicate Application',
        not already_applied,
        'Not applied yet' if not already_applied else 'Application already exists for this job',
        'Candidate has already applied for this job',
    )

    # 5. Percentage criteria
    min_pct = job.min_percentage
    if min_pct is not None:
        cand_pct = candidate.percentage
        pct_ok = cand_pct is not None and cand_pct >= min_pct
        pct_detail = f'Candidate: {cand_pct if cand_pct is not None else "N/A"}% (Min: {min_pct}%)'
    else:
        pct_ok = True
        pct_detail = 'No minimum percentage specified'
    add_check(
        'Minimum Percentage Criteria',
        pct_ok,
        pct_detail,
        f'Percentage below minimum requirement ({min_pct}%)',
    )

    # 6. Passing year criteria
    yr_ok = True
    if job.min_passing_year and candidate.passing_year < job.min_passing_year:
        yr_ok = False
    if job.max_passing_year and candidate.passing_year > job.max_passing_year:
        yr_ok = False
    yr_range = f'{job.min_passing_year or "Any"}–{job.max_passing_year or "Any"}'
    add_check(
        'Passing Year Range',
        yr_ok,
        f'Candidate: {candidate.passing_year} (Allowed: {yr_range})',
        f'Passing year {candidate.passing_year} outside allowed range ({yr_range})',
    )

    # 7. Backlog criteria
    bk_ok = candidate.backlog_count <= job.max_backlogs
    add_check(
        'Backlog Limit',
        bk_ok,
        f'Candidate: {candidate.backlog_count} (Max allowed: {job.max_backlogs})',
        f'Backlog count ({candidate.backlog_count}) exceeds allowed limit ({job.max_backlogs})',
    )

    # Informational skill match summary
    job_skills = list(JobSkill.objects.select_related('skill').filter(job=job))
    cand_skill_ids = set(
        CandidateSkill.objects.filter(candidate=candidate).values_list('skill_id', flat=True)
    )
    matched = [js.skill.skill_name for js in job_skills if js.skill_id in cand_skill_ids]
    missing_mandatory = [
        js.skill.skill_name for js in job_skills if js.mandatory_flag and js.skill_id not in cand_skill_ids
    ]

    return EligibilityResult(
        eligible=len(reasons) == 0,
        checks=checks,
        reasons=reasons,
        skill_summary={
            'required': [js.skill.skill_name for js in job_skills],
            'matched': matched,
            'missing_mandatory': missing_mandatory,
        },
    )
