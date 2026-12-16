from django.urls import path
from portal import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.dashboard_view, name='dashboard'),

    # Candidates
    path('candidates/', views.candidate_list, name='candidate_list'),
    path('candidates/add/', views.candidate_create, name='candidate_create'),
    path('candidates/<int:candidate_id>/', views.candidate_detail, name='candidate_detail'),
    path('candidates/<int:candidate_id>/edit/', views.candidate_edit, name='candidate_edit'),
    path('candidates/<int:candidate_id>/toggle-status/', views.candidate_toggle_status, name='candidate_toggle_status'),

    # Companies
    path('companies/', views.company_list, name='company_list'),
    path('companies/add/', views.company_create, name='company_create'),
    path('companies/<int:company_id>/', views.company_detail, name='company_detail'),
    path('companies/<int:company_id>/edit/', views.company_edit, name='company_edit'),
    path('companies/<int:company_id>/toggle-status/', views.company_toggle_status, name='company_toggle_status'),

    # Jobs
    path('jobs/', views.job_list, name='job_list'),
    path('jobs/add/', views.job_create, name='job_create'),
    path('jobs/<int:job_id>/', views.job_detail, name='job_detail'),
    path('jobs/<int:job_id>/edit/', views.job_edit, name='job_edit'),
    path('jobs/<int:job_id>/toggle-status/', views.job_toggle_status, name='job_toggle_status'),

    # Applications & Eligibility
    path('applications/', views.application_list, name='application_list'),
    path('applications/apply/', views.application_apply, name='application_apply'),
    path('applications/<int:application_id>/', views.application_detail, name='application_detail'),
    path('applications/<int:application_id>/transition/', views.application_transition, name='application_transition'),
    path('api/check-eligibility/', views.api_check_eligibility, name='api_check_eligibility'),

    # Interviews
    path('interviews/', views.interview_list, name='interview_list'),
    path('interviews/schedule/', views.interview_schedule, name='interview_schedule'),
    path('interviews/<int:interview_id>/status/', views.interview_update_status, name='interview_update_status'),
    path('interviews/<int:interview_id>/feedback/', views.interview_feedback, name='interview_feedback'),

    # Offers
    path('offers/', views.offer_list, name='offer_list'),
    path('offers/add/', views.offer_create, name='offer_create'),
    path('offers/<int:offer_id>/status/', views.offer_update_status, name='offer_update_status'),

    # Placements
    path('placements/', views.placement_list, name='placement_list'),
    path('placements/confirm/', views.placement_create, name='placement_create'),
    path('placements/<int:placement_id>/update/', views.placement_update, name='placement_update'),

    # Reports
    path('reports/', views.reports_dashboard, name='reports_dashboard'),
    path('reports/export/<str:report_key>/', views.report_export_csv, name='report_export_csv'),
]
