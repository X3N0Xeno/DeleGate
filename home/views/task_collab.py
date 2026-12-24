from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from home.models import DelegationTask, TaskComment, TaskLink
from home.services import can_manage_project, can_view_project


def _can_mutate_task(user, task):
    return can_view_project(user, task.project) and (
        task.claimed_by_id == user.pk or can_manage_project(user, task.project)
    )


@login_required
@require_POST
def task_toggle_blocker(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not _can_mutate_task(request.user, task):
        return HttpResponseForbidden('Only the assigned worker or a Project Manager can update this task.')

    if task.is_blocked:
        task.is_blocked = False
        task.blocker_note = ''
        task.save()
        messages.success(request, f'Blocker cleared on "{task.title}".')
    else:
        note = request.POST.get('blocker_note', '').strip() or 'Blocked by dependency'
        task.is_blocked = True
        task.blocker_note = note
        task.save()
        messages.warning(request, f'Flagged blocker on "{task.title}": {note}')

    return redirect(request.META.get('HTTP_REFERER') or 'home')


@login_required
@require_POST
def task_add_comment(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not _can_mutate_task(request.user, task):
        return HttpResponseForbidden('Only the assigned worker or a Project Manager can update this task.')

    body = request.POST.get('body', '').strip()
    if body:
        TaskComment.objects.create(task=task, author=request.user, body=body)
        messages.success(request, 'Comment added.')

    return redirect(request.META.get('HTTP_REFERER') or 'home')


@login_required
@require_POST
def task_add_link(request, pk):
    task = get_object_or_404(DelegationTask, pk=pk)
    if not _can_mutate_task(request.user, task):
        return HttpResponseForbidden('Only the assigned worker or a Project Manager can update this task.')

    url = request.POST.get('url', '').strip()
    title = request.POST.get('title', '').strip()
    if url:
        if not url.startswith(('http://', 'https://')):
            url = f'https://{url}'
        link = TaskLink.objects.create(task=task, url=url, title=title)
        messages.success(request, f'Added link "{link.display_title}" to ticket.')
    else:
        messages.error(request, 'Please provide a valid URL.')

    return redirect(request.META.get('HTTP_REFERER') or 'home')


@login_required
@require_POST
def task_delete_link(request, link_pk):
    link = get_object_or_404(TaskLink, pk=link_pk)
    if not _can_mutate_task(request.user, link.task):
        return HttpResponseForbidden('Only the assigned worker or a Project Manager can update this task.')

    title = link.display_title
    link.delete()
    messages.info(request, f'Removed link "{title}" from ticket.')
    return redirect(request.META.get('HTTP_REFERER') or 'home')