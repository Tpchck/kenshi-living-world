# STATUS (2026-11-21, 20:05). Читать первым; переписывается целиком.

Установлено 21.11 в 20:04: мир старта Castaway (этот коммит); в 19:46 старт в The Hub (ef54a64); в 19:11 kmod REMOVED (278d36e), слой модулей (55956eb,
346ad8f), силовая броня вне цивилизации (ef8cd80); mods.cfg 669. Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.6.0.

## Старт Castaway (плейтест 21.11; fix.json survival_start, castaway_world; tools/streams/castaway.py) — только новая игра
The Hub (ссылка town, как у ванильного Wanderer). STATS: 13 боевых 21, прочие 13, stats randomise 9: боевые 12-30, прочие 4-22.
Без травм, сыт, ни одной вещи, денег 0; награда 6000 +/-4000 (2000-10000) от фракции по умолчанию движка (United Cities),
случайной фракции движок не выбирает. Флаг мира: фракция-метка Castaways (без членов) + WES «KMM Castaway start» (player ally);
отношение 100 ставит только этот старт. За флагом: Dust Bandit Camp в nests Border Zone (вес 300, без override/захвата Хаба),
кампания Dust Bandits с target characters, территориальная 8-20 км, 0.15/день, повтор 5 дней (цель — игрок: город NPC целью
кампании быть не может), рекруты 2-3 Twinblade (копия living recruits банды Four-Teeth' Milton) в баре Хаба. В идущем сейве у
Хаба только лишняя ссылка в bar squads, отряд за флагом не появляется.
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
| Castaway | новая игра: The Hub, навыки разные; награда UC 2000-10000; «Dust Bandit raid» на игрока; рекруты Drifters в баре |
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
| Иконки ITEM, дети сняты (12:54, 16:32); kmod REMOVED, модули, силовая броня (19:11); Castaway в The Hub (19:46), мир старта (20:04) | установлено 21.11 |
Ждёт сигнала: удаление кода волны 2. Дальше по MODULES.md: один владелец спорных записей механики по модулю.
Открыто: NORMAL.dds «Unsupported FourCC» — workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
Оценка «изредка» (0.2 % веса) не проверена в игре: признак — число платунов фракций 40k в сейвах.
