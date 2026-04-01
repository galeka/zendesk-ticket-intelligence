@echo off
setlocal EnableExtensions

echo ===============================
echo AI Ticket Pipeline - Weekly Run
echo ===============================

REM ===== MOVE TO SCRIPT DIRECTORY (PORTABLE) =====
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"
if not exist "logs" mkdir "logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "RUN_TS=%%i"
set "LOG_FILE=logs\pipeline_%RUN_TS%.log"

REM ===== MODE ARGUMENT =====
REM Usage:
REM   run_weekly_pipeline.bat          -> fetch mode (default)
REM   run_weekly_pipeline.bat fetch    -> fetch mode
REM   run_weekly_pipeline.bat nofetch  -> skip fetch mode
REM   run_weekly_pipeline.bat help     -> show help
set "MODE=fetch"
if /I "%~1"=="fetch" set "MODE=fetch"
if /I "%~1"=="nofetch" set "MODE=nofetch"
if /I "%~1"=="help" goto :help
if /I "%~1"=="/?" goto :help

echo Working directory: %CD%
echo Log file         : %LOG_FILE%
echo ============================================== > "%LOG_FILE%"
echo AI Ticket Pipeline Run - %DATE% %TIME%>> "%LOG_FILE%"
echo Working directory: %CD%>> "%LOG_FILE%"
echo ==============================================>> "%LOG_FILE%"

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found.
    echo Run the setup script first: powershell -ExecutionPolicy Bypass -File .\create_env.ps1
    >> "%LOG_FILE%" echo [ERROR] Virtual environment not found.
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] .env file not found in the project root.
    echo Create a .env file and fill in your Zendesk and OpenAI credentials.
    >> "%LOG_FILE%" echo [ERROR] .env file not found.
    exit /b 1
)

echo Activating virtual environment...
>> "%LOG_FILE%" echo Activating virtual environment...
call "venv\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment.
    >> "%LOG_FILE%" echo [ERROR] Failed to activate virtual environment.
    exit /b 1
)

REM ===== GET YEAR =====
for /f %%i in ('powershell -NoProfile -Command "(Get-Date).Year"') do set "YEAR=%%i"

REM ===== GET ISO WEEK NUMBER =====
for /f %%i in ('powershell -NoProfile -Command "(Get-Culture).Calendar.GetWeekOfYear((Get-Date),[System.Globalization.CalendarWeekRule]::FirstFourDayWeek,[DayOfWeek]::Monday)"') do set "WEEK=%%i"
if 1%WEEK% LSS 110 set "WEEK=0%WEEK%"

REM ===== FETCH YEAR DEFAULT =====
if "%FETCH_YEAR%"=="" set "FETCH_YEAR=%YEAR%"

set "PIPELINE_SUFFIX=%YEAR%week%WEEK%"

echo.
echo Pipeline mode  : %MODE%
echo Pipeline suffix: %PIPELINE_SUFFIX%
echo Fetch year     : %FETCH_YEAR%
echo.
>> "%LOG_FILE%" echo Pipeline mode  : %MODE%
>> "%LOG_FILE%" echo Pipeline suffix: %PIPELINE_SUFFIX%
>> "%LOG_FILE%" echo Fetch year     : %FETCH_YEAR%

echo Running AI Ticket Pipeline...
if /I "%MODE%"=="nofetch" (
    >> "%LOG_FILE%" echo Command: python -m src.run_weekly_pipeline --year %YEAR% --week %WEEK% --skip-fetch
    python -m src.run_weekly_pipeline --year %YEAR% --week %WEEK% --skip-fetch >> "%LOG_FILE%" 2>&1
) else (
    >> "%LOG_FILE%" echo Command: python -m src.run_weekly_pipeline --year %YEAR% --week %WEEK% --fetch-year %FETCH_YEAR%
    python -m src.run_weekly_pipeline --year %YEAR% --week %WEEK% --fetch-year %FETCH_YEAR% >> "%LOG_FILE%" 2>&1
)

if errorlevel 1 (
    echo.
    echo [ERROR] Pipeline failed. See details in %LOG_FILE%.
    >> "%LOG_FILE%" echo [ERROR] Pipeline failed.
    exit /b 1
)

echo.
echo Pipeline completed successfully.
echo Output files are available in the outputs folder.
echo Full log saved to: %LOG_FILE%
>> "%LOG_FILE%" echo [OK] Pipeline completed successfully.
>> "%LOG_FILE%" echo End time: %DATE% %TIME%
exit /b 0

:help
echo Usage:
echo   run_weekly_pipeline.bat [fetch^|nofetch]
echo.
echo Examples:
echo   run_weekly_pipeline.bat
echo   run_weekly_pipeline.bat fetch
echo   run_weekly_pipeline.bat nofetch
exit /b 0
