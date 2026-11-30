from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render

from home.models import DelegationTask, GroveMembership, ProjectMembership
from .models import Profile


@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        profile.role_title = request.POST.get('role_title', profile.role_title).strip()
        profile.department = request.POST.get('department', profile.department).strip()
        profile.bio = request.POST.get('bio', profile.bio).strip()
        request.user.first_name = request.POST.get('first_name', request.user.first_name).strip()
        request.user.last_name = request.POST.get('last_name', request.user.last_name).strip()
        request.user.save()
        profile.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('user_profile:profile')

    total_dispatched = DelegationTask.objects.filter(created_by=request.user).count()
    mined_stats = DelegationTask.objects.filter(claimed_by=request.user).aggregate(
        total=Count('id'),
        completed=Count('id', filter=Q(status='COMPLETED')),
        active=Count('id', filter=~Q(status='COMPLETED')),
    )
    total_mined = mined_stats['total'] or 0
    completed_mined = mined_stats['completed'] or 0
    active_mined = mined_stats['active'] or 0
    completion_rate = int((completed_mined / total_mined * 100) if total_mined > 0 else 0)

    grove_memberships = list(GroveMembership.objects.filter(user=request.user).select_related('grove'))
    project_memberships = list(ProjectMembership.objects.filter(user=request.user).select_related('project', 'project__grove'))

    return render(request, 'user_profile/profile.html', {
        'profile': profile,
        'grove_memberships': grove_memberships,
        'project_memberships': project_memberships,
        'stats': {
            'dispatched': total_dispatched,
            'total_mined': total_mined,
            'completed': completed_mined,
            'active_mined': active_mined,
            'completion_rate': completion_rate,
        },
    })