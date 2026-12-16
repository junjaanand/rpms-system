from datetime import date
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render

from portal.exceptions import BusinessValidationError, InvalidStatusTransitionError
from portal.models import Offer, Placement
from portal.services.recruitment import confirm_placement, update_placement_joining
from portal.validators import parse_date_value, parse_decimal, parse_int
from portal.views.common import require_actor


@login_required
def placement_list(request):
    query = (request.GET.get('q') or '').strip()
    joining_status = (request.GET.get('joining_status') or '').strip()

    placements = Placement.objects.select_related('candidate', 'company', 'job', 'offer')
    if query:
        placements = placements.filter(
            Q(candidate__full_name__icontains=query)
            | Q(candidate__candidate_code__icontains=query)
            | Q(company__company_name__icontains=query)
            | Q(designation__icontains=query)
        )
    if joining_status:
        placements = placements.filter(joining_status=joining_status)

    return render(request, 'placements/list.html', {
        'page_title': 'Placements',
        'active_nav': 'placements',
        'placements': placements,
        'filters': {'q': query, 'joining_status': joining_status},
    })


@login_required
def placement_create(request):
    ready_offers = (
        Offer.objects.select_related(
            'application', 'application__candidate', 'application__job', 'application__job__company'
        )
        .filter(offer_status='ACCEPTED', placement__isnull=True)
        .order_by('-offer_id')
    )
    selected_offer_id = request.GET.get('offer_id') or request.POST.get('offer_id') or ''
    selected_offer = (
        ready_offers.filter(offer_id=int(selected_offer_id)).first()
        if str(selected_offer_id).isdigit()
        else None
    )

    if request.method == 'POST':
        try:
            actor = require_actor(request)
            offer_id = parse_int(selected_offer_id, 'Offer', min_val=1, required=True)
            final_pkg = parse_decimal(request.POST.get('final_package_lpa'), 'Final Package (LPA)', min_val=0, required=True)
            joining_status = (request.POST.get('joining_status') or 'JOINED').strip().upper()
            if joining_status not in {'PENDING', 'JOINED', 'NOT_JOINED', 'DEFERRED', 'NO_SHOW'}:
                raise ValueError('Invalid joining status.')
            actual_date = parse_date_value(request.POST.get('actual_joining_date'), 'Actual Joining Date', required=False)

            placement = confirm_placement(
                offer_id=offer_id,
                final_package_lpa=final_pkg,
                actual_joining_date=actual_date,
                joining_status=joining_status,
                actor=actor,
            )
            messages.success(
                request,
                f'Placement recorded for {placement.candidate.full_name} at {placement.company.company_name}.',
            )
            return redirect('placement_list')
        except (ValueError, BusinessValidationError, InvalidStatusTransitionError) as exc:
            messages.error(request, str(exc))

    return render(request, 'placements/form.html', {
        'page_title': 'Confirm Placement',
        'active_nav': 'placements',
        'ready_offers': ready_offers,
        'selected_offer_id': str(selected_offer_id),
        'selected_offer': selected_offer,
        'default_date': date.today().isoformat(),
    })


@login_required
def placement_update(request, placement_id: int):
    if request.method != 'POST':
        return redirect('placement_list')
    joining_status = (request.POST.get('joining_status') or 'JOINED').strip().upper()
    placement_status = (request.POST.get('placement_status') or 'ACTIVE').strip().upper()
    try:
        actor = require_actor(request)
        actual_date = parse_date_value(request.POST.get('actual_joining_date'), 'Actual Joining Date', required=False)
        update_placement_joining(
            placement_id=placement_id,
            joining_status=joining_status,
            actual_joining_date=actual_date,
            placement_status=placement_status,
            actor=actor,
        )
        messages.success(request, 'Placement status updated.')
    except (ValueError, BusinessValidationError, InvalidStatusTransitionError) as exc:
        messages.error(request, str(exc))
    return redirect('placement_list')
