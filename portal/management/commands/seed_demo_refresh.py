from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from portal.models import Job, PortalUser, Role


DEMO_ACCOUNTS = [
    ('admin', 'admin123', 'System Admin', 'admin@example.com', 'ADMIN', True),
    ('amit.recruiter', 'recruiter123', 'Amit Kulkarni', 'amit.recruiter@example.com', 'RECRUITER', False),
    ('sneha.recruiter', 'recruiter123', 'Sneha Patil', 'sneha.recruiter@example.com', 'RECRUITER', False),
    ('neha.placement', 'placement123', 'Neha Deshmukh', 'neha.placement@example.com', 'PLACEMENT_OFFICER', False),
]


class Command(BaseCommand):
    help = 'Seed Django login users mapped to MySQL users and refresh expired sample job deadlines.'

    def handle(self, *args, **options):
        role_defaults = {
            'ADMIN': 'Administrator',
            'RECRUITER': 'Recruiter',
            'PLACEMENT_OFFICER': 'Placement Officer',
        }
        roles = {}
        for code, name in role_defaults.items():
            role, _ = Role.objects.get_or_create(role_code=code, defaults={'role_name': name})
            roles[code] = role

        for username, password, full_name, email, role_code, is_admin in DEMO_ACCOUNTS:
            django_user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': email,
                    'first_name': full_name.split(' ')[0],
                    'last_name': ' '.join(full_name.split(' ')[1:]),
                    'is_staff': is_admin,
                    'is_superuser': is_admin,
                },
            )
            if created or not django_user.has_usable_password():
                django_user.set_password(password)
                django_user.is_staff = is_admin
                django_user.is_superuser = is_admin
                django_user.save()

            PortalUser.objects.get_or_create(
                username=username,
                defaults={
                    'password_hash': 'DJANGO_AUTH_MANAGED',
                    'full_name': full_name,
                    'email': email,
                    'role': roles[role_code],
                    'status': 'ACTIVE',
                },
            )

        today = date.today()
        expired_sample_jobs = Job.objects.filter(
            status='OPEN',
            job_code__startswith='JOB-2026-',
            application_deadline__lt=today,
        ).order_by('job_id')

        refreshed = 0
        for idx, job in enumerate(expired_sample_jobs):
            job.application_deadline = today + timedelta(days=30 + idx * 5)
            job.save(update_fields=['application_deadline'])
            refreshed += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Demo auth accounts ready ({len(DEMO_ACCOUNTS)} users). '
                f'Refreshed {refreshed} sample open job deadlines.'
            )
        )
