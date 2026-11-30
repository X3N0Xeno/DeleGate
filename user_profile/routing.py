"""Role routing: decides default dashboard from actual Grove/Project RBAC permissions."""
from django.urls import reverse

from home.services import has_any_management_role

WORKSPACE_URL_NAMES = {
    'CLAIMANT': 'claimant_dashboard',
    'ASSIGNER': 'assigner_dashboard',
}
VALID_ROLES = tuple(WORKSPACE_URL_NAMES)


def workspace_url_name(user):
    if has_any_management_role(user):
        return 'assigner_dashboard'
    return 'claimant_dashboard'


def workspace_url(user):
    return reverse(workspace_url_name(user))