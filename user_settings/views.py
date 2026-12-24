from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import UserSettings
from .services import (
    InvalidPriority,
    InvalidTheme,
    sync_dg_prefs,
    update_password,
    update_preferences,
    update_theme,
)


@require_POST
def set_theme(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {'ok': False, 'error': 'Authentication required.'},
            status=401,
        )

    theme = request.POST.get('theme', '')
    try:
        update_theme(request.user, theme, request.session)
    except InvalidTheme as exc:
        return JsonResponse({'ok': False, 'error': str(exc)}, status=400)
    return JsonResponse({'ok': True, 'theme': theme})


@login_required
def settings_view(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'preferences':
            priority = request.POST.get('default_priority')
            updates = {
                'compact_view': 'compact_view' in request.POST,
                'email_notifications': 'email_notifications' in request.POST,
                'weekly_digest': 'weekly_digest' in request.POST,
            }
            if priority is not None:
                updates['default_priority'] = priority
            try:
                update_preferences(settings_obj, updates)
            except InvalidPriority as exc:
                messages.error(request, str(exc))
                return redirect('user_settings:settings')

            sync_dg_prefs(
                request.session,
                compact_view=settings_obj.compact_view,
            )
            messages.success(request, 'Preferences saved.')

        elif action == 'password':
            current = request.POST.get('current_password', '') or ''
            new_pw = request.POST.get('new_password', '') or ''
            confirm = request.POST.get('confirm_password', '') or ''
            errors = update_password(request.user, current, new_pw, confirm, request)
            if errors:
                for error in errors:
                    messages.error(request, error)
            else:
                messages.success(request, 'Password updated successfully.')
        else:
            messages.error(request, 'Unknown settings action.')

        return redirect('user_settings:settings')

    return render(request, 'user_settings/user_settings.html', {
        'settings': settings_obj,
        'theme_choices': settings_obj.THEME_CHOICES,
        'compact_view': settings_obj.compact_view,
        'notification_toggles': [
            ('email_notifications', 'Email notifications', 'Get an email when a task is assigned to you', settings_obj.email_notifications),
            ('weekly_digest', 'Weekly digest', 'A Monday summary of your delegation activity', settings_obj.weekly_digest),
        ],
    })