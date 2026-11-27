@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Аварийный режим выключает моды KMM_*. Сейв, игранный с ними, без них может потерять объекты
echo при следующем сохранении: не пересохраняйте его. Копия кампании лежит в backup\saves
python tools\release.py safe
pause
