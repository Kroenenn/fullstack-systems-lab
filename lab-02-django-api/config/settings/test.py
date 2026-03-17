"""Configuración para tests — extiende base."""

from .base import *  # noqa: F401, F403

DEBUG = True

# Contraseña simple para acelerar el hashing en tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
