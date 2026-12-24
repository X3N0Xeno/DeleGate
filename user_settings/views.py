from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import UserSettings

PRIORITIES = {value for value, _ in UserSettings.PRIORITY_CHOICES}
THEMES = {value for value, _ in UserSettings.THEME_CHOICES}


@require_POST
def set_theme(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {'ok': False, 'error': 'Authentication required.'},
            status=401,
        )

    theme = request.POST.get('theme', '')
    if theme not in THEMES:
        return JsonResponse({'ok': False, 'error': 'Unknown theme.'}, status=400)
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    settings_obj.theme = theme
    settings_obj.save(update_fields=['theme'])
    prefs = request.session.get('dg_prefs')
    if isinstance(prefs, dict):
        prefs['theme'] = theme
        request.session.modified = True
    return JsonResponse({'ok': True, 'theme': theme})


@login_required
def settings_view(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'preferences':
            priority = request.POST.get('default_priority')
            if priority is not None and priority not in PRIORITIES:
                messages.error(request, 'Invalid default priority.')
                return redirect('user_settings:settings')
            if priority is not None:
                settings_obj.default_priority = priority
            settings_obj.compact_view = 'compact_view' in request.POST
            settings_obj.email_notifications = 'email_notifications' in request.POST
            settings_obj.weekly_digest = 'weekly_digest' in request.POST
            settings_obj.save(update_fields=[
                'default_priority',
                'compact_view',
                'email_notifications',
                'weekly_digest',
            ])

            prefs = request.session.get('dg_prefs')
            if isinstance(prefs, dict):
                prefs['compact_view'] = settings_obj.compact_view
                request.session.modified = True
            messages.success(request, 'Preferences saved.')

        elif action == 'password':
            current = request.POST.get('current_password', '') or ''
            new_pw = request.POST.get('new_password', '') or ''
            confirm = request.POST.get('confirm_password', '') or ''
            if not current:
                messages.error(request, 'Please enter your current password.')
            elif not new_pw:
                messages.error(request, 'Please enter a new password.')
            elif not request.user.check_password(current):
                messages.error(request, 'Current password is incorrect.')
            elif new_pw != confirm:
                messages.error(request, 'New passwords do not match.')
            elif len(new_pw) < 8:
                messages.error(request, 'Password must be at least 8 characters.')
            else:
                try:
                    validate_password(new_pw, user=request.user)
                except ValidationError as exc:
                    for error in exc.messages:
                        messages.error(request, error)
                else:
                    request.user.set_password(new_pw)
                    request.user.save(update_fields=['password'])
                    update_session_auth_hash(request, request.user)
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