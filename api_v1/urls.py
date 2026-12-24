from django.urls import path

from . import views

app_name = 'api_v1'

urlpatterns = [
    path('auth/me/', views.auth_me, name='auth_me'),
    path('auth/login/', views.auth_login, name='auth_login'),
    path('auth/logout/', views.auth_logout, name='auth_logout'),
    path('auth/register/', views.auth_register, name='auth_register'),
    path('profile/', views.profile, name='profile'),
    path('settings/', views.settings, name='settings'),
    path('settings/theme/', views.settings_theme, name='settings_theme'),
    path('settings/password/', views.settings_password, name='settings_password'),
    path('groves/', views.groves, name='groves'),
    path('groves/<int:grove_id>/members/', views.grove_members, name='grove_members'),
    path('projects/', views.projects, name='projects'),
    path('projects/<int:project_id>/', views.project_detail, name='project_detail'),
    path('projects/<int:project_id>/members/', views.project_members, name='project_members'),
    path(
        'projects/<int:project_id>/members/<int:user_id>/',
        views.project_remove_member,
        name='project_remove_member',
    ),
    path('projects/<int:project_id>/members/add/', views.project_add_member, name='project_add_member'),
    path('projects/<int:project_id>/gates/', views.project_add_gate, name='project_add_gate'),
    path('projects/<int:project_id>/sprints/', views.project_add_sprint, name='project_add_sprint'),
    path('projects/<int:project_id>/board/', views.project_board, name='project_board'),
    path('projects/<int:project_id>/tasks/', views.project_create_task, name='project_create_task'),
    path('pool/', views.pool, name='pool'),
    path('schedule/', views.schedule, name='schedule'),
    path('tasks/<int:task_id>/', views.task_detail, name='task_detail'),
    path('tasks/<int:task_id>/edit/', views.task_detail_mutation, name='task_detail_mutation'),
    path('tasks/<int:task_id>/claim/', views.task_claim, name='task_claim'),
    path('tasks/<int:task_id>/status/', views.task_status, name='task_status'),
    path('tasks/<int:task_id>/blocker/', views.task_blocker, name='task_blocker'),
    path('tasks/<int:task_id>/comments/', views.task_comments, name='task_comments'),
    path('tasks/<int:task_id>/links/', views.task_add_link, name='task_add_link'),
    path(
        'tasks/<int:task_id>/links/<int:link_id>/',
        views.task_delete_link,
        name='task_delete_link',
    ),
    path('gates/<int:gate_id>/pass/', views.gate_pass, name='gate_pass'),
    path('', views.api_not_found, name='api_root'),
    path('<path:unknown>', views.api_not_found, name='api_not_found'),
]
