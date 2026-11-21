# STATUS (2026-11-21, 16:02). Читать первым; переписывается целиком.

Установлено 21.11 в 16:02 (mods.cfg 665 модов, verify_all OK, 96 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Сессий плейтеста после 996e688 (19.11 20:07) не было. Сейв совместим: VERSION не поднят, sid на месте.
Курс: docs/core/ARCH.md (раздел «Внешние оверхолы мира — разбор 21.11»).

## Reactive World (плейтест 21.11): 1358096888 RW, 3402165999 патч FASTR, 3436658018 патч CATO
Порядок: tools/fast/lo.py EXTRA после Mech-Husk, перед Formations, всё до KMM_*. Выключатель: строка «Reactive World.mod»
в rules/excluded_mods.json (патчи уходят вместе с ним). Поздний мир (rules/late_world.json): потоки RW не видят, sid и
смысл записей KMM прежние; RW читает только tools/streams/rw_world.py (шаг fix). RW побеждает только в своих правках
(значение отличается от ванили), снимков у RW нет.
- Двойные override на городах RW: ссылки Kaizo сняты (62 на 27 городах); пары KMM_Elite LINKN отвязаны от городов RW
  (70, sid и записи сохранены, строки LUT убраны); цепочка UPK Blister Hill оставлена (её триггер RW не покрывает);
  квестовые варианты Side Quest оставлены.
- Патч CATO включён: V4 не ломает (209 записей совпадают, 93 своих V4 на месте).
- Зоны: 33 спорных инстанса получает ранний правщик планировки, у RW они уходят через zone_fix (late_losers).
- Удаление 94 ванильных городов RW принято. 82 города есть в сейве «Horus mian»: построек, хранилищ, персонажей,
  пленных и клеток игрока нет ни в одном. Ванильным оставлен только Distant Hive Village (297-rebirth-INGAME: 16 отрядов
  Western Hive приписаны к нему), копия RW убрана в KMM_Fix/leveldata.
- Явные удаления ссылок RW: 18, применено 13, восстановлено 5 (rules/streams/fix.json reactive_world.restore):
  биомы — 4 гнезда Painted Tribe Camp (Northern Coast, Cannibal Plains, Hidden Forest, Darkfinger) и Cannibal scrawny
  в Dreg (замены по world state у RW там нет); Shem, Cannibal Village, Stack, hive soldiers — как у RW; Royal Soldier
  Drone и Mukai — удаления применены, слоты не пустеют.
- RW переименовывает 15 записей (FACTION 518 Cannibals → «Canhead Exiles», Dead Cat → Deadcat): в игре имена RW.

## Сборка
Патч FASTR генератор слил в KMM_Merged; позиция слияния теперь после Reactive World.mod, полей сверено 101926,
расхождений 0. Вне слияния теперь Hiver Expansion Assault Sequence Fix и Katanas and Firelock EN (RW правит их sid
между ними и позицией слияния). Следующий коммит: kmod.apply (REMOVED как удаление, пропуск по change & 1) и merge_mods.

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| RW, варианты | сейв: GAMESTATE_TOWN.replacementTown у городов RW (сейчас ни одного; Hamlet ×4 и Endin в 'ded') |
| RW, лагеря | 11 включённых лагерей: 10 лагерей Cannibals/Canhead Exiles и Dust Bandit Camp (пока Dust Boss жив) |
| RW, Hamlet | у 5 Ravaged Hamlet пропадает отметка «открыт» (новые инстансы RW) |
| RW, бары | выжившие банд («KMM survivors of …») исчезают из бара, если город ушёл в вариант RW |
| Distant Hive Village | на прежнем месте, 16 отрядов Western Hive дома; копии RW рядом нет |
| иконки | MyGUI.log: «default_icon.png not found» около 0 (было 106 за 1 ч 53 мин) |
| выжившие | только в барах ближних к банде городов, без RELIC/силовой брони (кроме returners) |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю; просьб вступить единицы |
| probe | PROBE world_model и journal = off (runtime_off conductor), не fail |
| Р-мост | «ws bridge ok», «bridge ripple: …» не чаще раза в 5 мин на фракцию |
| видеопамять | нет nvlddmkm 153 / DEVICE_HUNG |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 молчит | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, дети и soul, аптечки, medic, шрифт, asset_fix, Курс 19.11 А/Б | установлено, признаков ещё нет |
| Выжившие по ступени главаря, калибровка шансов, probe off | установлено 19.11 20:07 |
| Иконки ITEM по классу | установлено 21.11 12:54 |
| Reactive World с патчами FASTR и CATO | установлено 21.11 16:02 |

Ждёт сигнала архитектора: удаление кода волны 2 (Nemesis, Outlaws, RecruitRace, рантайм Elite) по п.11.
Открыто: NORMAL.dds «Unsupported FourCC» — сторонний workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
