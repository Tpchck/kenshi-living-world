# STATUS (2026-11-19, день). Читать первым; переписывается целиком.

Установлено 19.11 13:00 (mods.cfg 663 мода, verify_all OK, 97 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway): сейвы Horus 3–7. Сейв совместим: VERSION не поднят, sid на месте,
слоты состояния (S.town, S.ext, S.base.ore) остаются в сейве и не читаются. Семя мира закреплено (794933059).

Курс (18.11): рантайм — на данные волнами по docs/core/ARCH.md: runtime_off → сессия → удаление и закрытие путей.

## Волна 1 — удалена (установка 19.11 09:10; сессия 18.11 13:24–13:52 «чисто»)
Удалены: KMM_Fates, KMM_Herds, KMM_Veterans, kmm_town.lua (KMM_Town.mod остаётся), моды KMM_Rumors и KMM_Ore (disabled).
Закрытые пути — коммит a4f55e1 (Outlaws/Diplo/Nemesis → Fates/Rumors, рудник ORE4, приём изделий Town в Stock, пробы).
Замены: shoppingecon, ванильная добыча, synergy, биомные спавны, «KMM <фракция> Veterans» в барах 75 городов.

## Волна 2 — этап runtime_off (установлено 19.11 09:10)
runtime_off: nemesis, outlaws, recruitrace, elite (хук преступлений Outlaws тоже молчит).
Данные synergy: узнавание (монологи met/hate в 58 пакетах лидеров банд); 29 охот «KMM hunt: <банда>» — старт
монологом встречавшего игрока врага (trigger campaign 12–72 ч, 50 %); месть за босса — враждебная реплика фракции
жертвы запускает её кампанию мести (12–72 ч, 25 %, 41 из 42), игроку без базы тоже.
Элита (вариант В): замок special squads — ванильное «player enemy» HN/UC, без ws_set; сейвы Horus 5/7: движок держит
замок сам (слоты есть, бойцов нет). sid KMM_Elite.mod не сдвинуты.
Инвариант сборки campaign_starts (verify_all): 113 кампаний KMM, у каждой есть запуск.

## Видеопамять — KMM_Vram (1-й уровень 09:24, 2-й 13:00)
Вылет 18.11 13:52: nvlddmkm 153 → DEVICE_HUNG. Аудит kenshi.log (tools/vram/audit.py): 2051 текстура, ~4946 МБ с мипами;
тяжёлых 104 (56 со стороной 4096, 48 несжатых 2048), 1854 МБ. При одинаковом имени движок берёт последний путь ресурса
(90 из 94 дублей), KMM_Vram стоит после KMM_Fix. 96 ужатых копий (tools/vram/shrink.py, реестр rules/vram.json):
DDS 4096 → 2048 тем же DXT, несжатые DDS 2048 → DXT5/DXT1, PNG 2048 → 1024, мипы полные; экономия ~1292 МБ.
Второй уровень включён сразу (ARCH: вылет хуже потери детали): броня/оружие/персонажи по пути в моде → 1024; всего 262
копии, ~−2024 МБ, ожидаемо ~2,9 ГБ. Ландшафт, здания, частицы не трогаются; бинарники вне git. settings.cfg: «texture resolution gimping=1» (файл игрока, не правится; ужимает вдвое только ~350 DDS с _hi).

## Шрифт и иконки (установлено 19.11 13:00)
Шрифт игры рисует коды 32–126 и 8127–8217. fix.font_fold (последний шаг потока fix): имя и описание видимых типов, text*
реплик — … → ..., “ ” → ", é → e, прочие символы снимаются; 160 записей. Буква вне шрифта (кириллица, иероглифы) роняет
сборку — инвариант в verify_all через холостую сборку. synergy берёт имена после rename_auto (реплики мести 710159/
710305/710308: «Reaver Blooded», не 流血掠夺者); внутренние имена записей прежние (sid_lock); добавились охота банды
KillerRobot и плакат Reaver Blooded (новые sid в конце). Иконки, которых нет ни в одном моде (icon_fix.rescue): map
в fix.json (3 книги Believer, PonchoG, FishSticks), имя + .png (Tamago-yaki), иначе default_icon2.png (Tight Rags 4, GenMod 2,
EXTRAS 2, Strangers 1); копии в KMM_Fix/icons. Тестовый старт Severin скрыт REMOVED (было в данных).

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| Волна 1 удалена | KenshiLua.log без «KMM_Fates/Herds/Veterans/Rumors/kmm_town/kmm_ore»; health без ошибок KMM |
| Волна 2 runtime_off | probe.log: mod_Nemesis/Outlaws/RecruitRace off (статус off, не fail); логи этих модулей не растут |
| Охоты и месть | «KMM hunt» / «KMM revenge» кампания в сейве после встречи с бандой |
| Элита | отряд «KMM Elite …» в мире только при вражде игрока с HN/UC |
| Состояние мира | KenshiLua.log «world state loaded via …»; «deserialize failed» — только если не сработали и запасные файлы |
| Видеопамять | audit.py: сумма ~2,9 ГБ; нет nvlddmkm 153 и DEVICE_HUNG |
| Иконки | MyGUI.log: нет «Texture 'default_icon.png' not found» (18.11: 209) |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки; волна 1 runtime_off | подтверждено |
| Волна 1 удаление, волна 2 runtime_off, элита данными | установлено 19.11, не проверено |
| Deeds, Stock/цены, хроника, пленники, свидетели; Diplo, Self, Tempo, Siege, RelicRace | признаки 17.11 / установлено |

## Открыто
- Волна 3 (Diplo на ванильные отношения; runtime_off traces, siege, relicrace, stock, conductor) — подготовка без установки.
- FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log.
