"""Configuración base compartida entre todos los entornos."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "lab03-insecure-default-key")

DEBUG = False

ALLOWED_HOSTS: list[str] = []

# ── Aplicaciones ─────────────────────────────────────────────────────────────
INSTALLED_APPS = [
    "daphne",                     # Debe ir antes de django.contrib.staticfiles
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",              # GeoDjango
    # Terceros
    "rest_framework",
    "django_filters",
    "channels",
    "django_celery_beat",              # Scheduler persistido en base de datos
    # Aplicaciones del proyecto
    "apps.tracking",
    "apps.tasks",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ── ASGI ───────────────────────────────────────────────────────────────────
ASGI_APPLICATION = "config.asgi.application"

# ── Base de datos ──────────────────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("POSTGRES_DB", "lab03"),
        "USER": os.environ.get("POSTGRES_USER", "lab03_user"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "lab03_pass"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

# ── Channel Layer — Redis ──────────────────────────────────────────────────
# Redis actúa como capa de mensajería entre workers Celery
# y consumers WebSocket.
# Cuando un worker publica una posición nueva, todos los consumers suscritos
# al mismo grupo la reciben de inmediato.
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [os.environ.get("REDIS_URL", "redis://redis:6379/0")],
        },
    },
}

# ── Celery ──────────────────────────────────────────────────────────────────
# Broker: RabbitMQ (AMQP) — entrega confiable para tareas críticas
# Backend de resultados: Redis — acceso rápido a resultados de tareas
CELERY_BROKER_URL = os.environ.get("RABBITMQ_URL",
                                   "amqp://guest:guest@rabbitmq:5672/")
CELERY_RESULT_BACKEND = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "America/Costa_Rica"

from apps.tasks.beat_schedule import BEAT_SCHEDULE  # noqa: E402
CELERY_BEAT_SCHEDULE = BEAT_SCHEDULE

# ── DRF ─────────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_FILTER_BACKENDS":
        ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS":
        "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# ── Internacionalización ────────────────────────────────────────────────────
LANGUAGE_CODE = "es"
TIME_ZONE = "America/Costa_Rica"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
