import re
from datetime import datetime
from django.db import transaction

from portal.context_processors import resolve_portal_user
from portal.models import (
    Candidate,
    CandidateSkill,
    Company,
    Job,
    JobSkill,
    PortalUser,
    Skill,
)
from portal.validators import is_valid_email, is_valid_mobile, parse_date_value, parse_decimal, parse_int


def require_actor(request) -> PortalUser:
    actor = resolve_portal_user(request.user)
    if actor is None:
        raise ValueError('No active portal user mapping found.')
    return actor


def generate_next_code(model, field_name: str, prefix: str, width: int = 4) -> str:
    pattern = re.compile(rf'^{re.escape(prefix)}(\d+)$')
    max_num = 0
    for code in model.objects.values_list(field_name, flat=True):
        if not code:
            continue
        match = pattern.match(str(code))
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f'{prefix}{max_num + 1:0{width}d}'


def sync_candidate_skills(candidate: Candidate, skill_ids: list[str], primary_tech: str):
    CandidateSkill.objects.filter(candidate=candidate).delete()
    clean_ids = [int(sid) for sid in skill_ids if str(sid).isdigit()]
    skills = Skill.objects.filter(skill_id__in=clean_ids)
    for skill in skills:
        is_primary = bool(primary_tech and skill.skill_name.lower() == primary_tech.strip().lower())
        CandidateSkill.objects.create(
            candidate=candidate,
            skill=skill,
            proficiency_level='INTERMEDIATE',
            years_experience=0,
            is_primary=is_primary,
        )


def sync_job_skills(job: Job, skill_ids: list[str]):
    JobSkill.objects.filter(job=job).delete()
    clean_ids = [int(sid) for sid in skill_ids if str(sid).isdigit()]
    for skill in Skill.objects.filter(skill_id__in=clean_ids):
        JobSkill.objects.create(
            job=job,
            skill=skill,
            minimum_level='INTERMEDIATE',
            mandatory_flag=True,
        )


@transaction.atomic
def save_candidate_from_post(post, existing: Candidate | None = None) -> tuple[Candidate, bool]:
    full_name = (post.get('full_name') or '').strip()
    email = (post.get('email') or '').strip()
    mobile = (post.get('mobile') or '').strip()
    qualification = (post.get('qualification') or '').strip()
    primary_technology = (post.get('primary_technology') or '').strip()

    if not full_name:
        raise ValueError('Full name is required.')
    if not is_valid_email(email):
        raise ValueError('Please enter a valid email address.')
    if not is_valid_mobile(mobile):
        raise ValueError('Mobile number must contain exactly 10 digits.')
    if not qualification:
        raise ValueError('Qualification is required.')

    passing_year = parse_int(post.get('passing_year'), 'Passing Year', min_val=2000, max_val=2035, required=True)
    percentage = parse_decimal(post.get('percentage'), 'Percentage', min_val=0, max_val=100, required=True)
    cgpa = parse_decimal(post.get('cgpa'), 'CGPA', min_val=0, max_val=10, required=False)
    backlog_count = parse_int(post.get('backlog_count') or '0', 'Backlog Count', min_val=0, max_val=50, required=True)
    dob = parse_date_value(post.get('date_of_birth'), 'Date of Birth', required=False)

    email_qs = Candidate.objects.filter(email__iexact=email)
    mobile_qs = Candidate.objects.filter(mobile=mobile)
    if existing:
        email_qs = email_qs.exclude(candidate_id=existing.candidate_id)
        mobile_qs = mobile_qs.exclude(candidate_id=existing.candidate_id)

    if email_qs.exists():
        raise ValueError('A candidate with this email already exists.')
    if mobile_qs.exists():
        raise ValueError('A candidate with this mobile number already exists.')

    raw_code = (post.get('candidate_code') or '').strip().upper()
    if not raw_code:
        raw_code = existing.candidate_code if existing else generate_next_code(
            Candidate, 'candidate_code', f'CAN-{datetime.now().year}-', width=4
        )
    code_qs = Candidate.objects.filter(candidate_code=raw_code)
    if existing:
        code_qs = code_qs.exclude(candidate_id=existing.candidate_id)
    if code_qs.exists():
        raise ValueError(f'Candidate code "{raw_code}" already exists.')

    profile_status = (post.get('profile_status') or (existing.profile_status if existing else 'ACTIVE')).strip().upper()
    if profile_status not in {'ACTIVE', 'INACTIVE', 'ON_HOLD', 'BLACKLISTED'}:
        raise ValueError('Invalid profile status.')

    is_new = existing is None
    candidate = existing or Candidate()
    candidate.candidate_code = raw_code
    candidate.full_name = full_name
    candidate.email = email
    candidate.mobile = mobile
    candidate.date_of_birth = dob
    candidate.gender = (post.get('gender') or '').strip() or None
    candidate.qualification = qualification
    candidate.college = (post.get('college') or '').strip() or None
    candidate.university = (post.get('university') or '').strip() or None
    candidate.passing_year = passing_year
    candidate.percentage = percentage
    candidate.cgpa = cgpa
    candidate.backlog_count = backlog_count
    candidate.primary_technology = primary_technology or None
    candidate.current_location = (post.get('current_location') or '').strip() or None
    candidate.preferred_location = (post.get('preferred_location') or '').strip() or None
    candidate.profile_status = profile_status
    if is_new:
        candidate.placement_status = 'NOT_PLACED'
        candidate.created_at = datetime.now()
    candidate.save()

    sync_candidate_skills(candidate, post.getlist('skills'), primary_technology)
    return candidate, is_new


@transaction.atomic
def save_company_from_post(post, existing: Company | None = None) -> tuple[Company, bool]:
    company_name = (post.get('company_name') or '').strip()
    if not company_name:
        raise ValueError('Company name is required.')

    hr_email = (post.get('hr_email') or '').strip()
    if hr_email and not is_valid_email(hr_email):
        raise ValueError('Please enter a valid HR email address.')

    hr_mobile = (post.get('hr_mobile') or '').strip()
    if hr_mobile and not is_valid_mobile(hr_mobile):
        raise ValueError('HR mobile must contain exactly 10 digits.')

    raw_code = (post.get('company_code') or '').strip().upper()
    if not raw_code:
        raw_code = existing.company_code if existing else generate_next_code(Company, 'company_code', 'COM-', width=3)

    code_qs = Company.objects.filter(company_code=raw_code)
    if existing:
        code_qs = code_qs.exclude(company_id=existing.company_id)
    if code_qs.exists():
        raise ValueError(f'Company code "{raw_code}" already exists.')

    status = (post.get('status') or (existing.status if existing else 'ACTIVE')).strip().upper()
    if status not in {'ACTIVE', 'INACTIVE'}:
        raise ValueError('Invalid company status.')

    is_new = existing is None
    company = existing or Company()
    company.company_code = raw_code
    company.company_name = company_name
    company.industry = (post.get('industry') or '').strip() or None
    company.website = (post.get('website') or '').strip() or None
    company.location = (post.get('location') or '').strip() or None
    company.company_type = (post.get('company_type') or '').strip() or None
    company.hr_name = (post.get('hr_name') or '').strip() or None
    company.hr_email = hr_email or None
    company.hr_mobile = hr_mobile or None
    company.status = status
    if is_new:
        company.created_at = datetime.now()
    company.save()
    return company, is_new


@transaction.atomic
def save_job_from_post(post, actor: PortalUser, existing: Job | None = None) -> tuple[Job, bool]:
    company_id = parse_int(post.get('company_id'), 'Company', min_val=1, required=True)
    company = Company.objects.filter(company_id=company_id).first()
    if not company:
        raise ValueError('Selected company was not found.')
    if not existing and company.status != 'ACTIVE':
        raise ValueError('Cannot post a new job for an INACTIVE company.')

    job_title = (post.get('job_title') or '').strip()
    location = (post.get('location') or '').strip()
    if not job_title:
        raise ValueError('Job title is required.')
    if not location:
        raise ValueError('Location is required.')

    openings = parse_int(post.get('openings'), 'Openings', min_val=1, max_val=1000, required=True)
    min_pkg = parse_decimal(post.get('min_package_lpa'), 'Minimum Package (LPA)', min_val=0, required=False)
    max_pkg = parse_decimal(post.get('max_package_lpa'), 'Maximum Package (LPA)', min_val=0, required=False)
    if min_pkg is not None and max_pkg is not None and min_pkg > max_pkg:
        raise ValueError('Minimum package cannot exceed maximum package.')

    min_pct = parse_decimal(post.get('min_percentage'), 'Minimum Percentage', min_val=0, max_val=100, required=False)
    min_yr = parse_int(post.get('min_passing_year'), 'Min Passing Year', min_val=2000, max_val=2035, required=False)
    max_yr = parse_int(post.get('max_passing_year'), 'Max Passing Year', min_val=2000, max_val=2035, required=False)
    if min_yr and max_yr and min_yr > max_yr:
        raise ValueError('Minimum passing year cannot exceed maximum passing year.')

    max_backlogs = parse_int(post.get('max_backlogs') or '0', 'Maximum Backlogs', min_val=0, max_val=50, required=True)
    exp_years = parse_decimal(post.get('experience_min_years') or '0', 'Min Experience', min_val=0, max_val=40, required=True)
    posted_date = parse_date_value(post.get('posted_date'), 'Posted Date', required=True)
    deadline = parse_date_value(post.get('application_deadline'), 'Application Deadline', required=True)
    if deadline < posted_date:
        raise ValueError('Application deadline cannot be earlier than posted date.')

    employment_type = (post.get('employment_type') or 'FULL_TIME').strip().upper()
    if employment_type not in {'FULL_TIME', 'INTERNSHIP', 'CONTRACT'}:
        raise ValueError('Invalid employment type.')

    status = (post.get('status') or (existing.status if existing else 'OPEN')).strip().upper()
    if status not in {'DRAFT', 'OPEN', 'CLOSED', 'CANCELLED'}:
        raise ValueError('Invalid job status.')

    raw_code = (post.get('job_code') or '').strip().upper()
    if not raw_code:
        raw_code = existing.job_code if existing else generate_next_code(
            Job, 'job_code', f'JOB-{datetime.now().year}-', width=3
        )
    code_qs = Job.objects.filter(job_code=raw_code)
    if existing:
        code_qs = code_qs.exclude(job_id=existing.job_id)
    if code_qs.exists():
        raise ValueError(f'Job code "{raw_code}" already exists.')

    is_new = existing is None
    job = existing or Job()
    job.job_code = raw_code
    job.company = company
    job.job_title = job_title
    job.employment_type = employment_type
    job.location = location
    job.openings = openings
    job.min_package_lpa = min_pkg
    job.max_package_lpa = max_pkg
    job.min_percentage = min_pct
    job.min_passing_year = min_yr
    job.max_passing_year = max_yr
    job.max_backlogs = max_backlogs
    job.experience_min_years = exp_years
    job.qualification_rule = (post.get('qualification_rule') or '').strip() or None
    job.posted_date = posted_date
    job.application_deadline = deadline
    job.status = status
    if is_new:
        job.created_by = actor
        job.created_at = datetime.now()
    job.save()

    sync_job_skills(job, post.getlist('skills'))
    return job, is_new
