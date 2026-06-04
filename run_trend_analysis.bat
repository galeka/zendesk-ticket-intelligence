@echo off
setlocal EnableExtensions

echo ===================================
echo AI Ticket Pipeline - Trend Analysis
echo ===================================

REM ===== MOVE TO SCRIPT DIRECTORY =====
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"
if not exist "logs" mkdir "logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "RUN_TS=%%i"
set "LOG_FILE=logs\trend_%RUN_TS%.log"

REM ===== ARG PARSING =====
REM Usage:
REM   run_trend_analysis.bat                -> weekly + monthly
REM   run_trend_analysis.bat weekly         -> only weekly
REM   run_trend_analysis.bat monthly        -> only monthly
REM   run_trend_analysis.bat both           -> weekly + monthly (explicit)
REM   run_trend_analysis.bat both skip_ai   -> aggregates only
REM   run_trend_analysis.bat help
set "MODE=%~1"
if "%MODE%"=="" set "MODE=both"
if /I "%MODE%"=="help" goto :help
if /I "%MODE%"=="/?" goto :help

set "FLAG=%~2"
set "EXTRA_ARGS="
if /I "%FLAG%"=="skip_ai"     set "EXTRA_ARGS=--no-ai"
if /I "%FLAG%"=="nofetch_ai"  set "EXTRA_ARGS=--no-ai"

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment belum ada.
    echo Jalankan dulu: powershell -ExecutionPolicy Bypass -File .\create_env.ps1
    >> "%LOG_FILE%" echo [ERROR] Virtual environment belum ada.
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] File .env tidak ditemukan di root project.
    >> "%LOG_FILE%" echo [ERROR] File .env tidak ditemukan di root project.
    exit /b 1
)

call "venv\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Gagal activate virtual environment.
    exit /b 1
)

set "GRAN_ARGS="
if /I "%MODE%"=="weekly"  set "GRAN_ARGS=--weekly"
if /I "%MODE%"=="monthly" set "GRAN_ARGS=--monthly"
if /I "%MODE%"=="both"    set "GRAN_ARGS=--weekly --monthly"

echo.
echo Mode       : %MODE%
echo Extra args : %EXTRA_ARGS%
echo Log file   : %LOG_FILE%
echo.
>> "%LOG_FILE%" echo Mode       : %MODE%
>> "%LOG_FILE%" echo Extra args : %EXTRA_ARGS%

>> "%LOG_FILE%" echo Command: python -m src.run_trend_analysis %GRAN_ARGS% %EXTRA_ARGS%
python -m src.run_trend_analysis %GRAN_ARGS% %EXTRA_ARGS% >> "%LOG_FILE%" 2>&1

if errorlevel 1 (
    echo.
    echo [ERROR] Trend analysis gagal. Cek %LOG_FILE%.
    exit /b 1
)

echo Trend analysis completed. Output di folder outputs (suffix YYYYMMDD).
exit /b 0

:help
echo Usage:
echo   run_trend_analysis.bat                  (weekly + monthly, with AI)
echo   run_trend_analysis.bat weekly           (only weekly)
echo   run_trend_analysis.bat monthly          (only monthly)
echo   run_trend_analysis.bat both skip_ai     (no AI call)
echo.
echo Outputs (in outputs\, suffix YYYYMMDD):
echo   weekly_trend_analysis_YYYYMMDD.{md,json,html}
echo   weekly_trend_aggregates_YYYYMMDD.json
echo   monthly_trend_analysis_YYYYMMDD.{md,json,html}
echo   monthly_trend_aggregates_YYYYMMDD.json
exit /b 0
