# LOOP 2.0 — Setup Guide

## Prerequisites
- Windows 10/11 (PowerShell 5.1+)
- Python 3.10+
- Node.js 20+ & npm
- Git

## Automated Setup (Recommended)
```powershell
.\scripts\setup.ps1
```

## Start Application
```powershell
.\scripts\start.ps1
```
- Frontend: http://localhost:5173
- Backend: http://127.0.0.1:8000
- API Docs: http://127.0.0.1:8000/docs

## Stop Application
```powershell
.\scripts\stop.ps1
```

## Optional Free Gemini API Configuration
1. Copy `backend/.env.example` to `backend/.env` (created automatically by `setup.ps1`).
2. Set `ENABLE_CLOUD_AI=true` and `GEMINI_API_KEY=<your-free-tier-key>`.
3. Toggle "Enable Optional Gemini Sentence Enhancement" in the Settings page.
4. Basic recognition and local deterministic translation continue to work even when Gemini is disabled or quota is exhausted.
