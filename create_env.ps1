$ErrorActionPreference = "Stop"

Write-Host "== AI Ticket Summarizer: Environment Setup ==" -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python tidak ditemukan di PATH. Install Python 3.11+ lalu coba lagi."
}

if (-not (Test-Path ".\venv")) {
    Write-Host "Membuat virtual environment..." -ForegroundColor Yellow
    python -m venv venv
} else {
    Write-Host "Virtual environment sudah ada. Lewati pembuatan venv." -ForegroundColor DarkYellow
}

Write-Host "Mengaktifkan virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

Write-Host "Upgrade pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

if (Test-Path ".\requirements.txt") {
    Write-Host "Menginstall dependency dari requirements.txt..." -ForegroundColor Yellow
    pip install -r requirements.txt
} else {
    Write-Warning "requirements.txt tidak ditemukan. Dependency belum terinstall."
}

Write-Host ""
Write-Host "Setup selesai." -ForegroundColor Green
Write-Host "Jalankan pipeline dengan: .\run_weekly_pipeline.bat"