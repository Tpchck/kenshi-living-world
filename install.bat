@echo off
rem One-click setup & verification wizard for Kenshi: Living World on Meitou.
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

tasklist | findstr /i "MeitouClient.exe kenshi_x64.exe" >nul && (
    echo Close Kenshi / MeitouClient before installing.
    pause
    exit /b 1
)

set "PY="
where python >nul 2>&1 && (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    where py >nul 2>&1 && (
        py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)" >nul 2>&1 && set "PY=py -3"
    )
)
if not defined PY call :find_python
if not defined PY (
    echo Python 3.12+ not found. Attempting automatic install via winget...
    where winget >nul 2>&1 || (
        echo [FAIL] winget is not available. Install Python 3.12+ from https://www.python.org/downloads/ and check "Add python.exe to PATH".
        pause
        exit /b 1
    )
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    call :find_python
)
if not defined PY (
    echo [FAIL] Python 3.12+ could not be located after install. Restart this window or install from https://www.python.org/downloads/
    pause
    exit /b 1
)

%PY% -I -X utf8 tools\setup_wizard.py %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%

:find_python
for %%D in ("%LOCALAPPDATA%\Programs\Python" "%ProgramFiles%") do (
    if exist "%%~D" (
        for /d %%P in ("%%~D\Python3*") do (
            if exist "%%~P\python.exe" (
                "%%~P\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)" >nul 2>&1 && set PY="%%~P\python.exe"
            )
        )
    )
)
exit /b 0
