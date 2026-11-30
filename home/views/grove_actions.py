from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from home.models import Grove, GroveMembership, Project, ProjectMembership
from home.services import (
    add_grove_member,
    assign_project_member,
    create_grove,
    get_manageable_projects,
    get_user_groves,
    is_grove_admin,
    remove_project_member,
)


@login_required
def switch_grove(request):
    grove_id = request.GET.get('grove') or request.POST.get('grove_id')
    grove = get_user_groves(request.user).filter(pk=grove_id).first()
    if grove:
        request.session['dg_grove_id'] = grove.pk
        if is_grove_admin(request.user, grove) or get_manageable_projects(request.user, grove=grove).exists():
            return redirect('assigner_dashboard')
        return redirect('claimant_dashboard')
    return redirect(request.META.get('HTTP_REFERER') or 'home')


@login_required
@require_POST
def create_grove_view(request):
    name = request.POST.get('name', '').strip()
    if not name:
        messages.error(request, 'Please provide a Grove name.')
        return redirect(request.META.get('HTTP_REFERER') or 'home')

    grove = create_grove(name, request.POST.get('description', ''), request.user)
    request.session['dg_grove_id'] = grove.pk
    messages.success(request, f'Created Grove "{grove.name}". You are its Grove Admin.')
    return redirect(f"/home/assign/?grove={grove.pk}")


@login_required
@require_POST
def grove_add_member_view(request, grove_pk):
    grove = get_object_or_404(Grove, pk=grove_pk)
    username = request.POST.get('username', '').strip()
    role = request.POST.get('role', GroveMembership.ROLE_MEMBER)
    target = User.objects.filter(username__iexact=username).first()

    if not target:
        messages.error(request, f'No user found with username "@{username}".')
        return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')

    try:
        add_grove_member(grove, request.user, target, role=role)
        messages.success(request, f'Added @{target.username} to {grove.name}.')
    except PermissionError as exc:
        messages.error(request, str(exc))

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def project_assign_member_view(request, pk):
    project = get_object_or_404(Project, pk=pk)
    username = request.POST.get('username', '').strip()
    user_id = request.POST.get('user_id', '').strip()
    role = request.POST.get('role', ProjectMembership.ROLE_MEMBER)

    target = User.objects.filter(pk=user_id).first() if user_id else User.objects.filter(username__iexact=username).first()
    if not target:
        messages.error(request, 'Select or enter a valid username to assign.')
        return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')

    try:
        assign_project_member(project, request.user, target, role=role)
        label = 'Project Manager' if role == ProjectMembership.ROLE_MANAGER else 'Member'
        messages.success(request, f'Assigned @{target.username} to {project.name} as {label}.')
    except PermissionError as exc:
        messages.error(request, str(exc))

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')


@login_required
@require_POST
def project_remove_member_view(request, pk, user_id):
    project = get_object_or_404(Project, pk=pk)
    target = get_object_or_404(User, pk=user_id)
    try:
        remove_project_member(project, request.user, target)
        messages.info(request, f'Removed @{target.username} from {project.name}.')
    except PermissionError as exc:
        messages.error(request, str(exc))

    return redirect(request.META.get('HTTP_REFERER') or 'assigner_dashboard')