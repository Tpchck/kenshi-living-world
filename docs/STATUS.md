# STATUS (2026-11-21, 19:50). Читать первым; переписывается целиком.

Установлено 21.11 в 19:46: старт Castaway в The Hub (этот коммит); в 19:11 kmod REMOVED (278d36e), слой модулей (55956eb,
346ad8f), силовая броня вне цивилизации (ef8cd80); mods.cfg 669. Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.6.0.

## Старт Castaway (плейтест 21.11; rules/streams/fix.json survival_start) — только новая игра, идущая кампания не меняется
Город The Hub (18919-Newwworld.mod, ссылка town, как у ванильного Wanderer) вместо точки в Великой пустыне. STATS: боевые
13 полей (attack, defence, dodge, unarmed, katana, sabres, hackers, heavy weapons, blunt, poles, bow, ff, turrets) 21, прочие
и атрибуты 13; CHARACTER stats randomise 9 (fcs.def: +/- на каждое поле): боевые 12-30, прочие 4-22. Relic Test в пустыне.
Сейв совместим: VERSION не поднят, sid на месте (sid_lock). Курс: docs/core/ARCH.md.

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
| Castaway | новая игра: старт в The Hub, навыки разные у каждого старта (не все 13/21) |
| броня | новых платунов с силовой бронёй в городах UC/HN/Shek нет; Drifters_11/12/40/44/79 доживают |
| модули | нет «Loaded mod» у FSM, Sacred Trash player only, Better Looking Crab Helm, RemoveTestStart - UPPER |
| owner_restore | у торговцев цены Machine Oil: Capacitor 2000; ванильные хранилища в категории Furniture |
| дети | нет «Loaded mod: ChildrenOfKenshi»; KenshiLua.log без @ChildrenOfKenshi |
| сейв | Slave Traders с Slaver Rookie; фракции The Hollow Feast и Orphans в сейве |
| RW | GAMESTATE_TOWN.replacementTown у городов RW; 11 лагерей Cannibals/Canhead Exiles и Dust Bandit Camp |
| иконки | MyGUI.log: «default_icon.png not found» около 0 (было 106) |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю; просьб вступить единицы |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 молчит | подтверждено |
| RW и патч CATO загружены; сессия 18:05-18:59 без вылетов, Lua-ошибок 0, bridge ok | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, soul, аптечки, medic, шрифт, asset_fix, Курс 19.11 А/Б | установлено, признаков ещё нет |
| Выжившие по ступени главаря, калибровка шансов, probe off | установлено 19.11 20:07 |
| Иконки ITEM, дети сняты (12:54, 16:32); kmod REMOVED, модули, силовая броня (19:11); Castaway в The Hub (19:46) | установлено 21.11 |

Ждёт сигнала: удаление кода волны 2. Дальше по MODULES.md: один владелец спорных записей механики по модулю.
Открыто: NORMAL.dds «Unsupported FourCC» — workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log. В работе: дополнение старта.
Оценка «изредка» (0.2 % веса, вес 1) не проверена частотой спавнов в игре: признак — число платунов фракций 40k в сейвах.
