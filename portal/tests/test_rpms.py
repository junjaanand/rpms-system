from datetime import date, time, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from portal.exceptions import (
    CandidateNotEligibleError,
    DuplicateApplicationError,
    InvalidStatusTransitionError,
)
from portal.models import (
    Application,
    ApplicationHistory,
    Candidate,
    Company,
    InterviewRound,
    Job,
    Offer,
    Placement,
    PortalUser,
    Role,
)
from portal.services.eligibility import evaluate_eligibility
from portal.context_processors import resolve_portal_user
from portal.services.recruitment import (
    apply_for_job,
    confirm_placement,
    create_offer,
    schedule_interview,
    submit_interview_feedback,
    update_offer_status,
    update_placement_joining,
)
from portal.services.reports import (
    applications_by_status,
    candidates_by_technology,
    company_wise_placements,
    open_jobs_report,
    placed_candidates_report,
    unplaced_candidates_report,
)
from portal.services.workflow import transition_application


class RpmsWorkflowAndViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.role = Role.objects.create(role_code='RECRUITER', role_name='Recruiter')
        cls.actor = PortalUser.objects.create(
            username='tester.recruiter',
            password_hash='TEST_HASH',
            full_name='Tester Recruiter',
            email='tester@example.com',
            role=cls.role,
            status='ACTIVE',
        )
        cls.django_user = User.objects.create_user(
            username='tester.recruiter',
            email='tester@example.com',
            password='password123',
        )

        cls.company = Company.objects.create(
            company_code='COM-901',
            company_name='Acme Cloud Labs',
            industry='Software',
            location='Pune',
            company_type='MNC',
            hr_name='Riya HR',
            hr_email='riya@acme.example.com',
            hr_mobile='9123456780',
            status='ACTIVE',
        )

        cls.candidate = Candidate.objects.create(
            candidate_code='CAN-2026-9001',
            full_name='Aarav Kulkarni',
            email='aarav@example.com',
            mobile='9876543210',
            qualification='BE',
            passing_year=2025,
            percentage=Decimal('78.50'),
            backlog_count=0,
            primary_technology='Python',
            profile_status='ACTIVE',
            placement_status='NOT_PLACED',
        )

        cls.weak_candidate = Candidate.objects.create(
            candidate_code='CAN-2026-9002',
            full_name='Kiran Shinde',
            email='kiran@example.com',
            mobile='9876543211',
            qualification='BCA',
            passing_year=2022,
            percentage=Decimal('52.00'),
            backlog_count=2,
            primary_technology='Java',
            profile_status='ACTIVE',
            placement_status='NOT_PLACED',
        )

        today = date.today()
        cls.open_job = Job.objects.create(
            job_code='JOB-2026-901',
            company=cls.company,
            job_title='Python Backend Engineer',
            employment_type='FULL_TIME',
            location='Pune',
            openings=5,
            min_package_lpa=Decimal('5.0'),
            max_package_lpa=Decimal('7.5'),
            min_percentage=Decimal('65.0'),
            min_passing_year=2024,
            max_passing_year=2026,
            max_backlogs=0,
            posted_date=today - timedelta(days=5),
            application_deadline=today + timedelta(days=20),
            status='OPEN',
            created_by=cls.actor,
        )

    def test_eligibility_pass_and_failure_reasons(self):
        ok_res = evaluate_eligibility(self.candidate, self.open_job)
        self.assertTrue(ok_res.eligible)
        self.assertEqual(ok_res.reasons, [])

        bad_res = evaluate_eligibility(self.weak_candidate, self.open_job)
        self.assertFalse(bad_res.eligible)
        self.assertEqual(len(bad_res.reasons), 3)

        with self.assertRaises(CandidateNotEligibleError):
            apply_for_job(self.weak_candidate.candidate_id, self.open_job.job_id, actor=self.actor)

    def test_duplicate_application_blocked(self):
        app = apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)
        self.assertEqual(app.application_status, 'APPLIED')
        with self.assertRaises(DuplicateApplicationError):
            apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)

    def test_workflow_blocks_invalid_direct_jump(self):
        app = apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)
        with self.assertRaises(InvalidStatusTransitionError):
            transition_application(app, 'JOINED', actor=self.actor)
        app.refresh_from_db()
        self.assertEqual(app.application_status, 'APPLIED')

    def test_end_to_end_pipeline_to_placement_and_reports(self):
        app = apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)
        transition_application(app, 'SHORTLISTED', actor=self.actor, remarks='Screened')

        interview = schedule_interview(
            application_id=app.application_id,
            round_type='TECHNICAL',
            scheduled_date=date.today() + timedelta(days=2),
            scheduled_time=time(11, 0),
            mode='ONLINE',
            interviewer_name='Sneha Panel',
            meeting_or_location='https://meet.example.com/1',
            actor=self.actor,
        )
        self.assertEqual(interview.round_number, 1)
        app.refresh_from_db()
        self.assertEqual(app.application_status, 'INTERVIEW_SCHEDULED')

        feedback = submit_interview_feedback(
            interview_id=interview.interview_id,
            technical_rating=Decimal('4.5'),
            communication_rating=Decimal('4.0'),
            problem_solving_rating=Decimal('4.5'),
            recommendation='SELECTED',
            remarks='Strong Python & SQL',
            actor=self.actor,
        )
        self.assertEqual(feedback.overall_rating, Decimal('4.3'))
        app.refresh_from_db()
        self.assertEqual(app.application_status, 'SELECTED')

        offer = create_offer(
            application_id=app.application_id,
            designation='Python Backend Engineer',
            offered_package_lpa=Decimal('6.2'),
            offer_date=date.today(),
            expected_joining_date=date.today() + timedelta(days=15),
            remarks='Standard offer',
            actor=self.actor,
        )
        app.refresh_from_db()
        self.assertEqual(app.application_status, 'OFFERED')

        update_offer_status(offer.offer_id, 'ACCEPTED', actor=self.actor)
        placement = confirm_placement(
            offer_id=offer.offer_id,
            final_package_lpa=Decimal('6.2'),
            actual_joining_date=date.today(),
            joining_status='JOINED',
            actor=self.actor,
        )

        self.candidate.refresh_from_db()
        app.refresh_from_db()
        self.assertEqual(placement.joining_status, 'JOINED')
        self.assertEqual(self.candidate.placement_status, 'PLACED')
        self.assertEqual(app.application_status, 'JOINED')
        self.assertGreaterEqual(ApplicationHistory.objects.filter(application=app).count(), 6)

        # Verify all 6 reports return accurate results
        self.assertTrue(any(r['technology'] == 'Python' and r['placed'] == 1 for r in candidates_by_technology()))
        self.assertEqual(len(open_jobs_report()), 1)
        status_dict, _ = applications_by_status()
        self.assertEqual(status_dict.get('JOINED'), 1)
        self.assertEqual(company_wise_placements()[0]['placed_count'], 1)
        self.assertEqual(placed_candidates_report().count(), 1)
        self.assertEqual(unplaced_candidates_report().count(), 1)

    def test_authenticated_views_and_candidate_validation(self):
        # Unauthenticated redirects to login
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 302)

        self.client.login(username='tester.recruiter', password='password123')

        for name in [
            'dashboard',
            'candidate_list',
            'candidate_create',
            'company_list',
            'company_create',
            'job_list',
            'job_create',
            'application_list',
            'application_apply',
            'interview_list',
            'interview_schedule',
            'offer_list',
            'offer_create',
            'placement_list',
            'placement_create',
            'reports_dashboard',
        ]:
            page = self.client.get(reverse(name))
            self.assertEqual(page.status_code, 200, f'Failed GET for {name}')

        # Duplicate email rejected
        dup = self.client.post(reverse('candidate_create'), {
            'candidate_code': 'CAN-2026-9999',
            'full_name': 'Duplicate User',
            'email': 'aarav@example.com',
            'mobile': '9999999999',
            'qualification': 'BE',
            'passing_year': '2025',
            'percentage': '75',
            'backlog_count': '0',
            'primary_technology': 'Python',
        })
        self.assertEqual(dup.status_code, 200)
        self.assertFalse(Candidate.objects.filter(candidate_code='CAN-2026-9999').exists())

        # Eligibility AJAX endpoint returns JSON
        api = self.client.get(reverse('api_check_eligibility'), {
            'candidate_id': self.candidate.candidate_id,
            'job_id': self.open_job.job_id,
        })
        self.assertEqual(api.status_code, 200)
        self.assertTrue(api.json()['eligible'])

        # Detail & edit views render cleanly
        app = apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)
        for name, kw in [
            ('candidate_detail', {'candidate_id': self.candidate.candidate_id}),
            ('candidate_edit', {'candidate_id': self.candidate.candidate_id}),
            ('company_detail', {'company_id': self.company.company_id}),
            ('company_edit', {'company_id': self.company.company_id}),
            ('job_detail', {'job_id': self.open_job.job_id}),
            ('job_edit', {'job_id': self.open_job.job_id}),
            ('application_detail', {'application_id': app.application_id}),
        ]:
            resp_detail = self.client.get(reverse(name, kwargs=kw))
            self.assertEqual(resp_detail.status_code, 200, f'Failed GET for {name}')

        # Illegal HTTP workflow jump APPLIED -> JOINED is blocked
        bad_jump = self.client.post(
            reverse('application_transition', kwargs={'application_id': app.application_id}),
            {'new_status': 'JOINED', 'remarks': 'Attempting skip'},
            follow=True,
        )
        self.assertEqual(bad_jump.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.application_status, 'APPLIED')

        # CSV Export works
        csv_resp = self.client.get(reverse('report_export_csv', args=['candidates_by_tech']))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])

    def test_update_placement_joining_reverts_not_placed_only_when_no_other_joined(self):
        app1 = apply_for_job(self.candidate.candidate_id, self.open_job.job_id, actor=self.actor)
        transition_application(app1, 'SHORTLISTED', actor=self.actor)
        transition_application(app1, 'INTERVIEW_SCHEDULED', actor=self.actor)
        transition_application(app1, 'INTERVIEWED', actor=self.actor)
        transition_application(app1, 'SELECTED', actor=self.actor)
        offer1 = create_offer(
            application_id=app1.application_id,
            designation='Engineer 1',
            offered_package_lpa=Decimal('5.5'),
            offer_date=date.today(),
            expected_joining_date=date.today() + timedelta(days=10),
            remarks='',
            actor=self.actor,
        )
        update_offer_status(offer1.offer_id, 'ACCEPTED', actor=self.actor)
        placement1 = confirm_placement(
            offer_id=offer1.offer_id,
            final_package_lpa=Decimal('5.5'),
            actual_joining_date=date.today(),
            joining_status='JOINED',
            actor=self.actor,
        )
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.placement_status, 'PLACED')

        # Changing JOINED -> NOT_JOINED with no other active joined placement reverts to NOT_PLACED
        update_placement_joining(
            placement_id=placement1.placement_id,
            joining_status='NOT_JOINED',
            actual_joining_date=None,
            placement_status='ACTIVE',
            actor=self.actor,
        )
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.placement_status, 'NOT_PLACED')

        # Re-confirm placement1 as JOINED, then create second active JOINED placement
        update_placement_joining(
            placement_id=placement1.placement_id,
            joining_status='JOINED',
            actual_joining_date=date.today(),
            placement_status='ACTIVE',
            actor=self.actor,
        )
        job2 = Job.objects.create(
            job_code='JOB-2026-902',
            company=self.company,
            job_title='Data Engineer',
            employment_type='FULL_TIME',
            location='Pune',
            openings=2,
            min_package_lpa=Decimal('6.0'),
            max_package_lpa=Decimal('8.0'),
            min_percentage=Decimal('60.0'),
            min_passing_year=2024,
            max_passing_year=2026,
            max_backlogs=0,
            posted_date=date.today() - timedelta(days=1),
            application_deadline=date.today() + timedelta(days=20),
            status='OPEN',
            created_by=self.actor,
        )
        app2 = apply_for_job(self.candidate.candidate_id, job2.job_id, actor=self.actor)
        transition_application(app2, 'SHORTLISTED', actor=self.actor)
        transition_application(app2, 'INTERVIEW_SCHEDULED', actor=self.actor)
        transition_application(app2, 'INTERVIEWED', actor=self.actor)
        transition_application(app2, 'SELECTED', actor=self.actor)
        offer2 = create_offer(
            application_id=app2.application_id,
            designation='Data Engineer',
            offered_package_lpa=Decimal('6.5'),
            offer_date=date.today(),
            expected_joining_date=date.today() + timedelta(days=10),
            remarks='',
            actor=self.actor,
        )
        update_offer_status(offer2.offer_id, 'ACCEPTED', actor=self.actor)
        placement2 = confirm_placement(
            offer_id=offer2.offer_id,
            final_package_lpa=Decimal('6.5'),
            actual_joining_date=date.today(),
            joining_status='JOINED',
            actor=self.actor,
        )

        # Marking placement1 NOT_JOINED keeps PLACED while placement2 is still active JOINED
        update_placement_joining(
            placement_id=placement1.placement_id,
            joining_status='NOT_JOINED',
            actual_joining_date=None,
            placement_status='ACTIVE',
            actor=self.actor,
        )
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.placement_status, 'PLACED')

        # Marking placement2 NOT_JOINED now leaves zero active JOINED placements -> NOT_PLACED
        update_placement_joining(
            placement_id=placement2.placement_id,
            joining_status='NOT_JOINED',
            actual_joining_date=None,
            placement_status='ACTIVE',
            actor=self.actor,
        )
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.placement_status, 'NOT_PLACED')

    def test_resolve_portal_user_returns_none_when_unmatched(self):
        unmapped = User.objects.create_user(
            username='unmapped.user',
            email='unmapped@example.com',
            password='password123',
        )
        self.assertIsNone(resolve_portal_user(unmapped))

        self.client.login(username='unmapped.user', password='password123')
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.context['portal_user'])
        self.assertEqual(resp.context['portal_role_name'], '')
        self.assertNotContains(resp, self.actor.full_name)
