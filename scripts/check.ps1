$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"

Write-Host "=== Running Backend Pytest ===" -ForegroundColor Cyan
Push-Location (Join-Path $Root "backend")
& $VenvPython -m pytest -v
Pop-Location

Write-Host "=== Running Frontend Build & Vitest ===" -ForegroundColor Cyan
Push-Location (Join-Path $Root "apps\web")
npm run build
npm test
Pop-Location
