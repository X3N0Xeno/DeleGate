"""Template context shared by every page: saved theme, density, active Grove, and RBAC workspace."""
from django.urls import reverse

from home.services import get_user_groves, has_any_management_role
from .models import UserSettings

DEFAULT_THEME = 'aether'
_WORKSPACES = {
    'CLAIMANT': ('claimant_dashboard', 'Open work'),
    'ASSIGNER': ('assigner_dashboard', 'Gate hub'),
}


def ui(request):
    user = getattr(request, 'user', None)
    ctx = {
        'ui_theme': DEFAULT_THEME,
        'ui_compact': False,
        'ui_workspace': None,
        'ui_groves': [],
        'ui_active_grove': None,
    }
    if user is None or not user.is_authenticated:
        return ctx

    session = getattr(request, 'session', None)
    prefs = session.get('dg_prefs') if session else None
    if prefs is None:
        prefs = UserSettings.objects.filter(user=user).values('theme', 'compact_view').first() or {'theme': DEFAULT_THEME, 'compact_view': False}
        if session is not None:
            session['dg_prefs'] = prefs

    ctx['ui_theme'] = prefs.get('theme') or DEFAULT_THEME
    ctx['ui_compact'] = prefs.get('compact_view', False)

    groves = list(get_user_groves(user))
    grove_id = request.GET.get('grove') or (session.get('dg_grove_id') if session else None)
    active_grove = next((g for g in groves if str(g.pk) == str(grove_id)), groves[0] if groves else None)
    ctx['ui_groves'] = groves
    ctx['ui_active_grove'] = active_grove

    can_manage = has_any_management_role(user)
    match = getattr(request, 'resolver_match', None)
    viewing = match.url_name if match else ''

    if not can_manage:
        ctx['ui_workspace'] = {
            'role': 'CLAIMANT',
            'url_name': 'claimant_dashboard',
            'label': 'Open work',
            'url': reverse('claimant_dashboard'),
            'can_switch': False,
        }
        return ctx

    role = 'CLAIMANT' if viewing == 'claimant_dashboard' else 'ASSIGNER'
    other = 'CLAIMANT' if role == 'ASSIGNER' else 'ASSIGNER'
    ctx['ui_workspace'] = {
        'role': role,
        'url_name': _WORKSPACES[role][0],
        'label': _WORKSPACES[role][1],
        'url': reverse(_WORKSPACES[role][0]),
        'other_url': reverse(_WORKSPACES[other][0]),
        'other_label': _WORKSPACES[other][1],
        'other_role': other,
        'can_switch': True,
    }
    return ctx