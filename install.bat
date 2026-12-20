@echo off
rem One-click setup & verification wizard for Kenshi: Living World on Meitou.
chcp 65001 >nul
cd /d "%~dp0"
tasklist | findstr /i "MeitouClient.exe kenshi_x64.exe" >nul && (echo Close Kenshi / MeitouClient before installing. & pause & exit /b 1)
python -I -X utf8 tools\setup_wizard.py %*
pause
