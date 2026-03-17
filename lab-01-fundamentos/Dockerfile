# Imagen base: Python 3.12 slim (sin herramientas del sistema innecesarias)
FROM python:3.12-slim

# Instalar uv copiándolo desde la imagen oficial (más rápido que pip install uv)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copiar solo el archivo de dependencias primero.
# Esto permite que Docker cachee la capa de instalación:
# si el código cambia pero pyproject.toml no, no se reinstala nada.
COPY pyproject.toml .

# uv pip install --system instala directamente en el Python del sistema,
# sin crear un virtualenv. Esto evita que el volume mount (- .:/app)
# sobreescriba el .venv y deje el contenedor sin dependencias.
# Las versiones se mantienen alineadas con las declaradas en pyproject.toml.
RUN uv pip install --system \
    "psycopg2-binary>=2.9" \
    "polars>=1.0" \
    "pyarrow>=16.0" \
    "textual>=0.70" \
    "httpx>=0.27" \
    "python-dotenv>=1.0" \
    "pytest>=8.0" \
    "pytest-asyncio>=0.23"

# Copiar el resto del código
COPY . .

# No hay proceso principal: el contenedor se mantiene vivo para
# recibir comandos con "docker compose exec app <comando>"
CMD ["sleep", "infinity"]
