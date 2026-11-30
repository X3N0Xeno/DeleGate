from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from home.models import Grove, Project, ProjectMembership, Sprint, StageGate
from home.services import can_manage_project, create_grove, get_user_groves, is_grove_admin


@login_required
@require_POST
def gate_pass(request, pk):
    gate = get_object_or_404(StageGate, pk=pk)
    if not can_manage_project(request.user, gate.project):
        messages.error(request, 'Only a Project Manager or Grove Admin can sign off stage gates.')
        return redirect('claimant_dashboard')

    if not gate.ready_to_pass:
        messages.error(
            request,
            f'Cannot pass Gate {gate.order} ({gate.name}): All tasks must be completed first ({gate.completed_tasks}/{gate.total_tasks}).',
        )
        return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')

    gate.is_passed = True
    gate.save()

    next_gate = StageGate.objects.filter(project=gate.project, order__gt=gate.order).order_by('order').first()
    if next_gate:
        next_gate.is_unlocked = True
        next_gate.unlocked_at = timezone.now()
        next_gate.save()
        messages.success(request, f'Gate {gate.order} cleared. Gate {next_gate.order} ({next_gate.name}) is now unlocked.')
    else:
        messages.success(request, f'Gate {gate.order} cleared. Every gate in "{gate.project.name}" is complete.')

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def add_gate(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if not can_manage_project(request.user, project):
        messages.error(request, 'Only a Project Manager or Grove Admin can add gates.')
        return redirect('claimant_dashboard')

    name = request.POST.get('name', '').strip()
    if name:
        max_order = project.gates.aggregate(models.Max('order'))['order__max'] or 0
        StageGate.objects.create(
            project=project,
            order=max_order + 1,
            name=name,
            exit_criteria=request.POST.get('exit_criteria', '').strip(),
            is_unlocked=(max_order == 0),
        )
        messages.success(request, f'Added Gate {max_order + 1}: {name}.')

    return redirect(f"/home/assign/?project={project.pk}")


@login_required
@require_POST
def create_sprint(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if not can_manage_project(request.user, project):
        messages.error(request, 'Only a Project Manager or Grove Admin can create sprints.')
        return redirect('claimant_dashboard')

    name = request.POST.get('name', '').strip()
    if name:
        s = Sprint.objects.create(
            project=project,
            name=name,
            goal=request.POST.get('goal', '').strip(),
            start_date=request.POST.get('start_date') or None,
            end_date=request.POST.get('end_date') or None,
            is_active=False,
        )
        messages.success(request, f'Created sprint "{s.name}".')

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def create_project(request):
    name = request.POST.get('name', '').strip()
    if not name:
        return redirect('assigner_dashboard')

    grove_id = request.POST.get('grove_id') or request.session.get('dg_grove_id')
    grove = Grove.objects.filter(pk=grove_id).first() if grove_id else get_user_groves(request.user).first()

    if grove is None:
        grove = create_grove(f"{request.user.username}'s Grove", 'Workspace grove', request.user)
    elif not is_grove_admin(request.user, grove):
        messages.error(request, f'Only a Grove Admin of {grove.name} can create new projects in it.')
        return redirect('assigner_dashboard')

    project = Project.objects.create(
        grove=grove,
        name=name,
        description=request.POST.get('description', '').strip(),
        owner=request.user,
    )
    ProjectMembership.objects.create(
        project=project,
        user=request.user,
        role=ProjectMembership.ROLE_MANAGER,
        assigned_by=request.user,
    )
    StageGate.objects.create(
        project=project,
        order=1,
        name='Gate 1: Initial Delivery',
        exit_criteria='Complete initial project milestones.',
        is_unlocked=True,
        unlocked_at=timezone.now(),
    )
    request.session['dg_grove_id'] = grove.pk
    messages.success(request, f'Created project "{project.name}" inside {grove.name}.')
    return redirect(f"/home/assign/?grove={grove.pk}&project={project.pk}")