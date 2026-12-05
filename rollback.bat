@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Rollback restores the previous build. A save written by the new build may lose objects under the old one
echo at the next save. A copy of the campaign made before the operation is in backup\saves
python tools\release.py rollback
pause
