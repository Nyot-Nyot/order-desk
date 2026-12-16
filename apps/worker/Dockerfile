# syntax=docker/dockerfile:1
# Production image for the OrderDesk Celery worker (workflow resumption + outbox dispatch).
FROM python:3.13-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY apps ./apps
COPY modules ./modules
COPY shared ./shared
COPY scripts ./scripts
RUN uv sync --frozen --no-dev

RUN useradd --create-home --uid 10001 orderdesk && chown -R orderdesk:orderdesk /app
USER orderdesk

CMD ["celery", "-A", "shared.queue.celery_app:celery_app", "worker", \
     "--loglevel=INFO", "--concurrency=2", "--without-gossip", "--without-mingle"]
