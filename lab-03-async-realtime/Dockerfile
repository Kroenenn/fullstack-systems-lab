FROM python:3.12-slim

# Librerías del sistema: GeoDjango (GDAL, GEOS, PROJ)
RUN apt-get update && apt-get install -y \
    bash \
    binutils \
    libproj-dev \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv desde su imagen oficial
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_SYSTEM_PYTHON=1

WORKDIR /app

# Instalar dependencias primero (capa cacheada si pyproject.toml no cambia)
COPY pyproject.toml .
RUN uv pip install --system \
    "django>=5.0" \
    "djangorestframework>=3.15" \
    "django-filter>=24.0" \
    "channels>=4.0" \
    "channels-redis>=4.2" \
    "daphne>=4.0" \
    "celery>=5.3" \
    "redis>=5.0" \
    "pika>=1.3" \
    "paho-mqtt>=2.0" \
    "django-celery-beat>=2.6" \
    "websockets>=12.0" \
    "psycopg2-binary>=2.9" \
    "python-dotenv>=1.0" \
    "pytest>=8.0" \
    "pytest-django>=4.8" \
    "pytest-asyncio>=0.23" \
    "flake8>=7.0" \
    "celery-types>=0.22"

# Copiar el código (cambia frecuentemente — va al final)
COPY . .

# Fallback: el comando real lo define docker-compose por servicio
CMD ["sleep", "infinity"]
