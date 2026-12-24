import hashlib
import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from home.models import APIToken


class Command(BaseCommand):
    help = 'Create an API token for a user and print it once.'

    def add_arguments(self, parser):
        parser.add_argument('username')
        parser.add_argument('--name', default='CLI token')

    def handle(self, *args, **options):
        try:
            user = get_user_model()._default_manager.get(username=options['username'])
        except get_user_model().DoesNotExist as exc:
            raise CommandError(f"User {options['username']!r} does not exist.") from exc

        if not user.is_active:
            raise CommandError('Cannot create an API token for an inactive user.')

        raw_token = secrets.token_urlsafe(32)
        APIToken.objects.create(
            user=user,
            name=options['name'],
            token_hash=hashlib.sha256(raw_token.encode('utf-8')).hexdigest(),
        )
        self.stdout.write(raw_token)
