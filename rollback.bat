@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Откат возвращает прежнюю сборку. Сейв, записанный новой сборкой, под старой может потерять объекты
echo при следующем сохранении. Копия кампании перед операцией лежит в backup\saves
python tools\release.py rollback
pause
