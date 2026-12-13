"""Test settings: in-memory SQLite, so the tests run without Docker."""

from .settings import *  # noqa: F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {"auth": "10000/hour", "oauth": "10000/hour", "two_factor": "10000/hour", "export": "10000/hour", "password_reset": "10000/hour"}}  # noqa: F405
