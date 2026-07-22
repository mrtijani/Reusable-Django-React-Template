"""Local development settings."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# Django's autoreloader handles bind-mounted source changes natively.
INSTALLED_APPS += []  # noqa: F405
