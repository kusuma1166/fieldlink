"""Development settings."""

from .base import *  # noqa: F401, F403
from .base import env

DEBUG = True
ALLOWED_HOSTS = ["*"]
DEMO_ACCOUNT_PASSWORD = env("DEMO_ACCOUNT_PASSWORD", default="fieldlink123")
