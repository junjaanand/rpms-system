from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render

from portal.exceptions import ApplicationNotFoundError, BusinessValidationError, InvalidStatusTransitionError
from portal.models import Application, Offer
from portal.services.recruitment import create_offer, update_offer_status
from portal.validators import parse_date_value, parse_decimal, parse_int
from portal.views.common import require_actor


@login_required
def offer_list(request):
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()

    offers = Offer.objects.select_related(
        'application',
        'application__candidate',
        'application__job',
        'application__job__company',
    )
    if query:
        offers = offers.filter(
            Q(offer_code__icontains=query)
            | Q(designation__icontains=query)
            | Q(application__candidate__full_name__icontains=query)
            | Q(application__job__company__company_name__icontains=query)
        )
    if status:
        offers = offers.filter(offer_status=status)

    return render(request, 'offers/list.html', {
        'page_title': 'Offers',
        'active_nav': 'offers',
        'offers': offers,
        'filters': {'q': query, 'status': status},
    })


@login_required
def offer_create(request):
    eligible_apps = (
        Application.objects.select_related('candidate', 'job', 'job__company')
        .filter(application_status='SELECTED', offer__isnull=True)
        .order_by('-application_id')
    )
    selected_app_id = request.GET.get('application_id') or request.POST.get('application_id') or ''
    selected_app = (
        eligible_apps.filter(application_id=int(selected_app_id)).first()
        if str(selected_app_id).isdigit()
        else None
    )

    if request.method == 'POST':
        try:
            actor = require_actor(request)
            app_id = parse_int(selected_app_id, 'Application', min_val=1, required=True)
            designation = (request.POST.get('designation') or '').strip()
            if not designation:
                raise ValueError('Designation is required.')
            pkg = parse_decimal(request.POST.get('offered_package_lpa'), 'Offered Package (LPA)', min_val=0, required=True)
            offer_date = parse_date_value(request.POST.get('offer_date'), 'Offer Date', required=True)
            joining_date = parse_date_value(request.POST.get('expected_joining_date'), 'Expected Joining Date', required=False)
            if joining_date and joining_date < offer_date:
                raise ValueError('Expected joining date cannot be earlier than offer date.')
            remarks = (request.POST.get('remarks') or '').strip()

            offer = create_offer(
                application_id=app_id,
                designation=designation,
                offered_package_lpa=pkg,
                offer_date=offer_date,
                expected_joining_date=joining_date,
                remarks=remarks,
                actor=actor,
            )
            messages.success(request, f'Offer {offer.offer_code} issued to {offer.application.candidate.full_name}.')
            return redirect('offer_list')
        except (ValueError, ApplicationNotFoundError, BusinessValidationError, InvalidStatusTransitionError) as exc:
            messages.error(request, str(exc))

    today = date.today()
    return render(request, 'offers/form.html', {
        'page_title': 'Create Offer',
        'active_nav': 'offers',
        'eligible_apps': eligible_apps,
        'selected_app_id': str(selected_app_id),
        'selected_app': selected_app,
        'default_offer_date': today.isoformat(),
        'default_joining_date': (today + timedelta(days=21)).isoformat(),
    })


@login_required
def offer_update_status(request, offer_id: int):
    if request.method != 'POST':
        return redirect('offer_list')
    new_status = (request.POST.get('offer_status') or '').strip().upper()
    remarks = (request.POST.get('remarks') or '').strip()
    try:
        actor = require_actor(request)
        offer = update_offer_status(offer_id, new_status, actor=actor, remarks=remarks)
        messages.success(request, f'Offer {offer.offer_code} marked {new_status}.')
    except (BusinessValidationError, InvalidStatusTransitionError, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect(request.POST.get('next') or 'offer_list')
