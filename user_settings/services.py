from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import UserSettings

PRIORITIES = {value for value, _ in UserSettings.PRIORITY_CHOICES}
THEMES = {value for value, _ in UserSettings.THEME_CHOICES}
PREFERENCE_FIELDS = {
    'default_priority',
    'compact_view',
    'email_notifications',
    'weekly_digest',
}


class InvalidTheme(ValueError):
    pass


class InvalidPriority(ValueError):
    pass


def sync_dg_prefs(session, **updates):
    prefs = session.get('dg_prefs')
    if isinstance(prefs, dict):
        prefs.update(updates)
        session.modified = True


def update_preferences(settings_obj, updates):
    if 'default_priority' in updates and updates['default_priority'] not in PRIORITIES:
        raise InvalidPriority('Invalid default priority.')

    update_fields = []
    for field, value in updates.items():
        if field not in PREFERENCE_FIELDS:
            raise ValueError(f'Unsupported preference field: {field}')
        setattr(settings_obj, field, value)
        update_fields.append(field)

    if update_fields:
        settings_obj.save(update_fields=update_fields)
    return settings_obj


def update_theme(user, theme, session):
    if theme not in THEMES:
        raise InvalidTheme('Unknown theme.')
    settings_obj, _ = UserSettings.objects.get_or_create(user=user)
    settings_obj.theme = theme
    settings_obj.save(update_fields=['theme'])
    sync_dg_prefs(session, theme=theme)
    return settings_obj


def update_password(user, current_password, new_password, confirm_password, request):
    if not current_password:
        return ['Please enter your current password.']
    if not new_password:
        return ['Please enter a new password.']
    if not user.check_password(current_password):
        return ['Current password is incorrect.']
    if new_password != confirm_password:
        return ['New passwords do not match.']
    if len(new_password) < 8:
        return ['Password must be at least 8 characters.']

    try:
        validate_password(new_password, user=user)
    except ValidationError as exc:
        return exc.messages

    user.set_password(new_password)
    user.save(update_fields=['password'])
    update_session_auth_hash(request, user)
    return []
