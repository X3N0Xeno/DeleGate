import calendar
from datetime import date, timedelta

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from home.models import (
    DelegationTask,
    Grove,
    GroveMembership,
    Project,
    ProjectMembership,
    Sprint,
    StageGate,
    TaskComment,
    TaskLink,
)
from home.services import (
    TaskWorkflowError,
    add_grove_member,
    can_manage_project,
    can_mutate_task,
    claim_task,
    create_grove,
    get_manageable_projects,
    get_user_groves,
    get_viewable_projects,
    is_grove_admin,
    remove_project_member,
    set_task_status,
    assign_project_member,
)
from user_profile.models import Profile
from user_settings.models import UserSettings
from user_settings.services import (
    InvalidPriority,
    InvalidTheme,
    sync_dg_prefs,
    update_password,
    update_preferences,
    update_theme,
)

from .common import api_endpoint, failure, success
from .serializers import serialize_gate, serialize_task, serialize_user


def _form_errors(form):
    return {
        field: [item['message'] for item in errors]
        for field, errors in form.errors.get_json_data().items()
    }


def _role_maps(user):
    project_roles = dict(
        ProjectMembership.objects.filter(user=user).values_list('project_id', 'role')
    )
    admin_grove_ids = set(
        GroveMembership.objects.filter(
            user=user,
            role=GroveMembership.ROLE_ADMIN,
        ).values_list('grove_id', flat=True)
    )
    owned_grove_ids = set(
        Grove.objects.filter(created_by=user).values_list('pk', flat=True)
    )
    return project_roles, admin_grove_ids | owned_grove_ids


def _project_role(user, project, project_roles, admin_grove_ids):
    if user.is_superuser or user.is_staff:
        return 'GROVE_ADMIN'
    if project.grove_id in admin_grove_ids:
        return 'GROVE_ADMIN'
    if project.owner_id == user.pk:
        return 'OWNER'
    role = project_roles.get(project.pk)
    if role == ProjectMembership.ROLE_MANAGER:
        return 'MANAGER'
    return 'MEMBER'


def _serialize_project(user, project, project_roles=None, admin_grove_ids=None):
    project_roles = project_roles or {}
    admin_grove_ids = admin_grove_ids or set()
    task_count = getattr(project, 'task_count', None)
    completed_count = getattr(project, 'completed_count', None)
    if task_count is None:
        task_count = project.tasks.count()
    if completed_count is None:
        completed_count = project.tasks.filter(status='COMPLETED').count()
    return {
        'id': project.pk,
        'name': project.name,
        'description': project.description,
        'owner_id': project.owner_id,
        'grove': (
            {'id': project.grove_id, 'name': project.grove.name}
            if project.grove_id
            else None
        ),
        'role': _project_role(user, project, project_roles, admin_grove_ids),
        'task_count': task_count,
        'completed_count': completed_count,
        'progress_percent': (
            int(round(completed_count / task_count * 100))
            if task_count
            else 0
        ),
        'created_at': project.created_at.isoformat(),
    }


def _me_data(user):
    profile, _ = Profile.objects.get_or_create(user=user)
    settings_obj, _ = UserSettings.objects.get_or_create(user=user)
    project_roles, admin_grove_ids = _role_maps(user)
    groves = list(get_user_groves(user).select_related('created_by'))
    projects = list(get_viewable_projects(user))
    grove_memberships = dict(
        GroveMembership.objects.filter(user=user).values_list('grove_id', 'role')
    )
    return {
        'authenticated': True,
        'user': {
            **serialize_user(user),
            'profile': {
                'preferred_role': profile.preferred_role,
                'role_title': profile.role_title,
                'department': profile.department,
                'bio': profile.bio,
            },
        },
        'settings': {
            'theme': settings_obj.theme,
            'compact_view': settings_obj.compact_view,
        },
        'roles': {
            'groves': [
                {
                    'id': grove.pk,
                    'name': grove.name,
                    'role': (
                        'ADMIN'
                        if (
                            user.is_superuser
                            or user.is_staff
                            or grove.pk in admin_grove_ids
                        )
                        else grove_memberships.get(
                            grove.pk,
                            GroveMembership.ROLE_MEMBER,
                        )
                    ),
                }
                for grove in groves
            ],
            'projects': [
                {
                    'id': project.pk,
                    'name': project.name,
                    'role': _project_role(
                        user,
                        project,
                        project_roles,
                        admin_grove_ids,
                    ),
                }
                for project in projects
            ],
        },
    }


def _accessible_project(user, project_id):
    return get_viewable_projects(user).filter(pk=project_id).first()


def _manager_project(user, project_id):
    return get_manageable_projects(user).filter(pk=project_id).first()


def _field_errors(data, allowed_fields):
    return {
        field: ['Unknown field.']
        for field in data
        if field not in allowed_fields
    }


def _string_fields(data, fields, *, required=()):
    values = {}
    errors = {}
    for field in fields:
        if field not in data:
            if field in required:
                errors[field] = ['This field is required.']
            continue
        value = data[field]
        if not isinstance(value, str):
            errors[field] = ['Must be a string.']
            continue
        values[field] = value.strip()
    return values, errors


def _parse_iso_date(value, field, errors):
    if value is None or value == '':
        return None
    if not isinstance(value, str):
        errors[field] = ['Must be an ISO date (YYYY-MM-DD).']
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        errors[field] = ['Must be an ISO date (YYYY-MM-DD).']
        return None
    if parsed.isoformat() != value:
        errors[field] = ['Must be an ISO date (YYYY-MM-DD).']
        return None
    return parsed


def _parse_positive_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
        return parsed if parsed > 0 else None
    return None


def _task_queryset():
    return DelegationTask.objects.select_related(
        'project',
        'gate',
        'sprint',
        'created_by',
        'claimed_by',
    )


def _serialize_membership(membership):
    return {
        'user': serialize_user(membership.user),
        'role': membership.role,
        'assigned_by': (
            serialize_user(membership.assigned_by)
            if membership.assigned_by
            else None
        ),
        'joined_at': membership.joined_at.isoformat(),
    }


@ensure_csrf_cookie
@api_endpoint(['GET'], auth=False)
def auth_me(request):
    if not request.user.is_authenticated:
        return success({'authenticated': False})
    return success(_me_data(request.user))


@api_endpoint(['POST'], auth=False, json_body=True)
def auth_login(request):
    data = request.api_data
    username = data.get('username')
    password = data.get('password')
    errors = {}
    if not isinstance(username, str) or not username.strip():
        errors['username'] = ['This field is required.']
    if not isinstance(password, str) or not password:
        errors['password'] = ['This field is required.']
    if errors:
        return failure('Invalid login data.', 400, errors)

    user = authenticate(
        request,
        username=username.strip(),
        password=password,
    )
    if user is None:
        return failure('Invalid username or password.', 401)
    login(request, user)
    return success(_me_data(user))


@api_endpoint(['POST'], json_body=False)
def auth_logout(request):
    logout(request)
    return success({'authenticated': False})


@api_endpoint(['POST'], auth=False, json_body=True)
def auth_register(request):
    unknown_fields = _field_errors(
        request.api_data,
        {'username', 'password1', 'password2'},
    )
    if unknown_fields:
        return failure('Registration data is invalid.', 400, unknown_fields)
    form = UserCreationForm(request.api_data)
    if not form.is_valid():
        return failure('Registration data is invalid.', 400, _form_errors(form))

    user = form.save()
    Profile.objects.get_or_create(user=user)
    UserSettings.objects.get_or_create(user=user)
    login(request, user)
    return success(_me_data(user), status=201)


@api_endpoint(['GET', 'PATCH'], json_body=True)
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'GET':
        return success({
            'user': serialize_user(request.user),
            'preferred_role': profile_obj.preferred_role,
            'role_title': profile_obj.role_title,
            'department': profile_obj.department,
            'bio': profile_obj.bio,
        })

    data = request.api_data
    allowed = {'first_name', 'last_name', 'role_title', 'department', 'bio'}
    errors = _field_errors(data, allowed)
    values, value_errors = _string_fields(data, allowed)
    errors.update(value_errors)
    if errors:
        return failure('Profile data is invalid.', 400, errors)

    user_fields = []
    profile_fields = []
    for field in ('first_name', 'last_name'):
        if field in values:
            setattr(request.user, field, values[field])
            user_fields.append(field)
    for field in ('role_title', 'department', 'bio'):
        if field in values:
            setattr(profile_obj, field, values[field])
            profile_fields.append(field)
    if user_fields:
        request.user.save(update_fields=user_fields)
    if profile_fields:
        profile_obj.save(update_fields=profile_fields)
    return success({
        'user': serialize_user(request.user),
        'preferred_role': profile_obj.preferred_role,
        'role_title': profile_obj.role_title,
        'department': profile_obj.department,
        'bio': profile_obj.bio,
    })


@api_endpoint(['GET', 'PATCH'], json_body=True)
def settings(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    if request.method == 'GET':
        return success({
            'default_priority': settings_obj.default_priority,
            'default_dashboard': settings_obj.default_dashboard,
            'theme': settings_obj.theme,
            'compact_view': settings_obj.compact_view,
            'email_notifications': settings_obj.email_notifications,
            'weekly_digest': settings_obj.weekly_digest,
        })

    data = request.api_data
    allowed = {
        'default_priority',
        'compact_view',
        'email_notifications',
        'weekly_digest',
    }
    errors = _field_errors(data, allowed)
    updates = {}
    if 'default_priority' in data:
        if not isinstance(data['default_priority'], str):
            errors['default_priority'] = ['Must be a string.']
        elif data['default_priority'] not in {
            value for value, _ in UserSettings.PRIORITY_CHOICES
        }:
            errors['default_priority'] = ['Invalid default priority.']
        else:
            updates['default_priority'] = data['default_priority']
    for field in ('compact_view', 'email_notifications', 'weekly_digest'):
        if field in data:
            if not isinstance(data[field], bool):
                errors[field] = ['Must be a boolean.']
            else:
                updates[field] = data[field]
    if errors:
        return failure('Settings data is invalid.', 400, errors)

    try:
        update_preferences(settings_obj, updates)
    except InvalidPriority as exc:
        return failure(str(exc), 400, {'default_priority': [str(exc)]})
    sync_dg_prefs(
        request.session,
        compact_view=settings_obj.compact_view,
    )
    return success({
        'default_priority': settings_obj.default_priority,
        'default_dashboard': settings_obj.default_dashboard,
        'theme': settings_obj.theme,
        'compact_view': settings_obj.compact_view,
        'email_notifications': settings_obj.email_notifications,
        'weekly_digest': settings_obj.weekly_digest,
    })


@api_endpoint(['POST'], json_body=True)
def settings_theme(request):
    theme = request.api_data.get('theme')
    if not isinstance(theme, str):
        return failure('Theme is required.', 400, {'theme': ['Must be a string.']})
    try:
        settings_obj = update_theme(request.user, theme, request.session)
    except InvalidTheme as exc:
        return failure(str(exc), 400, {'theme': [str(exc)]})
    return success({'theme': settings_obj.theme})


@api_endpoint(['POST'], json_body=True)
def settings_password(request):
    data = request.api_data
    required = ('current_password', 'new_password', 'confirm_password')
    errors = {
        field: ['This field is required.']
        for field in required
        if not isinstance(data.get(field), str) or not data.get(field)
    }
    if errors:
        return failure('Password data is invalid.', 400, errors)

    password_errors = update_password(
        request.user,
        data['current_password'],
        data['new_password'],
        data['confirm_password'],
        request,
    )
    if password_errors:
        return failure(
            'Password could not be updated.',
            400,
            {'password': password_errors},
        )
    return success({'password_updated': True})


@api_endpoint(['GET', 'POST'], json_body=True)
def groves(request):
    if request.method == 'GET':
        memberships = dict(
            GroveMembership.objects.filter(user=request.user).values_list(
                'grove_id',
                'role',
            )
        )
        items = []
        for grove in get_user_groves(request.user).select_related('created_by'):
            role = memberships.get(grove.pk, GroveMembership.ROLE_MEMBER)
            if (
                request.user.is_superuser
                or request.user.is_staff
                or grove.created_by_id == request.user.pk
            ):
                role = GroveMembership.ROLE_ADMIN
            items.append({
                'id': grove.pk,
                'name': grove.name,
                'description': grove.description,
                'role': role,
                'created_at': grove.created_at.isoformat(),
            })
        return success(items)

    values, errors = _string_fields(
        request.api_data,
        ('name', 'description'),
        required=('name',),
    )
    errors.update(_field_errors(request.api_data, {'name', 'description'}))
    if errors:
        return failure('Grove data is invalid.', 400, errors)
    if not values['name']:
        return failure('Grove data is invalid.', 400, {'name': ['Cannot be empty.']})
    grove = create_grove(
        values['name'],
        values.get('description', ''),
        request.user,
    )
    request.session['dg_grove_id'] = grove.pk
    return success({
        'id': grove.pk,
        'name': grove.name,
        'description': grove.description,
        'role': GroveMembership.ROLE_ADMIN,
    }, status=201)


@api_endpoint(['GET', 'POST'], json_body=True)
def grove_members(request, grove_id):
    grove = Grove.objects.filter(pk=grove_id).first()
    if grove is None:
        return failure('Grove not found.', 404)
    if request.method == 'GET':
        if not get_user_groves(request.user).filter(pk=grove.pk).exists():
            return failure('Grove not found.', 404)
        memberships = GroveMembership.objects.filter(
            grove=grove,
        ).select_related('user').order_by('user__username')
        return success({
            'grove_id': grove.pk,
            'members': [
                {
                    'user': serialize_user(membership.user),
                    'role': membership.role,
                    'joined_at': membership.joined_at.isoformat(),
                }
                for membership in memberships
            ],
        })
    data = request.api_data
    errors = _field_errors(
        data,
        {'user_id', 'username', 'role'},
    )
    role = data.get('role', GroveMembership.ROLE_MEMBER)
    if not isinstance(role, str) or role not in {
        GroveMembership.ROLE_ADMIN,
        GroveMembership.ROLE_MEMBER,
    }:
        errors['role'] = ['Invalid Grove role.']
    if errors:
        return failure('Grove membership data is invalid.', 400, errors)
    if not is_grove_admin(request.user, grove):
        return failure('Only a Grove Admin can add or update Grove members.', 403)
    target = _user_from_data(data)
    if target is None:
        return failure(
            'A valid user_id or username is required.',
            400,
            {'user': ['User not found.']},
        )
    try:
        membership = add_grove_member(
            grove,
            request.user,
            target,
            role=data.get('role', GroveMembership.ROLE_MEMBER),
        )
    except PermissionError as exc:
        return failure(str(exc), 403)
    return success({
        'user': serialize_user(membership.user),
        'role': membership.role,
        'grove_id': grove.pk,
    }, status=201)


def _user_from_data(data):
    User = get_user_model()
    user_id = data.get('user_id')
    username = data.get('username')
    if user_id is not None:
        parsed_id = _parse_positive_id(user_id)
        if parsed_id is None:
            return None
        return User._default_manager.filter(pk=parsed_id).first()
    if isinstance(username, str) and username.strip():
        return User._default_manager.filter(username__iexact=username.strip()).first()
    return None


@api_endpoint(['GET', 'POST'], json_body=True)
def projects(request):
    if request.method == 'GET':
        project_roles, admin_grove_ids = _role_maps(request.user)
        queryset = get_viewable_projects(request.user).annotate(
            task_count=Count('tasks', distinct=True),
            completed_count=Count(
                'tasks',
                filter=Q(tasks__status='COMPLETED'),
                distinct=True,
            ),
        )
        return success([
            _serialize_project(
                request.user,
                project,
                project_roles,
                admin_grove_ids,
            )
            for project in queryset
        ])

    data = request.api_data
    values, errors = _string_fields(
        data,
        ('name', 'description'),
        required=('name',),
    )
    errors.update(_field_errors(data, {'name', 'description', 'grove_id'}))
    if errors:
        return failure('Project data is invalid.', 400, errors)
    if not values['name']:
        return failure('Project data is invalid.', 400, {'name': ['Cannot be empty.']})

    grove_id_value = data.get('grove_id')
    if grove_id_value is None:
        grove_id_value = request.session.get('dg_grove_id')
    grove_id = _parse_positive_id(grove_id_value) if grove_id_value is not None else None
    if grove_id_value is not None and grove_id is None:
        return failure('Project data is invalid.', 400, {
            'grove_id': ['Must be a positive integer.'],
        })
    grove = (
        get_user_groves(request.user).filter(pk=grove_id).first()
        if grove_id
        else get_user_groves(request.user).first()
    )
    if grove_id and grove is None:
        return failure('Grove not found.', 404)
    if grove is not None and not is_grove_admin(request.user, grove):
        return failure('Only a Grove Admin can create projects in this Grove.', 403)

    with transaction.atomic():
        if grove is None:
            grove = create_grove(
                f"{request.user.username}'s Grove",
                'Workspace grove',
                request.user,
            )
        project = Project.objects.create(
            grove=grove,
            name=values['name'],
            description=values.get('description', ''),
            owner=request.user,
        )
        ProjectMembership.objects.create(
            project=project,
            user=request.user,
            role=ProjectMembership.ROLE_MANAGER,
            assigned_by=request.user,
        )
        gate = StageGate.objects.create(
            project=project,
            order=1,
            name='Gate 1: Initial Delivery',
            exit_criteria='Complete initial project milestones.',
            is_unlocked=True,
            unlocked_at=timezone.now(),
        )
    request.session['dg_grove_id'] = grove.pk
    return success({
        'project': _serialize_project(request.user, project),
        'initial_gate': serialize_gate(gate),
    }, status=201)


@api_endpoint(['GET'])
def project_detail(request, project_id):
    project = (
        get_viewable_projects(request.user)
        .annotate(
            task_count=Count('tasks', distinct=True),
            completed_count=Count(
                'tasks',
                filter=Q(tasks__status='COMPLETED'),
                distinct=True,
            ),
        )
        .filter(pk=project_id)
        .first()
    )
    if project is None:
        return failure('Project not found.', 404)
    project_roles, admin_grove_ids = _role_maps(request.user)
    return success(_serialize_project(
        request.user,
        project,
        project_roles,
        admin_grove_ids,
    ))


@api_endpoint(['GET'])
def project_members(request, project_id):
    project = _accessible_project(request.user, project_id)
    if project is None:
        return failure('Project not found.', 404)
    memberships = ProjectMembership.objects.filter(
        project=project,
    ).select_related('user', 'assigned_by')
    return success({
        'project_id': project.pk,
        'owner': serialize_user(project.owner),
        'members': [_serialize_membership(item) for item in memberships],
    })


@api_endpoint(['POST'], json_body=True)
def project_add_member(request, project_id):
    project = _manager_project(request.user, project_id)
    if project is None:
        return failure('Project not found or access denied.', 404)
    data = request.api_data
    errors = _field_errors(data, {'user_id', 'username', 'role'})
    role = data.get('role', ProjectMembership.ROLE_MEMBER)
    if not isinstance(role, str) or role not in {
        ProjectMembership.ROLE_MANAGER,
        ProjectMembership.ROLE_MEMBER,
    }:
        errors['role'] = ['Invalid project role.']
    if errors:
        return failure('Project membership data is invalid.', 400, errors)
    target = _user_from_data(data)
    if target is None:
        return failure(
            'A valid user_id or username is required.',
            400,
            {'user': ['User not found.']},
        )
    try:
        membership = assign_project_member(
            project,
            request.user,
            target,
            role=data.get('role', ProjectMembership.ROLE_MEMBER),
        )
    except PermissionError as exc:
        return failure(str(exc), 403)
    return success(_serialize_membership(membership), status=201)


@api_endpoint(['DELETE'])
def project_remove_member(request, project_id, user_id):
    project = _manager_project(request.user, project_id)
    if project is None:
        return failure('Project not found or access denied.', 404)
    target = get_user_model()._default_manager.filter(pk=user_id).first()
    if target is None:
        return failure('User not found.', 404)
    try:
        remove_project_member(project, request.user, target)
    except PermissionError as exc:
        return failure(str(exc), 403)
    return success({'project_id': project.pk, 'removed_user_id': target.pk})


@api_endpoint(['POST'], json_body=True)
def project_add_gate(request, project_id):
    project = _manager_project(request.user, project_id)
    if project is None:
        return failure('Project not found or access denied.', 404)
    values, errors = _string_fields(
        request.api_data,
        ('name', 'exit_criteria'),
        required=('name',),
    )
    errors.update(_field_errors(request.api_data, {'name', 'exit_criteria', 'target_date'}))
    if errors:
        return failure('Gate data is invalid.', 400, errors)
    if not values['name']:
        return failure('Gate data is invalid.', 400, {'name': ['Cannot be empty.']})

    date_errors = {}
    target_date = _parse_iso_date(
        request.api_data.get('target_date'),
        'target_date',
        date_errors,
    )
    if date_errors:
        return failure('Gate data is invalid.', 400, date_errors)
    with transaction.atomic():
        locked_project = Project.objects.select_for_update().get(pk=project.pk)
        max_order = locked_project.gates.aggregate(max_order=Max('order'))['max_order'] or 0
        gate = StageGate.objects.create(
            project=locked_project,
            order=max_order + 1,
            name=values['name'],
            exit_criteria=values.get('exit_criteria', ''),
            target_date=target_date,
            is_unlocked=(max_order == 0),
            unlocked_at=timezone.now() if max_order == 0 else None,
        )
    return success(serialize_gate(gate), status=201)


@api_endpoint(['GET', 'POST'], json_body=True)
def project_add_sprint(request, project_id):
    if request.method == 'GET':
        project = _accessible_project(request.user, project_id)
        if project is None:
            return failure('Project not found.', 404)
        sprints = Sprint.objects.filter(project=project).order_by(
            '-is_active',
            'start_date',
            'name',
            'pk',
        )
        return success([
            {
                'id': sprint.pk,
                'project_id': sprint.project_id,
                'name': sprint.name,
                'goal': sprint.goal,
                'start_date': sprint.start_date.isoformat() if sprint.start_date else None,
                'end_date': sprint.end_date.isoformat() if sprint.end_date else None,
                'is_active': sprint.is_active,
            }
            for sprint in sprints
        ])

    project = _manager_project(request.user, project_id)
    if project is None:
        return failure('Project not found or access denied.', 404)
    values, errors = _string_fields(
        request.api_data,
        ('name', 'goal'),
        required=('name',),
    )
    errors.update(_field_errors(
        request.api_data,
        {'name', 'goal', 'start_date', 'end_date'},
    ))
    if errors:
        return failure('Sprint data is invalid.', 400, errors)
    if not values['name']:
        return failure('Sprint data is invalid.', 400, {'name': ['Cannot be empty.']})
    date_errors = {}
    start_date = _parse_iso_date(request.api_data.get('start_date'), 'start_date', date_errors)
    end_date = _parse_iso_date(request.api_data.get('end_date'), 'end_date', date_errors)
    if date_errors:
        return failure('Sprint data is invalid.', 400, date_errors)
    if start_date and end_date and end_date < start_date:
        return failure('Sprint data is invalid.', 400, {'end_date': ['Must be on or after start_date.']})

    sprint = Sprint.objects.create(
        project=project,
        name=values['name'],
        goal=values.get('goal', ''),
        start_date=start_date,
        end_date=end_date,
        is_active=False,
    )
    return success({
        'id': sprint.pk,
        'project_id': sprint.project_id,
        'name': sprint.name,
        'goal': sprint.goal,
        'start_date': sprint.start_date.isoformat() if sprint.start_date else None,
        'end_date': sprint.end_date.isoformat() if sprint.end_date else None,
        'is_active': sprint.is_active,
    }, status=201)


@api_endpoint(['GET'])
def project_board(request, project_id):
    project = _accessible_project(request.user, project_id)
    if project is None:
        return failure('Project not found.', 404)

    gates = list(
        StageGate.objects.filter(project=project)
        .annotate(
            task_count=Count('tasks', distinct=True),
            completed_count=Count(
                'tasks',
                filter=Q(tasks__status='COMPLETED'),
                distinct=True,
            ),
        )
        .order_by('order')
    )
    tasks = list(
        _task_queryset()
        .filter(project=project)
        .prefetch_related('links', 'comments')
        .order_by('gate__order', '-priority', 'created_at')
    )
    columns = [
        {'status': status, 'label': label, 'tasks': []}
        for status, label in DelegationTask.STATUS_CHOICES
    ]
    columns_by_status = {column['status']: column for column in columns}
    for task in tasks:
        column = columns_by_status.get(task.status)
        if column is not None:
            column['tasks'].append(serialize_task(task, include_counts=True))
    for column in columns:
        column['count'] = len(column['tasks'])
        column['effort_points'] = sum(
            item['effort_points'] for item in column['tasks']
        )
    return success({
        'project': {
            'id': project.pk,
            'name': project.name,
            'description': project.description,
        },
        'gates': [
            {
                **serialize_gate(gate),
                'exit_criteria': gate.exit_criteria,
                'task_count': gate.task_count,
                'completed_count': gate.completed_count,
                'dependencies': [],
            }
            for gate in gates
        ],
        'columns': columns,
    })


@api_endpoint(['GET'])
def pool(request):
    projects_qs = get_viewable_projects(request.user)
    project_id_raw = request.GET.get('project_id')
    if project_id_raw:
        project_id = _parse_positive_id(project_id_raw)
        if project_id is None:
            return failure('Invalid project id.', 400, {
                'project_id': ['Must be a positive integer.'],
            })
        if not projects_qs.filter(pk=project_id).exists():
            return failure('Project not found.', 404)
        projects_qs = projects_qs.filter(pk=project_id)
    tasks = _task_queryset().filter(
        project__in=projects_qs,
        gate__is_unlocked=True,
        status='OPEN',
        claimed_by__isnull=True,
    ).order_by('-priority', 'created_at')
    return success([serialize_task(task) for task in tasks])


def _visible_task(user, task_id, *, details=False):
    queryset = _task_queryset().filter(
        pk=task_id,
        project__in=get_viewable_projects(user),
    )
    if details:
        queryset = queryset.prefetch_related('links', 'comments__author')
    return queryset.first()


@api_endpoint(['GET'])
def task_detail(request, task_id):
    task = _visible_task(request.user, task_id, details=True)
    if task is None:
        return failure('Task not found.', 404)
    return success(serialize_task(task, include_details=True))


@api_endpoint(['POST'], json_body=True)
def project_create_task(request, project_id):
    project = _manager_project(request.user, project_id)
    if project is None:
        return failure('Project not found or access denied.', 404)
    data = request.api_data
    allowed = {
        'title',
        'description',
        'priority',
        'effort_points',
        'gate_id',
        'due_date',
        'target_release_date',
        'start_date',
        'is_multiclaimable',
    }
    errors = _field_errors(data, allowed)
    values, string_errors = _string_fields(
        data,
        ('title', 'description', 'priority'),
        required=('title',),
    )
    errors.update(string_errors)
    if 'title' in values and not values['title']:
        errors['title'] = ['Cannot be empty.']
    priority = values.get('priority', 'MED')
    if priority not in {value for value, _ in DelegationTask.PRIORITY_CHOICES}:
        errors['priority'] = ['Invalid task priority.']
    effort = data.get('effort_points', 3)
    if isinstance(effort, bool) or not isinstance(effort, int) or effort < 1:
        errors['effort_points'] = ['Must be a positive integer.']
    multiclaimable = data.get('is_multiclaimable', False)
    if not isinstance(multiclaimable, bool):
        errors['is_multiclaimable'] = ['Must be a boolean.']
    date_errors = {}
    start_date = _parse_iso_date(data.get('start_date'), 'start_date', date_errors)
    due_date = _parse_iso_date(data.get('due_date'), 'due_date', date_errors)
    target_release_date = _parse_iso_date(
        data.get('target_release_date'),
        'target_release_date',
        date_errors,
    )
    errors.update(date_errors)
    gate_id = data.get('gate_id')
    if gate_id is None:
        errors['gate_id'] = ['This field is required.']
        gate = None
    else:
        parsed_gate_id = _parse_positive_id(gate_id)
        gate = (
            StageGate.objects.filter(pk=parsed_gate_id, project=project).first()
            if parsed_gate_id is not None
            else None
        )
        if gate is None:
            errors['gate_id'] = ['Gate not found in this project.']
    if errors:
        return failure('Task data is invalid.', 400, errors)

    task = DelegationTask.objects.create(
        project=project,
        gate=gate,
        title=values['title'],
        description=values.get('description', ''),
        priority=priority,
        effort_points=effort,
        is_multiclaimable=multiclaimable,
        start_date=start_date,
        due_date=due_date,
        target_release_date=target_release_date,
        created_by=request.user,
        status='OPEN',
    )
    return success(serialize_task(task), status=201)


@api_endpoint(['PATCH', 'DELETE'], json_body=True)
def task_detail_mutation(request, task_id):
    task = _visible_task(request.user, task_id)
    if task is None:
        return failure('Task not found.', 404)
    if request.method == 'DELETE':
        if not can_manage_project(request.user, task.project):
            return failure('Only a Project Manager or Grove Admin can delete tasks.', 403)
        task.delete()
        return success({'deleted': True, 'task_id': task_id})

    data = request.api_data
    if task.claimed_by_id == request.user.pk and not can_manage_project(request.user, task.project):
        allowed = {'progress_notes'}
    elif can_manage_project(request.user, task.project):
        allowed = {
            'title',
            'description',
            'priority',
            'effort_points',
            'gate_id',
            'sprint_id',
            'due_date',
            'start_date',
            'target_release_date',
            'is_multiclaimable',
            'progress_notes',
        }
    else:
        return failure('Only the assigned worker or a Project Manager can update this task.', 403)
    errors = _field_errors(data, allowed)
    values, string_errors = _string_fields(
        data,
        ('title', 'description', 'progress_notes', 'priority'),
    )
    errors.update(string_errors)
    for field in ('title',):
        if field in values and not values[field]:
            errors[field] = ['Cannot be empty.']
    if 'priority' in values and values['priority'] not in {
        value for value, _ in DelegationTask.PRIORITY_CHOICES
    }:
        errors['priority'] = ['Invalid task priority.']
    if 'effort_points' in data:
        value = data['effort_points']
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            errors['effort_points'] = ['Must be a positive integer.']
        else:
            values['effort_points'] = value
    if 'is_multiclaimable' in data:
        if not isinstance(data['is_multiclaimable'], bool):
            errors['is_multiclaimable'] = ['Must be a boolean.']
        else:
            values['is_multiclaimable'] = data['is_multiclaimable']
    date_values = {}
    date_errors = {}
    for field in ('start_date', 'due_date', 'target_release_date'):
        if field in data:
            date_values[field] = _parse_iso_date(data[field], field, date_errors)
    values.update(date_values)
    errors.update(date_errors)
    if 'gate_id' in data:
        parsed_gate_id = _parse_positive_id(data['gate_id'])
        gate = (
            StageGate.objects.filter(
                pk=parsed_gate_id,
                project=task.project,
            ).first()
            if parsed_gate_id is not None
            else None
        )
        if gate is None:
            errors['gate_id'] = ['Gate not found in this project.']
        else:
            values['gate'] = gate
    if 'sprint_id' in data:
        sprint = None
        if data['sprint_id'] is not None:
            parsed_sprint_id = _parse_positive_id(data['sprint_id'])
            if parsed_sprint_id is not None:
                sprint = Sprint.objects.filter(
                    pk=parsed_sprint_id,
                    project=task.project,
                ).first()
            if sprint is None:
                errors['sprint_id'] = ['Sprint not found in this project.']
        values['sprint'] = sprint
    if errors:
        return failure('Task data is invalid.', 400, errors)

    update_fields = []
    for field, value in values.items():
        setattr(task, field, value)
        update_fields.append(
            {'gate': 'gate', 'sprint': 'sprint'}.get(field, field)
        )
    if update_fields:
        task.save(update_fields=update_fields)
    return success(serialize_task(task))


@api_endpoint(['POST'], json_body=True)
def task_claim(request, task_id):
    try:
        task = claim_task(request.user, task_id)
    except TaskWorkflowError as exc:
        return failure(exc.message, exc.status_code)
    return success(serialize_task(task))


@api_endpoint(['POST'], json_body=True)
def task_status(request, task_id):
    target_status = request.api_data.get('status')
    try:
        task = set_task_status(request.user, task_id, target_status)
    except TaskWorkflowError as exc:
        return failure(exc.message, exc.status_code)
    return success(serialize_task(task))


@api_endpoint(['POST'], json_body=True)
def gate_pass(request, gate_id):
    with transaction.atomic():
        gate = (
            StageGate.objects.select_for_update(of=('self',))
            .select_related('project')
            .filter(pk=gate_id)
            .first()
        )
        if gate is None:
            return failure('Gate not found.', 404)
        if not can_manage_project(request.user, gate.project):
            return failure('Only a Project Manager or Grove Admin can pass gates.', 403)
        if not gate.ready_to_pass:
            return failure(
                'All gate tasks must be completed before passing.',
                400,
                {
                    'completed': gate.completed_tasks,
                    'total': gate.total_tasks,
                },
            )
        gate.is_passed = True
        gate.save(update_fields=['is_passed'])
        next_gate = (
            StageGate.objects.select_for_update(of=('self',))
            .filter(project=gate.project, order__gt=gate.order)
            .order_by('order')
            .first()
        )
        if next_gate and not next_gate.is_unlocked:
            next_gate.is_unlocked = True
            next_gate.unlocked_at = timezone.now()
            next_gate.save(update_fields=['is_unlocked', 'unlocked_at'])
    return success({
        'gate': serialize_gate(gate),
        'next_gate_unlocked': serialize_gate(next_gate) if next_gate else None,
    })


@api_endpoint(['PATCH'], json_body=True)
def task_blocker(request, task_id):
    task = _visible_task(request.user, task_id)
    if task is None:
        return failure('Task not found.', 404)
    if not can_mutate_task(request.user, task):
        return failure('Only the assigned worker or a Project Manager can update blockers.', 403)
    data = request.api_data
    errors = _field_errors(data, {'is_blocked', 'blocker_note'})
    if not isinstance(data.get('is_blocked'), bool):
        errors['is_blocked'] = ['Must be a boolean.']
    note = data.get('blocker_note', '')
    if not isinstance(note, str):
        errors['blocker_note'] = ['Must be a string.']
    if errors:
        return failure('Blocker data is invalid.', 400, errors)
    task.is_blocked = data['is_blocked']
    task.blocker_note = note.strip() if task.is_blocked else ''
    task.save(update_fields=['is_blocked', 'blocker_note'])
    return success({
        'task_id': task.pk,
        'is_blocked': task.is_blocked,
        'blocker_note': task.blocker_note,
    })


@api_endpoint(['GET', 'POST'], json_body=True)
def task_comments(request, task_id):
    task = _visible_task(request.user, task_id)
    if task is None:
        return failure('Task not found.', 404)
    if request.method == 'GET':
        comments = TaskComment.objects.filter(task=task).select_related('author')
        return success([
            {
                'id': comment.pk,
                'author': serialize_user(comment.author),
                'body': comment.body,
                'created_at': comment.created_at.isoformat(),
            }
            for comment in comments
        ])
    body = request.api_data.get('body')
    if not isinstance(body, str) or not body.strip():
        return failure('Comment body is required.', 400, {'body': ['Cannot be empty.']})
    comment = TaskComment.objects.create(
        task=task,
        author=request.user,
        body=body.strip(),
    )
    return success({
        'id': comment.pk,
        'author': serialize_user(request.user),
        'body': comment.body,
        'created_at': comment.created_at.isoformat(),
    }, status=201)


@api_endpoint(['POST'], json_body=True)
def task_add_link(request, task_id):
    task = _visible_task(request.user, task_id)
    if task is None:
        return failure('Task not found.', 404)
    if not can_mutate_task(request.user, task):
        return failure('Only the assigned worker or a Project Manager can edit links.', 403)
    data = request.api_data
    values, errors = _string_fields(
        data,
        ('url', 'title'),
        required=('url',),
    )
    errors.update(_field_errors(data, {'url', 'title'}))
    url = values.get('url', '')
    if url and not url.lower().startswith(('http://', 'https://')):
        url = f'https://{url}'
    if url:
        try:
            URLValidator()(url)
        except ValidationError:
            errors['url'] = ['Enter a valid URL.']
    if errors:
        return failure('Link data is invalid.', 400, errors)
    link = TaskLink.objects.create(
        task=task,
        url=url,
        title=values.get('title', ''),
    )
    return success({
        'id': link.pk,
        'url': link.url,
        'title': link.display_title,
    }, status=201)


@api_endpoint(['DELETE'])
def task_delete_link(request, task_id, link_id):
    task = _visible_task(request.user, task_id)
    if task is None:
        return failure('Task not found.', 404)
    if not can_mutate_task(request.user, task):
        return failure('Only the assigned worker or a Project Manager can edit links.', 403)
    link = TaskLink.objects.filter(pk=link_id, task=task).first()
    if link is None:
        return failure('Link not found.', 404)
    link.delete()
    return success({'deleted': True, 'link_id': link_id})


@api_endpoint(['GET'])
def schedule(request):
    today = timezone.localdate()
    start_raw = request.GET.get('start')
    end_raw = request.GET.get('end')
    date_errors = {}
    start = _parse_iso_date(start_raw, 'start', date_errors)
    end = _parse_iso_date(end_raw, 'end', date_errors)
    if request.GET.get('start') and start is None:
        return failure('Invalid date range.', 400, {'start': ['Use YYYY-MM-DD.']})
    if request.GET.get('end') and end is None:
        return failure('Invalid date range.', 400, {'end': ['Use YYYY-MM-DD.']})
    if start is None and end is None:
        start = today.replace(day=1)
        end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    elif start is None:
        start = end - timedelta(days=30)
    elif end is None:
        end = start + timedelta(days=30)
    if end < start:
        return failure('Invalid date range.', 400, {'end': ['Must be on or after start.']})

    projects_qs = get_viewable_projects(request.user)
    project_id_raw = request.GET.get('project_id')
    if project_id_raw:
        project_id = _parse_positive_id(project_id_raw)
        if project_id is None:
            return failure('Invalid project id.', 400, {
                'project_id': ['Must be a positive integer.'],
            })
        project = projects_qs.filter(pk=project_id).first()
        if project is None:
            return failure('Project not found.', 404)
        projects_qs = projects_qs.filter(pk=project.pk)

    date_range = Q(due_date__range=(start, end)) | Q(
        target_release_date__range=(start, end)
    ) | Q(start_date__range=(start, end))
    tasks = _task_queryset().filter(
        project__in=projects_qs,
    ).filter(date_range).order_by('due_date', 'target_release_date', 'start_date')
    return success({
        'start': start.isoformat(),
        'end': end.isoformat(),
        'tasks': [serialize_task(task) for task in tasks],
    })


def api_not_found(request, *args, **kwargs):
    return failure('API endpoint not found.', 404)
