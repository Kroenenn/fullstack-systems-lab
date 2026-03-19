"""Configuración de desarrollo local."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .base import *  # noqa: F401, F403

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

DEBUG = True

ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS",
                               "localhost,127.0.0.1").split(",")
