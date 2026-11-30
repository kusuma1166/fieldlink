"""Template context processors for project-wide settings."""

from django.conf import settings


def demo_users(request):
    return {
        "demo_account_password": settings.DEMO_ACCOUNT_PASSWORD,
        "demo_users_enabled": settings.DEMO_USERS_ENABLED,
    }
