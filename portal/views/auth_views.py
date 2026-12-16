from datetime import datetime
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from portal.context_processors import resolve_portal_user
from portal.services.activity_log import log_activity
from portal.services.reports import get_dashboard_summary


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            portal_user = resolve_portal_user(user)
            if portal_user:
                portal_user.last_login_at = datetime.now()
                portal_user.save(update_fields=['last_login_at'])
                log_activity(
                    module_name='USER',
                    action_name='LOGIN',
                    record_id=portal_user.user_id,
                    description=f'{portal_user.username} logged in',
                    actor=portal_user,
                )
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            next_url = request.GET.get('next') or 'dashboard'
            return redirect(next_url)
        messages.error(request, 'Invalid username or password. Try one of the demo accounts below.')

    return render(request, 'auth/login.html')


@login_required
def logout_view(request):
    if request.method == 'POST':
        portal_user = resolve_portal_user(request.user)
        if portal_user:
            log_activity(
                module_name='USER',
                action_name='LOGOUT',
                record_id=portal_user.user_id,
                description=f'{portal_user.username} logged out',
                actor=portal_user,
            )
        logout(request)
        messages.info(request, 'You have been signed out.')
    return redirect('login')


@login_required
def dashboard_view(request):
    summary = get_dashboard_summary()
    return render(request, 'dashboard/index.html', {
        'page_title': 'Dashboard',
        'active_nav': 'dashboard',
        **summary,
    })
