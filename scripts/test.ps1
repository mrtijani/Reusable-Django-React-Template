# Full quality gate. Requires the Compose stack to be running:
#   docker compose up -d
$ErrorActionPreference = 'Stop'

Set-Location (Join-Path $PSScriptRoot '..')

$runningServices = docker compose ps --status=running --services 2>$null
if (-not ($runningServices -contains 'backend')) {
    Write-Error 'The Compose stack is not running. Start it first: docker compose up -d'
    exit 1
}

function Invoke-Step {
    param([string]$Name, [scriptblock]$Action)
    Write-Host "==> $Name"
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "$Name failed with exit code $LASTEXITCODE" }
}

Write-Host '==> backend: environment delivery guard'
# Every variable .env.example documents for the backend must actually reach the
# running backend container (see AGENTS.md's "Definition of done" and
# compose.yaml's env_file wiring). The list is derived from .env.example, not
# hand-enumerated here, so a newly documented variable is covered automatically.
$hostOrFrontendOnly = @(
    'BACKEND_PORT', 'FRONTEND_PORT', 'WEBSITE_PORT', 'POSTGRES_PORT_HOST', 'REDIS_PORT_HOST',
    'VITE_API_BASE_URL', 'VITE_NOTIFICATION_POLL_INTERVAL_MS', 'INTERNAL_API_BASE_URL', 'PUBLIC_SITE_URL',
    'DESIGN_TOKENS_DIR', 'REPO_ROOT_DIR'
)
$containerEnv = docker compose exec -T backend printenv
$declaredVars = Select-String -Path '.env.example' -Pattern '^[A-Z_][A-Z0-9_]*=' |
    ForEach-Object { ($_.Matches[0].Value).TrimEnd('=') }
$missing = @()
foreach ($var in $declaredVars) {
    if ($hostOrFrontendOnly -contains $var) { continue }
    if (-not ($containerEnv -match "^$var=")) { $missing += $var }
}
if ($missing.Count -ne 0) {
    Write-Error "These variables are documented in .env.example but never reached the backend container's environment (compose.yaml delivery is broken): $($missing -join ', ')"
    exit 1
}
Write-Host '  all backend-relevant .env.example variables reached the container.'

Write-Host '==> worker: environment delivery guard'
# The billing renewal/reconcile Celery tasks run in celery-worker and
# celery-beat, not the backend web process, so the same derived var list must
# also reach THEM - a billing/Paystack var delivered only to backend would
# make the API work while renewals silently ran with an empty/default value.
# This closes the Phase 2 deferred item now that Phase 3 introduced vars
# (PAYSTACK_*, PAYMENT_GATEWAY_ADAPTER, BILLING_*) the worker actually reads.
foreach ($service in @('celery-worker', 'celery-beat')) {
    $serviceEnv = docker compose exec -T $service printenv
    $serviceMissing = @()
    foreach ($var in $declaredVars) {
        if ($hostOrFrontendOnly -contains $var) { continue }
        if (-not ($serviceEnv -match "^$var=")) { $serviceMissing += $var }
    }
    if ($serviceMissing.Count -ne 0) {
        Write-Error "These variables are documented in .env.example but never reached the $service container's environment (compose.yaml delivery is broken): $($serviceMissing -join ', ')"
        exit 1
    }
    Write-Host "  all $service-relevant .env.example variables reached the container."
}

Invoke-Step 'backend: ruff'          { docker compose exec -T backend ruff check . }
Invoke-Step 'backend: ruff format'   { docker compose exec -T backend ruff format --check . }
Invoke-Step 'backend: mypy'          { docker compose exec -T backend mypy . }
Invoke-Step 'backend: pytest'        { docker compose exec -T backend pytest -v }

Invoke-Step 'design tokens: sync check' {
    & powershell -File scripts/sync-tokens.ps1 | Out-Null
    git diff --quiet -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css
    if ($LASTEXITCODE -ne 0) {
        Write-Error 'Generated token copies are stale. Run scripts/sync-tokens.ps1 and commit the result.'
        git --no-pager diff --stat -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css
        exit 1
    }
}

Invoke-Step 'frontend: OpenAPI type drift check' {
    # Regenerates frontend/src/api/schema.d.ts from the backend's live OpenAPI schema and
    # fails if the committed file is stale - the generated types must always match the
    # backend that produced them (see scripts/gen-frontend-types.ps1).
    & (Join-Path $PSScriptRoot 'gen-frontend-types.ps1')
    if ($LASTEXITCODE -ne 0) { throw "gen-frontend-types.ps1 failed with exit code $LASTEXITCODE" }
    git diff --exit-code frontend/src/api/schema.d.ts
    if ($LASTEXITCODE -ne 0) {
        Write-Error 'frontend/src/api/schema.d.ts is stale. Regenerate it with scripts/gen-frontend-types.ps1 (or .sh) and commit the result.'
        exit 1
    }
    Write-Host '  frontend/src/api/schema.d.ts is up to date.'
}

Invoke-Step 'frontend: typecheck'    { docker compose exec -T frontend pnpm typecheck }
Invoke-Step 'frontend: vitest'       { docker compose exec -T frontend pnpm test }
Invoke-Step 'frontend: eslint'       { docker compose exec -T frontend pnpm lint }
Invoke-Step 'website: astro check'   { docker compose exec -T website pnpm check }
Invoke-Step 'website: build'        { docker compose exec -T website pnpm build }

Write-Host '==> frontend: playwright smoke test'
Push-Location frontend
try {
    pnpm test:e2e
    if ($LASTEXITCODE -ne 0) { throw "playwright failed with exit code $LASTEXITCODE" }
}
finally { Pop-Location }

Write-Host ''
Write-Host 'All checks passed.'
