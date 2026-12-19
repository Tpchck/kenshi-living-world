@echo off
rem Starts the build on Meitou (docs/decisions/0019). The original game is not changed: Meitou reads its files.
chcp 65001 >nul
cd /d "%~dp0"
tasklist | findstr /i "MeitouClient.exe kenshi_x64.exe" >nul && (echo A game is already running. & pause & exit /b 1)
set "GAME="
for /f "delims=" %%v in ('dir /b /ad /on "state\meitou_bin\v*"') do for /d %%d in ("state\meitou_bin\%%v\Meitou-*-win-x64") do set "GAME=%%~fd"
if not defined GAME (echo Meitou is not found in state\meitou_bin & pause & exit /b 1)
python -I -X utf8 tools\meitou\mods_cfg.py --out build\meitou_mods.cfg --settings || (pause & exit /b 1)
if not exist logs mkdir logs
set "KMM_LOG_DIR=%~dp0logs"
set "CFG=%~dp0build\meitou_mods.cfg"
cd /d "%GAME%"
start "" MeitouClient.exe --mods-cfg "%CFG%"
