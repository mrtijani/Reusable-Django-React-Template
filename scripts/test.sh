#!/usr/bin/env bash
# Full quality gate. Requires the Compose stack to be running:
#   docker compose up -d
#
# Exits non-zero on the first failure so CI (Phase 5) and agents get a clear signal.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> backend: ruff"
docker compose exec -T backend ruff check .

echo "==> backend: ruff format check"
docker compose exec -T backend ruff format --check .

echo "==> backend: mypy"
docker compose exec -T backend mypy .

echo "==> backend: pytest (includes architecture contracts)"
docker compose exec -T backend pytest -v

echo "==> frontend: typecheck"
docker compose exec -T frontend pnpm typecheck

echo "==> frontend: vitest"
docker compose exec -T frontend pnpm test

echo "==> website: astro check"
docker compose exec -T website pnpm check

echo "==> website: build"
docker compose exec -T website pnpm build

echo "==> frontend: playwright smoke test"
(cd frontend && pnpm test:e2e)

echo ""
echo "All checks passed."
