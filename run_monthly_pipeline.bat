@echo off
setlocal EnableExtensions

echo ===============================
echo AI Ticket Pipeline - Monthly Run
echo ===============================

REM ===== MOVE TO SCRIPT DIRECTORY (PORTABLE) =====
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"
if not exist "logs" mkdir "logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "RUN_TS=%%i"
set "LOG_FILE=logs\monthly_pipeline_%RUN_TS%.log"

REM ===== ARG PARSING =====
REM Usage:
REM   run_monthly_pipeline.bat                        -> previous calendar month
REM   run_monthly_pipeline.bat 2026 4                 -> April 2026
REM   run_monthly_pipeline.bat 2026 4 nofetch_ai      -> skip AI call
REM   run_monthly_pipeline.bat help
set "ARG_YEAR=%~1"
set "ARG_MONTH=%~2"
set "ARG_FLAG=%~3"
if /I "%ARG_YEAR%"=="help" goto :help
if /I "%ARG_YEAR%"=="/?" goto :help

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment belum ada.
    echo Jalankan dulu: powershell -ExecutionPolicy Bypass -File .\create_env.ps1
    >> "%LOG_FILE%" echo [ERROR] Virtual environment belum ada.
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] File .env tidak ditemukan di root project.
    echo Buat .env dan isi credential Zendesk/OpenAI terlebih dahulu.
    >> "%LOG_FILE%" echo [ERROR] File .env tidak ditemukan di root project.
    exit /b 1
)

echo Working directory: %CD%
echo Log file         : %LOG_FILE%
echo ============================================== > "%LOG_FILE%"
echo AI Ticket Pipeline Monthly Run - %DATE% %TIME%>> "%LOG_FILE%"
echo Working directory: %CD%>> "%LOG_FILE%"
echo ==============================================>> "%LOG_FILE%"

echo Activating virtual environment...
>> "%LOG_FILE%" echo Activating virtual environment...
call "venv\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Gagal activate virtual environment.
    >> "%LOG_FILE%" echo [ERROR] Gagal activate virtual environment.
    exit /b 1
)

REM ===== DEFAULT MONTH = previous calendar month =====
if "%ARG_YEAR%"=="" (
    for /f %%i in ('powershell -NoProfile -Command "(Get-Date).AddMonths(-1).Year"') do set "TARGET_YEAR=%%i"
    for /f %%i in ('powershell -NoProfile -Command "(Get-Date).AddMonths(-1).Month"') do set "TARGET_MONTH=%%i"
) else (
    set "TARGET_YEAR=%ARG_YEAR%"
    set "TARGET_MONTH=%ARG_MONTH%"
)

if "%TARGET_MONTH%"=="" (
    echo [ERROR] Month argument tidak diberikan. Usage: run_monthly_pipeline.bat YYYY MM
    >> "%LOG_FILE%" echo [ERROR] Month argument tidak diberikan.
    exit /b 1
)

set "EXTRA_ARGS="
if /I "%ARG_FLAG%"=="nofetch_ai" set "EXTRA_ARGS=--skip-ai"
if /I "%ARG_FLAG%"=="skip_ai"    set "EXTRA_ARGS=--skip-ai"

echo.
echo Target year  : %TARGET_YEAR%
echo Target month : %TARGET_MONTH%
echo Extra args   : %EXTRA_ARGS%
echo.
>> "%LOG_FILE%" echo Target year  : %TARGET_YEAR%
>> "%LOG_FILE%" echo Target month : %TARGET_MONTH%
>> "%LOG_FILE%" echo Extra args   : %EXTRA_ARGS%

echo Running Monthly AI Ticket Pipeline...
>> "%LOG_FILE%" echo Command: python -m src.run_monthly_pipeline --year %TARGET_YEAR% --month %TARGET_MONTH% %EXTRA_ARGS%
python -m src.run_monthly_pipeline --year %TARGET_YEAR% --month %TARGET_MONTH% %EXTRA_ARGS% >> "%LOG_FILE%" 2>&1

if errorlevel 1 (
    echo.
    echo [ERROR] Monthly pipeline gagal. Cek detail di %LOG_FILE%.
    >> "%LOG_FILE%" echo [ERROR] Monthly pipeline gagal.
    exit /b 1
)

echo.
echo Monthly pipeline completed successfully.
echo Output files tersedia di folder outputs (suffix YYYY-MM).
echo Detail log tersimpan di: %LOG_FILE%
>> "%LOG_FILE%" echo [OK] Monthly pipeline completed successfully.
>> "%LOG_FILE%" echo End time: %DATE% %TIME%
exit /b 0

:help
echo Usage:
echo   run_monthly_pipeline.bat                       (previous calendar month)
echo   run_monthly_pipeline.bat YYYY MM               (specific month, e.g. 2026 4)
echo   run_monthly_pipeline.bat YYYY MM skip_ai       (skip AI call, only aggregates)
echo.
echo Outputs (in outputs\):
echo   monthly_performance_report_YYYY-MM.md
echo   monthly_performance_report_YYYY-MM.json
echo   monthly_recommendations_YYYY-MM.csv
echo   monthly_aggregates_YYYY-MM.json
echo   monthly_clevel_report_YYYY-MM.html
exit /b 0
