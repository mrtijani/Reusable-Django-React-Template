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
    'VITE_API_BASE_URL', 'INTERNAL_API_BASE_URL', 'PUBLIC_SITE_URL'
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

Invoke-Step 'backend: ruff'          { docker compose exec -T backend ruff check . }
Invoke-Step 'backend: ruff format'   { docker compose exec -T backend ruff format --check . }
Invoke-Step 'backend: mypy'          { docker compose exec -T backend mypy . }
Invoke-Step 'backend: pytest'        { docker compose exec -T backend pytest -v }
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
