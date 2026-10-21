# UserApp — Start FastAPI backend
# Run from the project root: .\UserApp\start_backend.ps1

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "Starting Intraday Analyzer backend on http://localhost:8000 ..." -ForegroundColor Green
Write-Host "API docs available at http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host ""

python -m uvicorn UserApp.backend.main:app --reload --port 8000 --host 0.0.0.0
