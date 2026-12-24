from django.contrib.auth.models import User
import hashlib
import hmac
from functools import wraps

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Subquery
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .models import APIToken, DelegationTask, StageGate
from .services import can_manage_project, can_view_project, get_viewable_projects


def _get_bearer_token(request):
    authorization = request.headers.get('Authorization', '')
    scheme, separator, credentials = authorization.partition(' ')
    if scheme.lower() == 'bearer':
        return credentials.strip() if separator else ''
    return None


def _authenticate_bearer(raw_token):
    if not raw_token:
        return None

    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    matched_token = None
    for candidate in APIToken.objects.select_related('user').all().iterator():
        if hmac.compare_digest(candidate.token_hash, token_hash):
            matched_token = candidate

    if (
        matched_token is None
        or not matched_token.is_active
        or not matched_token.user.is_active
    ):
        return None

    matched_token.last_used_at = timezone.now()
    matched_token.save(update_fields=['last_used_at'])
    return matched_token


def api_auth_required(view_func):
    @csrf_exempt
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        bearer_token = _get_bearer_token(request)
        if bearer_token is not None:
            token = _authenticate_bearer(bearer_token)
            if token is None:
                return JsonResponse(
                    {'status': 'error', 'message': 'Invalid or inactive API token.'},
                    status=401,
                )
            request.user = token.user
            request.api_token = token
            return view_func(request, *args, **kwargs)

        if not request.user.is_authenticated:
            return JsonResponse(
                {'status': 'error', 'message': 'Authentication required.'},
                status=401,
            )

        if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'}:
            csrf_response = CsrfViewMiddleware(lambda req: None).process_view(
                request,
                view_func,
                args,
                kwargs,
            )
            if csrf_response is not None:
                return JsonResponse(
                    {'status': 'error', 'message': 'CSRF verification failed.'},
                    status=403,
                )
        return view_func(request, *args, **kwargs)

    return wrapped


@api_auth_required
@require_http_methods(["GET"])
def api_pool_tasks(request):
    user = request.user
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


@api_auth_required
@require_POST
def api_mine_task(request, task_id):
    user = request.user

    with transaction.atomic():
        get_user_model()._default_manager.select_for_update().get(pk=user.pk)
        try:
            task = DelegationTask.objects.select_for_update(of=('self',)).select_related('project', 'gate').get(pk=task_id)
        except DelegationTask.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': f'Task #{task_id} not found.'}, status=404)

        if not can_view_project(user, task.project):
            return JsonResponse({'status': 'error', 'message': 'You are not assigned to this project.'}, status=403)
        if task.status != 'OPEN' or task.claimed_by is not None:
            return JsonResponse({'status': 'error', 'message': f'Task "{task.title}" is no longer open.'}, status=400)
        if not task.gate:
            return JsonResponse({'status': 'error', 'message': 'Task has no stage gate.'}, status=400)
        if not task.gate.is_unlocked:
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


@api_auth_required
@require_POST
def api_pass_gate(request, gate_id):
    user = request.user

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