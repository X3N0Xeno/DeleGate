from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from home.models import DelegationTask, Grove, Project, ProjectMembership, StageGate
from .grove_service import create_grove


@transaction.atomic
def ensure_starter_project(user):
    """Only seed an initial Grove + Project if the entire database has zero Groves/Projects."""
    if Grove.objects.exists() or Project.objects.exists():
        return

    grove = create_grove('Starter Grove', 'Initial collaborative workspace', user)
    project = Project.objects.create(
        grove=grove,
        name='DeleGate Launch Initiative',
        description='Initial stage-gated delivery pipeline.',
        owner=user,
    )
    ProjectMembership.objects.create(
        project=project,
        user=user,
        role=ProjectMembership.ROLE_MANAGER,
        assigned_by=user,
    )

    now = timezone.now()
    today = timezone.localdate()
    g1 = StageGate.objects.create(
        project=project,
        order=1,
        name='Gate 1: Foundation & Architecture',
        exit_criteria='Core schemas, RBAC, and baseline endpoints verified.',
        is_unlocked=True,
        unlocked_at=now,
        target_date=today + timedelta(days=5),
    )
    StageGate.objects.create(
        project=project,
        order=2,
        name='Gate 2: Verification & Release',
        exit_criteria='End-to-end QA sign-off and production deployment.',
        is_unlocked=False,
        target_date=today + timedelta(days=12),
    )
    DelegationTask.objects.create(
        project=project,
        gate=g1,
        title='Configure project stage gates and dispatch initial backlog',
        description='Review your team roster and assign tasks to your Grove members.',
        created_by=user,
        priority='HIGH',
        effort_points=3,
        status='OPEN',
    )