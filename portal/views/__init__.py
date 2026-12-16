from .auth_views import dashboard_view, login_view, logout_view
from .candidate_views import (
    candidate_create,
    candidate_detail,
    candidate_edit,
    candidate_list,
    candidate_toggle_status,
)
from .company_views import (
    company_create,
    company_detail,
    company_edit,
    company_list,
    company_toggle_status,
)
from .job_views import (
    job_create,
    job_detail,
    job_edit,
    job_list,
    job_toggle_status,
)
from .application_views import (
    api_check_eligibility,
    application_apply,
    application_detail,
    application_list,
    application_transition,
)
from .interview_views import (
    interview_feedback,
    interview_list,
    interview_schedule,
    interview_update_status,
)
from .offer_views import offer_create, offer_list, offer_update_status
from .placement_views import placement_create, placement_list, placement_update
from .report_views import report_export_csv, reports_dashboard

__all__ = [
    'login_view', 'logout_view', 'dashboard_view',
    'candidate_list', 'candidate_create', 'candidate_edit', 'candidate_detail', 'candidate_toggle_status',
    'company_list', 'company_create', 'company_edit', 'company_detail', 'company_toggle_status',
    'job_list', 'job_create', 'job_edit', 'job_detail', 'job_toggle_status',
    'application_list', 'application_apply', 'api_check_eligibility', 'application_detail', 'application_transition',
    'interview_list', 'interview_schedule', 'interview_update_status', 'interview_feedback',
    'offer_list', 'offer_create', 'offer_update_status',
    'placement_list', 'placement_create', 'placement_update',
    'reports_dashboard', 'report_export_csv',
]
