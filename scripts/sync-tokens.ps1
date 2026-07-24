# Copy design/tokens.css into each app's build context. See scripts/sync-tokens.sh
# for why the copies exist and are committed.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$sourceFile = Join-Path $root 'design/tokens.css'

$emDash = [char]0x2014
$headerLines = @(
  "/* GENERATED FILE $emDash DO NOT EDIT.",
  ' * Source: design/tokens.css',
  ' * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)',
  ' */',
  ''
)
$header = ($headerLines -join "`n")

# Read as raw text and normalise to LF so the two scripts agree byte for byte.
# -Encoding UTF8 is required: design/tokens.css has no BOM, and Windows
# PowerShell 5.1 otherwise falls back to the system codepage, mangling the
# non-ASCII characters (em dashes) in the source comments.
$body = (Get-Content -Raw -Encoding UTF8 -Path $sourceFile) -replace "`r`n", "`n"

foreach ($relative in @('frontend/src/styles/tokens.generated.css', 'website/src/styles/tokens.generated.css')) {
  $target = Join-Path $root $relative
  $dir = Split-Path -Parent $target
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
  $content = $header + $body
  [System.IO.File]::WriteAllText($target, $content, (New-Object System.Text.UTF8Encoding($false)))
  Write-Host "wrote $target"
}
