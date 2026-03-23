FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

RUN uv pip install --system \
    "django>=5.0" \
    "djangorestframework>=3.15" \
    "django-prometheus>=2.3" \
    "opentelemetry-sdk>=1.25" \
    "opentelemetry-exporter-otlp-proto-grpc>=1.25" \
    "opentelemetry-instrumentation-django>=0.46b0" \
    "opentelemetry-instrumentation-psycopg2>=0.46b0" \
    "psycopg2-binary>=2.9"

COPY . .

EXPOSE 8002

ENV DJANGO_SETTINGS_MODULE=config.settings

CMD ["python", "manage.py", "runserver", "0.0.0.0:8002"]
