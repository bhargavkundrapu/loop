$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== LOOP 2.0 Setup ===" -ForegroundColor Cyan

# Check tools
foreach ($cmd in @("python", "node", "npm", "git")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$cmd' not found in PATH."
    }
}

# Python venv
$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment..."
    python -m venv (Join-Path $Root "backend\.venv")
}

Write-Host "Installing Python dependencies (CPU PyTorch + FastAPI)..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install torch --index-url https://download.pytorch.org/whl/cpu
& $VenvPython -m pip install -r (Join-Path $Root "backend\requirements.txt")

# Env files (never overwrite existing secrets)
$BackendEnv = Join-Path $Root "backend\.env"
$BackendEnvEx = Join-Path $Root "backend\.env.example"
if (-not (Test-Path $BackendEnv) -and (Test-Path $BackendEnvEx)) {
    Copy-Item $BackendEnvEx $BackendEnv
    Write-Host "Created backend\.env from .env.example"
}

$WebEnv = Join-Path $Root "apps\web\.env"
$WebEnvEx = Join-Path $Root "apps\web\.env.example"
if (-not (Test-Path $WebEnv) -and (Test-Path $WebEnvEx)) {
    Copy-Item $WebEnvEx $WebEnv
    Write-Host "Created apps\web\.env from .env.example"
}

# Frontend dependencies
Write-Host "Installing frontend dependencies..."
Push-Location (Join-Path $Root "apps\web")
npm install
Pop-Location

# Download INCLUDE-50 pretrained model
Write-Host "Downloading verified AI4Bharat/INCLUDE-50 pretrained model..."
& $VenvPython (Join-Path $Root "ml\scripts\download_models.py") --model include50_transformer_small

Write-Host "Setup complete! Run .\scripts\start.ps1 to launch LOOP." -ForegroundColor Green
