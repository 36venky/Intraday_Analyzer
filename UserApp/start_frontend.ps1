# UserApp - Start React frontend dev server
#
# Run from the project root:
# .\UserApp\start_frontend.ps1

$frontendDir = Join-Path $PSScriptRoot "frontend"

Set-Location $frontendDir

Write-Host "Starting React dev server on http://localhost:5173 ..." -ForegroundColor Green

Write-Host "API calls are proxied to http://localhost:8000" -ForegroundColor Cyan

Write-Host ""

# Install dependencies if node_modules is missing
if (-not (Test-Path "node_modules")) {
    Write-Host "node_modules not found - running npm install first..." -ForegroundColor Yellow

    npm install

    if ($LASTEXITCODE -ne 0) {
        Write-Host "npm install failed." -ForegroundColor Red
        exit 1
    }
}

Write-Host "Starting Vite development server..." -ForegroundColor Green

npm run dev