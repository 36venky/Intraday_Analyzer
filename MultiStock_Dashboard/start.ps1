# Multi-Stock Dashboard Startup Script
# Run both frontend and backend concurrently

Write-Host "🚀 Starting Multi-Stock Dashboard..." -ForegroundColor Green
Write-Host ""

# Check if virtual environment is activated
if (-not $env:VIRTUAL_ENV) {
    Write-Host "⚠️  Warning: Virtual environment not detected" -ForegroundColor Yellow
    Write-Host "   Make sure you're in the (intraday) environment" -ForegroundColor Yellow
    Write-Host ""
}

# Start backend in background
Write-Host "📡 Starting Backend (FastAPI on port 8001)..." -ForegroundColor Cyan
$backendPath = Join-Path $PSScriptRoot "backend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$backendPath'; python main.py"

# Wait for backend to start
Start-Sleep -Seconds 3

# Start frontend
Write-Host "🎨 Starting Frontend (React on port 5174)..." -ForegroundColor Magenta
$frontendPath = Join-Path $PSScriptRoot "frontend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$frontendPath'; npm run dev"

Write-Host ""
Write-Host "✅ Dashboard started!" -ForegroundColor Green
Write-Host "   Frontend: http://localhost:5174" -ForegroundColor White
Write-Host "   Backend:  http://localhost:8001" -ForegroundColor White
Write-Host ""
Write-Host "Press any key to exit..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
