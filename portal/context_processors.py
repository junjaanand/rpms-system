from portal.models import PortalUser


def resolve_portal_user(django_user) -> PortalUser | None:
    if not django_user or not django_user.is_authenticated:
        return None
    portal_user = PortalUser.objects.select_related('role').filter(username=django_user.username).first()
    if portal_user:
        return portal_user
    if django_user.email:
        portal_user = PortalUser.objects.select_related('role').filter(email=django_user.email).first()
        if portal_user:
            return portal_user
    return PortalUser.objects.select_related('role').order_by('user_id').first()


def rpms_context(request):
    portal_user = resolve_portal_user(getattr(request, 'user', None))
    role_name = portal_user.role.role_name if portal_user and portal_user.role_id else 'Recruiter'
    return {
        'portal_user': portal_user,
        'portal_role_name': role_name,
    }
