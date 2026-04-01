$ErrorActionPreference = "Stop"

Write-Host "== AI Ticket Intelligence: Environment Setup ==" -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python not found in PATH. Install Python 3.11+ and try again."
}

if (-not (Test-Path ".\venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
} else {
    Write-Host "Virtual environment already exists. Skipping creation." -ForegroundColor DarkYellow
}

Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

Write-Host "Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

if (Test-Path ".\requirements.txt") {
    Write-Host "Installing dependencies from requirements.txt..." -ForegroundColor Yellow
    pip install -r requirements.txt
} else {
    Write-Warning "requirements.txt not found. Dependencies have not been installed."
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Run the pipeline with: .\run_weekly_pipeline.bat"
