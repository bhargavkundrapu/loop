$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root ".loop_pids.json"

$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Python virtual environment not found. Run .\scripts\setup.ps1 first."
}

Write-Host "Starting LOOP Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $Root "backend") `
    -PassThru -WindowStyle Hidden

Write-Host "Starting LOOP Frontend (http://localhost:5173)..." -ForegroundColor Cyan
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $Root "apps\web") `
    -PassThru -WindowStyle Hidden

@{
    backendPid = $BackendProc.Id
    frontendPid = $FrontendProc.Id
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# Wait for backend health
$healthy = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2
        if ($h.status -eq "ok") {
            $healthy = $true
            Write-Host "Backend healthy | Model loaded: $($h.modelLoaded)" -ForegroundColor Green
            break
        }
    } catch {}
}

if (-not $healthy) {
    Write-Warning "Backend did not respond to /api/health within 10s. Check logs or run uvicorn manually."
}

Write-Host ""
Write-Host "LOOP 2.0 is running:" -ForegroundColor Green
Write-Host "  Frontend: http://localhost:5173"
Write-Host "  Backend:  http://127.0.0.1:8000"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "Run .\scripts\stop.ps1 to stop LOOP processes."
