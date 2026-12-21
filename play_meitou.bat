@echo off
rem Starts the build on Meitou (docs/decisions/0019). The original game is not changed: Meitou reads its files.
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
tasklist | findstr /i "MeitouClient.exe kenshi_x64.exe" >nul && (echo A game is already running. & pause & exit /b 1)
set "GAME="
for /f "delims=" %%v in ('dir /b /ad /on "state\meitou_bin\v*"') do for /d %%d in ("state\meitou_bin\%%v\Meitou-*-win-x64") do set "GAME=%%~fd"
if not defined GAME (echo Meitou is not found in state\meitou_bin & pause & exit /b 1)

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
    echo Python 3.12+ not found. Run install.bat first.
    pause
    exit /b 1
)

%PY% -I -X utf8 tools\meitou\mods_cfg.py --out build\meitou_mods.cfg --settings || (pause & exit /b 1)
if not exist logs mkdir logs
set "KMM_LOG_DIR=%~dp0logs"
set "CFG=%~dp0build\meitou_mods.cfg"
cd /d "%GAME%"
start "" MeitouClient.exe --mods-cfg "%CFG%"
exit /b 0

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
