from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from home.models import DelegationTask, Sprint, TaskComment
from home.services import can_manage_project, can_view_project


@login_required
@require_POST
def mine_task(request, pk):
    with transaction.atomic():
        get_user_model()._default_manager.select_for_update().get(pk=request.user.pk)
        task = get_object_or_404(DelegationTask.objects.select_for_update(of=('self',)), pk=pk)

        if not can_view_project(request.user, task.project):
            messages.error(request, 'You are not assigned to this project.')
        elif not task.gate or not task.gate.is_unlocked:
            messages.error(request, f'Cannot mine "{task.title}": Its gate is locked!')
        elif task.claimed_by is not None or task.status != 'OPEN':
            messages.warning(request, f'Task "{task.title}" was already mined by another claimant.')
        else:
            user_has_active = DelegationTask.objects.filter(
                claimed_by=request.user,
                status__in=['CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'],
            ).exists()
            if user_has_active and not task.is_multiclaimable:
                messages.error(request, 'Finish or submit your active task first (only Multi-Claim tasks can be stacked).')
            else:
                task.claimed_by = request.user
                task.status = 'CLAIMED'
                task.claimed_at = timezone.now()
                task.save()
                messages.success(request, f'Mined "{task.title}" ({task.effort_points} pts). It\'s in your queue now.')

    return redirect(request.META.get('HTTP_REFERER') or 'claimant_dashboard')


@login_required
@require_POST
def task_status_action(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not can_view_project(request.user, task.project):
        messages.error(request, 'Access denied for this project.')
        return redirect('claimant_dashboard')

    is_manager = can_manage_project(request.user, task.project)
    if task.claimed_by != request.user and not is_manager:
        messages.error(request, 'Only the assigned worker or a Project Manager can update this task.')
        return redirect(request.META.get('HTTP_REFERER') or 'claimant_dashboard')

    action = request.POST.get('action')
    if action == 'start':
        task.status = 'IN_PROGRESS'
        task.save()
        messages.success(request, f'Started work on "{task.title}".')
    elif action == 'review':
        task.status = 'IN_REVIEW'
        task.save()
        messages.info(request, f'Submitted "{task.title}" for manager review.')
    elif action == 'complete':
        messages.error(request, 'Workers cannot mark tasks as completed. Submit for review so a Project Manager can approve it.')
    elif action == 'release':
        title = task.title
        task.status = 'OPEN'
        task.claimed_by = None
        task.claimed_at = None
        task.save()
        messages.info(request, f'Released "{title}" back to the open pool.')

    return redirect(request.META.get('HTTP_REFERER') or 'claimant_dashboard')


@login_required
@require_POST
def task_update_notes(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not can_view_project(request.user, task.project) or task.claimed_by != request.user:
        messages.error(request, 'You can only update notes on your own mined tasks.')
    else:
        task.progress_notes = request.POST.get('progress_notes', '').strip()
        task.save()
        messages.success(request, f'Progress notes saved for "{task.title}".')

    return redirect(request.META.get('HTTP_REFERER') or 'claimant_dashboard')


@login_required
@require_POST
def task_manager_review(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not can_manage_project(request.user, task.project):
        messages.error(request, 'Only a Project Manager or Grove Admin can review tasks.')
        return redirect('claimant_dashboard')

    review_action = request.POST.get('review_action')
    if review_action == 'approve':
        if task.status != 'IN_REVIEW':
            messages.error(request, 'Only tasks submitted for review can be approved.')
            return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')
        task.status = 'COMPLETED'
        task.save()
        TaskComment.objects.create(
            task=task,
            author=request.user,
            body='[Manager Approved]: Task verified and marked as COMPLETED.',
        )
        messages.success(request, f'Approved "{task.title}". It\'s marked completed.')
    elif review_action == 'return':
        if task.status != 'IN_REVIEW':
            messages.error(request, 'Only tasks submitted for review can be returned.')
            return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')
        feedback = request.POST.get('feedback', '').strip() or 'Revisions requested by manager.'
        today = timezone.localdate()
        if task.due_date and task.due_date < today:
            task.dissolved_count += 1
            former_claimant = task.claimed_by.username if task.claimed_by else 'Worker'
            task.claimed_by = None
            task.claimed_at = None
            task.status = 'OPEN'
            task.save()
            TaskComment.objects.create(
                task=task,
                author=request.user,
                body=f'[Dissolved to Pool - Overdue]: Returned to open pool with all progress preserved. Feedback: {feedback}',
            )
            messages.warning(
                request,
                f'Task "{task.title}" was overdue (due {task.due_date}) and dissolved back to the pool. Notes by @{former_claimant} preserved.',
            )
        else:
            task.status = 'IN_PROGRESS'
            task.save()
            worker_name = task.claimed_by.username if task.claimed_by else 'worker'
            TaskComment.objects.create(task=task, author=request.user, body=f'[Returned for Revision]: {feedback}')
            messages.info(request, f'Task "{task.title}" returned to @{worker_name} for revision.')

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def task_set_sprint(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not can_manage_project(request.user, task.project):
        messages.error(request, 'Only a Project Manager or Grove Admin can assign sprints.')
        return redirect('claimant_dashboard')

    sprint_id = request.POST.get('sprint_id', '').strip()
    if sprint_id in ('', 'none', 'backlog'):
        task.sprint = None
        task.save()
        messages.success(request, f'Moved "{task.title}" to Product Backlog.')
    else:
        sprint = get_object_or_404(Sprint, pk=sprint_id, project=task.project)
        task.sprint = sprint
        task.save()
        messages.success(request, f'Moved "{task.title}" into {sprint.name}.')

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def task_quick_status(request, pk):
    with transaction.atomic():
        get_user_model()._default_manager.select_for_update().get(pk=request.user.pk)
        try:
            task = (
                DelegationTask.objects.select_for_update(of=('self',))
                .select_related('project', 'gate')
                .get(pk=pk)
            )
        except DelegationTask.DoesNotExist:
            return JsonResponse(
                {'status': 'error', 'message': f'Task #{pk} not found.'},
                status=404,
            )

        if not can_view_project(request.user, task.project):
            return JsonResponse(
                {'status': 'error', 'message': 'Access denied for this project.'},
                status=403,
            )

        is_manager = can_manage_project(request.user, task.project)
        if task.claimed_by_id != request.user.pk and not is_manager:
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'Only the assigned worker or a Project Manager can update this task.',
                },
                status=403,
            )

        target_status = request.POST.get('status')
        valid_statuses = {status for status, _ in DelegationTask.STATUS_CHOICES}
        if target_status not in valid_statuses:
            return JsonResponse(
                {'status': 'error', 'message': 'Invalid task status.'},
                status=400,
            )
        if target_status == 'COMPLETED' and not is_manager:
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'Only a Project Manager can mark tasks completed.',
                },
                status=403,
            )
        if target_status == 'COMPLETED' and task.status != 'IN_REVIEW':
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'Only tasks submitted for review can be completed.',
                },
                status=400,
            )

        active_statuses = ('CLAIMED', 'IN_PROGRESS', 'IN_REVIEW')
        if target_status in active_statuses:
            if not task.gate or not task.gate.is_unlocked:
                return JsonResponse(
                    {'status': 'error', 'message': 'Cannot activate a task in a locked gate.'},
                    status=400,
                )
            if target_status == 'IN_REVIEW' and task.claimed_by_id is None:
                return JsonResponse(
                    {'status': 'error', 'message': 'Only a claimed task can be submitted for review.'},
                    status=400,
                )
            assignee_id = task.claimed_by_id or request.user.pk
            user_has_active_task = DelegationTask.objects.filter(
                claimed_by_id=assignee_id,
                status__in=active_statuses,
            ).exclude(pk=task.pk).exists()
            if user_has_active_task and not task.is_multiclaimable:
                return JsonResponse(
                    {
                        'status': 'error',
                        'message': 'Finish or submit your active task first.',
                    },
                    status=409,
                )

        if target_status == 'OPEN':
            task.claimed_by = None
            task.claimed_at = None
        elif target_status in ('CLAIMED', 'IN_PROGRESS') and task.claimed_by_id is None:
            task.claimed_by = request.user
            task.claimed_at = timezone.now()
        task.status = target_status
        task.save()
        success_message = f'Updated "{task.title}" to {task.get_status_display()}.'

    messages.success(request, success_message)
    return redirect(request.META.get('HTTP_REFERER') or 'home')


@login_required
@require_POST
def task_delete(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not can_manage_project(request.user, task.project):
        messages.error(request, 'Only a Project Manager or Grove Admin can delete tasks.')
        return redirect('claimant_dashboard')

    title = task.title
    task.delete()
    messages.success(request, f'Task "{title}" removed.')
    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')