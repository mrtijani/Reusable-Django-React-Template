# Generates frontend/src/api/schema.d.ts from the backend's OpenAPI schema.
# Requires the Compose stack to be running: docker compose up -d
$ErrorActionPreference = 'Stop'

Set-Location (Join-Path $PSScriptRoot '..')

docker compose exec -T backend python manage.py spectacular --format openapi-json --file /app/schema.json
if ($LASTEXITCODE -ne 0) { throw "spectacular schema generation failed with exit code $LASTEXITCODE" }

docker compose cp backend:/app/schema.json frontend/schema.json
if ($LASTEXITCODE -ne 0) { throw "docker compose cp failed with exit code $LASTEXITCODE" }

docker compose exec -T frontend pnpm gen:types
if ($LASTEXITCODE -ne 0) { throw "pnpm gen:types failed with exit code $LASTEXITCODE" }
