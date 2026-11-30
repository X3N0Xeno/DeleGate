from django.db import transaction

from home.models import Grove, GroveMembership, Project, ProjectMembership
from .permissions import can_manage_project, is_grove_admin


@transaction.atomic
def create_grove(name, description, creator):
    grove = Grove.objects.create(
        name=name.strip(),
        description=(description or '').strip(),
        created_by=creator,
    )
    GroveMembership.objects.create(
        grove=grove,
        user=creator,
        role=GroveMembership.ROLE_ADMIN,
    )
    return grove


@transaction.atomic
def add_grove_member(grove, actor, target_user, role=GroveMembership.ROLE_MEMBER):
    if not is_grove_admin(actor, grove):
        raise PermissionError('Only a Grove Admin can add or update Grove members.')
    valid_roles = {GroveMembership.ROLE_ADMIN, GroveMembership.ROLE_MEMBER}
    chosen_role = role if role in valid_roles else GroveMembership.ROLE_MEMBER
    membership, _ = GroveMembership.objects.update_or_create(
        grove=grove,
        user=target_user,
        defaults={'role': chosen_role},
    )
    return membership


@transaction.atomic
def assign_project_member(project, actor, target_user, role=ProjectMembership.ROLE_MEMBER):
    if not can_manage_project(actor, project):
        raise PermissionError('You do not have permission to manage this project roster.')

    is_admin = bool(project.grove and is_grove_admin(actor, project.grove))
    if role == ProjectMembership.ROLE_MANAGER and not is_admin:
        raise PermissionError('Only a Grove Admin can appoint a Project Manager.')

    if project.grove:
        GroveMembership.objects.get_or_create(
            grove=project.grove,
            user=target_user,
            defaults={'role': GroveMembership.ROLE_MEMBER},
        )

    existing = ProjectMembership.objects.filter(project=project, user=target_user).first()
    if existing and existing.role == ProjectMembership.ROLE_MANAGER and role != ProjectMembership.ROLE_MANAGER and not is_admin:
        raise PermissionError('Only a Grove Admin can change a Project Manager role.')

    chosen_role = role if role in {ProjectMembership.ROLE_MANAGER, ProjectMembership.ROLE_MEMBER} else ProjectMembership.ROLE_MEMBER
    membership, _ = ProjectMembership.objects.update_or_create(
        project=project,
        user=target_user,
        defaults={'role': chosen_role, 'assigned_by': actor},
    )
    return membership


@transaction.atomic
def remove_project_member(project, actor, target_user):
    if not can_manage_project(actor, project):
        raise PermissionError('You do not have permission to manage this project roster.')
    existing = ProjectMembership.objects.filter(project=project, user=target_user).first()
    if not existing:
        return
    is_admin = bool(project.grove and is_grove_admin(actor, project.grove))
    if existing.role == ProjectMembership.ROLE_MANAGER and not is_admin:
        raise PermissionError('Only a Grove Admin can remove a Project Manager.')
    existing.delete()


@transaction.atomic
def backfill_legacy_groves():
    """Attach any pre-RBAC projects to a default Grove and sync owner memberships."""
    orphans = Project.objects.filter(grove__isnull=True).select_related('owner')
    for proj in orphans:
        grove = Grove.objects.filter(created_by=proj.owner).first()
        if grove is None:
            grove = create_grove(f"{proj.owner.username}'s Grove", 'Default workspace grove', proj.owner)
        proj.grove = grove
        proj.save(update_fields=['grove'])
        ProjectMembership.objects.get_or_create(
            project=proj,
            user=proj.owner,
            defaults={'role': ProjectMembership.ROLE_MANAGER, 'assigned_by': proj.owner},
        )