from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Subquery
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .models import DelegationTask, StageGate
from .services import can_manage_project, can_view_project, get_viewable_projects


def _get_api_user(request):
    if request.user.is_authenticated:
        return request.user
    cli_user = request.headers.get('X-User')
    if cli_user:
        u = User.objects.filter(username=cli_user, is_active=True).first()
        if u:
            return u
    return None


@require_http_methods(["GET"])
def api_pool_tasks(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'status': 'error', 'message': 'Authentication required (provide session or X-User header).'}, status=401)

    viewable_projects = get_viewable_projects(user)
    project_id = request.GET.get('project')
    if project_id:
        project = viewable_projects.filter(pk=project_id).first()
        if not project:
            return JsonResponse(
                {'status': 'error', 'message': 'Project not found or access denied.'},
                status=403,
            )
    else:
        project = viewable_projects.filter(tasks__isnull=False).distinct().first() or viewable_projects.first()
        if not project:
            return JsonResponse({'status': 'ok', 'count': 0, 'project': None, 'tasks': []})

    unlocked_gates_subquery = StageGate.objects.filter(project=project, is_unlocked=True).values('id')
    tasks_qs = (
        DelegationTask.objects.filter(
            project=project,
            gate_id__in=Subquery(unlocked_gates_subquery),
            status='OPEN',
            claimed_by__isnull=True,
        )
        .select_related('gate', 'project', 'created_by', 'claimed_by')
        .order_by('-priority', 'created_at')
    )

    tasks_data = [
        {
            'id': t.id,
            'title': t.title,
            'description': t.description,
            'effort_points': t.effort_points,
            'priority': t.priority,
            'status': t.status,
            'is_multiclaimable': t.is_multiclaimable,
            'gate': {'id': t.gate.id, 'order': t.gate.order, 'name': t.gate.name} if t.gate else None,
            'project': {'id': t.project.id, 'name': t.project.name} if t.project else None,
            'created_by': t.created_by.username if t.created_by else 'system',
            'claimed_by': None,
            'due_date': t.due_date.isoformat() if t.due_date else None,
        }
        for t in tasks_qs
    ]
    return JsonResponse({'status': 'ok', 'count': len(tasks_data), 'project': project.name, 'tasks': tasks_data})


@csrf_exempt
@require_POST
def api_mine_task(request, task_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'status': 'error', 'message': 'Authentication required.'}, status=401)

    with transaction.atomic():
        try:
            task = DelegationTask.objects.select_for_update(of=('self',)).select_related('project', 'gate').get(pk=task_id)
        except DelegationTask.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': f'Task #{task_id} not found.'}, status=404)

        if not can_view_project(user, task.project):
            return JsonResponse({'status': 'error', 'message': 'You are not assigned to this project.'}, status=403)
        if task.status != 'OPEN' or task.claimed_by is not None:
            return JsonResponse({'status': 'error', 'message': f'Task "{task.title}" is no longer open.'}, status=400)
        if task.gate and not task.gate.is_unlocked:
            return JsonResponse({'status': 'error', 'message': f'Task belongs to locked Gate {task.gate.order}.'}, status=400)

        user_has_active = DelegationTask.objects.filter(
            claimed_by=user,
            status__in=['CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'],
        ).exists()
        if user_has_active and not task.is_multiclaimable:
            return JsonResponse({'status': 'error', 'message': 'Finish or submit your active task first.'}, status=400)

        task.status = 'CLAIMED'
        task.claimed_by = user
        task.claimed_at = timezone.now()
        task.save()

    return JsonResponse({
        'status': 'ok',
        'message': f'Successfully mined task #{task.id}: "{task.title}".',
        'task': {
            'id': task.id,
            'title': task.title,
            'status': task.status,
            'claimed_by': user.username,
            'effort_points': task.effort_points,
            'gate_order': task.gate.order if task.gate else None,
        },
    })


@csrf_exempt
@require_POST
def api_pass_gate(request, gate_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'status': 'error', 'message': 'Authentication required.'}, status=401)

    with transaction.atomic():
        try:
            gate = StageGate.objects.select_for_update(of=('self',)).select_related('project').get(pk=gate_id)
        except StageGate.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': f'StageGate #{gate_id} not found.'}, status=404)

        if not can_manage_project(user, gate.project):
            return JsonResponse({'status': 'error', 'message': 'Only a Project Manager or Grove Admin can pass gates.'}, status=403)
        if not gate.is_unlocked:
            return JsonResponse({'status': 'error', 'message': f'{gate.name} is still locked.'}, status=400)

        tot_tasks = gate.tasks.count()
        comp_tasks = gate.tasks.filter(status='COMPLETED').count()
        if tot_tasks == 0 or comp_tasks < tot_tasks:
            return JsonResponse({'status': 'error', 'message': f'Locked: {comp_tasks}/{tot_tasks} tasks completed.'}, status=400)

        gate.is_passed = True
        gate.save()

        next_gate = StageGate.objects.filter(project=gate.project, order__gt=gate.order).order_by('order').first()
        next_gate_info = None
        if next_gate and not next_gate.is_unlocked:
            next_gate.is_unlocked = True
            next_gate.unlocked_at = timezone.now()
            next_gate.save()
            next_gate_info = {'id': next_gate.id, 'order': next_gate.order, 'name': next_gate.name}

    return JsonResponse({
        'status': 'ok',
        'message': f'Successfully approved and passed {gate.name}.',
        'gate': {'id': gate.id, 'order': gate.order, 'name': gate.name, 'is_passed': gate.is_passed},
        'next_gate_unlocked': next_gate_info,
    })