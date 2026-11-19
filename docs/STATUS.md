# STATUS (2026-11-19, вечер). Читать первым; переписывается целиком.

Установлено 19.11 вечером (mods.cfg 663 мода, verify_all OK, 97 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway): сейвы Horus 3–7. Сейв совместим: VERSION не поднят, sid на месте,
слоты состояния (S.town, S.ext, S.base.ore) остаются в сейве и не читаются. Семя мира закреплено (794933059).

Курс (18.11): рантайм — на данные волнами по docs/core/ARCH.md: runtime_off → сессия → удаление и закрытие путей.

## Волна 1 — удалена (установка 19.11 09:10; сессия 18.11 13:24–13:52 «чисто»)
Удалены KMM_Fates, KMM_Herds, KMM_Veterans, kmm_town.lua, моды KMM_Rumors и KMM_Ore (disabled); пути — коммит a4f55e1.

## Волна 2 — этап runtime_off (установлено 19.11 09:10)
runtime_off: nemesis, outlaws, recruitrace, elite (хук преступлений Outlaws тоже молчит).
Данные synergy: узнавание (58 пакетов лидеров), 30 охот «KMM hunt», месть за босса (41 из 42), игроку без базы тоже.
Элита: замок special squads — ванильное «player enemy» HN/UC. Инвариант campaign_starts: 113 кампаний с запуском.

## Видеопамять — KMM_Vram (1-й уровень 09:24, 2-й 13:00)
Вылет 18.11: nvlddmkm 153 → DEVICE_HUNG. Копии тяжёлых текстур под теми же именами (tools/vram/shrink.py, реестр
rules/vram.json): DDS 4096 → 2048, несжатые → DXT, 2-й уровень (броня/оружие/персонажи) → 1024. Сессия 19.11: 242 копии
загружены, GPU-сбоев нет. Ландшафт и здания не трогаются; бинарники вне git.

## Вылет 19.11 13:26 (сессия 13:03–13:26 на 08b87ab)
0xC0000005 Kenshi_x64+0x35892F, главный поток, обновление тела персонажа. Код собирает имя анимации «shoulder lift <сторона>»
(подъём тела на плечо) и берёт null из виртуального вызова. Аварийный сейв: Child Thief (Shinobi Thieves, раса
1535099-ChildrenOfKenshi) несёт Beansprout (Dark Hive); в квиксейве за 20 с до этого — нет. WorkForCats, RentTower и
SquadAutonomy в стеке — сквозные хуки обновления. Причина до конца не доказана: подъём тела ребёнком (CK меняет расу
setRace на лету). Данных-рычага нет; сторонний мод не правится. Если вылет повторится на подъёме — разбирать CK.
Починено данными (fix.asset_fix, инвариант в verify_all: путь mesh у MAP_FEATURES и RACE в игре должен существовать):
Fractal_Distiller_Feature → Tarsand_Fractal_Distiller01_Tower.mesh (ошибка mesh за 1 с до вылета), AshDomeComplex →
AshDome-RUIN-WallS-EXT01.mesh, 4 дубля «Greenlander Child» → меши ChildrenOfKenshi, Behemoth Arm female → свой male.
KMM_Vram: копии из character/animal не побеждали (группа ресурсов Characters ищется раньше General): копия кладётся в
папку той же группы (character/textures, particles/textures). +25 текстур из лога 19.11 (Machinists 123/123 n,
RadiantWindmill и др.): 286 копий, ~−2217 МБ.

## Шрифт и иконки (установлено 19.11 13:00; default_icon в сессии 19.11: 11 против 209)
fix.font_fold: видимые тексты сведены к кодам шрифта 32–126, 8127–8217 (160 записей); буква вне шрифта роняет сборку.
Иконки, которых нет ни в одном моде, — icon_fix.rescue (map, имя + .png, default_icon2.png).

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| Волна 1 удалена | KenshiLua.log без «KMM_Fates/Herds/Veterans/Rumors/kmm_town/kmm_ore»; health без ошибок KMM |
| Волна 2 runtime_off | probe.log: mod_Nemesis/Outlaws/RecruitRace off (статус off, не fail); логи этих модулей не растут |
| Охоты и месть | «KMM hunt» / «KMM revenge» кампания в сейве после встречи с бандой |
| Элита | отряд «KMM Elite …» в мире только при вражде игрока с HN/UC |
| Состояние мира | KenshiLua.log «world state loaded via …»; «deserialize failed» — только если не сработали и запасные файлы |
| Видеопамять | kenshi.log: Whipbot_NRM, Sailback_DIF, 123.dds грузятся ≤2048; нет nvlddmkm 153 и DEVICE_HUNG |
| Вылет 13:26 | kenshi_info: нет «Loaded mesh doesn't exist»; crash.txt без +0x35892F |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки; волна 1 runtime_off; KMM_Vram (242 копии загружены 19.11) | подтверждено |
| Волна 1 удаление, волна 2 runtime_off, элита данными | установлено 19.11, не проверено |
| Deeds, Stock/цены, хроника, пленники, свидетели; Diplo, Self, Tempo, Siege, RelicRace | признаки 17.11 / установлено |

## Открыто
- Волна 3 (Diplo на ванильные отношения; runtime_off traces, siege, relicrace, stock, conductor) — подготовка без установки
  (заслонки Siege/RelicRace/хуков дирижёра в git stash «wave3 gates»).
- FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log.
