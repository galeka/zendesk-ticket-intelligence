@echo off
REM ============================================================
REM  Backlog & Aging Ticket Report - Windows
REM  Advance.AI | Zendesk Weekly Statistics
REM
REM  Usage (non-interactive):
REM    run_backlog_report.bat              -- interactive menu
REM    run_backlog_report.bat sample       -- data sampel
REM    run_backlog_report.bat existing     -- data CSV existing
REM    run_backlog_report.bat fetch        -- tarik dari Zendesk
REM
REM  Dengan tanggal custom:
REM    run_backlog_report.bat sample  2026-04-25 2026-05-01
REM    run_backlog_report.bat fetch   2026-04-25 2026-05-01
REM ============================================================

setlocal enabledelayedexpansion

REM ── Move to script directory ──────────────────────────────
cd /d "%~dp0"

REM ── Banner ────────────────────────────────────────────────
echo.
echo  ==================================================
echo   Backlog ^& Aging Ticket Report
echo   Advance.AI ^| Zendesk Weekly Statistics
echo  ==================================================
echo.

REM ── Parse first argument ──────────────────────────────────
set "ARG_MODE=%~1"
set "ARG_START=%~2"
set "ARG_END=%~3"

if /i "%ARG_MODE%"=="help"     goto :show_help
if /i "%ARG_MODE%"=="-h"       goto :show_help
if /i "%ARG_MODE%"=="--help"   goto :show_help
if /i "%ARG_MODE%"=="sample"   goto :run_sample
if /i "%ARG_MODE%"=="existing" goto :run_existing
if /i "%ARG_MODE%"=="fetch"    goto :run_fetch
if "%ARG_MODE%"==""            goto :interactive_menu

echo [ERROR] Mode tidak dikenal: %ARG_MODE%
echo Gunakan: sample ^| existing ^| fetch ^| help
exit /b 1

REM ──────────────────────────────────────────────────────────
:interactive_menu
echo  Pilih sumber data:
echo.
echo    1) Sample Data    - data contoh bawaan (tidak perlu file/API)
echo    2) Existing CSV   - pakai CSV tiket yang sudah ada di project
echo    3) Fetch Zendesk  - tarik data live dari Zendesk API
echo.
set /p "MENU_CHOICE=Pilihan [1/2/3]: "

if "%MENU_CHOICE%"=="1" (
    set "SELECTED_MODE=sample"
    goto :ask_dates
)
if "%MENU_CHOICE%"=="2" (
    set "SELECTED_MODE=existing"
    goto :ask_dates
)
if "%MENU_CHOICE%"=="3" (
    set "SELECTED_MODE=fetch"
    call :check_env_file
    if errorlevel 1 exit /b 1
    goto :ask_dates
)

echo [ERROR] Pilihan tidak valid.
exit /b 1

:ask_dates
echo.
echo  Periode laporan:
echo  Kosongkan untuk default (7 hari terakhir)
echo.
set /p "START_DATE=Start date (YYYY-MM-DD) [Enter=auto]: "
set /p "END_DATE=End date   (YYYY-MM-DD) [Enter=hari ini]: "
echo.
set "ARG_START=%START_DATE%"
set "ARG_END=%END_DATE%"
goto :run_with_mode

REM ──────────────────────────────────────────────────────────
:run_sample
set "SELECTED_MODE=sample"
goto :run_with_mode

:run_existing
set "SELECTED_MODE=existing"
goto :run_with_mode

:run_fetch
call :check_env_file
if errorlevel 1 exit /b 1
set "SELECTED_MODE=fetch"
goto :run_with_mode

REM ──────────────────────────────────────────────────────────
:run_with_mode
call :detect_python
if errorlevel 1 (
    echo [ERROR] Python 3.8+ tidak ditemukan.
    echo Install Python dari https://python.org
    echo Pastikan Python ditambahkan ke PATH.
    pause
    exit /b 1
)

call :activate_venv

REM ── Build timestamp for log ───────────────────────────────
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set "DT=%%I"
set "TS=%DT:~0,8%_%DT:~8,6%"

if not exist "logs" mkdir logs
set "LOG_FILE=logs\backlog_report_%TS%.log"

REM ── Build command ─────────────────────────────────────────
set "CMD=%PYTHON_BIN% generate_backlog_report.py --mode %SELECTED_MODE%"

if not "%ARG_START%"=="" set "CMD=%CMD% --start-date %ARG_START%"
if not "%ARG_END%"==""   set "CMD=%CMD% --end-date %ARG_END%"

echo [INFO] Python : %PYTHON_BIN%
echo [INFO] Mode   : %SELECTED_MODE%
if not "%ARG_START%"=="" echo [INFO] Start  : %ARG_START%
if not "%ARG_END%"==""   echo [INFO] End    : %ARG_END%
echo [INFO] Log    : %LOG_FILE%
echo.
echo [INFO] Menjalankan: %CMD%
echo.

%CMD% 2>&1 | tee "%LOG_FILE%"
set "EXIT_CODE=!errorlevel!"

echo.
if "%EXIT_CODE%"=="0" (
    echo [OK]   Report berhasil dibuat. Cek folder outputs\
    echo [LOG]  Log tersimpan di: %LOG_FILE%
    echo.

    REM ── Find latest HTML and offer to open ────────────────
    set "LATEST_HTML="
    for /f "delims=" %%F in ('dir /b /o-d "outputs\backlog_report_*.html" 2^>nul') do (
        if "!LATEST_HTML!"=="" set "LATEST_HTML=outputs\%%F"
    )

    if not "!LATEST_HTML!"=="" (
        set /p "OPEN_IT=Buka laporan di browser? [Y/n]: "
        if /i "!OPEN_IT!"=="" set "OPEN_IT=Y"
        if /i "!OPEN_IT!"=="Y" (
            start "" "!LATEST_HTML!"
        )
    )
) else (
    echo [ERROR] Script gagal (exit code: %EXIT_CODE%)
    echo Cek detail di: %LOG_FILE%
)

echo.
pause
exit /b %EXIT_CODE%

REM ──────────────────────────────────────────────────────────
:detect_python
REM Try python, python3, py in order
set "PYTHON_BIN="

for %%P in (python python3 py) do (
    if "!PYTHON_BIN!"=="" (
        where %%P >nul 2>&1
        if not errorlevel 1 (
            for /f "tokens=2" %%V in ('%%P --version 2^>^&1') do (
                for /f "tokens=1,2 delims=." %%A in ("%%V") do (
                    if %%A GEQ 3 (
                        if %%A GTR 3 (
                            set "PYTHON_BIN=%%P"
                        ) else (
                            if %%B GEQ 8 set "PYTHON_BIN=%%P"
                        )
                    )
                )
            )
        )
    )
)

if "!PYTHON_BIN!"=="" exit /b 1
exit /b 0

REM ──────────────────────────────────────────────────────────
:activate_venv
if exist "venv\Scripts\activate.bat" (
    echo [INFO] Aktivasi virtual environment (venv)...
    call venv\Scripts\activate.bat
) else if exist ".venv\Scripts\activate.bat" (
    echo [INFO] Aktivasi virtual environment (.venv)...
    call .venv\Scripts\activate.bat
)
REM re-detect python after venv activation
call :detect_python
exit /b 0

REM ──────────────────────────────────────────────────────────
:check_env_file
if not exist ".env" (
    echo.
    echo [ERROR] File .env tidak ditemukan.
    echo.
    echo Buat file .env di root project dengan isi:
    echo   ZENDESK_SUBDOMAIN=your-subdomain
    echo   ZENDESK_USER_EMAIL=your@email.com
    echo   ZENDESK_API_TOKEN=your_api_token
    echo.
    pause
    exit /b 1
)
REM Check required keys
set "ENV_OK=1"
findstr /i "ZENDESK_SUBDOMAIN=" .env >nul 2>&1 || (
    echo [WARN] ZENDESK_SUBDOMAIN tidak ditemukan di .env
    set "ENV_OK=0"
)
findstr /i "ZENDESK_USER_EMAIL=" .env >nul 2>&1 || (
    echo [WARN] ZENDESK_USER_EMAIL tidak ditemukan di .env
    set "ENV_OK=0"
)
findstr /i "ZENDESK_API_TOKEN=" .env >nul 2>&1 || (
    echo [WARN] ZENDESK_API_TOKEN tidak ditemukan di .env
    set "ENV_OK=0"
)
if "%ENV_OK%"=="0" (
    echo [WARN] Lengkapi .env sebelum menggunakan mode fetch.
    echo.
)
exit /b 0

REM ──────────────────────────────────────────────────────────
:show_help
echo Usage:
echo   run_backlog_report.bat                     -- interactive menu
echo   run_backlog_report.bat sample              -- data sampel
echo   run_backlog_report.bat existing            -- CSV existing
echo   run_backlog_report.bat fetch               -- fetch Zendesk API
echo.
echo Dengan tanggal custom:
echo   run_backlog_report.bat sample  2026-04-25 2026-05-01
echo   run_backlog_report.bat fetch   2026-04-25 2026-05-01
echo.
exit /b 0
