"""Initialize a new production database and create its configured administrator."""

from __future__ import annotations

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.schedule.models import Project


class Command(BaseCommand):
    help = "Seed a new production database and create its configured administrator."

    def handle(self, *args, **options):
        if settings.DEMO_USERS_ENABLED:
            raise CommandError("Use production settings with demo users disabled.")

        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "admin")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if not email or not password:
            raise CommandError("DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD must be set.")

        if not Project.objects.exists():
            call_command("seed_demo")

        User = get_user_model()
        if settings.DEMO_ACCOUNT_PASSWORD:
            for demo_username in ("site_engineer", "planner"):
                demo_user = User.objects.filter(username=demo_username).first()
                if demo_user is None:
                    raise CommandError(f"Demo account {demo_username!r} is missing.")
                if not demo_user.check_password(settings.DEMO_ACCOUNT_PASSWORD):
                    demo_user.set_password(settings.DEMO_ACCOUNT_PASSWORD)
                    demo_user.save(update_fields=["password"])

        administrator = User.objects.filter(username=username).first()
        if administrator is not None:
            if not administrator.is_superuser:
                raise CommandError(f"User {username!r} exists but is not a superuser.")
            if not administrator.check_password(password):
                administrator.set_password(password)
                administrator.save(update_fields=["password"])
            return

        User.objects.create_superuser(username, email, password)
