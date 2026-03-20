FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_SYSTEM_PYTHON=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN uv pip install --system \
    "prefect>=3.0" \
    "polars>=1.0" \
    "pyarrow>=16.0" \
    "psycopg2-binary>=2.9" \
    "python-dotenv>=1.0" \
    "pytest>=8.0" \
    "pytest-asyncio>=0.23" \
    "jupyterlab>=4.0"

COPY . .
