from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from .models import UserSettings


class UserSettingsViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='settings-user',
            email='settings-user@example.com',
            password='Original-Harbor-29',
        )
        self.settings_obj = UserSettings.objects.create(user=self.user)
        self.settings_url = reverse('user_settings:settings')
        self.theme_url = reverse('user_settings:set_theme')
        self.client.force_login(self.user)

    def message_texts(self, response):
        return [str(message) for message in get_messages(response.wsgi_request)]

    def set_session_prefs(self, prefs):
        session = self.client.session
        session['dg_prefs'] = prefs
        session.save()

    def test_set_theme_requires_authentication_with_json_401(self):
        self.client.logout()

        response = self.client.post(self.theme_url, {'theme': 'mist'})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {
            'ok': False,
            'error': 'Authentication required.',
        })

    def test_set_theme_rejects_get(self):
        self.client.logout()

        response = self.client.get(self.theme_url)

        self.assertEqual(response.status_code, 405)

    def test_set_theme_rejects_unknown_theme(self):
        response = self.client.post(self.theme_url, {'theme': 'unknown'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {'ok': False, 'error': 'Unknown theme.'})

    def test_set_theme_updates_model_and_session_preferences(self):
        self.set_session_prefs({'theme': 'aether', 'compact_view': True})

        response = self.client.post(self.theme_url, {'theme': 'terrace'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'ok': True, 'theme': 'terrace'})
        self.settings_obj.refresh_from_db()
        self.assertEqual(self.settings_obj.theme, 'terrace')
        self.assertEqual(self.client.session['dg_prefs'], {
            'theme': 'terrace',
            'compact_view': True,
        })

    def test_set_theme_ignores_non_dict_session_preferences(self):
        self.set_session_prefs('malformed')

        response = self.client.post(self.theme_url, {'theme': 'mist'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session['dg_prefs'], 'malformed')

    def test_settings_page_recovers_non_dict_session_preferences(self):
        self.set_session_prefs('malformed')

        response = self.client.get(self.settings_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session['dg_prefs'], {
            'theme': self.settings_obj.theme,
            'compact_view': self.settings_obj.compact_view,
        })

    def test_settings_view_redirects_anonymous_users(self):
        self.client.logout()

        response = self.client.get(self.settings_url)

        self.assertEqual(response.status_code, 302)

    def test_preferences_preserve_theme_and_sync_compact_view(self):
        self.settings_obj.theme = 'aether'
        self.settings_obj.save(update_fields=['theme'])
        self.set_session_prefs({'theme': 'mist', 'compact_view': False})

        response = self.client.post(self.settings_url, {
            'action': 'preferences',
            'compact_view': 'on',
        })

        self.assertEqual(response.status_code, 302)
        self.settings_obj.refresh_from_db()
        self.assertEqual(self.settings_obj.theme, 'aether')
        self.assertTrue(self.settings_obj.compact_view)
        self.assertEqual(self.client.session['dg_prefs'], {
            'theme': 'mist',
            'compact_view': True,
        })

    def test_preferences_preserve_priority_when_omitted(self):
        self.settings_obj.default_priority = 'CRIT'
        self.settings_obj.save(update_fields=['default_priority'])

        response = self.client.post(self.settings_url, {
            'action': 'preferences',
            'compact_view': 'on',
        })

        self.assertEqual(response.status_code, 302)
        self.settings_obj.refresh_from_db()
        self.assertEqual(self.settings_obj.default_priority, 'CRIT')

    def test_preferences_reject_invalid_priority(self):
        self.settings_obj.default_priority = 'HIGH'
        self.settings_obj.save(update_fields=['default_priority'])

        response = self.client.post(self.settings_url, {
            'action': 'preferences',
            'default_priority': 'INVALID',
            'compact_view': 'on',
        })

        self.assertEqual(response.status_code, 302)
        self.settings_obj.refresh_from_db()
        self.assertEqual(self.settings_obj.default_priority, 'HIGH')
        self.assertFalse(self.settings_obj.compact_view)
        self.assertIn('Invalid default priority.', self.message_texts(response))

    def test_unknown_or_missing_action_shows_error(self):
        for data in ({}, {'action': 'unsupported'}):
            with self.subTest(data=data):
                response = self.client.post(self.settings_url, data)

                self.assertEqual(response.status_code, 302)
                self.assertIn('Unknown settings action.', self.message_texts(response))

    def post_password(self, **data):
        return self.client.post(self.settings_url, {'action': 'password', **data})

    def test_missing_password_fields_do_not_crash(self):
        for data in (
            {},
            {'current_password': 'Original-Harbor-29'},
        ):
            with self.subTest(data=data):
                response = self.post_password(**data)

                self.assertEqual(response.status_code, 302)
                self.assertTrue(self.user.check_password('Original-Harbor-29'))
                self.assertTrue(self.message_texts(response))

    def test_password_change_rejects_wrong_current_password(self):
        response = self.post_password(
            current_password='incorrect',
            new_password='New-Silver-Compass-42!',
            confirm_password='New-Silver-Compass-42!',
        )

        self.assertIn('Current password is incorrect.', self.message_texts(response))
        self.assertTrue(self.user.check_password('Original-Harbor-29'))

    def test_password_change_rejects_mismatch(self):
        response = self.post_password(
            current_password='Original-Harbor-29',
            new_password='New-Silver-Compass-42!',
            confirm_password='New-Silver-Compass-43!',
        )

        self.assertIn('New passwords do not match.', self.message_texts(response))
        self.assertTrue(self.user.check_password('Original-Harbor-29'))

    def test_password_change_rejects_password_under_eight_characters(self):
        response = self.post_password(
            current_password='Original-Harbor-29',
            new_password='Short7!',
            confirm_password='Short7!',
        )

        self.assertIn(
            'Password must be at least 8 characters.',
            self.message_texts(response),
        )
        self.assertTrue(self.user.check_password('Original-Harbor-29'))

    def test_password_change_surfaces_django_validator_errors(self):
        response = self.post_password(
            current_password='Original-Harbor-29',
            new_password='12345678',
            confirm_password='12345678',
        )

        self.assertTrue(any(
            'entirely numeric' in message
            for message in self.message_texts(response)
        ))
        self.assertTrue(self.user.check_password('Original-Harbor-29'))

    def test_password_change_keeps_session_authenticated(self):
        new_password = 'New-Silver-Compass-42!'

        response = self.post_password(
            current_password='Original-Harbor-29',
            new_password=new_password,
            confirm_password=new_password,
        )

        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertEqual(
            self.client.session['_auth_user_hash'],
            self.user.get_session_auth_hash(),
        )
        self.assertEqual(self.client.get(self.settings_url).status_code, 200)

    def test_password_inputs_are_required_and_new_passwords_have_minimum_length(self):
        response = self.client.get(self.settings_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="current_password" id="current_password" autocomplete="current-password" required')
        self.assertContains(response, 'name="new_password" id="new_password" autocomplete="new-password" minlength="8" required')
        self.assertContains(response, 'name="confirm_password" id="confirm_password" autocomplete="new-password" minlength="8" required')
