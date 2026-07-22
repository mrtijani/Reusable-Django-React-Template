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
