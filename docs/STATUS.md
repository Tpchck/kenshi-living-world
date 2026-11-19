# STATUS (2026-11-19, утро). Читать первым; переписывается целиком.

Установлено 19.11 09:24 (mods.cfg 663 мода, verify_all OK, 97 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway): сейвы Horus 3–7. Сейв совместим: VERSION не поднят, sid на месте,
слоты состояния (S.town, S.ext, S.base.ore) остаются в сейве и не читаются. Семя мира закреплено (794933059).

## Курс (18.11)
Рантайм — на данные волнами по docs/core/ARCH.md: runtime_off → сессия без ошибок → удаление и закрытие путей.

## Волна 1 — удалена (установка 19.11 09:10; сессия 18.11 13:24–13:52 «чисто»)
Удалены: KMM_Fates, KMM_Herds, KMM_Veterans (init дирижёра), kmm_town.lua (данные KMM_Town.mod остаются), моды KMM_Rumors
и KMM_Ore (load_order disabled, папки сняты из Kenshi\mods при установке, снимок pre_install).
Закрытые пути: Outlaws→Fates (найм главаря, охотник-герой, экспорты add_bounty/native_bounty); Diplo→Fates (вызов на
поединок героям); Nemesis→Rumors (journaled, chronicled, greet_said); рудник игрока ORE4 в дирижёре (player_mined,
town_mined, base_ore, ore_claim, налог tax_try, мотив рейда «ore», ценность рудника в Nemesis/Traces; параметры
ore.claim/raid/tax/worth вычищены); Stock: приём изделий Town (made, vis_made, take/add/workshop/put_item/pick_item);
поток town больше не пишет kmm_town_data.lua; Probe: пробы ore_nodes, ore_module, carrier_api и mod_* удалённых модулей
сняты; session_report: маркеры fates/rumors/U3; save_replay, test_runtime, smoke, herds.json, gen_herds.py.
Замены данными (с 18.11): торговля — shoppingecon + ванильное пополнение; добыча — ванильная; реакции мира — synergy;
стада — биомные спавны; ветераны — «KMM <фракция> Veterans» в bar squads 75 городов (25 %).

## Волна 2 — этап runtime_off (установлено 19.11 09:10)
runtime_off: nemesis, outlaws, recruitrace, elite (хук преступлений Outlaws тоже молчит).
Данные synergy: узнавание (монологи met/hate в 58 пакетах лидеров банд); 29 охот «KMM hunt: <банда>» — старт
монологом встречавшего игрока врага (trigger campaign 12–72 ч, 50 %); месть за босса — враждебная реплика фракции
жертвы запускает её кампанию мести (12–72 ч, 25 %, 41 из 42), игроку без базы тоже.
Элита (вариант В ARCH 19.11): замок special squads «KMM Elite Phoenix Seraphs / Tenka Gusoku Guard» — ванильное
«player enemy» своей фракции (Holy Nation / United Cities), без ws_set. Сейвы Horus 5/7: слоты sq0/sq1 фракций есть,
бойцов элиты нет — движок держит замок отряда сам. sid KMM_Elite.mod не сдвинуты.
Инвариант сборки campaign_starts (verify_all): 113 кампаний KMM, у каждой есть запуск.

## Видеопамять — KMM_Vram (установлено 19.11 09:24)
Вылет 18.11 13:52: nvlddmkm 153 → DEVICE_HUNG. Аудит kenshi.log (tools/vram/audit.py): 2051 текстура, ~4946 МБ с мипами;
тяжёлых 104 (56 со стороной 4096, 48 несжатых 2048), 1854 МБ. При одинаковом имени движок берёт последний путь ресурса
(90 из 94 дублей), KMM_Vram стоит после KMM_Fix. 96 ужатых копий (tools/vram/shrink.py, реестр rules/vram.json):
DDS 4096 → 2048 тем же DXT, несжатые DDS 2048 → DXT5/DXT1, PNG 2048 → 1024, мипы полные; экономия ~1292 МБ.
Второй уровень (rules/vram.json level2.enabled, выкл.): броня/оружие/персонажи 2048 → 1024, 209 текстур, ~−1170 МБ —
включить, если в сессии снова nvlddmkm 153 / DEVICE_HUNG. Ландшафт и здания не трогаются; бинарники вне git. settings.cfg: «texture resolution gimping=1» (файл игрока, не правится; ужимает вдвое только ~350 DDS с _hi).

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| Волна 1 удалена | KenshiLua.log без «KMM_Fates/Herds/Veterans/Rumors/kmm_town/kmm_ore»; health без ошибок KMM |
| Волна 2 runtime_off | probe.log: mod_Nemesis/Outlaws/RecruitRace off (статус off, не fail); логи этих модулей не растут |
| Охоты и месть | «KMM hunt» / «KMM revenge» кампания в сейве после встречи с бандой |
| Элита | отряд «KMM Elite …» в мире только при вражде игрока с HN/UC |
| Состояние мира | KenshiLua.log «world state loaded via …»; «deserialize failed» — только если не сработали и запасные файлы |
| Ветераны | отряд «KMM … Veterans» в баре города (сейв, kmod.py) |
| Видеопамять | audit.py: сумма МБ ниже ~3650; kenshi.log «Texture: Wall4_Diff.dds … 2048x2048»; нет nvlddmkm 153 |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки; волна 1 runtime_off | подтверждено |
| Волна 1 удаление, волна 2 runtime_off, элита данными | установлено 19.11, не проверено |
| Deeds, Stock/цены, хроника, пленники, свидетели; Diplo, Self, Tempo, Siege, RelicRace | признаки 17.11 / установлено |

## Открыто
- Очередь архитектора 19.11: шрифт (знаки вне 32–126/8127–8217), тестовый старт, битые иконки, инвариант в verify_all.
- FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log.
