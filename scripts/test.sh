#!/usr/bin/env bash
# Full quality gate. Requires the Compose stack to be running:
#   docker compose up -d
#
# Exits non-zero on the first failure so CI (Phase 5) and agents get a clear signal.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ -z "$(docker compose ps --status=running --services 2>/dev/null | grep -x backend || true)" ]; then
    echo "error: the Compose stack is not running. Start it first: docker compose up -d" >&2
    exit 1
fi

echo "==> backend: environment delivery guard"
# Every variable .env.example documents for the backend must actually reach the
# running backend container (see AGENTS.md's "Definition of done" and
# compose.yaml's env_file wiring). This does not hardcode the variable list —
# hand-enumerating variables is exactly the mistake that let Phase 2 settings
# go undelivered for three tasks in a row — it derives the list from
# .env.example itself, so a newly documented variable is covered automatically.
# Host-only / frontend-only / website-only variables never reach the backend
# process and are deliberately excluded.
host_or_frontend_only="BACKEND_PORT FRONTEND_PORT WEBSITE_PORT POSTGRES_PORT_HOST REDIS_PORT_HOST VITE_API_BASE_URL VITE_NOTIFICATION_POLL_INTERVAL_MS INTERNAL_API_BASE_URL PUBLIC_SITE_URL DESIGN_TOKENS_DIR REPO_ROOT_DIR"
container_env="$(docker compose exec -T backend printenv)"
missing=()
for var in $(grep -oE '^[A-Z_][A-Z0-9_]*=' .env.example | sed 's/=$//'); do
    case " $host_or_frontend_only " in
        *" $var "*) continue ;;
    esac
    if ! grep -q "^${var}=" <<<"$container_env"; then
        missing+=("$var")
    fi
done
if [ ${#missing[@]} -ne 0 ]; then
    echo "error: these variables are documented in .env.example but never reached" >&2
    echo "the backend container's environment (compose.yaml delivery is broken):" >&2
    printf '  %s\n' "${missing[@]}" >&2
    exit 1
fi
echo "  all backend-relevant .env.example variables reached the container."

echo "==> worker: environment delivery guard"
# The billing renewal/reconcile Celery tasks run in celery-worker and
# celery-beat, not the backend web process, so the same derived var list must
# also reach THEM — a billing/Paystack var delivered only to backend would
# make the API work while renewals silently ran with an empty/default value.
# This closes the Phase 2 deferred item now that Phase 3 introduced vars
# (PAYSTACK_*, PAYMENT_GATEWAY_ADAPTER, BILLING_*) the worker actually reads.
for service in celery-worker celery-beat; do
    service_env="$(docker compose exec -T "$service" printenv)"
    service_missing=()
    for var in $(grep -oE '^[A-Z_][A-Z0-9_]*=' .env.example | sed 's/=$//'); do
        case " $host_or_frontend_only " in
            *" $var "*) continue ;;
        esac
        if ! grep -q "^${var}=" <<<"$service_env"; then
            service_missing+=("$var")
        fi
    done
    if [ ${#service_missing[@]} -ne 0 ]; then
        echo "error: these variables are documented in .env.example but never reached" >&2
        echo "the ${service} container's environment (compose.yaml delivery is broken):" >&2
        printf '  %s\n' "${service_missing[@]}" >&2
        exit 1
    fi
    echo "  all ${service}-relevant .env.example variables reached the container."
done

echo "==> backend: ruff"
docker compose exec -T backend ruff check .

echo "==> backend: ruff format check"
docker compose exec -T backend ruff format --check .

echo "==> backend: mypy"
docker compose exec -T backend mypy .

echo "==> backend: pytest (includes architecture contracts)"
docker compose exec -T backend pytest -v

echo "==> design tokens: sync check"
bash scripts/sync-tokens.sh > /dev/null
if ! git diff --quiet -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css; then
  echo "ERROR: generated token copies are stale. Run scripts/sync-tokens.sh and commit the result." >&2
  git --no-pager diff --stat -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css >&2
  exit 1
fi

echo "==> frontend: OpenAPI type drift check"
# Regenerates frontend/src/api/schema.d.ts from the backend's live OpenAPI schema and
# fails if the committed file is stale — the generated types must always match the
# backend that produced them (see scripts/gen-frontend-types.sh).
bash "$(dirname "$0")/gen-frontend-types.sh"
git diff --exit-code frontend/src/api/schema.d.ts || {
    echo "error: frontend/src/api/schema.d.ts is stale. Regenerate it with" >&2
    echo "  scripts/gen-frontend-types.sh (or .ps1) and commit the result." >&2
    exit 1
}
echo "  frontend/src/api/schema.d.ts is up to date."

echo "==> frontend: typecheck"
docker compose exec -T frontend pnpm typecheck

echo "==> frontend: vitest"
docker compose exec -T frontend pnpm test

echo "==> frontend: eslint"
docker compose exec -T frontend pnpm lint

echo "==> website: astro check"
docker compose exec -T website pnpm check

echo "==> website: build"
docker compose exec -T website pnpm build

echo "==> frontend: playwright smoke test"
(cd frontend && pnpm test:e2e)

echo ""
echo "All checks passed."
