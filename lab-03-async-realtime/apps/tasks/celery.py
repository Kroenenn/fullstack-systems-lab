"""Configuración de la aplicación Celery.

Este módulo se importa desde config/asgi.py y desde los workers.
El patrón estándar es crear una instancia Celery que lee su
configuración desde Django settings, lo que centraliza toda la
configuración en un solo lugar.
"""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("lab03")

# Lee la configuración desde Django settings.
# El prefijo "CELERY_" evita colisiones con otras variables de Django.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Registra explícitamente los módulos que contienen tareas.
# autodiscover_tasks() sin argumentos busca archivos llamados tasks.py,
# pero las tareas de este proyecto están en workers.py.
app.autodiscover_tasks(["apps.tasks"])
app.conf.include = ["apps.tasks.workers"]
