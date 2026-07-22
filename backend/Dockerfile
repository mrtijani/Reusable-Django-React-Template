# syntax=docker/dockerfile:1
FROM python:3.13-slim-trixie

# Pin uv by tag; never use :latest in a template others will inherit.
COPY --from=ghcr.io/astral-sh/uv:0.11.31 /uv /uvx /bin/

# UV_LINK_MODE=copy is required when using cache mounts.
ENV UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Install dependencies in their own layer so application edits do not
# invalidate the dependency cache.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

COPY . /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
