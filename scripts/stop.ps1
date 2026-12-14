$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root ".loop_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No LOOP PID file found."
    exit 0
}

$pids = Get-Content $PidFile | ConvertFrom-Json
foreach ($p in @($pids.backendPid, $pids.frontendPid)) {
    if ($p) {
        $proc = Get-Process -Id $p -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped LOOP process PID $p"
        }
    }
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "LOOP stopped." -ForegroundColor Green
