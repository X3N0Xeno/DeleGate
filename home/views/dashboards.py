from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import models
from django.db.models import Subquery
from django.shortcuts import redirect, render
from django.utils import timezone

from home.models import DelegationTask, GroveMembership, ProjectMembership, StageGate, TaskLink
from home.services import (
    can_manage_project,
    ensure_starter_project,
    get_manageable_projects,
    get_project_role_label,
    get_user_groves,
    get_viewable_projects,
    get_work_views_context,
    has_any_management_role,
    is_grove_admin,
)
from user_profile.routing import workspace_url_name


def _resolve_workspace_scope(request, manage_only=False):
    groves = list(get_user_groves(request.user))
    grove_id = request.GET.get('grove') or request.session.get('dg_grove_id')
    active_grove = next((g for g in groves if str(g.pk) == str(grove_id)), groves[0] if groves else None)

    project_getter = get_manageable_projects if manage_only else get_viewable_projects
    projects = list(project_getter(request.user, grove=active_grove).order_by('-created_at'))

    if active_grove:
        request.session['dg_grove_id'] = active_grove.pk

    project_id = request.GET.get('project')
    project = next((p for p in projects if str(p.pk) == str(project_id)), projects[0] if projects else None)
    return groves, active_grove, projects, project


@login_required
def home_view(request):
    ensure_starter_project(request.user)
    groves = list(get_user_groves(request.user))
    grove_id = request.GET.get('grove') or request.session.get('dg_grove_id')
    active_grove = next((g for g in groves if str(g.pk) == str(grove_id)), groves[0] if groves else None)
    if active_grove and (is_grove_admin(request.user, active_grove) or get_manageable_projects(request.user, grove=active_grove).exists()):
        return redirect('assigner_dashboard')
    return redirect(workspace_url_name(request.user))


@login_required
def claimant_dashboard(request):
    ensure_starter_project(request.user)
    groves, active_grove, projects, project = _resolve_workspace_scope(request, manage_only=False)

    if not project:
        return render(request, 'home/claimant_dashboard.html', {
            'groves': groves,
            'active_grove': active_grove,
            'projects': [],
            'project': None,
            'can_manage_current_project': False,
            'is_current_grove_admin': is_grove_admin(request.user, active_grove),
        })

    current_view = request.GET.get('view', 'gates')
    work_views = get_work_views_context(project, current_view, request)

    gates = list(project.gates.annotate(
        total_tasks_count=models.Count('tasks'),
        completed_tasks_count=models.Count('tasks', filter=models.Q(tasks__status='COMPLETED')),
    ).prefetch_related('tasks'))

    tot_tasks = sum(g.total_tasks for g in gates)
    comp_tasks = sum(g.completed_tasks for g in gates)
    project._overall_progress = int(round((comp_tasks / tot_tasks) * 100)) if tot_tasks > 0 else 0

    user_active_count = DelegationTask.objects.filter(
        claimed_by=request.user,
        status__in=['CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'],
    ).count()

    unlocked_gate_subquery = StageGate.objects.filter(project=project, is_unlocked=True).values('id')
    active_miner_subquery = DelegationTask.objects.filter(
        project=project,
        claimed_by__isnull=False,
        status__in=['CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'],
    ).values('claimed_by_id')
    active_miners = list(User.objects.filter(id__in=Subquery(active_miner_subquery)).distinct())

    open_pool_tasks = list(DelegationTask.objects.filter(
        project=project,
        gate_id__in=Subquery(unlocked_gate_subquery),
        status='OPEN',
        claimed_by__isnull=True,
    ).select_related('gate', 'project', 'created_by', 'claimed_by').prefetch_related('links').order_by('-priority', 'created_at'))

    locked_preview_tasks = list(DelegationTask.objects.filter(
        project=project,
        gate__is_unlocked=False,
    ).select_related('gate', 'project', 'created_by', 'claimed_by').order_by('gate__order', 'created_at'))

    all_my_tasks = list(DelegationTask.objects.filter(
        project=project,
        claimed_by=request.user,
    ).select_related('gate', 'project', 'created_by', 'claimed_by').prefetch_related('comments__author', 'links').order_by('-created_at'))

    all_project_tasks = list(DelegationTask.objects.filter(
        project=project,
    ).select_related('gate', 'project', 'created_by', 'claimed_by', 'sprint').prefetch_related('comments__author', 'links').order_by('gate__order', '-created_at'))

    my_counts = {
        'all': len(all_my_tasks),
        'claimed': sum(1 for t in all_my_tasks if t.status == 'CLAIMED'),
        'in_progress': sum(1 for t in all_my_tasks if t.status == 'IN_PROGRESS'),
        'in_review': sum(1 for t in all_my_tasks if t.status == 'IN_REVIEW'),
        'completed': sum(1 for t in all_my_tasks if t.status == 'COMPLETED'),
    }

    my_tab = request.GET.get('my_tab', 'all')
    tab_status_map = {
        'claimed': 'CLAIMED',
        'in_progress': 'IN_PROGRESS',
        'in_review': 'IN_REVIEW',
        'completed': 'COMPLETED',
    }
    my_tasks = [t for t in all_my_tasks if t.status == tab_status_map[my_tab]] if my_tab in tab_status_map else all_my_tasks

    my_tabs_list = [
        {'key': 'all', 'label': 'All Mined', 'count': my_counts['all'], 'active': (my_tab == 'all')},
        {'key': 'claimed', 'label': 'Claimed', 'count': my_counts['claimed'], 'active': (my_tab == 'claimed')},
        {'key': 'in_progress', 'label': 'In Progress', 'count': my_counts['in_progress'], 'active': (my_tab == 'in_progress')},
        {'key': 'in_review', 'label': 'In Review', 'count': my_counts['in_review'], 'active': (my_tab == 'in_review')},
        {'key': 'completed', 'label': 'Completed', 'count': my_counts['completed'], 'active': (my_tab == 'completed')},
    ]

    return render(request, 'home/claimant_dashboard.html', {
        'groves': groves,
        'active_grove': active_grove,
        'projects': projects,
        'project': project,
        'can_manage_current_project': can_manage_project(request.user, project),
        'is_current_grove_admin': is_grove_admin(request.user, active_grove),
        'project_role_label': get_project_role_label(request.user, project),
        'current_view': current_view,
        'work_views': work_views,
        'all_project_tasks': all_project_tasks,
        'gates': gates,
        'open_pool_tasks': open_pool_tasks,
        'locked_preview_tasks': locked_preview_tasks,
        'my_tasks': my_tasks,
        'all_my_tasks': all_my_tasks,
        'my_tab': my_tab,
        'my_tabs_list': my_tabs_list,
        'user_has_active_task': user_active_count > 0,
        'user_active_count': user_active_count,
        'active_miners': active_miners,
        'kpi': {
            'open_to_mine': len(open_pool_tasks),
            'my_mined': sum(1 for t in all_my_tasks if t.status != 'COMPLETED'),
            'story_points': sum(t.effort_points for t in all_my_tasks if t.status != 'COMPLETED'),
            'completed_by_me': my_counts['completed'],
        },
        'today': timezone.localdate(),
    })


@login_required
def assigner_dashboard(request):
    ensure_starter_project(request.user)
    groves, active_grove, projects, project = _resolve_workspace_scope(request, manage_only=True)
    is_admin = is_grove_admin(request.user, active_grove)
    if not (is_admin or projects):
        messages.error(request, 'Gate Hub is restricted to Grove Admins and Project Managers.')
        return redirect('claimant_dashboard')

    if not project:
        return render(request, 'home/assigner_dashboard.html', {
            'groves': groves,
            'active_grove': active_grove,
            'projects': [],
            'project': None,
            'can_manage_current_project': False,
            'is_current_grove_admin': is_admin,
            'grove_members': list(GroveMembership.objects.filter(grove=active_grove).select_related('user')) if active_grove else [],
            'project_members': [],
        })

    current_view = request.GET.get('view', 'gates')
    work_views = get_work_views_context(project, current_view, request)

    if request.method == 'POST' and request.POST.get('action') == 'dispatch_task':
        if not can_manage_project(request.user, project):
            messages.error(request, 'You do not have manager access to dispatch tasks here.')
            return redirect('claimant_dashboard')

        title = request.POST.get('title', '').strip()
        gate = StageGate.objects.filter(pk=request.POST.get('gate'), project=project).first()
        if title and gate:
            is_multiclaimable = 'is_multiclaimable' in request.POST
            task = DelegationTask.objects.create(
                project=project,
                gate=gate,
                title=title,
                description=request.POST.get('description', '').strip(),
                created_by=request.user,
                priority=request.POST.get('priority', 'MED'),
                effort_points=int(request.POST.get('effort_points', 3)),
                due_date=request.POST.get('due_date') or None,
                status='OPEN',
                is_multiclaimable=is_multiclaimable,
            )
            for line in request.POST.get('initial_links', '').strip().splitlines():
                raw = line.strip()
                if raw:
                    TaskLink.objects.create(task=task, url=raw if raw.startswith(('http://', 'https://')) else f'https://{raw}')
            multi_note = ' [Multi-Claim]' if is_multiclaimable else ''
            messages.success(request, f'Dispatched "{task.title}" ({task.effort_points} pts){multi_note} into {gate.name}.')
            return redirect(f"/home/assign/?project={project.pk}&view={current_view}")

    gates = list(project.gates.annotate(
        total_tasks_count=models.Count('tasks'),
        completed_tasks_count=models.Count('tasks', filter=models.Q(tasks__status='COMPLETED')),
    ).prefetch_related('tasks__claimed_by', 'tasks__created_by'))

    tot_tasks = sum(g.total_tasks for g in gates)
    comp_tasks = sum(g.completed_tasks for g in gates)
    project._overall_progress = int(round((comp_tasks / tot_tasks) * 100)) if tot_tasks > 0 else 0

    status_filter = request.GET.get('status', 'all')
    gate_filter = request.GET.get('gate', 'all')

    all_tasks = list(DelegationTask.objects.filter(project=project).select_related('gate', 'project', 'claimed_by', 'created_by', 'sprint').prefetch_related('comments__author', 'links').order_by('gate__order', '-created_at'))
    tasks_for_counts = [t for t in all_tasks if str(t.gate_id) == str(gate_filter)] if gate_filter != 'all' else all_tasks

    counts = {
        'all': len(tasks_for_counts),
        'open': sum(1 for t in tasks_for_counts if t.status == 'OPEN'),
        'mined': sum(1 for t in tasks_for_counts if t.status in ('CLAIMED', 'IN_PROGRESS')),
        'review': sum(1 for t in tasks_for_counts if t.status == 'IN_REVIEW'),
        'blocked': sum(1 for t in tasks_for_counts if t.is_blocked),
        'completed': sum(1 for t in tasks_for_counts if t.status == 'COMPLETED'),
    }

    status_predicates = {
        'open': lambda t: t.status == 'OPEN',
        'mined': lambda t: t.status in ('CLAIMED', 'IN_PROGRESS'),
        'review': lambda t: t.status == 'IN_REVIEW',
        'blocked': lambda t: t.is_blocked,
        'completed': lambda t: t.status == 'COMPLETED',
    }
    filtered_tasks = [t for t in tasks_for_counts if status_predicates[status_filter](t)] if status_filter in status_predicates else tasks_for_counts

    active_miner_subquery = DelegationTask.objects.filter(
        project=project,
        claimed_by__isnull=False,
        status__in=['CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'],
    ).values('claimed_by_id')
    active_miners = list(User.objects.filter(id__in=Subquery(active_miner_subquery)).distinct())

    filter_tabs = [
        {'key': 'all', 'label': 'All Tasks', 'count': counts['all'], 'active': (status_filter == 'all')},
        {'key': 'open', 'label': 'Open in Pool', 'count': counts['open'], 'active': (status_filter == 'open')},
        {'key': 'mined', 'label': 'Mined / In Progress', 'count': counts['mined'], 'active': (status_filter == 'mined')},
        {'key': 'review', 'label': 'In Review', 'count': counts['review'], 'active': (status_filter == 'review')},
        {'key': 'blocked', 'label': 'Blocked', 'count': counts['blocked'], 'active': (status_filter == 'blocked')},
        {'key': 'completed', 'label': 'Completed', 'count': counts['completed'], 'active': (status_filter == 'completed')},
    ]

    grove_members = list(GroveMembership.objects.filter(grove=project.grove).select_related('user')) if project.grove else []
    project_members = list(ProjectMembership.objects.filter(project=project).select_related('user', 'assigned_by'))

    return render(request, 'home/assigner_dashboard.html', {
        'groves': groves,
        'active_grove': project.grove or active_grove,
        'projects': projects,
        'project': project,
        'can_manage_current_project': True,
        'is_current_grove_admin': is_grove_admin(request.user, project.grove),
        'project_role_label': get_project_role_label(request.user, project),
        'grove_members': grove_members,
        'project_members': project_members,
        'current_view': current_view,
        'work_views': work_views,
        'gates': gates,
        'tasks': filtered_tasks,
        'all_tasks': all_tasks,
        'status_filter': status_filter,
        'gate_filter': gate_filter,
        'active_miners': active_miners,
        'filter_tabs': filter_tabs,
        'priority_choices': DelegationTask.PRIORITY_CHOICES,
        'effort_choices': [1, 2, 3, 5, 8],
        'today': timezone.localdate(),
    })