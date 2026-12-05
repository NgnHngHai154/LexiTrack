# syntax=docker/dockerfile:1

# ---------- base: system setup + runtime dependencies ----------
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

# ---------- dev: hot reload, test tooling, source is bind-mounted ----------
FROM base AS dev

COPY requirements-dev.txt ./
RUN pip install -r requirements-dev.txt

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ---------- prod: source baked in, non-root user ----------
FROM base AS prod

RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY pyproject.toml alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers"]