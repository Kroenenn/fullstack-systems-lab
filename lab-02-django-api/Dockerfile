FROM python:3.12-slim

# Librerías del sistema requeridas por GeoDjango (GDAL, GEOS, PROJ)
RUN apt-get update && apt-get install -y \
    binutils \
    libproj-dev \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_SYSTEM_PYTHON=1

WORKDIR /app

# Instalar dependencias Python (capa cacheada — se invalida solo si cambia pyproject.toml)
COPY pyproject.toml .
RUN uv pip install --system \
    "django>=5.0" \
    "djangorestframework>=3.15" \
    "django-filter>=24.0" \
    "psycopg2-binary>=2.9" \
    "python-dotenv>=1.0" \
    "pytest>=8.0" \
    "pytest-django>=4.8" \
    "factory-boy>=3.3"

# Copiar el código fuente
COPY . .

CMD ["sleep", "infinity"]
