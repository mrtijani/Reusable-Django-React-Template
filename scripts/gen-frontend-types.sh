#!/usr/bin/env bash
# Generates frontend/src/api/schema.d.ts from the backend's OpenAPI schema.
# Requires the Compose stack to be running: docker compose up -d
set -euo pipefail

cd "$(dirname "$0")/.."

# On Git Bash for Windows, MSYS rewrites leading-slash arguments (e.g. /app/schema.json)
# into host Windows paths before they reach `docker compose`, corrupting the in-container
# path. MSYS_NO_PATHCONV=1 disables that rewriting. This is a no-op on Linux/macOS.
export MSYS_NO_PATHCONV=1

docker compose exec -T backend python manage.py spectacular --format openapi-json --file /app/schema.json
docker compose cp backend:/app/schema.json frontend/schema.json
docker compose exec -T frontend pnpm gen:types
