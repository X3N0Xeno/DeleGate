from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from home.models import DelegationTask
from .permissions import can_manage_project, can_view_project

ACTIVE_TASK_STATUSES = ('CLAIMED', 'IN_PROGRESS', 'IN_REVIEW')


class TaskWorkflowError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _lock_task_and_users(user, task_id, *, lock_assignee=False):
    user_model = get_user_model()
    user_ids = {user.pk}
    if lock_assignee:
        claimed_by_id = (
            DelegationTask.objects.filter(pk=task_id)
            .values_list('claimed_by_id', flat=True)
            .first()
        )
        if claimed_by_id is not None:
            user_ids.add(claimed_by_id)
    list(
        user_model._default_manager.select_for_update()
        .filter(pk__in=user_ids)
        .order_by('pk')
    )
    try:
        task = (
            DelegationTask.objects.select_for_update(of=('self',))
            .select_related('project', 'gate')
            .get(pk=task_id)
        )
    except DelegationTask.DoesNotExist as exc:
        raise TaskWorkflowError(f'Task #{task_id} not found.', 404) from exc
    if (
        lock_assignee
        and task.claimed_by_id is not None
        and task.claimed_by_id not in user_ids
    ):
        raise TaskWorkflowError(
            'Task assignment changed. Please retry the status update.',
            409,
        )
    return task


def claim_task(user, task_id):
    with transaction.atomic():
        task = _lock_task_and_users(user, task_id)
        if not can_view_project(user, task.project):
            raise TaskWorkflowError('You are not assigned to this project.', 403)
        if task.status != 'OPEN' or task.claimed_by_id is not None:
            raise TaskWorkflowError(f'Task "{task.title}" is no longer open.', 409)
        if not task.gate or not task.gate.is_unlocked:
            raise TaskWorkflowError('Task belongs to a locked or missing gate.', 400)

        has_active_task = DelegationTask.objects.filter(
            claimed_by_id=user.pk,
            status__in=ACTIVE_TASK_STATUSES,
        ).exists()
        if has_active_task and not task.is_multiclaimable:
            raise TaskWorkflowError('Finish or submit your active task first.', 409)

        task.claimed_by = user
        task.status = 'CLAIMED'
        task.claimed_at = timezone.now()
        task.save(update_fields=['claimed_by', 'status', 'claimed_at'])
        return task


def set_task_status(user, task_id, target_status):
    with transaction.atomic():
        task = _lock_task_and_users(user, task_id, lock_assignee=True)
        if not can_view_project(user, task.project):
            raise TaskWorkflowError('Access denied for this project.', 403)

        is_manager = can_manage_project(user, task.project)
        if task.claimed_by_id != user.pk and not is_manager:
            raise TaskWorkflowError(
                'Only the assigned worker or a Project Manager can update this task.',
                403,
            )

        valid_statuses = {status for status, _ in DelegationTask.STATUS_CHOICES}
        if not isinstance(target_status, str) or target_status not in valid_statuses:
            raise TaskWorkflowError('Invalid task status.', 400)
        if target_status == 'COMPLETED':
            if not is_manager:
                raise TaskWorkflowError(
                    'Only a Project Manager can mark tasks completed.',
                    403,
                )
            if task.status != 'IN_REVIEW':
                raise TaskWorkflowError(
                    'Only tasks submitted for review can be completed.',
                    400,
                )

        if target_status in ACTIVE_TASK_STATUSES:
            if not task.gate or not task.gate.is_unlocked:
                raise TaskWorkflowError(
                    'Cannot activate a task in a locked gate.',
                    400,
                )
            if target_status == 'IN_REVIEW' and task.claimed_by_id is None:
                raise TaskWorkflowError(
                    'Only a claimed task can be submitted for review.',
                    400,
                )

            assignee_id = task.claimed_by_id or user.pk
            has_other_active_task = DelegationTask.objects.filter(
                claimed_by_id=assignee_id,
                status__in=ACTIVE_TASK_STATUSES,
            ).exclude(pk=task.pk).exists()
            if has_other_active_task and not task.is_multiclaimable:
                raise TaskWorkflowError(
                    'Finish or submit your active task first.',
                    409,
                )

        if target_status == 'OPEN':
            task.claimed_by = None
            task.claimed_at = None
        elif target_status in ('CLAIMED', 'IN_PROGRESS') and task.claimed_by_id is None:
            task.claimed_by = user
            task.claimed_at = timezone.now()
        task.status = target_status
        task.save()
        return task
