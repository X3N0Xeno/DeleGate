from django.db.models import Q

from home.models import Grove, GroveMembership, Project, ProjectMembership


def get_user_groves(user):
    if not user or not user.is_authenticated:
        return Grove.objects.none()
    return Grove.objects.filter(
        Q(created_by=user)
        | Q(memberships__user=user)
        | Q(projects__owner=user)
        | Q(projects__memberships__user=user)
    ).distinct()


def is_grove_admin(user, grove):
    if not user or not user.is_authenticated or grove is None:
        return False
    if user.is_superuser or user.is_staff:
        return True
    return GroveMembership.objects.filter(
        grove=grove,
        user=user,
        role=GroveMembership.ROLE_ADMIN,
    ).exists()



def get_viewable_projects(user, grove=None):
    """Projects available through ownership, membership, or Grove administration."""
    if not user or not user.is_authenticated:
        return Project.objects.none()
    qs = Project.objects.filter(
        Q(owner=user)
        | Q(memberships__user=user)
        | Q(grove__created_by=user)
        | Q(
            grove__memberships__user=user,
            grove__memberships__role=GroveMembership.ROLE_ADMIN,
        )
    ).select_related('grove', 'owner').distinct()
    if grove is not None:
        qs = qs.filter(grove=grove)
    return qs


def get_manageable_projects(user, grove=None):
    """Projects manageable through ownership, Project Manager role, or Grove Admin."""
    if not user or not user.is_authenticated:
        return Project.objects.none()
    qs = Project.objects.filter(
        Q(owner=user)
        | Q(memberships__user=user, memberships__role=ProjectMembership.ROLE_MANAGER)
        | Q(grove__created_by=user)
        | Q(
            grove__memberships__user=user,
            grove__memberships__role=GroveMembership.ROLE_ADMIN,
        )
    ).select_related('grove', 'owner').distinct()
    if grove is not None:
        qs = qs.filter(grove=grove)
    return qs


def can_view_project(user, project):
    if not user or not user.is_authenticated or project is None:
        return False
    return get_viewable_projects(user).filter(pk=project.pk).exists()


def can_manage_project(user, project):
    if not user or not user.is_authenticated or project is None:
        return False
    return get_manageable_projects(user).filter(pk=project.pk).exists()


def can_mutate_task(user, task):
    if not task or not can_view_project(user, task.project):
        return False
    return task.claimed_by_id == user.pk or can_manage_project(user, task.project)


def has_any_management_role(user):
    return get_manageable_projects(user).exists()


def get_project_role_label(user, project):
    if project is None or not user or not user.is_authenticated:
        return 'Member'
    if project.grove and is_grove_admin(user, project.grove):
        return 'Grove Admin'
    pm = ProjectMembership.objects.filter(project=project, user=user).first()
    if pm and pm.role == ProjectMembership.ROLE_MANAGER:
        return 'Project Manager'
    if pm:
        return 'Member'
    return 'No Access'