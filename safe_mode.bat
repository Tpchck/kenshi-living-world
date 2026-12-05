@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Safe mode turns the KMM_* mods off. A save played with them may lose objects without them
echo at the next save: do not save over it. A copy of the campaign is in backup\saves
python tools\release.py safe
pause
