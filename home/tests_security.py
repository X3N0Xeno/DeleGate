import hashlib
import secrets
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from home.models import (
    APIToken,
    DelegationTask,
    Grove,
    Project,
    ProjectMembership,
    StageGate,
    TaskLink,
)


class APIAuthenticationTests(TestCase):
    def setUp(self):
        self.worker = User.objects.create_user(username='api-worker', password='worker-pass')
        self.manager = User.objects.create_user(username='api-manager', password='manager-pass')
        self.grove = Grove.objects.create(name='API Grove', created_by=self.manager)
        self.project = Project.objects.create(
            grove=self.grove,
            name='API Project',
            owner=self.manager,
        )
        ProjectMembership.objects.create(
            project=self.project,
            user=self.worker,
            role=ProjectMembership.ROLE_MEMBER,
        )
        ProjectMembership.objects.create(
            project=self.project,
            user=self.manager,
            role=ProjectMembership.ROLE_MANAGER,
        )
        self.gate = StageGate.objects.create(
            project=self.project,
            order=1,
            name='Gate 1',
            is_unlocked=True,
        )
        self.task = DelegationTask.objects.create(
            project=self.project,
            gate=self.gate,
            created_by=self.manager,
            title='API task',
        )
        self.pool_url = reverse('api_pool_tasks')
        self.mine_url = reverse('api_mine_task', kwargs={'task_id': self.task.pk})
        self.pass_gate_url = reverse('api_pass_gate', kwargs={'gate_id': self.gate.pk})

    def create_token(self, user, *, is_active=True):
        raw_token = secrets.token_urlsafe(32)
        token = APIToken.objects.create(
            user=user,
            name='test token',
            token_hash=hashlib.sha256(raw_token.encode('utf-8')).hexdigest(),
            is_active=is_active,
        )
        return raw_token, token

    def test_x_user_header_does_not_authenticate(self):
        response = self.client.get(self.pool_url, HTTP_X_USER=self.worker.username)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['message'], 'Authentication required.')

    def test_invalid_or_inactive_bearer_does_not_fall_back_to_session(self):
        inactive_token, _ = self.create_token(self.worker, is_active=False)
        self.client.force_login(self.worker)

        for token in ('not-a-real-token', inactive_token):
            with self.subTest(token_active=token == inactive_token):
                response = self.client.get(
                    self.pool_url,
                    HTTP_AUTHORIZATION=f'Bearer {token}',
                )
                self.assertEqual(response.status_code, 401)

    def test_valid_bearer_authenticates_pool(self):
        raw_token, token = self.create_token(self.worker)

        response = self.client.get(
            self.pool_url,
            HTTP_AUTHORIZATION=f'Bearer {raw_token}',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['project'], self.project.name)
        token.refresh_from_db()
        self.assertIsNotNone(token.last_used_at)

    def test_valid_bearer_authenticates_mine_task(self):
        raw_token, _ = self.create_token(self.worker)

        response = self.client.post(
            self.mine_url,
            HTTP_AUTHORIZATION=f'Bearer {raw_token}',
        )

        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.claimed_by, self.worker)

    def test_valid_bearer_authenticates_pass_gate(self):
        raw_token, _ = self.create_token(self.manager)
        self.task.status = 'COMPLETED'
        self.task.save(update_fields=['status'])

        response = self.client.post(
            self.pass_gate_url,
            HTTP_AUTHORIZATION=f'Bearer {raw_token}',
        )

        self.assertEqual(response.status_code, 200)
        self.gate.refresh_from_db()
        self.assertTrue(self.gate.is_passed)

    def test_anonymous_session_gets_json_401(self):
        get_response = self.client.get(self.pool_url)
        post_response = self.client.post(self.mine_url)

        self.assertEqual(get_response.status_code, 401)
        self.assertEqual(post_response.status_code, 401)
        self.assertEqual(get_response['Content-Type'], 'application/json')
        self.assertEqual(post_response['Content-Type'], 'application/json')

    def test_session_post_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.worker)

        response = csrf_client.post(self.mine_url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['message'], 'CSRF verification failed.')

    def test_token_creation_command_prints_raw_value_and_stores_only_hash(self):
        output = StringIO()

        call_command(
            'create_api_token',
            self.worker.username,
            stdout=output,
        )

        raw_token = output.getvalue().strip()
        token = APIToken.objects.get(user=self.worker)
        self.assertTrue(raw_token)
        self.assertEqual(
            token.token_hash,
            hashlib.sha256(raw_token.encode('utf-8')).hexdigest(),
        )
        self.assertNotEqual(token.token_hash, raw_token)


class TaskMutationAuthorizationTests(TestCase):
    def setUp(self):
        self.worker = User.objects.create_user(username='assigned-worker')
        self.member = User.objects.create_user(username='other-member')
        self.manager = User.objects.create_user(username='project-manager')
        self.grove = Grove.objects.create(name='Task Grove', created_by=self.manager)
        self.project = Project.objects.create(
            grove=self.grove,
            name='Task Project',
            owner=self.manager,
        )
        for user, role in (
            (self.worker, ProjectMembership.ROLE_MEMBER),
            (self.member, ProjectMembership.ROLE_MEMBER),
            (self.manager, ProjectMembership.ROLE_MANAGER),
        ):
            ProjectMembership.objects.create(
                project=self.project,
                user=user,
                role=role,
            )
        self.gate = StageGate.objects.create(
            project=self.project,
            order=1,
            name='Gate 1',
            is_unlocked=True,
        )
        self.task = DelegationTask.objects.create(
            project=self.project,
            gate=self.gate,
            created_by=self.manager,
            claimed_by=self.worker,
            status='CLAIMED',
            title='Assigned task',
        )
        self.link = TaskLink.objects.create(
            task=self.task,
            url='https://example.test/task',
            title='Task reference',
        )

    def test_non_owner_member_cannot_quick_update_task(self):
        self.client.force_login(self.member)

        response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'IN_PROGRESS'},
        )

        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'CLAIMED')

    def test_non_owner_member_cannot_toggle_blocker(self):
        self.client.force_login(self.member)

        response = self.client.post(
            reverse('task_toggle_blocker', kwargs={'pk': self.task.pk}),
            {'blocker_note': 'blocked'},
        )

        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertFalse(self.task.is_blocked)

    def test_non_owner_member_cannot_delete_task_link(self):
        self.client.force_login(self.member)

        response = self.client.post(
            reverse('task_delete_link', kwargs={'link_pk': self.link.pk}),
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(TaskLink.objects.filter(pk=self.link.pk).exists())

    def test_project_member_can_comment_but_cannot_add_links(self):
        self.client.force_login(self.member)

        comment_response = self.client.post(
            reverse('task_add_comment', kwargs={'pk': self.task.pk}),
            {'body': 'Project collaboration comment'},
        )
        link_response = self.client.post(
            reverse('task_add_link', kwargs={'pk': self.task.pk}),
            {'url': 'https://example.test/unauthorized'},
        )

        self.assertEqual(comment_response.status_code, 302)
        self.assertEqual(link_response.status_code, 403)
        self.assertEqual(self.task.comments.count(), 1)
        self.assertEqual(self.task.links.count(), 1)

    def test_gate_locked_task_cannot_be_activated(self):
        self.client.force_login(self.worker)
        self.gate.is_unlocked = False
        self.gate.save(update_fields=['is_unlocked'])

        response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'IN_PROGRESS'},
        )

        self.assertEqual(response.status_code, 400)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'CLAIMED')

    def test_quick_status_enforces_single_active_task_limit(self):
        DelegationTask.objects.create(
            project=self.project,
            gate=self.gate,
            claimed_by=self.worker,
            status='IN_PROGRESS',
            title='Other active task',
        )
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'IN_PROGRESS'},
        )

        self.assertEqual(response.status_code, 409)

    def test_task_owner_can_update_task_and_blocker(self):
        self.client.force_login(self.worker)

        status_response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'IN_PROGRESS'},
        )
        blocker_response = self.client.post(
            reverse('task_toggle_blocker', kwargs={'pk': self.task.pk}),
            {'blocker_note': 'Waiting on dependency'},
        )

        self.assertEqual(status_response.status_code, 302)
        self.assertEqual(blocker_response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'IN_PROGRESS')
        self.assertTrue(self.task.is_blocked)

    def test_authorized_manager_can_complete_and_delete_link(self):
        self.task.status = 'IN_REVIEW'
        self.task.save(update_fields=['status'])
        self.client.force_login(self.manager)

        status_response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'COMPLETED'},
        )
        link_response = self.client.post(
            reverse('task_delete_link', kwargs={'link_pk': self.link.pk}),
        )

        self.assertEqual(status_response.status_code, 302)
        self.assertEqual(link_response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'COMPLETED')
        self.assertFalse(TaskLink.objects.filter(pk=self.link.pk).exists())

    def test_manager_cannot_complete_task_before_review(self):
        self.client.force_login(self.manager)

        quick_status_response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'COMPLETED'},
        )
        review_response = self.client.post(
            reverse('task_manager_review', kwargs={'pk': self.task.pk}),
            {'review_action': 'approve'},
        )

        self.assertEqual(quick_status_response.status_code, 400)
        self.assertEqual(review_response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'CLAIMED')

    def test_quick_status_returns_400_for_unknown_status(self):
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('task_quick_status', kwargs={'pk': self.task.pk}),
            {'status': 'NOT_A_STATUS'},
        )

        self.assertEqual(response.status_code, 400)
