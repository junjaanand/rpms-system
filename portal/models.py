from datetime import datetime
from django.db import models


class Qualification(models.Model):
    qualification_id = models.AutoField(primary_key=True)
    qualification_name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'qualifications'
        ordering = ['qualification_name']

    def __str__(self):
        return self.qualification_name


class Location(models.Model):
    location_id = models.AutoField(primary_key=True)
    city_name = models.CharField(max_length=100)
    state_name = models.CharField(max_length=100)
    country_name = models.CharField(max_length=100, default='India')
    is_active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'locations'
        ordering = ['city_name']

    def __str__(self):
        return f'{self.city_name}, {self.state_name}'


class Role(models.Model):
    role_id = models.AutoField(primary_key=True)
    role_code = models.CharField(max_length=30, unique=True)
    role_name = models.CharField(max_length=80)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'roles'

    def __str__(self):
        return f'{self.role_name} ({self.role_code})'


class PortalUser(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
        ('LOCKED', 'Locked'),
    ]

    user_id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=80, unique=True)
    password_hash = models.CharField(max_length=255)
    full_name = models.CharField(max_length=120)
    email = models.CharField(max_length=150, unique=True, null=True, blank=True)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, db_column='role_id')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'users'

    def __str__(self):
        return f'{self.full_name} ({self.username})'


class Skill(models.Model):
    skill_id = models.AutoField(primary_key=True)
    skill_name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=60, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'skills'
        ordering = ['skill_name']

    def __str__(self):
        return self.skill_name


class Candidate(models.Model):
    PROFILE_STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
        ('ON_HOLD', 'On Hold'),
        ('BLACKLISTED', 'Blacklisted'),
    ]
    PLACEMENT_STATUS_CHOICES = [
        ('NOT_PLACED', 'Not Placed'),
        ('PLACED', 'Placed'),
    ]

    candidate_id = models.AutoField(primary_key=True)
    candidate_code = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    email = models.CharField(max_length=150, unique=True)
    mobile = models.CharField(max_length=20, unique=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, null=True, blank=True)
    qualification = models.CharField(max_length=80)
    college = models.CharField(max_length=180, null=True, blank=True)
    university = models.CharField(max_length=180, null=True, blank=True)
    passing_year = models.SmallIntegerField()
    percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    backlog_count = models.IntegerField(default=0)
    primary_technology = models.CharField(max_length=80, null=True, blank=True)
    current_location = models.CharField(max_length=100, null=True, blank=True)
    preferred_location = models.CharField(max_length=100, null=True, blank=True)
    profile_status = models.CharField(max_length=20, choices=PROFILE_STATUS_CHOICES, default='ACTIVE')
    placement_status = models.CharField(max_length=20, choices=PLACEMENT_STATUS_CHOICES, default='NOT_PLACED')
    created_at = models.DateTimeField(default=datetime.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'candidates'
        ordering = ['candidate_id']

    def __str__(self):
        return f'{self.candidate_code} - {self.full_name}'


class CandidateSkill(models.Model):
    LEVEL_CHOICES = [
        ('BASIC', 'Basic'),
        ('INTERMEDIATE', 'Intermediate'),
        ('ADVANCED', 'Advanced'),
    ]

    candidate_skill_id = models.AutoField(primary_key=True)
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, db_column='candidate_id', related_name='candidate_skills')
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, db_column='skill_id')
    proficiency_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, null=True, blank=True)
    years_experience = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        managed = False
        db_table = 'candidate_skills'
        unique_together = [('candidate', 'skill')]


class Company(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
    ]
    TYPE_CHOICES = [
        ('MNC', 'MNC'),
        ('MID_SIZE', 'Mid-Size'),
        ('STARTUP', 'Startup'),
        ('CONSULTANCY', 'Consultancy'),
    ]

    company_id = models.AutoField(primary_key=True)
    company_code = models.CharField(max_length=30, unique=True)
    company_name = models.CharField(max_length=180)
    industry = models.CharField(max_length=100, null=True, blank=True)
    website = models.CharField(max_length=200, null=True, blank=True)
    location = models.CharField(max_length=120, null=True, blank=True)
    company_type = models.CharField(max_length=30, null=True, blank=True)
    hr_name = models.CharField(max_length=120, null=True, blank=True)
    hr_email = models.CharField(max_length=150, null=True, blank=True)
    hr_mobile = models.CharField(max_length=20, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'companies'
        ordering = ['company_id']

    def __str__(self):
        return f'{self.company_code} - {self.company_name}'


class Job(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('OPEN', 'Open'),
        ('CLOSED', 'Closed'),
        ('CANCELLED', 'Cancelled'),
    ]
    EMPLOYMENT_TYPE_CHOICES = [
        ('FULL_TIME', 'Full Time'),
        ('INTERNSHIP', 'Internship'),
        ('CONTRACT', 'Contract'),
    ]

    job_id = models.AutoField(primary_key=True)
    job_code = models.CharField(max_length=40, unique=True)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, db_column='company_id', related_name='jobs')
    job_title = models.CharField(max_length=150)
    employment_type = models.CharField(max_length=30, choices=EMPLOYMENT_TYPE_CHOICES, default='FULL_TIME')
    location = models.CharField(max_length=120)
    openings = models.IntegerField()
    min_package_lpa = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_package_lpa = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_passing_year = models.SmallIntegerField(null=True, blank=True)
    max_passing_year = models.SmallIntegerField(null=True, blank=True)
    max_backlogs = models.IntegerField(default=0)
    experience_min_years = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    qualification_rule = models.CharField(max_length=255, null=True, blank=True)
    posted_date = models.DateField()
    application_deadline = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')
    created_by = models.ForeignKey(PortalUser, on_delete=models.PROTECT, db_column='created_by', related_name='created_jobs')
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'jobs'
        ordering = ['job_id']

    def __str__(self):
        return f'{self.job_code} - {self.job_title}'


class JobSkill(models.Model):
    LEVEL_CHOICES = [
        ('BASIC', 'Basic'),
        ('INTERMEDIATE', 'Intermediate'),
        ('ADVANCED', 'Advanced'),
    ]

    job_skill_id = models.AutoField(primary_key=True)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, db_column='job_id', related_name='job_skills')
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, db_column='skill_id')
    minimum_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, null=True, blank=True)
    mandatory_flag = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'job_skills'
        unique_together = [('job', 'skill')]


class Application(models.Model):
    ELIGIBILITY_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ELIGIBLE', 'Eligible'),
        ('NOT_ELIGIBLE', 'Not Eligible'),
    ]
    APPLICATION_STATUS_CHOICES = [
        ('APPLIED', 'Applied'),
        ('ELIGIBILITY_VERIFIED', 'Eligibility Verified'),
        ('SHORTLISTED', 'Shortlisted'),
        ('INTERVIEW_SCHEDULED', 'Interview Scheduled'),
        ('INTERVIEWED', 'Interviewed'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
        ('OFFERED', 'Offered'),
        ('JOINED', 'Joined'),
        ('WITHDRAWN', 'Withdrawn'),
    ]

    application_id = models.AutoField(primary_key=True)
    application_code = models.CharField(max_length=40, unique=True)
    candidate = models.ForeignKey(Candidate, on_delete=models.PROTECT, db_column='candidate_id', related_name='applications')
    job = models.ForeignKey(Job, on_delete=models.PROTECT, db_column='job_id', related_name='applications')
    applied_at = models.DateTimeField(default=datetime.now)
    eligibility_status = models.CharField(max_length=20, choices=ELIGIBILITY_STATUS_CHOICES, default='PENDING')
    eligibility_reason = models.CharField(max_length=500, null=True, blank=True)
    application_status = models.CharField(max_length=30, choices=APPLICATION_STATUS_CHOICES, default='APPLIED')
    source = models.CharField(max_length=50, null=True, blank=True)
    assigned_recruiter = models.ForeignKey(PortalUser, on_delete=models.SET_NULL, null=True, blank=True, db_column='assigned_recruiter_id', related_name='assigned_applications')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'applications'
        unique_together = [('candidate', 'job')]
        ordering = ['-application_id']

    def __str__(self):
        return f'{self.application_code} ({self.candidate.full_name} -> {self.job.job_title})'


class ApplicationHistory(models.Model):
    history_id = models.BigAutoField(primary_key=True)
    application = models.ForeignKey(Application, on_delete=models.CASCADE, db_column='application_id', related_name='history')
    old_status = models.CharField(max_length=30, null=True, blank=True)
    new_status = models.CharField(max_length=30)
    remarks = models.CharField(max_length=500, null=True, blank=True)
    changed_by = models.ForeignKey(PortalUser, on_delete=models.PROTECT, db_column='changed_by')
    changed_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'application_history'
        ordering = ['changed_at', 'history_id']


class InterviewRound(models.Model):
    MODE_CHOICES = [
        ('ONLINE', 'Online'),
        ('OFFLINE', 'Offline'),
        ('TELEPHONIC', 'Telephonic'),
    ]
    STATUS_CHOICES = [
        ('SCHEDULED', 'Scheduled'),
        ('COMPLETED', 'Completed'),
        ('RESCHEDULED', 'Rescheduled'),
        ('CANCELLED', 'Cancelled'),
        ('NO_SHOW', 'No Show'),
    ]
    ROUND_TYPE_CHOICES = [
        ('TECHNICAL', 'Technical'),
        ('CODING', 'Coding'),
        ('MANAGERIAL', 'Managerial'),
        ('HR', 'HR'),
    ]

    interview_id = models.AutoField(primary_key=True)
    application = models.ForeignKey(Application, on_delete=models.CASCADE, db_column='application_id', related_name='interviews')
    round_number = models.IntegerField(default=1)
    round_type = models.CharField(max_length=50)
    scheduled_date = models.DateField()
    scheduled_time = models.TimeField(null=True, blank=True)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='ONLINE')
    interviewer_name = models.CharField(max_length=120, null=True, blank=True)
    meeting_or_location = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SCHEDULED')
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'interview_rounds'
        unique_together = [('application', 'round_number')]
        ordering = ['-scheduled_date', '-interview_id']

    def __str__(self):
        return f'Round {self.round_number} ({self.round_type}) - {self.application.application_code}'


class InterviewFeedback(models.Model):
    RECOMMENDATION_CHOICES = [
        ('NEXT_ROUND', 'Next Round'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
        ('ON_HOLD', 'On Hold'),
    ]

    feedback_id = models.AutoField(primary_key=True)
    interview = models.OneToOneField(InterviewRound, on_delete=models.CASCADE, db_column='interview_id', related_name='feedback')
    technical_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    communication_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    problem_solving_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    overall_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    recommendation = models.CharField(max_length=30, choices=RECOMMENDATION_CHOICES)
    remarks = models.TextField(null=True, blank=True)
    submitted_by = models.ForeignKey(PortalUser, on_delete=models.PROTECT, db_column='submitted_by')
    submitted_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'interview_feedback'


class Offer(models.Model):
    STATUS_CHOICES = [
        ('OFFERED', 'Offered'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
        ('EXPIRED', 'Expired'),
        ('WITHDRAWN', 'Withdrawn'),
    ]

    offer_id = models.AutoField(primary_key=True)
    offer_code = models.CharField(max_length=40, unique=True)
    application = models.OneToOneField(Application, on_delete=models.PROTECT, db_column='application_id', related_name='offer')
    designation = models.CharField(max_length=120)
    offered_package_lpa = models.DecimalField(max_digits=6, decimal_places=2)
    offer_date = models.DateField()
    expected_joining_date = models.DateField(null=True, blank=True)
    offer_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OFFERED')
    remarks = models.CharField(max_length=500, null=True, blank=True)
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'offers'
        ordering = ['-offer_id']

    def __str__(self):
        return f'{self.offer_code} - {self.designation}'


class Placement(models.Model):
    JOINING_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('JOINED', 'Joined'),
        ('NOT_JOINED', 'Not Joined'),
        ('DEFERRED', 'Deferred'),
        ('NO_SHOW', 'No Show'),
    ]
    PLACEMENT_STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('CANCELLED', 'Cancelled'),
    ]

    placement_id = models.AutoField(primary_key=True)
    candidate = models.ForeignKey(Candidate, on_delete=models.PROTECT, db_column='candidate_id', related_name='placements')
    company = models.ForeignKey(Company, on_delete=models.PROTECT, db_column='company_id', related_name='placements')
    job = models.ForeignKey(Job, on_delete=models.PROTECT, db_column='job_id', related_name='placements')
    offer = models.OneToOneField(Offer, on_delete=models.PROTECT, db_column='offer_id', related_name='placement')
    designation = models.CharField(max_length=120)
    final_package_lpa = models.DecimalField(max_digits=6, decimal_places=2)
    expected_joining_date = models.DateField(null=True, blank=True)
    actual_joining_date = models.DateField(null=True, blank=True)
    joining_status = models.CharField(max_length=20, choices=JOINING_STATUS_CHOICES, default='PENDING')
    placement_status = models.CharField(max_length=20, choices=PLACEMENT_STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'placements'
        ordering = ['-placement_id']

    def __str__(self):
        return f'{self.candidate.full_name} @ {self.company.company_name}'


class ActivityLog(models.Model):
    log_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(PortalUser, on_delete=models.SET_NULL, null=True, blank=True, db_column='user_id')
    module_name = models.CharField(max_length=60)
    action_name = models.CharField(max_length=80)
    record_id = models.CharField(max_length=60, null=True, blank=True)
    description = models.CharField(max_length=500, null=True, blank=True)
    logged_at = models.DateTimeField(default=datetime.now)

    class Meta:
        managed = False
        db_table = 'activity_logs'
        ordering = ['-logged_at', '-log_id']
