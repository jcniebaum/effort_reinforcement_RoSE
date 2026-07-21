@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM Run Experiment (Windows)
REM Mirrors run_experiment.bash: dependency checks, timestamped log,
REM uv sync in config/, uv run python experiment.py, log
REM rename with subject number on exit.
REM
REM Double-click or run from `cmd.exe`. For PowerShell, wrap: cmd /c run_experiment.cmd

set "EYNA_STATE_MACHINE=true"

REM Resolve script directory
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "WORKING_DIR=%SCRIPT_DIR%"
cd /d "%WORKING_DIR%"

REM Timestamped log
if not exist "%SCRIPT_DIR%\data\logs" mkdir "%SCRIPT_DIR%\data\logs"
for /f %%A in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TIMESTAMP=%%A"
set "LOG_FILE=%SCRIPT_DIR%\data\logs\temp_%TIMESTAMP%.txt"

REM Tee via PowerShell: run this script's core body, capture stdout+stderr
REM to both console and log. The rest of the script runs inside a subshell.
REM We detect our own re-invocation via the __EYNA_TEE flag.
if "%__EYNA_TEE%"=="1" goto :body

set "__EYNA_TEE=1"
powershell -NoProfile -Command "& { cmd /c '\"%~f0\"' 2>&1 | Tee-Object -FilePath '%LOG_FILE%' }"
set "EXIT_CODE=!ERRORLEVEL!"
call :rename_log
exit /b !EXIT_CODE!

:body

echo ================================================================
echo Script started at: %date% %time%
echo Script path: %~f0
echo Log file: %LOG_FILE%
echo ================================================================
echo Current working Directory: %WORKING_DIR%
echo.

REM ---- Dependency checks ----
echo ================================================================
echo Checking for dependencies
echo ----------------------------------------------------------------

where uv >nul 2>nul
if errorlevel 1 (
    echo ERROR: uv not installed. See EYNA docs.
    echo    1. Install uv ^(PowerShell^): powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 ^| iex"
    echo    2. Restart your shell
    echo    3. Verify: uv --version
    exit /b 1
)
echo uv installed OK

for /f "tokens=*" %%V in ('uv --version 2^>^&1') do set "UV_VER_LINE=%%V"
echo uv version: %UV_VER_LINE% ^(uv manages Python 3.11 automatically^)
echo ================================================================
echo.

REM ---- uv sync ----
echo ================================================================
echo Installing experiment dependencies (uv sync)
echo ----------------------------------------------------------------
cd /d "%WORKING_DIR%\config" || (echo ERROR: cannot cd to config/ ^& exit /b 1)
uv sync
if errorlevel 1 (
    echo ERROR: uv sync failed
    exit /b 1
)
echo ================================================================
echo Dependencies installed successfully
echo ================================================================
echo.

REM ---- Run experiment ----
echo ================================================================
echo Running Experiment with uv (Python 3.11, uv-managed)
echo ----------------------------------------------------------------
uv run python ..\experiment\experiment.py
set "RUN_EXIT=!ERRORLEVEL!"
if !RUN_EXIT! neq 0 (
    echo ERROR: experiment exited with code !RUN_EXIT!
    exit /b !RUN_EXIT!
)
echo Experiment completed successfully.
echo ================================================================

exit /b 0

:rename_log
REM Scan log for "Subject: N" and rename if found
if not exist "%LOG_FILE%" goto :eof
for /f "tokens=*" %%L in ('powershell -NoProfile -Command "(Select-String -Path '%LOG_FILE%' -Pattern 'Subject:\s*(\d+)' | Select-Object -First 1).Matches.Groups[1].Value"') do set "SUBJECT_NUM=%%L"
if not "%SUBJECT_NUM%"=="" (
    set "NEW_LOG=%SCRIPT_DIR%\data\logs\subject_%SUBJECT_NUM%_%TIMESTAMP%.txt"
    move /y "%LOG_FILE%" "!NEW_LOG!" >nul 2>nul
    echo Full log saved to: !NEW_LOG!
) else (
    echo Full log saved to: %LOG_FILE%
)
goto :eof
