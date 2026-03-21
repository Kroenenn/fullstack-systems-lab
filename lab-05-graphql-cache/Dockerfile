FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

RUN uv pip install --system \
    "django>=5.0" \
    "strawberry-graphql[django]>=0.240" \
    "django-redis>=5.4" \
    "psycopg2-binary>=2.9" \
    "python-dotenv>=1.0" \
    "pytest>=8.0" \
    "pytest-django>=4.8" \
    "pytest-asyncio>=0.23"

COPY . .

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
