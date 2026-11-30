"""Production settings."""

from django.core.exceptions import ImproperlyConfigured

from . import base
from .base import *  # noqa: F401, F403

DEBUG = False
DEMO_USERS_ENABLED = False
if base.SECRET_KEY == "dev-insecure-change-me-in-production":
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set for production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
