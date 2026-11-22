# STATUS (2026-11-22, 23:55). Читать первым; переписывается целиком.

Установлено 22.11 в 23:52: старт Castaway в Flats Lagoon (этот коммит); 21.11: мир старта (482e3d8), kmod REMOVED, модули,
силовая броня (19:11); mods.cfg 669. Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.6.0.

## Старт Castaway (плейтест 22.11; fix.json survival_start, castaway_world; tools/streams/castaway.py) — только новая игра
Единственный старт в меню (Relic Test скрыт REMOVED, его записи и sid 790001-790004 остались: они в установленном KMM_Fix).
Отряд 6: ведёт Castaway old hand (боевые 55 +/-5 = 50-60), Castaway veteran (45 +/-10 = 35-55), 4 Castaway (30 +/-10 = 20-40);
прочие и атрибуты 26 с разбросом шаблона (16-36, у old hand 21-31). Сборку роняет выход боевых за 20-60 (combat_limits).
Точка (19462, 47373): Flats Lagoon, 500 м к востоку от центра ванильного города Flats Lagoon (Tech Hunters), суша ~175 м по
fullmap.tif. Денег 50000; у каждого награда 20000 +/-10000 (фракция движка по умолчанию — UC), без травм, сыт; Dyed Rag Shirt
и Halfpants (ragged), одно случайное из 5 ванильных клинков/дубин (val2 20 x 5), weapon level Unknown; без рюкзака.
Флаг мира (метка Castaways, WES «KMM Castaway start») ставит этот старт; за ним, как 21.11: Dust Bandit Camp в Border Zone,
рейд Dust Bandits на игрока у их городов (target characters), рекруты 2-3 Twinblade в баре Хаба. Новые sid 790005-790008.
Сейв совместим: VERSION не поднят, sid на месте (sid_lock, реестр synergy_sids). Курс: docs/core/ARCH.md.

## Силовая броня вне цивилизации (плейтест 21.11; tools/streams/pa_zone.py, rules/streams/fix.json pa_zone)
Причина: Drifters в силовой броне вырезали город UC. Пятеро из quicksave 18:23 (Drifters_11/12/40 World Eater, 44/79 Iron
Warrior Terminator) — клоны строки bars до 996e688, есть в «Horus 7» 19.11 19:15; награда UC заработана в игре (crimes,
суммы растут), в данных 0. Новых таких не появится; эти пятеро живут до смерти, скриптом не удаляются.
Правило (все отряды): отряд нецивилизованной фракции, у бойца которого силовая броня (power_rx или наборы pa_sets) с долей
веса в слоте >= 0.5, не стоит в списках отрядов городов 13 цивилизованных фракций (outpost/town/village/slave camp/military/
prison), в их FACTION bar squads и в homeless spawns 32 биомов с такими городами. В 41 отдалённом биоме суммарный вес не
больше max(1, 0.2 % остальных спавнов). Отряды цивилизованных фракций и без фракции дома (реликтовые наборы лидеров).
Сделано рычагом: из городов 0 (сторонних там не было), из цивилизованных биомов 7 спавнов (Stobe's Gamble, Rebirth, Okran's
Pride: World Eater patrol, Midnight Lord, Imperial Remnant), в отдалённых снято 30 и понижено 10, 11 отрядов без места
переехали в ближайший свободный отдалённый биом с весом 1 (замок RELIC цел). Сборку роняет pa_zone.guard.
Выжившие банд: в барах только снаряжение ниже силовой брони; returners и veterans в силовой броне или RELIC — редкий отряд
Drifters (Patrol map (short range), в города не заходит) в ближайшем свободном отдалённом биоме: Adidan -> Wend, Baron Samedi
-> Floodlands, Wulfs returners -> Cannibal Plains, Iron Warrior - Collector veterans -> Obedience, returners -> The
Shrieking Forest. Конфликт: «тот же шанс 3-2 %» против «изредка»; вес 1 в пределах бюджета биома.

## Слой модулей и kmod (подробно в docs/core/MODULES.md)
rules/modules.json: мод -> модуль (733); dup_ok 113 пар; rollback_ok 21 пара; 31 поле возвращено владельцам от MEGA - Item
Integration Patch (fix.json owner_restore); 9 модов без вклада сняты (excluded_mods.json).
kmod: "REMOVED": True удаляет запись; правку несуществующей с change & 1 игра пропускает. strict_check сессии 18:05-18:59:
76 из 76 строк предсказаны. Прогноз на установке 19:11: 58 строк «does not exist» (было 76); наших 2 — KMM_Cleanup
1724 и 947 (снятые лагеря Астартес), 56 сторонних (MEGA 16, Social lives UC 9, Kaizo 8, cats clothing 6 и др.).

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| kmod | kenshi_info.log: «modified by … does not exist» около 58, из KMM_* только KMM_Cleanup (2) |
| Castaway | новая игра: 6 в Flats Lagoon, у каждого свои навыки в пределах шаблона, награда UC 10-30k, 50000 денег |
| броня | новых платунов с силовой бронёй в городах UC/HN/Shek нет; Drifters_11/12/40/44/79 доживают |
| модули | нет «Loaded mod» у FSM, Sacred Trash player only, Better Looking Crab Helm, RemoveTestStart - UPPER |
| сейв | Slave Traders с Slaver Rookie; фракции The Hollow Feast и Orphans в сейве |
| RW | GAMESTATE_TOWN.replacementTown у городов RW; 11 лагерей Cannibals/Canhead Exiles и Dust Bandit Camp |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю; просьб вступить единицы |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 молчит | подтверждено |
| RW и патч CATO загружены; сессия 18:05-18:59 без вылетов, Lua-ошибок 0, bridge ok | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, soul, аптечки, medic, шрифт, asset_fix, Курс 19.11 А/Б | установлено, признаков ещё нет |
| Выжившие по ступени главаря, калибровка шансов, probe off | установлено 19.11 20:07 |
| Иконки ITEM, дети сняты (12:54, 16:32); kmod REMOVED, модули, силовая броня (19:11); мир старта (20:04) | установлено 21.11 |
Ждёт сигнала: удаление кода волны 2. Дальше по MODULES.md: один владелец спорных записей механики по модулю.
Открыто: NORMAL.dds «Unsupported FourCC» — workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
