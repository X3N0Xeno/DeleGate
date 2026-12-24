import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from home.models import (
    DelegationTask,
    Grove,
    Project,
    ProjectMembership,
    StageGate,
    Sprint,
    TaskLink,
)
from user_profile.models import Profile
from user_settings.models import UserSettings


class APIv1Tests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username='svelte-manager',
            password='Manager-Canopy-52!',
        )
        self.worker = User.objects.create_user(
            username='svelte-worker',
            password='Worker-Canopy-52!',
        )
        self.member = User.objects.create_user(username='svelte-member')
        self.other_user = User.objects.create_user(
            username='other-project-owner',
            password='Other-Canopy-52!',
        )

        self.grove = Grove.objects.create(
            name='Primary Grove',
            created_by=self.manager,
        )
        self.project = Project.objects.create(
            grove=self.grove,
            name='Primary Project',
            owner=self.manager,
        )
        ProjectMembership.objects.create(
            project=self.project,
            user=self.manager,
            role=ProjectMembership.ROLE_MANAGER,
        )
        ProjectMembership.objects.create(
            project=self.project,
            user=self.worker,
            role=ProjectMembership.ROLE_MEMBER,
        )
        ProjectMembership.objects.create(
            project=self.project,
            user=self.member,
            role=ProjectMembership.ROLE_MEMBER,
        )
        self.gate = StageGate.objects.create(
            project=self.project,
            order=1,
            name='Initial Gate',
            is_unlocked=True,
        )
        self.task = DelegationTask.objects.create(
            project=self.project,
            gate=self.gate,
            created_by=self.manager,
            title='First task',
            due_date=timezone.localdate() + timedelta(days=3),
        )

        self.other_grove = Grove.objects.create(
            name='Private Grove',
            created_by=self.other_user,
        )
        self.other_project = Project.objects.create(
            grove=self.other_grove,
            name='Private Project',
            owner=self.other_user,
        )
        ProjectMembership.objects.create(
            project=self.other_project,
            user=self.other_user,
            role=ProjectMembership.ROLE_MANAGER,
        )
        self.other_gate = StageGate.objects.create(
            project=self.other_project,
            order=1,
            name='Private Gate',
            is_unlocked=True,
        )
        self.other_task = DelegationTask.objects.create(
            project=self.other_project,
            gate=self.other_gate,
            created_by=self.other_user,
            title='Private task',
        )

        self.client.force_login(self.worker)
        self.api = 'api_v1'

    def url(self, name, **kwargs):
        return reverse(f'{self.api}:{name}', kwargs=kwargs or None)

    def json_request(self, method, url, data=None, *, client=None, headers=None):
        client = client or self.client
        return client.generic(
            method,
            url,
            data='' if data is None else json.dumps(data),
            content_type='application/json',
            **(headers or {}),
        )

    def test_auth_me_issues_csrf_cookie_and_reports_anonymous_state(self):
        client = Client()

        response = client.get(self.url('auth_me'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'ok': True,
            'data': {'authenticated': False},
        })
        self.assertIn('csrftoken', response.cookies)

    def test_login_logout_and_registration_use_session_auth(self):
        client = Client(enforce_csrf_checks=True)
        bootstrap = client.get(self.url('auth_me'))
        csrf = bootstrap.cookies['csrftoken'].value

        login_response = self.json_request(
            'POST',
            self.url('auth_login'),
            {'username': self.worker.username, 'password': 'Worker-Canopy-52!'},
            client=client,
            headers={'HTTP_X_CSRFTOKEN': csrf},
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertTrue(login_response.json()['data']['authenticated'])
        self.assertEqual(client.get(self.url('profile')).status_code, 200)

        csrf = client.cookies['csrftoken'].value
        logout_response = self.json_request(
            'POST',
            self.url('auth_logout'),
            client=client,
            headers={'HTTP_X_CSRFTOKEN': csrf},
        )
        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(logout_response.json()['data']['authenticated'], False)

        registration_client = Client(enforce_csrf_checks=True)
        bootstrap = registration_client.get(self.url('auth_me'))
        registration_response = self.json_request(
            'POST',
            self.url('auth_register'),
            {
                'username': 'svelte-new-user',
                'password1': 'N7$Qr4!vL8@pK2#x',
                'password2': 'N7$Qr4!vL8@pK2#x',
            },
            client=registration_client,
            headers={
                'HTTP_X_CSRFTOKEN': bootstrap.cookies['csrftoken'].value,
            },
        )
        self.assertEqual(
            registration_response.status_code,
            201,
            registration_response.json(),
        )
        self.assertTrue(registration_response.json()['data']['authenticated'])
        self.assertTrue(User.objects.filter(username='svelte-new-user').exists())

    def test_anonymous_protected_requests_are_json_401(self):
        client = Client()

        response = client.get(self.url('settings'))
        unsafe_response = self.json_request(
            'POST',
            self.url('settings_theme'),
            {'theme': 'mist'},
            client=Client(enforce_csrf_checks=True),
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(unsafe_response.status_code, 401)
        self.assertEqual(response['Content-Type'], 'application/json')
        self.assertEqual(response.json()['ok'], False)

    def test_unsafe_session_requests_without_csrf_are_json_403(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.worker)
        client.get(self.url('auth_me'))

        theme_response = self.json_request(
            'POST',
            self.url('settings_theme'),
            {'theme': 'mist'},
            client=client,
        )
        profile_response = self.json_request(
            'PATCH',
            self.url('profile'),
            {'bio': 'Updated bio'},
            client=client,
        )

        self.assertEqual(theme_response.status_code, 403)
        self.assertEqual(profile_response.status_code, 403)
        self.assertEqual(theme_response['Content-Type'], 'application/json')

    def test_invalid_json_and_wrong_method_return_json_errors(self):
        invalid_json = self.client.generic(
            'POST',
            self.url('auth_login'),
            data='{invalid',
            content_type='application/json',
        )
        wrong_method = self.client.get(self.url('auth_login'))

        self.assertEqual(invalid_json.status_code, 400)
        self.assertEqual(invalid_json.json()['ok'], False)
        self.assertEqual(wrong_method.status_code, 405)
        self.assertEqual(wrong_method.json()['ok'], False)

    def test_profile_patch_only_updates_existing_editable_fields(self):
        response = self.json_request(
            'PATCH',
            self.url('profile'),
            {
                'first_name': 'Svelte',
                'role_title': 'Frontend engineer',
                'department': 'Product',
                'bio': 'Builds interfaces',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.worker.refresh_from_db()
        profile = Profile.objects.get(user=self.worker)
        self.assertEqual(self.worker.first_name, 'Svelte')
        self.assertEqual(profile.role_title, 'Frontend engineer')
        self.assertEqual(profile.department, 'Product')
        self.assertEqual(profile.bio, 'Builds interfaces')

    def test_settings_patch_preserves_omitted_values_and_syncs_session(self):
        settings_obj = UserSettings.objects.create(
            user=self.worker,
            default_priority='CRIT',
            email_notifications=True,
            weekly_digest=True,
            theme='terrace',
        )
        session = self.client.session
        session['dg_prefs'] = {'theme': 'mist', 'compact_view': False}
        session.save()

        response = self.json_request(
            'PATCH',
            self.url('settings'),
            {'compact_view': True},
        )

        self.assertEqual(response.status_code, 200)
        settings_obj.refresh_from_db()
        self.assertEqual(settings_obj.default_priority, 'CRIT')
        self.assertTrue(settings_obj.email_notifications)
        self.assertTrue(settings_obj.weekly_digest)
        self.assertTrue(settings_obj.compact_view)
        self.assertEqual(self.client.session['dg_prefs'], {
            'theme': 'mist',
            'compact_view': True,
        })

    def test_settings_reject_invalid_priority_and_theme(self):
        invalid_priority = self.json_request(
            'PATCH',
            self.url('settings'),
            {'default_priority': 'INVALID'},
        )
        invalid_theme = self.json_request(
            'POST',
            self.url('settings_theme'),
            {'theme': 'unknown'},
        )

        self.assertEqual(invalid_priority.status_code, 400)
        self.assertEqual(invalid_theme.status_code, 400)
        self.assertIn('default_priority', invalid_priority.json()['errors'])
        self.assertIn('theme', invalid_theme.json()['errors'])

    def test_theme_update_and_password_validation_share_legacy_rules(self):
        session = self.client.session
        session['dg_prefs'] = {'theme': 'terrace'}
        session.save()
        theme_response = self.json_request(
            'POST',
            self.url('settings_theme'),
            {'theme': 'mist'},
        )
        settings_obj = UserSettings.objects.get(user=self.worker)
        self.assertEqual(theme_response.status_code, 200)
        self.assertEqual(settings_obj.theme, 'mist')
        self.assertEqual(self.client.session['dg_prefs']['theme'], 'mist')

        invalid_password = self.json_request(
            'POST',
            self.url('settings_password'),
            {
                'current_password': 'Worker-Canopy-52!',
                'new_password': '12345678',
                'confirm_password': '12345678',
            },
        )
        self.assertEqual(invalid_password.status_code, 400)
        self.assertIn('password', invalid_password.json()['errors'])

        new_password = 'Svelte-Frontend-74!'
        valid_password = self.json_request(
            'POST',
            self.url('settings_password'),
            {
                'current_password': 'Worker-Canopy-52!',
                'new_password': new_password,
                'confirm_password': new_password,
            },
        )
        self.worker.refresh_from_db()
        self.assertEqual(valid_password.status_code, 200)
        self.assertTrue(self.worker.check_password(new_password))
        self.assertEqual(
            self.client.session['_auth_user_hash'],
            self.worker.get_session_auth_hash(),
        )

    def test_project_list_and_detail_are_scoped_by_membership_or_ownership(self):
        project_list = self.client.get(self.url('projects'))
        private_detail = self.client.get(
            self.url('project_detail', project_id=self.other_project.pk)
        )
        owner_client = Client()
        owner_client.force_login(self.other_user)
        owner_detail = owner_client.get(
            self.url('project_detail', project_id=self.other_project.pk)
        )

        self.assertEqual(project_list.status_code, 200)
        self.assertEqual(
            [item['id'] for item in project_list.json()['data']],
            [self.project.pk],
        )
        self.assertEqual(private_detail.status_code, 404)
        self.assertEqual(owner_detail.status_code, 200)

    def test_grove_membership_list_is_scoped_to_accessible_groves(self):
        visible = self.client.get(self.url('grove_members', grove_id=self.grove.pk))
        hidden = self.client.get(
            self.url('grove_members', grove_id=self.other_grove.pk)
        )

        self.assertEqual(visible.status_code, 200)
        self.assertEqual(visible.json()['data']['grove_id'], self.grove.pk)
        self.assertEqual(hidden.status_code, 404)

    def test_project_b_board_tasks_and_schedule_are_not_visible(self):
        board = self.client.get(
            self.url('project_board', project_id=self.other_project.pk)
        )
        task = self.client.get(
            self.url('task_detail', task_id=self.other_task.pk)
        )
        schedule = self.client.get(
            self.url('schedule'),
            {'project_id': self.other_project.pk},
        )

        self.assertEqual(board.status_code, 404)
        self.assertEqual(task.status_code, 404)
        self.assertEqual(schedule.status_code, 404)
        self.assertEqual(board.json()['ok'], False)

    def test_invalid_schedule_filter_returns_json_validation_error(self):
        response = self.client.get(self.url('schedule'), {'project_id': 'not-an-id'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['ok'], False)

    def test_pool_only_returns_open_tasks_from_accessible_projects(self):
        self.other_task.due_date = timezone.localdate() + timedelta(days=2)
        self.other_task.save(update_fields=['due_date'])

        response = self.client.get(self.url('pool'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([task['id'] for task in response.json()['data']], [self.task.pk])

    def test_claim_and_status_enforce_gate_active_and_review_rules(self):
        self.gate.is_unlocked = False
        self.gate.save(update_fields=['is_unlocked'])
        locked_response = self.json_request(
            'POST',
            self.url('task_claim', task_id=self.task.pk),
        )
        self.assertEqual(locked_response.status_code, 400)

        self.gate.is_unlocked = True
        self.gate.save(update_fields=['is_unlocked'])
        DelegationTask.objects.create(
            project=self.project,
            gate=self.gate,
            claimed_by=self.worker,
            status='IN_PROGRESS',
            title='Already active',
        )
        active_response = self.json_request(
            'POST',
            self.url('task_claim', task_id=self.task.pk),
        )
        self.assertEqual(active_response.status_code, 409)

        manager_client = Client()
        manager_client.force_login(self.manager)
        premature_completion = self.json_request(
            'POST',
            self.url('task_status', task_id=self.task.pk),
            {'status': 'COMPLETED'},
            client=manager_client,
        )
        self.assertEqual(premature_completion.status_code, 400)

        invalid_status = self.json_request(
            'POST',
            self.url('task_status', task_id=self.task.pk),
            {'status': []},
            client=manager_client,
        )
        self.assertEqual(invalid_status.status_code, 400)

    def test_manager_can_pass_a_ready_gate_and_unlock_the_next_gate(self):
        next_gate = StageGate.objects.create(
            project=self.project,
            order=2,
            name='Second Gate',
            is_unlocked=False,
        )
        self.task.status = 'COMPLETED'
        self.task.save(update_fields=['status'])
        manager_client = Client()
        manager_client.force_login(self.manager)

        response = self.json_request(
            'POST',
            self.url('gate_pass', gate_id=self.gate.pk),
            client=manager_client,
        )

        self.assertEqual(response.status_code, 200)
        self.gate.refresh_from_db()
        next_gate.refresh_from_db()
        self.assertTrue(self.gate.is_passed)
        self.assertTrue(next_gate.is_unlocked)

    def test_task_status_and_link_deletion_reject_other_project_members(self):
        self.task.claimed_by = self.worker
        self.task.status = 'IN_PROGRESS'
        self.task.save(update_fields=['claimed_by', 'status'])
        link = TaskLink.objects.create(task=self.task, url='https://example.test/owned')
        member_client = Client()
        member_client.force_login(self.member)

        status_response = self.json_request(
            'POST',
            self.url('task_status', task_id=self.task.pk),
            {'status': 'COMPLETED'},
            client=member_client,
        )
        delete_response = member_client.delete(
            self.url(
                'task_delete_link',
                task_id=self.task.pk,
                link_id=link.pk,
            )
        )

        self.assertEqual(status_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)

    def test_task_owner_and_manager_can_transition_after_review(self):
        self.task.claimed_by = self.worker
        self.task.status = 'IN_REVIEW'
        self.task.save(update_fields=['claimed_by', 'status'])

        manager_client = Client()
        manager_client.force_login(self.manager)
        response = self.json_request(
            'POST',
            self.url('task_status', task_id=self.task.pk),
            {'status': 'COMPLETED'},
            client=manager_client,
        )

        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'COMPLETED')

    def test_assigned_worker_can_claim_and_start_a_task(self):
        claim_response = self.json_request(
            'POST',
            self.url('task_claim', task_id=self.task.pk),
        )
        status_response = self.json_request(
            'POST',
            self.url('task_status', task_id=self.task.pk),
            {'status': 'IN_PROGRESS'},
        )

        self.assertEqual(claim_response.status_code, 200)
        self.assertEqual(status_response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.claimed_by, self.worker)
        self.assertEqual(self.task.status, 'IN_PROGRESS')

    def test_blockers_and_links_are_owner_or_manager_only_but_members_can_comment(self):
        self.task.claimed_by = self.worker
        self.task.status = 'CLAIMED'
        self.task.save(update_fields=['claimed_by', 'status'])
        link = TaskLink.objects.create(
            task=self.task,
            url='https://example.test/attached',
        )

        blocker = self.json_request(
            'PATCH',
            self.url('task_blocker', task_id=self.task.pk),
            {'is_blocked': True, 'blocker_note': 'Waiting'},
        )
        add_link = self.json_request(
            'POST',
            self.url('task_add_link', task_id=self.task.pk),
            {'url': 'https://example.test/new'},
        )
        delete_link = self.client.delete(
            self.url(
                'task_delete_link',
                task_id=self.task.pk,
                link_id=link.pk,
            )
        )
        comment = self.json_request(
            'POST',
            self.url('task_comments', task_id=self.task.pk),
            {'body': 'Team update'},
        )

        member_client = Client()
        member_client.force_login(self.member)
        denied_blocker = self.json_request(
            'PATCH',
            self.url('task_blocker', task_id=self.task.pk),
            {'is_blocked': True},
            client=member_client,
        )
        denied_link = self.json_request(
            'POST',
            self.url('task_add_link', task_id=self.task.pk),
            {'url': 'https://example.test/denied'},
            client=member_client,
        )
        member_comment = self.json_request(
            'POST',
            self.url('task_comments', task_id=self.task.pk),
            {'body': 'Another project member comment'},
            client=member_client,
        )

        self.assertEqual(blocker.status_code, 200)
        self.assertEqual(add_link.status_code, 201)
        self.assertEqual(delete_link.status_code, 200)
        self.assertEqual(comment.status_code, 201)
        self.assertEqual(denied_blocker.status_code, 403)
        self.assertEqual(denied_link.status_code, 403)
        self.assertEqual(member_comment.status_code, 201)

    def _count_queries(self, url):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(queries)

    def test_board_and_schedule_query_counts_do_not_grow_with_task_count(self):
        board_url = self.url('project_board', project_id=self.project.pk)
        schedule_url = self.url(
            'schedule',
            # Query strings are appended below so both paths use same scope.
        )
        schedule_url = f'{schedule_url}?project_id={self.project.pk}'
        board_small = self._count_queries(board_url)
        schedule_small = self._count_queries(schedule_url)

        DelegationTask.objects.bulk_create([
            DelegationTask(
                project=self.project,
                gate=self.gate,
                created_by=self.manager,
                title=f'Performance task {index}',
                due_date=timezone.localdate() + timedelta(days=5),
            )
            for index in range(12)
        ])

        board_large = self._count_queries(board_url)
        schedule_large = self._count_queries(schedule_url)
        self.assertEqual(board_small, board_large)
        self.assertEqual(schedule_small, schedule_large)
        self.assertLessEqual(board_large, 12)
        self.assertLessEqual(schedule_large, 12)

    def test_board_gate_includes_exit_criteria(self):
        self.gate.exit_criteria = 'All milestones are complete.'
        self.gate.save(update_fields=['exit_criteria'])

        response = self.client.get(
            self.url('project_board', project_id=self.project.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()['data']['gates'][0]['exit_criteria'],
            'All milestones are complete.',
        )

    def test_project_sprints_are_listed_for_members_and_hidden_from_outsiders(self):
        later = Sprint.objects.create(
            project=self.project,
            name='Later sprint',
            start_date=timezone.localdate() + timedelta(days=14),
            is_active=False,
        )
        active = Sprint.objects.create(
            project=self.project,
            name='Current sprint',
            start_date=timezone.localdate(),
            is_active=True,
        )

        response = self.client.get(
            self.url('project_add_sprint', project_id=self.project.pk),
        )
        outsider_client = Client()
        outsider_client.force_login(self.other_user)
        outsider_response = outsider_client.get(
            self.url('project_add_sprint', project_id=self.project.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'ok': True,
            'data': [
                {
                    'id': active.pk,
                    'project_id': self.project.pk,
                    'name': 'Current sprint',
                    'goal': '',
                    'start_date': active.start_date.isoformat(),
                    'end_date': None,
                    'is_active': True,
                },
                {
                    'id': later.pk,
                    'project_id': self.project.pk,
                    'name': 'Later sprint',
                    'goal': '',
                    'start_date': later.start_date.isoformat(),
                    'end_date': None,
                    'is_active': False,
                },
            ],
        })
        self.assertEqual(outsider_response.status_code, 404)
        self.assertEqual(outsider_response.json(), {
            'ok': False,
            'error': 'Project not found.',
        })
