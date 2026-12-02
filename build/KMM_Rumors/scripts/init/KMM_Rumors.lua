-- KMM_Rumors v0 — слухи из хроники дирижёра (поток B RUMORS).
-- Источник: C:\KenshiModMap\logs\chronicle.log (контракт потока A, TSV):
--   game_day, event_id, event_type, town_sid, town_name, faction_attacker, faction_defender,
--   leader_sid, leader_name, status, text
-- Доставка (то, что подтверждено рабочими примерами CK/Bloodlines или биндингами — см. docs/streams/RUMORS.md):
--   * реплика NPC рядом с игроком: Character:say(text)              [подтверждено: CKBloodlines.lua]
--   * журнал услышанного (V3):     ManagementScreen.getSingleton():addMessage(owner, msg, ML_NORMAL)   [✓код BindingsReference ManagementScreen; в игре — маркер «journal: addMessage ok»]
--   * мелочь города при входе (V4), чистые имена и слияние шума (V6), глобальная память рассказанного (V2), метрика VISIBILITY (B1)
-- Задержка: слух доступен через расстояние(событие, игрок)/NEWS_SPEED дней (0..NEWS_MAX_DAYS), крупные события быстрее, вестники (беженцы/караван рядом) — сразу.
-- Искажение: зависит от роли рассказчика (имя шаблона персонажа) и расстояния до места события.

-- T-003 (pillar P3, a world that remembers; returned from a4f55e1^): news of the world reach the player through vanilla speech
-- (Character:say near the player) and the vanilla message log. "VISIBILITY events=0 shown=0" of 18.11 was not a defect of the
-- module: Rumors stood in runtime_off then (98fb998), its tick never read the conductor journal and the only VISIBILITY lines were
-- written at saves. Now a save without a read in this session logs "VISIBILITY skipped" instead of zeros; on 17.11, with the tick on,
-- 18.5 % of the world events reached the player. Switch: runtime_off "rumors". Log: logs/rumors.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
----------------------------------------------------------------------- ПАРАМЕТРЫ
local CFG = {
  CHRONICLE_PATH       = KMM_ROOT("C:/KenshiModMap/logs/chronicle.log"),
  TOLD_PATH            = KMM_ROOT("C:/KenshiModMap/logs/rumors_told.tsv"),  -- только журнал для диагностики; рабочий список — в сейве (kmm_rumors_told)
  LOG_PATH             = KMM_ROOT("C:/KenshiModMap/logs/rumors.log"),       -- наш лог доставки (для проверки)
  LANG                 = "en",     -- "en" | "ru" (кириллица в пузыре реплики не проверена — игра на en_GB)
  -- НОВОСТИ С ЗАДЕРЖКОЙ (2026-11-13): слух доступен через dist/NEWS_SPEED дней после события (0..NEWS_MAX_DAYS).
  -- Калибровка: карта ~ +-140k ед., медиана расстояния до ближайшего города ~11k -> сосед ~0.6 дня, через полкарты ~4 дня, край-в-край 7 (предел).
  NEWS_SPEED           = 18000,    -- единиц мира в игровой день (новость идёт со скоростью путника)
  NEWS_MAX_DAYS        = 7,        -- потолок задержки
  NEWS_NOCOORD_DAYS    = 1,        -- события без координат (руда, сюжет): общая задержка
  BIG_SPEED_MULT       = { faction_fell = 4, town_captured = 3, faction_split = 2, leader_killed = 2, succession_crisis = 2, chaos_incursion = 3, faction_rise = 1.5, caravan_short = 2 },  -- крупные события идут быстрее; caravan_short: цены в городе уже растут, игроку нужно успеть к перепаду
  WHERE_SIDE_MIN       = 1500,     -- место потери каравана дальше стольких ед. от города — к городу добавляется сторона («on the north road»); ближе — просто «near»
  WHERE_TOWN_MAX       = 40000,    -- ближайший город дальше этого — места не называем (без точных координат и без случайных городов)
  HERALD_RADIUS        = 4500,     -- путник (беженцы/караван из Traces.travelers) ближе стольких ед. к игроку = вестник; T-015 L1: путники появляются в 1800-3200 от игрока и идут к нему, радиус с запасом
  HERALD_NEWS_RADIUS   = 45000,    -- вестник приносит вести о событиях не дальше стольких ед. от места, откуда он идёт
  MAX_AGE_DAYS         = 90,       -- старше — уже не новость
  FAR_DISTANCE         = 150000,   -- дальше — искажение +1 уровень
  CHECK_INTERVAL_SEC   = 20,       -- как часто (реальные секунды) проверять, есть ли кому рассказать
  TALK_RADIUS          = 900,      -- рассказчик должен быть ближе стольких единиц к персонажу игрока
  -- B1/V2 пропускная способность: окно города TOWN_COOLDOWN_HOURS игровых часов, в нём до MAX_PER_TOWN слухов,
  -- между слухами не меньше RUMOR_GAP_SEC реальных секунд (пузыри не налезают друг на друга)
  TOWN_COOLDOWN_HOURS  = 8,
  MAX_PER_TOWN         = 3,
  RUMOR_GAP_SEC        = 40,
  MAX_PER_CHECK        = 1,        -- слухов за одну проверку
  SPEAKER_MAX_DAY      = 2,        -- один рассказчик — не больше стольких слухов за игровой день; повторный рассказчик в визите — штраф
  -- приоритет кандидата: вес типа x свежесть x близость (близость к игроку/городу), тай-брейк — расстояние, потом свежесть
  FRESH_DAYS           = 2,        -- свежесть = 1/(1 + возраст/FRESH_DAYS)
  NEAR_SCALE           = 20000,    -- близость = 1/(1 + расстояние/NEAR_SCALE); без координат — 0.5
  BIG_WEIGHT           = 3,        -- вес крупных событий (тип есть в BIG_SPEED_MULT)
  HERALD_WEIGHT        = 1.5,      -- весть принёс путник
  -- V6 шум: однотипные события одной пары за MERGE_DAYS сливаются в один слух (остальные помечаются рассказанными),
  -- суточный потолок рассказанного и пониженный вес; дело самого игрока (by_player) потолком не режется
  MERGE_DAYS           = 1,
  NOISY                = { deed = { cap = 2, weight = 0.35 }, loot_carried = { cap = 1, weight = 0.25 },
                           road_escort = { cap = 1, weight = 0.6 }, road_wait = { cap = 1, weight = 0.8 },
                           nemesis_contempt = { cap = 1, weight = 0.8 }, nemesis_beat_again = { cap = 1, weight = 0.8 } },   -- соперник и игрок: не чаще слуха в сутки на вид
  -- V3 журнал услышанного: каждый сказанный слух — строка во вкладке сообщений (ManagementScreen:addMessage, ML_NORMAL)
  JOURNAL_ON           = true,
  JOURNAL_ECHO         = true,     -- T6: no read-back of the message tab is known, so the first journal line of a game day also goes through GameWorld:showPlayerAMessage_withLog (a second channel the player sees at the top of the screen); the log tells which one was used
  MET_WEIGHT           = 2,        -- T5: a fate of a character the player met (fate event with met) outranks other news of the same age and distance
  -- types the conductor model emits with no effect in the engine (no real mine, camp or faction behind them): not told (true = muted)
  MODEL_ONLY_MUTED     = { mine_opened = true, siege_sortie = true },   -- siege_sortie: only the garrison column (Traces); siege_lifted tells the outcome;   -- no event in the world behind it; faction_fell and mine_exhausted stay: Traces spawns refugees for both; settlement_founded told since exit wave 1 (Traces garrison patrol)
  JOURNAL_MAX_DAY     = 15,       -- строк за игровой день
  JOURNAL_MAX_CHARS    = 200,
  JOURNAL_QUEUE        = 6,        -- окна ещё нет (ранняя загрузка) — строки ждут
  SHOW_IN_MESSAGE_LOG  = false,    -- фолбэк, если класса ManagementScreen нет: GameWorld:showPlayerAMessage_withLog
  -- V4 город всегда говорит при входе: в визите не прозвучал слух — через ENTRY_DELAY_SEC местная мелочь из модели
  SMALLTALK_ON         = true,
  ENTRY_DELAY_SEC      = 45,       -- после приветствия Nemesis (greet_delay_s 25)
  SMALLTALK_CD_HOURS   = 6,        -- не чаще раза на город
  NEAR_OUTLAW_R        = 25000,    -- разыскиваемый ближе к игроку — «бродит рядом»
  NEAR_TRAVELER_R      = 15000,
  STOCK_LOW            = 0.5,      -- полка KMM_Stock ниже доли нормы — «дорого»
  STOCK_HIGH           = 1.4,      -- выше — «дёшево»
  VIS_LOG_SEC          = 300,
  -- ревью: память рассказанного в сейве не растёт годами — раз в игровой день и при сохранении удаляются записи о событиях,
  -- которых нет в журнале дирижёра или которые старше TOLD_KEEP_DAYS, и самые старые сверх TOLD_MAX (только при источнике-дирижёре)
  TOLD_KEEP_DAYS       = 120,      -- > MAX_AGE_DAYS: такие события слухом уже не станут
  TOLD_MAX             = 3000,     -- ключей told + heard      -- B1 метрика: строка VISIBILITY в rumors.log не чаще (и при сохранении)
  WRONG_OUTCOME_CHANCE = 0.3,      -- уровень искажения 2: шанс перепутать исход (убит <-> пленён / отбились <-> пал)
  -- роль рассказчика по имени шаблона (data.name), первое совпадение; уровень: 0 точно, 1 без имён, 2 преувеличивает/путает
  ROLES = {
    { match = { "barman", "bartender", "bar keeper", "innkeeper" }, level = 0, prefer = 3, kind = "barman" },
    { match = { "trader", "merchant", "caravan", "shop" },           level = 0, prefer = 2, kind = "trader" },
    { match = { "guard", "samurai", "soldier", "police", "paladin" }, level = 1, prefer = 1, kind = "guard" },
    { match = { "bandit", "thug", "drifter", "vagrant", "beggar", "slave" }, level = 2, prefer = 1, kind = "low" },
  },
  DEFAULT_LEVEL        = 1,
  -- B1 формы речи: вес формы по манере рассказчика (номер формы: 1 прямо, 2 слух, 3 коротко/грубо, 4 с оценкой; 5+ как 2)
  MANNER = { barman = { 1, 3, 1, 3 }, trader = { 3, 1, 1, 3 }, guard = { 3, 1, 3, 1 }, low = { 1, 2, 3, 1 }, default = { 2, 3, 2, 1 } },
  -- T-015 L1: the form key is type#form@actor (the event's main faction or person); one form of one type for one actor is not
  -- repeated for FORM_COOLDOWN_DAYS game days. The yearly lock (FORM_YEAR_DAYS, key type#form) stays for story_* types only.
  -- Ledger in the save (kmm_rumors_forms), ceiling FORMS_MAX; keys of an earlier build (no actor) simply expire.
  FORM_COOLDOWN_DAYS   = 4,
  FORM_YEAR_DAYS       = 365,
  FORMS_MAX            = 2000,
  -- T-015 L1 road delivery: outside towns the nearest free NPC of the nearest squad within ROAD_TALK_RADIUS tells one fresh
  -- event near the player; with nobody around, a near event goes into the journal only.
  ROAD_ON              = true,
  ROAD_TALK_RADIUS     = 700,
  ROAD_EVENT_RADIUS    = 30000,    -- the speaker tells events no farther than this from the player
  ROAD_FRESH_DAYS      = 12,       -- ... and no older than this
  ROAD_GAP_SEC         = 90,       -- real seconds between two road bubbles
  ROAD_JOURNAL_RADIUS  = 20000,    -- the journal line for a near event when no speaker is around
  ROAD_JOURNAL_DAYS    = 8,
  ROAD_JOURNAL_GAP_SEC = 120,
  ROAD_MAX_DAY         = 8,        -- road tellings (bubbles + journal lines) per game day
}

local TAG = "[KMM_Rumors] "

----------------------------------------------------------------------- ТЕКСТЫ
local T = {
  en = {
    -- B1 формы речи (en): [1] прямо, [2] слух через третьих, [3] коротко и грубо, [4] с оценкой рассказчика, [5+] ещё слух.
    -- Ключ формы «тип#номер»: одна форма — не чаще раза в FORM_YEAR_DAYS (CFG); все формы типа за год сказаны — слух этого типа молчит
    leader_killed = { "%LEADER% is dead. %ATT% did the killing at %TOWN%.", "Word is %LEADER% was cut down at %TOWN%. %ATT% did it, they say.", "%LEADER%? Dead. %ATT% saw to it at %TOWN%.", "%ATT% killed %LEADER% at %TOWN%. Bold. Or stupid. We'll see which." },
    leader_captured = { "%ATT% took %LEADER% alive at %TOWN%.", "Heard %LEADER% is wearing %ATT% chains now. Taken at %TOWN%, they say.", "%LEADER% is in a cage. %ATT% hold the key.", "%ATT% caught %LEADER% at %TOWN%. Alive is worse than dead, if you ask me." },
    attack_repelled = { "%ATT% hit %TOWN% and %DEF% threw them back.", "They say %ATT% went for %TOWN%, but %DEF% held the walls.", "%ATT% tried %TOWN%. Got their teeth kicked in by %DEF%.", "%DEF% held %TOWN% against %ATT%. Good for them. Won't be the last try, though." },
    raid = { "%ATT% raided %DEF%. Carts of loot went past here.", "Heard %DEF% got hit by %ATT% again.", "%ATT% robbed %DEF% blind. Same old.", "%ATT% keep raiding %DEF%. Someone ought to stop them, but nobody will.", "Folk say %ATT% bands came down on %DEF% in the night." },
    town_captured = { "%TOWN% belongs to %ATT% now. %DEF% lost it.", "They say %ATT% flew their colours over %TOWN%.", "%TOWN% fell. %ATT% own it now.", "%ATT% took %TOWN% off %DEF%. New masters, same taxes, I'd wager." },
    mobilized = { "%ATT% are on the march. Big warbands, out in the open.", "Word is something stirred %ATT%. They're mustering.", "%ATT% are arming up. Stay off the roads.", "When %ATT% march like that, somebody's town burns. Hope it isn't ours." },
    demobilized = { "%ATT% went back to their own business.", "Folk say whatever riled %ATT% is over.", "%ATT% stood down. For now.", "%ATT% quieted down. I don't trust it." },
    treaty_signed = { "%ATT% and %DEF% made a deal.", "Word is %ATT% and %DEF% shook hands.", "%ATT% and %DEF%, friends now. Huh.", "%ATT% and %DEF% signed something. Deals like that cost someone else." },
    treaty_broken = { "%ATT% and %DEF% are done with each other.", "Heard that pact between %ATT% and %DEF% is gone.", "%ATT% tore up the deal with %DEF%.", "%ATT% and %DEF% broke it off. Never lasts, does it?" },
    betrayal = { "%ATT% stabbed %DEF% in the back.", "They say %DEF% trusted %ATT%, and paid for it.", "%ATT% sold out %DEF%. Snakes.", "%ATT% betrayed %DEF%. Nobody sane will deal with them now." },
    ally_help = { "%ATT% came to help %DEF%. Kept their word.", "Word is %ATT% sent fighters to back %DEF%.", "%ATT% showed up for %DEF%. Fair play.", "%ATT% stood by %DEF%. Rare thing these days." },
    ally_failed = { "%DEF% called for help and %ATT% never came.", "Heard %ATT% left %DEF% to hang.", "%ATT% let %DEF% down. Cowards.", "%ATT% broke faith with %DEF%. Remember that before you trust them." },
    faction_fell = { "They say %ATT% have lost their last foothold.", "Nobody answers for %ATT% any more, I hear. Scattered, most of them.", "%ATT% hold nothing now. Whoever is left is on the road.", "Word is %ATT% were broken. You may still meet stragglers." },
    faction_rise = { "%ATT% are getting strong. More towns every season.", "Word is %ATT% are taking ground everywhere.", "%ATT% are on the up. Get used to it.", "Mark my words, %ATT% will rule half the map." },
    faction_decline = { "%ATT% are losing ground.", "Folk say things look bad for %ATT%. Town after town lost.", "%ATT% are slipping.", "%ATT% are on the way down. Wouldn't want to be one of them." },
    revolt = { "%TOWN% rose up against %DEF%.", "Heard the people of %TOWN% threw %DEF% out.", "%TOWN% kicked out %DEF%. Just like that.", "%TOWN% turned on %DEF%. Squeeze people long enough and they bite." },
    town_rejoined = { "%TOWN% went back to %ATT%. No fighting.", "They say %ATT% have %TOWN% again. Quietly.", "%TOWN% is %ATT% again.", "%TOWN% is back with %ATT%. Better the devil you know." },
    mine_exhausted = { "The seams at %TOWN% are dead. The miners walked off.", "Word is there's nothing left to dig at %TOWN%.", "%TOWN% mine's empty.", "The %TOWN% mine is played out. Hard times for that lot." },
    mine_opened = { "%ATT% sank a deep mine at %TOWN%.", "Heard %ATT% are digging deep near %TOWN%.", "%ATT% got a new mine at %TOWN%.", "%ATT% are digging at %TOWN%. Iron's worth the risk now, I suppose." },
    ore_crisis = { "Iron is scarce everywhere. Smiths melt down old blades.", "They say every caravan with ore gets hit these days.", "No iron. Anywhere.", "Metal prices keep climbing. People will kill for scrap soon, mark my words." },
    story_scramble = { "More and more people are digging in the old ruins.", "They say something is out there in the ruins. Everyone's digging.", "Ruin-diggers everywhere. Fools with shovels.", "Every fool with a shovel dreams of getting rich in the ruins. Most just get dead." },
    story_famine = { "Iron is the only thing anyone talks about now.", "Word is smiths are turning customers away. No metal.", "No metal. No work.", "Hunger for metal is worse than hunger for bread, some say. I'm not so sure." },
    story_twilight = { "The old war-gear is failing.", "They say ancient armour cracks and nobody can mend it.", "Old gear's breaking. Good riddance.", "The ones who wore the old armour are nervous. As they should be." },
    story_night = { "The dark gods whisper louder every month.", "Folk say even the guards pray at night now.", "Bad nights. Bar your door.", "People pray to anything that listens these days. Can't blame them." },
    story_forge = { "Smiths say the ancient craft can be learned again.", "Word is some forge is making old-style steel again.", "Good steel's coming back. Costly.", "The old craft is coming back, slowly. About time something did." },
    story_ashes = { "Too many burned towns. Folk are starting over in the ashes.", "They say the worst of it has passed. What's left is ash.", "Ash and graves. That's what's left.", "Stubborn people are rebuilding on the ashes. I respect that." },
    story_quiet = { "Fires burn quietly again. The worst is behind us.", "Folk say the roads are calm these days.", "Quiet times. Enjoy them.", "The worst is behind us, they say. For now. It never lasts." },
    elite_hunger = { "%ATT% can't mend their wonders anymore.", "Heard even %ATT% are running out of the old parts.", "%ATT% are scraping for parts.", "%ATT% patrols look desperate. Desperate men are dangerous." },
    ruin_expedition = { "%ATT% went digging in %TOWN%. Came back with scrap.", "Word is %ATT% hauled junk out of %TOWN%.", "%ATT% looted the ruins at %TOWN%.", "%ATT% are picking %TOWN% clean. Let's hope they don't wake anything." },
    famine = { "Hunger in %TOWN%. Families on the roads.", "They say %ATT% can't feed their people. Bread lines at %TOWN%.", "%TOWN% is starving.", "%TOWN% is going hungry and %ATT% do nothing. Shameful." },
    theft = { "Thieves of %ATT% cleaned out %DEF% storehouses.", "Word is the stolen goods everywhere are %ATT% work.", "%ATT% robbed %DEF% stores.", "%ATT% thieves hit %DEF% again. Lock up your goods." },
    drug_bust = { "%ATT% caught smugglers of %DEF% with a load of dope.", "Heard %ATT% burned a hashish cargo of %DEF%.", "%ATT% busted %DEF% smugglers.", "%ATT% burned %DEF% hash. Prices will go up, you watch." },
    slave_raid = { "%ATT% hunters took people of %DEF% in chains.", "They say another slave column came from %DEF% lands. %ATT% again.", "%ATT% grabbed %DEF% folk. Chains and all.", "%ATT% are taking %DEF% people as slaves. Filthy business." },
    black_market = { "%ATT% unloaded a cargo at %TOWN% you don't ask about. %DEF% paid.", "Word is %DEF% buy from %ATT% at %TOWN%. Everyone knows, nobody says.", "%ATT% sell, %DEF% buy, at %TOWN%. Don't ask what.", "Busy nights at %TOWN%: %ATT% and %DEF% trading things best left unnamed. Not my business." },
    slaves_freed = { "%ATT% struck a %DEF% slave column and set them all free.", "Heard %ATT% freed slaves of %DEF%.", "%ATT% broke %DEF% chains.", "%ATT% freed %DEF% slaves. Good. Some things need doing." },
    succession_crisis = { "%ATT% are fighting over who leads them.", "They say nobody rules %ATT% now. Knives are out.", "%ATT% have no boss. Chaos.", "%ATT% are tearing themselves apart over the top seat. Fools." },
    succession_resolved = { "%ATT% have a new master.", "Word is the squabbling in %ATT% is over.", "%ATT% got a new boss.", "%ATT% settled on a new leader. Let's see if this one lasts." },
    faction_split = { "%ATT% broke away from %DEF%.", "Heard %DEF% split. %ATT% walk their own road now.", "%ATT% left %DEF%. Clean break.", "%ATT% went their own way from %DEF%. Trouble will follow." },
    warlord_rose = { "A warlord gathers men. %ATT%, they call themselves.", "They say some warlord is rallying the angry ones of %DEF%. %ATT%.", "New warband out there: %ATT%.", "%ATT% are a warlord's crew. Men like that end badly, and take others with them." },
    chaos_cult = { "Strange cultists in %TOWN%. Whispering about dark gods.", "Word is people vanish at night in %TOWN%.", "Cultists in %TOWN%. Stay away.", "Something foul grows in %TOWN%. I wouldn't sleep there." },
    base_raid = { "%ATT% want what's in that new settlement of the Nameless.", "Heard %ATT% plan to hit the Nameless settlement.", "%ATT% are coming for the Nameless.", "%ATT% keep talking about the Nameless and their settlement. Won't end well for someone." },
    recruit_merc_hired = { "%LEADER% of %ATT% hired %DEF% blades near %TOWN%.", "They say %ATT% paid %DEF% to guard %LEADER%. Two days.", "%LEADER% has %DEF% guards now.", "%LEADER% hired %DEF% swords. Strike when the contract runs out, if you're clever." },
    recruit_merc_left = { "The %DEF% blades left %LEADER% of %ATT%. Contract's over.", "Word is %LEADER% of %ATT% walks without guards again.", "%LEADER%'s guards went home.", "%LEADER% of %ATT% walks alone again. Careless." },
    recruit_slave_bought = { "%ATT% bought the strongest slave in %TOWN%: %LEADER%.", "Heard %ATT% took %LEADER% from the %TOWN% cages first.", "%LEADER% went to %ATT%. Sold.", "%ATT% snapped up %LEADER% in %TOWN%. Nobody else had a chance." },
    recruit_slave_freed = { "%LEADER%, bought by %ATT%, walks free.", "They say somebody broke %LEADER% out of %ATT% chains.", "%LEADER% got loose from %ATT%.", "%LEADER% slipped the %ATT% chains. Good for %LEADER%." },
    ally_joins = { "%ATT% marched out against %DEF%, beside some drifters.", "Word is %ATT% joined a fight against %DEF%.", "%ATT% went after %DEF%.", "%ATT% took on %DEF% with the Nameless at their side. Strange company." },
    relic_salvage = { "%ATT% dragged something ancient out of the ruins.", "They say %ATT% found a vault of the old ones.", "%ATT% got an old-world relic.", "%ATT% found something that still hums. I'd leave it buried." },
    elite_seen = { "%ATT% sent their elite out near %TOWN%.", "Heard an honour guard of %ATT% was seen by %TOWN%.", "%ATT% elite near %TOWN%. Steer clear.", "%ATT% heavy armour near %TOWN%. Cold eyes. Nothing good comes of that." },
    stock_shortage = { "%TOWN% is running out of %CAT%.", "Word is you can't find %CAT% in %TOWN% for love or money.", "No %CAT% in %TOWN%.", "Folk in %TOWN% go short of %CAT%. Prices will climb, you'll see." },
    stock_glut = { "%TOWN% is drowning in %CAT%.", "They say traders sell %CAT% for nothing in %TOWN%.", "Cheap %CAT% in %TOWN%.", "Too much %CAT% in %TOWN%. Good time to buy, if you're smart." },
    stock_sacked = { "%ATT% stripped %TOWN% bare.", "Heard the warehouses of %TOWN% were looted by %ATT%.", "%ATT% emptied %TOWN%.", "%ATT% sacked %TOWN%. Those poor traders." },
    town_shortage = { "Workshops in %TOWN% are short on %CAT%.", "Word is the smiths of %TOWN% stand idle. No %CAT%.", "%TOWN% is out of %CAT%.", "No %CAT% in the workshops of %TOWN%. Idle hands, empty bellies." },
    smuggle_run = { "Smugglers got a load of %CAT% into %TOWN% past the guards.", "They say somebody ran %CAT% into %TOWN% in the night.", "Smuggled %CAT% in %TOWN%. Don't ask.", "Smugglers brought %CAT% to %TOWN%. Pricey, but at least it's there." },
    contraband_caught = { "%ATT% guards nabbed a drifter selling %CAT% in %TOWN%.", "Heard a Nameless trader was caught peddling %CAT% in %TOWN%.", "Somebody got caught with %CAT% in %TOWN%. %ATT% are furious.", "Selling %CAT% under %ATT% noses in %TOWN%. Brave or stupid." },
    gear_worn = { "%ATT% patrols walk about in rusted armour.", "Word is %ATT% armouries are empty.", "%ATT% soldiers in rust and rags.", "%ATT% kit is falling apart. Hard times for them, easier for their enemies." },
    player_sold = { "Some drifter has been selling %CAT% in %TOWN%. Prices are falling.", "They say a Nameless trader unloaded a lot of %CAT% in %TOWN%.", "Cheap %CAT% in %TOWN%. Some drifter dumped it.", "A drifter is flooding %TOWN% with %CAT%. The local traders hate it." },
    caravan_short = { "A caravan to %TOWN% never arrived.", "Word is the %CAT% caravan bound for %TOWN% never showed up.", "No %CAT% came to %TOWN%. The caravan's gone.", "The %CAT% caravan for %TOWN% is lost. Prices there will climb, you'll see." },
    caravan_lost = { "A %ATT% caravan never arrived. It went down %WHERE%.%KILL%", "Heard %ATT% lost a trade caravan %WHERE%. Bodies by the track.%KILL%", "%ATT% caravan's gone, %WHERE%.%KILL%", "Another %ATT% caravan lost %WHERE%. The roads get worse every season." },
    -- 02.12 Traces: road hazards and assassins (Traces emits road_wait, road_escort, assassin_*; assassin lines never name the target)
    road_wait = { "A %ATT% caravan bound for %TOWN% is sitting out the road. Something is wrong out there.", "They say %ATT% held a caravan back from %TOWN%. Beasts on the track, or wrecks.", "%ATT% caravan for %TOWN% won't move. The road is bad.", "%ATT% are holding their caravans. Wise. The road to %TOWN% eats the careless." },
    road_escort = { "%ATT% caravans travel with guards now.", "Heard %ATT% put armed men beside their caravans. The roads have cost them.", "%ATT% caravan, guards at its flank. Don't try anything.", "%ATT% guard their caravans now. The roads taught them." },
    assassin_avenge = { "%ATT% have sent a quiet crew after someone. Over their dead leader, they say.", "Word is %ATT% want a killing done for their fallen leader. Quiet people are on the road.", "%ATT% quiet crew out on the roads. A grudge, nothing else.", "%ATT% sent knives out for their leader's sake. Somebody should watch their back." },
    assassin_bounty = { "%ATT% put a quiet crew on a head with a big price.", "They say %ATT% paid for a killer, not a hunter. Somebody's price got too high.", "%ATT% killers on the road. Not hunters. Killers.", "%ATT% want a head with a big price and sent knives, not hunters. Somebody is in trouble." },
    assassin_rival = { "%ATT% are paying for a killing among %DEF%. A quiet crew is on the road.", "Heard %ATT% sent knives after someone of %DEF%. Over a lost town.", "%ATT% killers heading for %DEF%. Stay clear.", "%ATT% want revenge on %DEF% and chose knives. Cheaper than a war." },
    assassin_rival_squad = { "%ATT% are asking about a band that grew too strong. A quiet crew is on the road.", "They say %ATT% paid for knives. Not for a bounty. For a band that got too big.", "%ATT% don't like strangers who win too often. Killers heading out.", "A strong band makes %ATT% nervous. Hired blades are said to be on the way." },
    -- assassin outcome (Traces assassin_done, result killed|down|wiped|gave_up); the target is named only here, after the attempt
    assassin_done_killed = { "%ATT% knives found a stranger with a price on the head. It is over.", "Word is %ATT% got their killing done. A stranger is dead.", "%ATT% killers did their work. A stranger with a price on the head.", "A stranger with a price on the head went down to %ATT% knives. Nobody weeps." },
    assassin_done_killed_named = { "%ATT% knives found %LEADER%. It is over.", "Word is %ATT% got their killing done. %LEADER% is dead.", "%LEADER% fell to %ATT% killers.", "%LEADER% went down to %ATT% knives. Somebody paid well." },
    assassin_done_down = { "%ATT% knives caught a stranger with a price on the head and left them bleeding.", "They say a stranger with a price on the head went down under %ATT% knives. Alive, maybe.", "%ATT% killers dropped a stranger in the dirt. Not sure it took.", "A stranger took %ATT% knives and fell. A pity if they stood up again." },
    assassin_done_down_named = { "%ATT% knives caught %LEADER% and left them down.", "They say %LEADER% went down under %ATT% knives. Alive, maybe.", "%ATT% killers dropped %LEADER% in the dirt. Not sure it took.", "%LEADER% took %ATT% knives and fell. A pity if they stood up again." },
    assassin_done_wiped = { "%ATT% knives never came back. Whoever they went for fought better than they paid.", "Heard %ATT% lost their whole quiet crew on a job.", "%ATT% killers are dead. Their mark is not.", "%ATT% sent knives and lost them. Expensive lesson." },
    assassin_done_gave_up = { "%ATT% knives went hunting and came back empty.", "Word is %ATT% killers gave up the trail.", "%ATT% crew lost their mark. Back to counting coins.", "The %ATT% knives lost patience, they say. Their mark still walks." },
    refugees = { "Refugees from %TOWN% are on the roads.", "Word is whole families left %TOWN% with what they could carry.", "%TOWN% folk on the run. Hungry ones.", "Refugees from %TOWN% everywhere. Poor souls, and nobody wants them." },
    relic_forge_known = { "The Nameless built a thinking machine of the ancients.", "They say some drifters assembled a machine mind.", "Drifters made a machine that thinks. Madness.", "A machine mind, built by drifters. Fools or geniuses, I can't decide." },
    trade_for = { "%ATT% are buying up %CAT% from %DEF%.", "Heard caravans of %ATT% carry %CAT% from %DEF%. Paid in full.", "%ATT% want %CAT%. %DEF% sell.", "%ATT% pay %DEF% any price for %CAT%. Somebody's getting rich." },
    raid_surplus = { "%ATT% came back from %TOWN% loaded with %CAT%.", "Word is %ATT% have more %CAT% than they can store after %TOWN%.", "%ATT% robbed %TOWN%. Swimming in %CAT% now.", "%ATT% sit on piles of %CAT% from %TOWN%. Stolen goods sell cheap." },
    waylay = { "%ATT% are robbing travellers of %DEF% on the roads.", "They say %ATT% wait in the hills for %DEF% caravans.", "%ATT% on the roads. Take an escort.", "%ATT% keep picking off %DEF% caravans. Nobody's safe out there." },
    loot_sold = { "Somebody is selling plundered %CAT% in %TOWN%.", "Heard %ATT% unload their loot in %TOWN%. Mostly %CAT%.", "Stolen %CAT% in %TOWN%. Cheap.", "%ATT% loot on the %TOWN% market. Buy it and you're no better than them." },
    chaos_incursion = { "Something tore the sky open near %TOWN%. Things with horns came out.", "They say daemons walk near %TOWN%.", "Daemons near %TOWN%. I'm not joking.", "Horned things near %TOWN%. End of the world, some say. I'd believe it." },
    nemesis_contempt = { "%LEADER% caught the Nameless with empty pockets and let them crawl off.", "They say %LEADER% spat at the Nameless and walked away. Not worth robbing.", "%LEADER% didn't even bother with the Nameless. Too poor.", "%LEADER% let the Nameless go, broke and beaten. That's a grudge in the making." },
    nemesis_beat_again = { "%LEADER% put the Nameless in the dirt again.", "Heard %LEADER% beat the Nameless once more. %ATT% drink to it.", "%LEADER% beat the Nameless. Again.", "%LEADER% keeps beating the Nameless. One day it'll go the other way." },
    trade_route = { "%ATT% caravans run to %TOWN% now.", "Word is %ATT% and %DEF% are doing business at %TOWN%.", "New road to %TOWN%. %ATT% trade there.", "%ATT% caravans to %TOWN%, steady trade with %DEF%. Good for everyone, for once." },
    loot_carried = { "A band of %ATT% went by, hauling loot from a fight.", "They say %ATT% are dragging plunder off a battlefield to the markets.", "%ATT% with loot. Keep away.", "%ATT% hauling plunder again. Somebody lost that fight badly." },
    base_campaign = { "%ATT% are mounting a campaign against the new Nameless settlement.", "Word is %ATT% are gathering fighters to march on the Nameless camp.", "%ATT% on the march. The Nameless are the mark.", "%ATT% mean to break what the Nameless built. I'd put up walls, if I were them." },
    -- формы для типов без шаблона (готовый текст события %TEXT%): та же манера по номеру
    wrap = { "%TEXT%", "Word on the road: %TEXT%", "%TEXT% That's all I know.", "%TEXT% Mark my words, there's more to it." },
    -- story_* (выше): сюжет идёт оборотами (~5 лет), каждый может звучать снова — тексты без «впервые/навсегда»; номер оборота (cycle) не выводится
    cats = { food = "food", metal = "metal", weapons = "weapons", armor = "armour", med = "medicine", drugs = "drugs", lux = "luxuries", scrap = "scrap", goods = "goods" },
    some_leader = "some big shot", some_faction = "someone", far = "somewhere far to the %DIR%",
    dirs = { n = "north", s = "south", e = "east", w = "west" },
    hedge = { " Or so they say.", " Don't quote me.", "" },
    herald = "Newcomers off the road say: ",
    msg = "Rumour (%WHO%): %TEXT%",
    merged = " And not for the first time, either.",
    place_dir = "a place to the %DIR%", place_any = "somewhere out in the wastes",
    where_near = "near %TOWN%", where_dir = "near %TOWN%, on the %DIR% road", where_none = "out on the road", kill = " Folk say it was the work of %KILL%.",
    journal_owner = "Rumour", journal_day = "Day %d, %s: %s", journal_day0 = "Day %d: %s",
    small = {
      owner = { "%OWNER% run this town. Their law, their prices.", "This is %OWNER% ground. Keep your nose clean." },
      low   = { "You pay dear for %CAT% here this week. The stalls are near empty.", "Good luck finding %CAT% in this town. Everyone is short." },
      high  = { "Plenty of %CAT% in the stalls. Cheap, for once.", "Traders here are sitting on piles of %CAT%." },
      outlaw = { "There is a price on %NAME%, %BOUNTY% cats. Seen around these parts.", "%NAME% was spotted not far from here. %BOUNTY% cats on that head." },
      outlaw_at = { "There is a price on %NAME%, %BOUNTY% cats. Seen around %TOWN%.", "%NAME% was spotted around %TOWN%. %BOUNTY% cats on that head." },
      refugees = { "Refugees came through on the road. Hungry and quiet." },
      caravan = { "A caravan passed by not long ago. Guards looked nervous." },
      column = { "A column of %FAC% marched past. In a hurry, too." },
      courier = { "A %FAC% runner went by at full tilt. Something is up." },
      traveler = { "Drifters on the road again. More every week." },
      quiet = { "Quiet week. Caravans come, caravans go.", "Nothing much happens here. That is how we like it.", "Same dust, same faces. Buy something or move on." },
      -- бытовая болтовня (B1): без годового учёта форм, может повторяться; вес — по состоянию города (smallLines)
      weather = { "Hot again. The wind just moves the dust around.", "Dust storm coming, by the look of the sky.", "Cold night last night. Couldn't sleep.",
                  "Rain? Haven't seen rain in years." },
      work = { "Long day at the workshop. My back is killing me.", "Pay's late again. Always late.", "Somebody has to haul the crates. Today it was me.",
               "The mines want more hands. Not mine, thanks." },
      guard = { "Guards are on edge today. Keep your hands where they can see them.", "Watch for pickpockets near the bar.",
                "The patrol came through twice this morning. Twice." },
      tense = { "Somebody threw a rock at the guards last night. It'll get worse.", "People whisper in corners. Nobody trusts anybody.",
                "The guards beat a man in the street today. Folk just watched." },
      hunger = { "Bread is thin and dear. My kids ate twice this week.", "Saw a man fight a dog for scraps today.", "Everyone's counting rations. Nobody says it out loud." },
      prices = { "Prices went up again. Everything costs double.", "Traders smile and charge you twice. Same as ever.", "Can't afford a decent meal on my pay." },
    },
  },
  ru = {
    leader_killed   = { "Говорят, %LEADER% убит у %TOWN%. Это всё %ATT%.", "Слыхал? %LEADER% мёртв — %ATT% ударили по %TOWN%." },
    leader_captured = { "Говорят, %ATT% взяли %LEADER% живым у %TOWN%.", "Ходят слухи, %LEADER% теперь в цепях у %ATT%." },
    attack_repelled = { "%ATT% полезли на %TOWN%, но %DEF% отбились.", "У %TOWN% была драка. %DEF% выстояли." },
    raid            = { "%ATT% ограбили %DEF% — мимо везли добычу.", "Слыхал, %DEF% опять пострадали от %ATT%." },
    town_captured   = { "%TOWN% теперь за %ATT%. %DEF% её потеряли.", "Говорят, над %TOWN% теперь знамёна %ATT%." },
    mobilized       = { "%ATT% выступили. Большие отряды, открыто.", "Что-то растревожило %ATT%. Собирают силы." },
    demobilized     = { "%ATT% снова затихли.", "Похоже, %ATT% успокоились." },
    treaty_signed   = { "%ATT% и %DEF% договорились.", "Говорят, %ATT% и %DEF% ударили по рукам. Жди беды." },
    treaty_broken   = { "%ATT% и %DEF% разошлись.", "Того уговора между %ATT% и %DEF% больше нет." },
    betrayal        = { "%ATT% предали %DEF%. Им теперь никто не поверит.", "%DEF% доверились %ATT%. Зря." },
    ally_help       = { "%ATT% пришли на помощь %DEF%. Слово сдержали.", "%ATT% прислали бойцов за %DEF%." },
    ally_failed     = { "%DEF% звали на помощь, а %ATT% не пришли.", "%ATT% бросили %DEF% одних." },
    faction_fell    = { "С %ATT% покончено. Разбежались кто куда.", "Про %ATT% давно не слышно. Конец им." },
    faction_rise    = { "%ATT% набирают силу. Что ни сезон — новый город.", "Попомни моё слово, %ATT% полмира под себя подомнут." },
    faction_decline = { "%ATT% сдают позиции.", "Плохи дела у %ATT%: город за городом теряют." },
    revolt          = { "%TOWN% восстала против %DEF%.", "Слыхал, в %TOWN% прогнали %DEF%." },
    town_rejoined   = { "%TOWN% вернулась к %ATT%. Тихо, без драки.", "%ATT% снова держат %TOWN%." },
    mine_exhausted  = { "Жилы у %TOWN% выработаны. Шахтёры просто ушли.", "У %TOWN% копать больше нечего." },
    mine_opened     = { "%ATT% пробили глубокую шахту у %TOWN%. Железо того стоит.", "%ATT% роют глубоко у %TOWN%." },
    ore_crisis      = { "Железа нигде нет. Кузнецы перековывают старые клинки.", "Металл дорожает. Любой караван с рудой грабят." },
    story_scramble  = { "В старых руинах копаются всё чаще. Говорят, там что-то есть.", "Копатели руин опять за своё. Каждый дурак с лопатой мечтает разбогатеть." },
    story_famine    = { "Теперь все говорят только о железе. Голод по металлу.", "Металла опять не достать. Кузнецы гонят заказчиков." },
    story_twilight  = { "Древнее снаряжение отказывает. Те, кто его носил, нервничают.", "Древняя броня трескается, и чинить некому. Гордецы боятся." },
    story_night     = { "Тёмные боги шепчут всё громче. Даже стража молится.", "Опять дурные ночи. Люди запирают двери и молятся кому угодно." },
    story_forge     = { "Кузнецы говорят: древнему ремеслу можно научиться заново. Медленно и дорого.", "Где-то опять куют сталь по-старому. Дорого, зато настоящая." },
    story_ashes     = { "Слишком много сожжённых городов, слишком много могил. Люди разбирают пепелища и начинают заново.", "Худшее, говорят, позади. Остались пепел да упрямые люди." },
    story_quiet     = { "У костров снова тихо. Говорят, худшее позади. Пока что.", "На дорогах спокойно, в барах людно. Тихие времена, пока длятся." },
    elite_hunger    = { "%ATT% больше не могут чинить свои диковины. Патрули злые и голодные.", "Даже у %ATT% кончаются старые детали." },
    ruin_expedition = { "%ATT% полезли в %TOWN%. Вернулись со скрапом.", "Видел, как %ATT% тащили хлам из %TOWN%." },
    famine          = { "В %TOWN% голод. Семьи уходят по дорогам.", "%ATT% не могут прокормить своих. Очереди за хлебом в %TOWN%." },
    theft           = { "Воры %ATT% обчистили склады %DEF%.", "Краденое повсюду — работа %ATT%, говорят." },
    drug_bust       = { "%ATT% поймали контрабандистов %DEF% с гашишем.", "%ATT% сожгли груз гашиша. %DEF% это не понравится." },
    slave_raid      = { "Охотники %ATT% увели людей %DEF% в цепях.", "Опять колонна рабов с земель %DEF%. Снова %ATT%." },
    black_market    = { "%ATT% сбыли в %TOWN% товар, о котором не спрашивают. %DEF% заплатили молча.", "В %TOWN% шумная ночь: %ATT% продают, %DEF% скупают. Что — лучше не знать.", "Говорят, %DEF% берут товар у %ATT% в %TOWN%. Все знают, никто не говорит." },
    slaves_freed    = { "%ATT% разбили колонну рабов %DEF% и всех отпустили.", "Слыхал, %ATT% освободили рабов %DEF%." },
    succession_crisis = { "%ATT% грызутся за власть.", "У %ATT% нет главного. Ножи наголо." },
    succession_resolved = { "У %ATT% новый хозяин.", "Свара у %ATT% кончилась. Новый главный." },
    faction_split   = { "%ATT% откололись от %DEF%.", "%DEF% раскололись — %ATT% теперь сами по себе." },
    warlord_rose    = { "Какой-то варлорд собирает людей — зовут себя %ATT%.", "Варлорд сколачивает банду из недовольных %DEF%." },
    chaos_cult      = { "В %TOWN% странные сектанты. Шепчут о тёмных богах.", "В %TOWN% завелась какая-то мерзость. Люди пропадают по ночам." },
    base_raid       = { "%ATT% всё говорят о новом поселении. Хотят то, что там лежит.", "%ATT% собираются ударить по поселению Безымянных." },
    base_campaign   = { "%ATT% всё говорят о новом поселении. Хотят то, что там лежит.", "%ATT% собираются ударить по поселению Безымянных." },   -- U2: рейд-кампания движка
    recruit_merc_hired   = { "%LEADER% из %ATT% нанял клинки %DEF% у %TOWN%. Бей, когда контракт кончится.", "%ATT% заплатили %DEF%, чтобы стеречь %LEADER%. Говорят, на два дня." },   -- X2
    recruit_merc_left    = { "Наёмники %DEF% ушли от %LEADER% (%ATT%). Контракт кончился.", "%LEADER% снова ходит без охраны. %DEF% ушли." },
    recruit_slave_bought = { "%ATT% купили лучшего раба в %TOWN% — %LEADER%. Другим не досталось.", "Самый крепкий в клетках %TOWN%, %LEADER%? Его первыми забрали %ATT%." },
    recruit_slave_freed  = { "%LEADER%, купленный %ATT%, на свободе. Кто-то сбил цепи.", "Слыхал? %LEADER% ушёл из цепей %ATT%. Кто-то помог." },
    ally_joins      = { "%ATT% выступили против %DEF% вместе с какими-то бродягами.", "%ATT% ввязались в драку с %DEF%." },
    relic_salvage   = { "%ATT% вытащили из руин что-то древнее. Оно до сих пор гудит.", "Говорят, %ATT% нашли тайник древних." },
    elite_seen      = { "%ATT% вывели свою гвардию у %TOWN%. Тяжёлая броня, холодные глаза.", "У %TOWN% видели элиту %ATT%. Лучше обойти стороной." },
    stock_shortage  = { "В %TOWN% кончается %CAT%. Цены лезут вверх.", "В %TOWN% %CAT% не достать ни за какие деньги." },
    stock_glut      = { "%TOWN% завалили: %CAT% отдают за бесценок.", "В %TOWN% столько, что не знают куда девать — %CAT%. Самое время покупать." },
    stock_sacked    = { "%ATT% вынесли из %TOWN% всё подчистую — склады, лавки, всё.", "Склады %TOWN% разграбили %ATT%." },
    town_shortage   = { "Мастера в %TOWN% сидят без дела — нет сырья: %CAT%.", "В мастерских %TOWN% не хватает: %CAT%." },
    smuggle_run     = { "Контрабандисты протащили в %TOWN% партию: %CAT%. Дорого, зато есть.", "Ночью в %TOWN% провезли %CAT% мимо стражи. Лишних вопросов не задавай." },
    contraband_caught = { "Стража %ATT% поймала бродягу, торговавшего в %TOWN% запретным: %CAT%. Они в ярости.", "Безымянного торговца взяли в %TOWN% с запретным товаром: %CAT%. %ATT% этого не забудут." },
    gear_worn       = { "Патрули %ATT% ходят в ржавой броне. Арсеналы пусты.", "У солдат %ATT% рванина и ржавое железо. Тяжёлые времена." },
    player_sold     = { "Какой-то бродяга сбыл товар в %TOWN%. На %CAT% цены падают.", "Безымянный торговец выгрузил в %TOWN% кучу: %CAT%." },
    caravan_short   = { "Караван в %TOWN% так и не дошёл.", "В %TOWN% не дождались каравана: %CAT%. Цены там полезут вверх." },
    caravan_lost    = { "Караван %ATT% так и не дошёл. Пропал %WHERE%.%KILL%", "%ATT% потеряли торговый караван %WHERE%. Тела у колеи.%KILL%" },
    refugees        = { "Беженцы из %TOWN% на дорогах. Голодные.", "Целые семьи ушли из %TOWN% с тем, что смогли унести." },
    relic_forge_known = { "Говорят, Безымянные собрали машинный разум древних.", "Ходят слухи, что какие-то бродяги собрали мыслящую машину. Безумцы или гении." },
    trade_for       = { "%ATT% скупают %CAT% у %DEF% по любой цене.", "Караваны %ATT% везут %CAT% от %DEF%. Платят сполна." },
    raid_surplus    = { "%ATT% вернулись из %TOWN% гружёные: %CAT%.", "После налёта на %TOWN% у %ATT% добра — девать некуда: %CAT%." },
    waylay          = { "%ATT% грабят на дорогах людей %DEF%. Без охраны лучше не ходить.", "Караваны %DEF% пропадают один за другим; шепчутся, что %ATT% сидят в засаде у тракта." },
    loot_sold       = { "В %TOWN% кто-то сбывает награбленное: %CAT%, дёшево и без лишних вопросов.", "Говорят, в %TOWN% %ATT% продают свою добычу. Больше всего: %CAT%." },
    cats = { food = "еда", metal = "металл", weapons = "оружие", armor = "броня", med = "лекарства", drugs = "дурь", lux = "роскошь", scrap = "скрап", goods = "товар" },
    chaos_incursion = { "У %TOWN% разорвалось небо. Оттуда вылезли рогатые твари.", "У %TOWN% демоны. Я не шучу." },
    some_leader = "какой-то важный тип", some_faction = "кто-то", far = "где-то далеко на %DIR%",
    dirs = { n = "севере", s = "юге", e = "востоке", w = "западе" },
    hedge = { " Так говорят.", " Только я тебе этого не говорил.", "" },
    herald = "Путники с дороги рассказывают: ",
    msg = "Слух (%WHO%): %TEXT%",
    nemesis_contempt   = { "%LEADER% поймал Безымянных с пустыми карманами и отпустил ползти дальше. Не стоят хлопот, говорит.",
                           "Говорят, %LEADER% плюнул Безымянным под ноги и ушёл. Приходите, когда будет что взять, — так и сказал." },
    nemesis_beat_again = { "%LEADER% снова уложил Безымянных в пыль. Уже со счёта сбился.",
                           "Слыхал, %LEADER% опять побил Безымянных. %ATT% пьют за это каждый вечер." },
    trade_route     = { "Караваны %ATT% теперь ходят в %TOWN%. Торгуют с %DEF%.", "Новый торговый путь в %TOWN%: %ATT% и %DEF% ведут дела." },
    loot_carried = { "Мимо прошли %ATT% — тащили добычу после драки.", "%ATT% волокут добро с поля боя на рынок." },
    merged = " И уже не в первый раз.",
    place_dir = "одно место на %DIR%", place_any = "где-то в пустошах",
    where_near = "у %TOWN%", where_dir = "у %TOWN%, на %DIR% от него", where_none = "где-то на дороге", kill = " Говорят, это дело рук %KILL%.",
    journal_owner = "Слух", journal_day = "День %d, %s: %s", journal_day0 = "День %d: %s",
    small = {
      owner = { "Здесь правят %OWNER%. Их закон, их цены.", "Это земля %OWNER%. Веди себя тихо." },
      low   = { "%CAT% тут нынче в цене. Прилавки почти пустые.", "%CAT% в этом городе не найти. Всем не хватает." },
      high  = { "%CAT% на прилавках завались. Дёшево, для разнообразия.", "Торговцы тут сидят на горах: %CAT%." },
      outlaw = { "За голову %NAME% дают %BOUNTY%. Видели в этих краях.", "%NAME% видели неподалёку. %BOUNTY% за голову." },
      outlaw_at = { "За голову %NAME% дают %BOUNTY%. Видели около %TOWN%.", "%NAME% видели около %TOWN%. %BOUNTY% за голову." },
      refugees = { "По дороге прошли беженцы. Голодные и молчаливые." },
      caravan = { "Недавно прошёл караван. Охрана нервничала." },
      column = { "Мимо прошла колонна %FAC%. Спешили." },
      courier = { "Гонец %FAC% пронёсся во весь опор. Что-то стряслось." },
      traveler = { "Опять бродяги на дороге. Что ни неделя — больше." },
      quiet = { "Тихая неделя. Караваны приходят, караваны уходят.", "Ничего тут не происходит. Нам так и нравится.", "Та же пыль, те же лица. Покупай или иди дальше." },
    },
  },
}

----------------------------------------------------------------------- СОСТОЯНИЕ
local R = rawget(_G, "KMM_Rumors") or {}   -- T-003: publish with rawset (own sandbox per init script)
rawset(_G, "KMM_Rumors", R)
R.events = R.events or {}          -- event_id -> событие (последняя строка с этим id)
R.order = R.order or {}            -- порядок event_id
R.told = R.told or {}              -- "event_id|town" -> true (сказано в town); "event_id|=town" — слито с рассказанным (V6). Рассказано = любой ключ с этим id
R.townLastHour = R.townLastHour or {}   -- начало окна города (игровые часы)
R.townCount = R.townCount or {}         -- слухов в текущем окне города
R.smallHour = R.smallHour or {}         -- V4: когда город последний раз говорил мелочь
R.vstat = R.vstat or { journal = 0, small = 0, journal_fail = 0 }   -- B1 метрика (за сессию)
R.fileSize = R.fileSize or -1
R.lastCheck = R.lastCheck or 0

local okTowns, TOWNS = pcall(require, "kmm_rumors_towns")
if not okTowns or type(TOWNS) ~= "table" then TOWNS = {}; print(TAG .. "town table not loaded: " .. tostring(TOWNS)) end

local function log(line)
  local ok, f = pcall(io.open, CFG.LOG_PATH, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S") .. "\t" .. line .. "\n"); f:close() end
  print(TAG .. line)
end

-- HEALTH: отказы идут в реестр KMM_Gov (ключи KMM_Rumors.tick|map|journal|<обработчик>): пауза 60/300/1800 с и повтор; без Gov - до перезапуска.
local HPK, HTR = {}, {}
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
-- отказ: t[f] = true; пауза реестра -> вернёт секунды (флаг снимет h_live), иначе nil
local function h_down(t, f, key, err)
  t[f] = true; HPK[key], HTR[key] = nil, nil
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, key, err); if ok and type(r) == "number" then p = r end end
  if p then HPK[key] = true end
  return p
end
-- true = выключено сейчас; пауза истекла -> флаг снят, одна попытка
local function h_live(t, f, key)
  if not t[f] then return false end
  if HPK[key] then
    local g = HG()
    local ok, up = pcall(g and g.h_up or function() return true end, key)
    if (not ok) or up ~= false then t[f] = nil; HPK[key] = nil; HTR[key] = true; return false end
  end
  return true
end
local function h_done(key) if HTR[key] then HTR[key] = nil; local g = HG(); if g then pcall(g.h_ok, key) end end end
local function h_msg(what, p, err) return what .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err) end

local function gameHours()
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  return ok and h or nil
end

local function vec(v)  -- Vector3 приходит таблицей или userdata
  if not v then return nil end
  local ok, x, z = pcall(function() return v.x or v[1], v.z or v[3] end)
  if ok and x and z then return x, z end
  return nil
end

----------------------------------------------------------------------- ХРОНИКА
local function split(line)
  local t = {}
  for field in (line .. "\t"):gmatch("([^\t]*)\t") do t[#t + 1] = field end
  return t
end

local function readChronicle()
  local ok, f = pcall(io.open, CFG.CHRONICLE_PATH, "r")
  if not (ok and f) then return end
  local size = f:seek("end")
  if size == R.fileSize then f:close(); return end
  f:seek("set", 0)
  local n = 0
  for line in f:lines() do
    line = line:gsub("\r$", "")
    local c = split(line)
    if #c >= 11 and tonumber(c[1]) then
      local e = { day = tonumber(c[1]), id = c[2], type = c[3], town_sid = c[4], town = c[5], att = c[6], def = c[7],
                  leader_sid = c[8], leader = c[9], status = c[10], text = c[11] }   -- ptr: key (a name)
      if e.type ~= "materialized" then              -- materialized = подтверждение применения, не новое событие
        if not R.events[e.id] then R.order[#R.order + 1] = e.id end
        R.events[e.id] = e
        n = n + 1
      end
    end
  end
  f:close()
  R.fileSize = size
  R.src = "file"
  log(string.format("chronicle read: %d event lines, %d known events", n, #R.order))
end

-- Источник событий текущего мира: журнал дирижёра в памяти (KMM_Conductor.state(); он живёт в сейве этого мира).
-- chronicle.log общий для всех игр, и id событий в новом мире снова начинаются с 1, поэтому файл — только запасной
-- источник, если KMM_Conductor не загружен.
local function readConductor()
  local ok, S = pcall(function() local C = rawget(_G, "KMM_Conductor"); return C and C.state and C.state() end)
  if not (ok and type(S) == "table" and type(S.events) == "table") then return false end
  local events, order = {}, {}
  for _, ev in ipairs(S.events) do
   if not (ev.type == "deed" and ev.witnessed == false) then   -- Y1: дело игрока без свидетелей не становится слухом
    local id = tostring(ev.id)
    events[id] = { day = ev.day or 0, id = id, type = ev.type, town_sid = ev.town_sid or "", town = ev.town_name or "",
                   att = ev.attacker or "", def = ev.defender or "", leader_sid = ev.leader_sid or "", leader = ev.leader_name or "",   -- ptr: key (a name)
                   status = ev.status or "", cat = ev.cat or "", text = (type(ev.text) == "string" and #ev.text < 300) and ev.text or "", a = ev.a, b = ev.b, fid = ev.fid,
                   x = tonumber(ev.x), z = tonumber(ev.z),    -- R2: точка события (место боя и т.п.) для метки на карте
                   sender = ev.sender,    -- caravan_short: the faction that sent the lost caravan
                   again = ev.again,      -- faction_fell: this faction has fallen before, not news a second time
                   mark = ev.mark, native = ev.native,   -- what stands behind war news in the save (Conductor war_backed)
                   killer = ev.killer,    -- caravan_lost: the faction of the nearest foreign NPC at the wreck (a faction id; ev.attacker is the victim's name)
                   result = ev.result, kind = ev.kind, by_player = ev.by_player and true or nil,
                   met = ev.met and true or nil }   -- T5: a fate of a character the player met (KMM_Fates)   -- V6: вид дела ядра (слияние однотипного шума)
    order[#order + 1] = id
   end
  end
  R.events, R.order, R.src = events, order, "conductor"
  return true
end

----------------------------------------------------------------------- НОВОСТИ: место события, задержка, вестники
R.heard = R.heard or {}            -- event_id -> true: весть уже принёс вестник (сохраняется в told-списке строкой "@id")

local function townXZ(sid)
  if not sid or sid == "" then return nil end
  local okc, info = pcall(function() local C = rawget(_G, "KMM_Conductor"); local c = C and C.cfg and C.cfg(); return c and c.town_info and c.town_info[sid] end)
  if okc and type(info) == "table" and info.x then return info.x, info.z end
  local tp = TOWNS[sid]
  if tp and tp.x then return tp.x, tp.z end
  return nil
end

-- как Traces.event_xz: город события, иначе позиция фракции (b, a, fid)
local function eventXZ(e)
  local x, z = townXZ(e.town_sid)
  if x then return x, z end
  local C = rawget(_G, "KMM_Conductor")
  if C and C.fpos then
    for _, k in ipairs({ "b", "a", "fid" }) do
      local fid = e[k]
      if fid then
        local ok, fx, fz = pcall(C.fpos, fid)
        if ok and fx then return fx, fz end
      end
    end
  end
  return nil
end

-- задержка новости (дни) от места события до точки (px,pz); без координат -> общая задержка
local function newsDelay(e, ex, ez, px, pz)
  if not (ex and px) then return CFG.NEWS_NOCOORD_DAYS, nil end
  local d = math.sqrt((ex - px) ^ 2 + (ez - pz) ^ 2)
  local days = d / CFG.NEWS_SPEED / (CFG.BIG_SPEED_MULT[e.type] or 1)
  if days > CFG.NEWS_MAX_DAYS then days = CFG.NEWS_MAX_DAYS end
  return days, d
end

-- вестники: путники Traces рядом с игроком; их место-источник (город from, иначе точка выхода) знает новости в радиусе HERALD_NEWS_RADIUS
R.heraldNear = R.heraldNear or {}  -- T-015 L1: platoon keys of the travellers near the player (the road speaker prefers them)
local function scanHeralds(lx, lz)
  R.heraldNear = {}
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.travelers and lx) then return 0 end
  local ok, list = pcall(T.travelers)
  if not (ok and type(list) == "table") then return 0 end
  local n = 0
  for _, t in ipairs(list) do
    local x, z = type(t) == "table" and (t.lx or t.sx), type(t) == "table" and (t.lz or t.sz)
    if x and z and (x - lx) ^ 2 + (z - lz) ^ 2 <= CFG.HERALD_RADIUS ^ 2 then
      if type(t.key) == "string" and t.key ~= "" then R.heraldNear[t.key] = true end
      local ox, oz = townXZ(t.from)
      if not ox then ox, oz = t.sx, t.sz end
      if ox then
        for _, id in ipairs(R.order) do
          local e = R.events[id]
          local hk = tostring(id)   -- review 3 N3/N4: heard keys are strings only (a number key goes through KC.ser %.6g)
          if e and not R.heard[hk] then
            local ex, ez = eventXZ(e)
            if ex and (ex - ox) ^ 2 + (ez - oz) ^ 2 <= CFG.HERALD_NEWS_RADIUS ^ 2 then R.heard[hk] = true; n = n + 1 end
          end
        end
      end
    end
  end
  if n > 0 then log("heralds brought news of " .. n .. " events") end
  return n
end

----------------------------------------------------------------------- ИСКАЖЕНИЕ
local function roleOf(ch)
  local ok, name = pcall(function() return ch.data and ch.data.name or ch:getName() end)
  name = (ok and name or ""):lower()
  for _, r in ipairs(CFG.ROLES) do
    for _, m in ipairs(r.match) do
      if name:find(m, 1, true) then return r.level, r.prefer, name, r.kind end
    end
  end
  return CFG.DEFAULT_LEVEL, 0, name, "default"
end

local function direction(fromX, fromZ, toX, toZ)
  local dx, dz = toX - fromX, toZ - fromZ
  if math.abs(dx) > math.abs(dz) then return dx > 0 and "e" or "w" end
  return dz > 0 and "s" or "n"   -- в Kenshi север — отрицательный z (не проверено; при ошибке поменять местами)
end

----------------------------------------------------------------------- V6 ЧИСТЫЕ ИМЕНА: никаких иероглифов и служебных хвостов в тексте
-- Допустимы ASCII, латиница-1/расширенная (U+00A0..U+024F), типографская пунктуация (U+2010..U+2027), при LANG=ru — кириллица.
-- Прочее (CJK и т.п.) — «грязный» отрезок: в имени места имя целиком заменяется описанием («a place to the north»),
-- в готовом тексте события — только сам отрезок. Служебное: «(defunct and broken)», хвостовой номер « 103».
local function cpAt(s, i)
  local c = s:byte(i)
  if c < 0x80 then return c, 1 end
  local b2, b3, b4 = s:byte(i + 1, i + 3)
  if c >= 0xF0 then return (c % 8) * 262144 + ((b2 or 128) % 64) * 4096 + ((b3 or 128) % 64) * 64 + (b4 or 128) % 64, 4 end
  if c >= 0xE0 then return (c % 16) * 4096 + ((b2 or 128) % 64) * 64 + (b3 or 128) % 64, 3 end
  if c >= 0xC0 then return (c % 32) * 64 + (b2 or 128) % 64, 2 end
  return 0xFFFD, 1   -- оборванный байт продолжения
end
local function okCp(cp)
  if cp < 0x80 or (cp >= 0xA0 and cp <= 0x24F) or (cp >= 0x2010 and cp <= 0x2027) then return true end
  return CFG.LANG == "ru" and cp >= 0x400 and cp <= 0x4FF
end
local DIRTY = "\1"
local function markDirty(s)   -- грязные символы -> \1; соседние грязные отрезки (через пробелы) -> один
  local out, i, n, any = {}, 1, #s, false
  while i <= n do
    local cp, len = cpAt(s, i)
    if okCp(cp) then out[#out + 1] = s:sub(i, i + len - 1) else out[#out + 1] = DIRTY; any = true end
    i = i + len
  end
  if not any then return s, false end
  local r = table.concat(out):gsub("\1[%s\1]*\1", "\1")
  return r, true
end
local function stripService(s)
  s = s:gsub("%s*%b()", "")       -- «(defunct and broken)» и подобные пометки редактора
  s = s:gsub("%s+%d+$", "")       -- хвостовой номер экземпляра
  return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end
local function placeDesc(dir)
  local L = T[CFG.LANG] or T.en
  if dir and L.dirs[dir] then return (L.place_dir:gsub("%%DIR%%", L.dirs[dir])) end
  return L.place_any
end
-- имя места/фракции/лидера: чистое имя или fallback (описание места, «someone»...)
local function cleanName(s, fallback)
  if type(s) ~= "string" or s == "" or s == "?" then return fallback, true end
  if s:find("%.mod$") or s:find("%.base$") or s:find("^%d+%-[%w_]+%.") then return fallback, true end   -- a raw faction/record sid is not a name (T-011 A1)
  local m, dirty = markDirty(s)
  if dirty then return fallback, true end
  m = stripService(m)
  if m == "" then return fallback, true end
  return m, m ~= s
end
-- a composed English text goes through the conductor's shared pass ("The" inside a sentence, stray spaces)
local function shared(s)
  local C = rawget(_G, "KMM_Conductor")
  if CFG.LANG ~= "en" or type(C) ~= "table" or not C.tidy then return s end
  local ok, v = pcall(C.tidy, s)
  return (ok and type(v) == "string") and v or s
end
-- готовый текст: грязные отрезки -> описание места, служебные пометки места убраны, первая буква заглавная
local function cleanText(s, dir)
  if type(s) ~= "string" or s == "" then return s, false end
  local m, dirty = markDirty(s)
  local s2 = m:gsub("%s*%([^)]*defunct[^)]*%)%s*%d*", ""):gsub("%s*%([^)]*broken[^)]*%)%s*%d*", "")
  if dirty then
    local desc = placeDesc(dir):gsub("%%", "%%%%")
    s2 = s2:gsub("\1", desc)
  end
  s2 = shared((s2:gsub("^%l", string.upper)))
  return s2, s2 ~= s
end
R.clean = { name = cleanName, text = cleanText, place = placeDesc }   -- офлайн-тест

-- «где»: ближайший к точке город с чистым именем (из town_info дирижёра, иначе из таблицы слухов), без точных координат наружу
-- -> имя, x, z города или nil, если города нет ближе WHERE_TOWN_MAX
local function nearestTown(x, z, towns)
  local best, bd, bx, bz, bsid
  local function scan(tbl, citiesOnly)
    for sid, i in pairs(tbl) do
      if type(i) == "table" and tonumber(i.x) and tonumber(i.z) and (not citiesOnly or i.kind == "city") then
        local nm = cleanName(i.name, nil)
        if nm then
          local d = (i.x - x) ^ 2 + (i.z - z) ^ 2
          if not bd or d < bd or (d == bd and tostring(sid) < bsid) then best, bd, bx, bz, bsid = nm, d, i.x, i.z, tostring(sid) end
        end
      end
    end
  end
  local ok, info = pcall(function() local C = rawget(_G, "KMM_Conductor"); local c = C and C.cfg and C.cfg(); return c and c.town_info end)
  if ok and type(info) == "table" then scan(info, true) end
  if not best then scan(TOWNS, false) end
  if best and bd <= CFG.WHERE_TOWN_MAX ^ 2 then return best, bx, bz end
  return nil
end
local function whereText(e, level, dist, dir)   -- «near <town>, on the <side> road»; far/garbled -> «somewhere far to the <side>»; no town -> «out on the road»
  local L = T[CFG.LANG] or T.en
  local function esc(v) return (tostring(v):gsub("%%", "%%%%")) end
  if (level >= 2 or (dist and dist > CFG.FAR_DISTANCE)) and dir and L.dirs[dir] then return (L.far:gsub("%%DIR%%", L.dirs[dir])) end
  local ex, ez = tonumber(e.x), tonumber(e.z)
  local name, tx, tz
  if ex and ez then name, tx, tz = nearestTown(ex, ez) end
  if not name then
    name = cleanName(e.town, nil)
    if name then tx, tz = townXZ(e.town_sid) end
  end
  if not name then return L.where_none end
  if tx and ex and (ex - tx) ^ 2 + (ez - tz) ^ 2 >= CFG.WHERE_SIDE_MIN ^ 2 then
    return (L.where_dir:gsub("%%TOWN%%", esc(name)):gsub("%%DIR%%", L.dirs[direction(tx, tz, ex, ez)]))
  end
  return (L.where_near:gsub("%%TOWN%%", esc(name)))
end
local function killText(e, level)   -- only a faction named by the event's killer field, only an undistorted rumour
  if level >= 2 or e.killer == nil or e.killer == "" or e.killer == e.a then return "" end
  local L = T[CFG.LANG] or T.en
  local ok, n = pcall(function() local C = rawget(_G, "KMM_Conductor"); return C and C.name_known and C.name_known(e.killer) end)
  local nm = ok and cleanName(n, nil)
  if not nm then return "" end
  return (L.kill:gsub("%%KILL%%", (nm:gsub("^The ", "the "):gsub("%%", "%%%%"))))
end

-- слух можно сложить из события: есть шаблон, или тип внешнего модуля с готовым текстом
local PFX = { "fate_", "relic_", "siege_", "herd", "veteran", "bounty_hunters", "slave_caravan", "famine_refugees", "outlaw_", "nemesis_", "debt_", "deed", "base_raid_", "recruit_", "settlement_", "goal_milestone", "lie_low", "gang_", "turf_", "hunger_", "predator_", "pact_" }   -- gang_/turf_/hunger_/predator_/pact_ (cohesion 30.11): падения банд, войны за территорию, смерти от голода, хищники и договоры звучат в слухах; deed: дела мира из KMM_Deeds (ядро affectRelations); B1: settlement_/goal_milestone/lie_low — готовый текст мира
local NON_TYPE = { cats = true, dirs = true, hedge = true, small = true, wrap = true }   -- служебные таблицы текстов, не типы событий
local function doneKind(e)   -- assassin_done: one pool per result; a named pool only for a named (NPC) target
  local r = tostring(e.result)
  if r ~= "killed" and r ~= "down" and r ~= "wiped" and r ~= "gave_up" then return nil end
  local named = (r == "killed" or r == "down") and e.leader and e.leader ~= ""
  return "assassin_done_" .. r .. (named and "_named" or "")
end
local function tellable(e)
  local L = T[CFG.LANG] or T.en
  local kind = tostring(e.type)
  if kind == "assassin_done" then kind = doneKind(e); if not kind then return false end end
  if CFG.MODEL_ONLY_MUTED[kind] or e.again then return false end
  if type(L[kind]) == "table" and not NON_TYPE[kind] then return true end
  if not (e.text and e.text ~= "") then return false end
  for _, p in ipairs(PFX) do if kind:sub(1, #p) == p then return true end end
  return false
end

----------------------------------------------------------------------- B1 ФОРМЫ РЕЧИ: годовой учёт по ключу «тип#номер»
-- R.forms[key] = игровой день, когда форма прозвучала. Свободна, если не звучала FORM_YEAR_DAYS (или время ушло назад).
-- Выбор среди свободных — с весом по манере рассказчика (CFG.MANNER). Свободных нет — слух этого типа не говорится (nil).
R.forms = R.forms or {}
local function isStory(kind) return tostring(kind):sub(1, 6) == "story_" end
local function formDays(key) return isStory(key) and CFG.FORM_YEAR_DAYS or CFG.FORM_COOLDOWN_DAYS end
local function formFree(key, day)
  local last = R.forms[key]
  return not (last and day and day >= last and day - last < formDays(key))
end
-- the main actor of an event: its faction, else the leader, else the attached faction id, else the town; "" = none (story types never carry one)
local function actorOf(e)
  if type(e) ~= "table" or isStory(e.type) then return "" end
  local c = { e.att, e.leader_sid, e.leader, e.a, e.def, e.town_sid }
  for i = 1, 6 do   -- not ipairs: the list has holes
    local v = c[i]
    if v ~= nil and tostring(v) ~= "" then return (tostring(v):gsub("[%c|]", " "):sub(1, 40)) end
  end
  return ""
end
local function formKey(kind, i, actor)
  return kind .. "#" .. i .. ((actor and actor ~= "" and not isStory(kind)) and ("@" .. actor) or "")
end
local function pickForm(n, kind, rkind, day, actor)
  local w = CFG.MANNER[rkind or "default"] or CFG.MANNER.default
  local opts, tot = {}, 0
  for i = 1, n do
    if formFree(formKey(kind, i, actor), day) then
      local wi = w[i] or w[2] or 1
      opts[#opts + 1] = { i, wi }; tot = tot + wi
    end
  end
  if #opts == 0 then return nil end
  local r = math.random() * tot
  for _, o in ipairs(opts) do r = r - o[2]; if r <= 0 then return o[1] end end
  return opts[#opts][1]
end
-- учёт: форма старше своего срока (cooldown; story_* — год) — долой, сверх FORMS_MAX — самые старые
local function pruneForms(day)
  local keys = {}
  for k, d in pairs(R.forms) do
    if type(d) ~= "number" or (day and (day - d >= formDays(k) or d > day + 1)) then R.forms[k] = nil else keys[#keys + 1] = k end
  end
  local cut = 0
  if #keys > CFG.FORMS_MAX then
    table.sort(keys, function(a, b) if R.forms[a] ~= R.forms[b] then return R.forms[a] < R.forms[b] end return a < b end)
    for i = 1, #keys - CFG.FORMS_MAX do R.forms[keys[i]] = nil; cut = cut + 1 end
  end
  return cut
end
R.formsfn = { free = formFree, pick = pickForm, prune = pruneForms, actor = actorOf, key = formKey }   -- офлайн-тест

-- текст слуха: (текст, тип, ключ формы) или nil, reason ("forms_used" — все формы типа звучали за год)
local function compose(e, level, dist, dir, merged, rkind, day)
  local L = T[CFG.LANG] or T.en
  local kind = e.type
  if kind == "assassin_done" then kind = doneKind(e); if not kind then return nil end end
  if level >= 2 and math.random() < CFG.WRONG_OUTCOME_CHANCE then
    local swap = { leader_killed = "leader_captured", leader_captured = "leader_killed", attack_repelled = "leader_killed",
                   treaty_signed = "betrayal", treaty_broken = "betrayal", mobilized = "raid", ally_help = "ally_failed", faction_decline = "faction_fell" }
    kind = swap[kind] or kind
    if CFG.MODEL_ONLY_MUTED[kind] then kind = e.type end   -- a swap never brings a muted type back
  end
  local pool = L[kind]
  local tail = (merged and merged > 1 and L.merged) or ""   -- V6: слитая группа однотипного шума
  local function esc(x) return (tostring(x):gsub("%%", "%%%%")) end   -- % в подстановке gsub
  if type(pool) ~= "table" or NON_TYPE[kind] then   -- ЖИВОЙ МИР (2026-11-13): типы внешних модулей без шаблона — готовый текст события (en) в форме-обёртке
    if not tellable({ type = kind, text = e.text }) then return nil end
    local wrap = L.wrap or T.en.wrap
    local actor = actorOf(e)
    local fi = pickForm(#wrap, kind, rkind, day, actor)
    if not fi then return nil, "forms_used" end
    local s0 = wrap[fi]:gsub("%%TEXT%%", esc(cleanText(e.text, dir)))
    s0 = s0 .. tail
    if level >= 1 and L.hedge and fi ~= 2 then s0 = s0 .. L.hedge[math.random(#L.hedge)] end
    return s0, kind, formKey(kind, fi, actor)
  end
  local actor = actorOf(e)
  local fi = pickForm(#pool, kind, rkind, day, actor)
  if not fi then return nil, "forms_used" end
  local s = pool[fi]
  local leader = cleanName(e.leader, L.some_leader)
  if level >= 1 then leader = L.some_leader end
  local town = cleanName(e.town, placeDesc(dir))
  if (level >= 2 or (dist and dist > CFG.FAR_DISTANCE)) and dir then town = L.far:gsub("%%DIR%%", L.dirs[dir]) end
  local att = cleanName(e.att, L.some_faction)
  local def = cleanName(e.def, L.some_faction)
  if level >= 2 and math.random() < 0.5 then if math.random() < 0.5 then att = L.some_faction else def = L.some_faction end end   -- путает, кто это был
  s = s:gsub("%%LEADER%%", esc(leader)):gsub("%%TOWN%%", esc(town)):gsub("%%ATT%%", esc(att)):gsub("%%DEF%%", esc(def))
  local cats = L.cats or {}
  s = s:gsub("%%CAT%%", esc(cats[e.cat or ""] or cats.goods or "goods"))
  if s:find("%%WHERE%%") then local w = whereText(e, level, dist, dir); s = s:gsub("%%WHERE%%", function() return w end) end   -- caravan_lost: near <town>, on the <side> road
  if s:find("%%KILL%%") then local k = killText(e, level); s = s:gsub("%%KILL%%", function() return k end) end
  s = cleanText(s, dir) .. tail   -- страховка: в шаблон ничего грязного не просочилось
  if level >= 1 and fi ~= 2 then s = s .. L.hedge[math.random(#L.hedge)] end
  return s, kind, formKey(kind, fi, actor)
end

----------------------------------------------------------------------- ДОСТАВКА
local function playerInTown()
  local ok, chars = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
  if not ok or not chars then return nil end
  for _, c in pairs(chars) do
    local okT, town = pcall(function() return c:getCurrentTownLocation() end)
    local okD, dead = pcall(function() return c:isDead() end)
    if okT and town and not (okD and dead) then return c, town end
  end
  return nil
end

local function townKey(town)
  local ok, n = pcall(function() return town:getName() end)
  if ok and n and n ~= "" then return n end
  local okP, x, z = pcall(function() return vec(town:getPosition()) end)
  if okP and x then return string.format("%d_%d", math.floor(x / 1000), math.floor(z / 1000)) end
  return "?"
end

-- V2: разные рассказчики. Рассказчик дня (имя) с SPEAKER_MAX_DAY слухами пропускается; уже говоривший в этом визите — штраф.
-- Без учёта (R.spk = nil, команды консоли) — без штрафа.
local function speakerName(ch)
  local ok, n = pcall(function() return ch:getName() end)
  return (ok and type(n) == "string") and n or "?"
end
local function speakerPenalty(ch)
  local sp = R.spk
  if not sp then return 0 end
  local nm = speakerName(ch)
  if (sp.n[nm] or 0) >= CFG.SPEAKER_MAX_DAY then return nil end
  return ((R.visit and R.visit.spk[nm]) or 0) * 12000   -- больше разницы ролей (prefer x 10000): второй слух — у другого, если он есть
end

-- Снимок загруженных NPC (PERF): KMM_Gov.snapshot(ttl), без Gov/при ошибке — прежний обход списка (фолбэк ниже).
local function findSpeakerSnap(listener, lx, lz)
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.snapshot) then return nil, false end
  local ok, snap = pcall(g.snapshot, 5)
  if not (ok and snap) then return nil, false end
  local best, bestScore
  for _, r in ipairs(snap.list) do
    if not r.dead then
      local d = math.sqrt((r.x - lx) ^ 2 + (r.z - lz) ^ 2)
      if d <= CFG.TALK_RADIUS and r.town then
        local alive = true
        pcall(function() if r.ch:isDead() then alive = false end end)   -- снимок мог устареть
        local pen = alive and speakerPenalty(r.ch)
        if alive and pen then
          local level, prefer = roleOf(r.ch)
          local score = prefer * 10000 - d - pen
          if not bestScore or score > bestScore then best, bestScore = r.ch, score end
        end
      end
    end
  end
  return best, true
end

local function findSpeaker(listener)
  local lx, lz = vec(listener:getPosition())
  if not lx then return nil end
  local okS, sp, used = pcall(findSpeakerSnap, listener, lx, lz)
  if okS and used then return sp end
  local ok, list = pcall(function() return getGameWorld():getCharacterUpdateList() end)
  if not ok or not list then return nil end
  local best, bestScore
  for c in pairs(list) do
    local good = pcall(function()
      if c:isPlayerCharacter() or c:isDead() or not c:getCurrentTownLocation() then return end
      local x, z = vec(c:getPosition())
      if not x then return end
      local d = math.sqrt((x - lx) ^ 2 + (z - lz) ^ 2)
      if d > CFG.TALK_RADIUS then return end
      local pen = speakerPenalty(c)
      if not pen then return end
      local level, prefer = roleOf(c)
      local score = prefer * 10000 - d - pen
      if not bestScore or score > bestScore then best, bestScore = c, score end
    end)
  end
  return best
end

----------------------------------------------------------------------- V2 ГЛОБАЛЬНАЯ ПАМЯТЬ РАССКАЗАННОГО
-- R.told хранит ключи "id|town" (формат сейва прежний); рассказанным считается событие с ЛЮБЫМ ключом своего id —
-- одно событие не пересказывают в каждом новом городе. Индекс строится заново на каждой проверке (тесты и загрузка меняют R.told целиком).
-- Значение индекса: "say" — сказано, "merged" — слито с рассказанным (V6), "journal" — T-015 L1: дорога без говорящего, строка только
-- в журнале (ключ "id|~road"; в метрике видимости отдельно от сказанного), "fail" — say() упал (на экран не дошло).
-- Несколько ключей одного id: берётся старший по рангу say > merged > journal > fail.
local TOLD_RANK = { say = 4, merged = 3, journal = 2, fail = 1 }
local function toldIndex()
  local idx = {}
  for k in pairs(R.told) do
    local id, rest = tostring(k):match("^([^|]*)|?(.*)$")
    if id and id ~= "" then
      local c1 = rest:sub(1, 1)
      local v = (c1 == "=") and "merged" or ((c1 == "!") and "fail" or ((c1 == "~") and "journal" or "say"))
      if not idx[id] or TOLD_RANK[v] > TOLD_RANK[idx[id]] then idx[id] = v end
    end
  end
  return idx
end

-- One loss, one rumour: caravan_lost (the wreck was seen) and caravan_short (the destination goes without) of one sender on one day
-- are the same loss. The shortage line is silent while such a loss is known; once the shortage line was told, the loss is silent.
local function lossKey(who, day)
  if who == nil or who == "" then return "" end
  return tostring(who) .. "|" .. math.floor(tonumber(day) or 0)
end
local function sameLoss(idx)   -- -> function(e) -> true: e is the second half of a loss and is not told
  local lost, short = {}, {}
  for _, id in ipairs(R.order) do
    local e = R.events[id]
    local ty = e and e.type
    if ty == "caravan_lost" then lost[lossKey(e.a, e.day)] = true
    elseif ty == "caravan_short" and idx[tostring(id)] then short[lossKey(e.sender, e.day)] = true end
  end
  lost[""], short[""] = nil, nil   -- no known sender: never paired
  return function(e)
    if e.type == "caravan_short" then return lost[lossKey(e.sender, e.day)] == true end
    if e.type == "caravan_lost" then return short[lossKey(e.a, e.day)] == true end
    return false
  end
end

----------------------------------------------------------------------- V3 ЖУРНАЛ УСЛЫШАННОГО
-- ManagementScreen.getSingleton():addMessage(owner, msg, MessageLogColor.ML_NORMAL) — вкладка сообщений окна управления (✓код, BindingsReference ManagementScreen).
-- Окна нет (ранняя загрузка) — строка ждёт в очереди; класса нет и SHOW_IN_MESSAGE_LOG — showPlayerAMessage_withLog. Ошибка вызова выключает только журнал.
R.jq = R.jq or {}
R.jday = R.jday or { day = -1, n = 0 }
R.jdone = R.jdone or {}   -- id событий, записанных в журнал за сессию (KMM_Rumors.journaled — для хроники Nemesis)
-- ревью: хроника Nemesis уже записала это событие во вкладку сообщений — не дублировать. KMM_Nemesis.chronicled(event_id) -> bool;
-- нет модуля/функции или ошибка — прежнее поведение. id дирижёра — число, у нас строка: спрашиваем числом, потом строкой
local function chronicled(id)
  local NM = rawget(_G, "KMM_Nemesis")
  local f = type(NM) == "table" and NM.chronicled
  if type(f) ~= "function" then return false end
  local n = tonumber(id)
  local ok, r = pcall(f, n or id)
  if ok and r == true then return true end
  if n ~= nil and type(id) == "string" then
    local ok2, r2 = pcall(f, tostring(id))
    if ok2 and r2 == true then return true end
  end
  return false
end
local function journalFlush()
  if not CFG.JOURNAL_ON or h_live(R, "journalOff", "KMM_Rumors.journal") or #R.jq == 0 then return end
  local MS = rawget(_G, "ManagementScreen")
  if not MS then
    if CFG.SHOW_IN_MESSAGE_LOG then
      local q = table.remove(R.jq, 1)
      local ok, err = pcall(function() getGameWorld():showPlayerAMessage_withLog(q.owner .. ": " .. q.msg, true) end)
      if ok then R.vstat.journal = R.vstat.journal + 1; log("journal ok via=showPlayerAMessage text=" .. q.msg)
      else local p = h_down(R, "journalOff", "KMM_Rumors.journal", err); R.vstat.journal_fail = R.vstat.journal_fail + 1; log(h_msg("journal", p, "showPlayerAMessage_withLog FAILED: " .. tostring(err))) end
    end
    return
  end
  local okS, ms = pcall(function() return MS.getSingleton() end)
  if not (okS and ms) then return end   -- окно ещё не создано — ждём
  local col = rawget(_G, "MessageLogColor")
  local okc, c0 = pcall(function() return col and col.ML_NORMAL end)
  while #R.jq > 0 do
    local q = table.remove(R.jq, 1)
    if chronicled(q.id) then log("journal skip event=" .. tostring(q.id) .. " reason=chronicled"); return journalFlush() end
    local ok, err = pcall(function() ms:addMessage(q.owner, q.msg, (okc and c0) or 0) end)
    if not ok then
      local p = h_down(R, "journalOff", "KMM_Rumors.journal", err); R.vstat.journal_fail = R.vstat.journal_fail + 1
      log(h_msg("journal", p, "addMessage FAILED: " .. tostring(err)))
      return
    end
    R.vstat.journal = R.vstat.journal + 1
    h_done("KMM_Rumors.journal")
    R.jdone[tostring(q.id)] = true
    if CFG.JOURNAL_ECHO and q.day and R.echoDay ~= q.day then   -- T6: one line a day through the second channel; its pcall result is the only proof of the call
      R.echoDay = q.day
      local oke, erre = pcall(function() getGameWorld():showPlayerAMessage_withLog(q.owner .. ": " .. q.msg, true) end)
      if oke then
        R.vstat.echo = (R.vstat.echo or 0) + 1
        log("journal echo ok via=showPlayerAMessage_withLog event=" .. tostring(q.id))
      else
        R.vstat.echo_fail = (R.vstat.echo_fail or 0) + 1; R.echoDay = nil; CFG.JOURNAL_ECHO = false
        log("journal echo FAILED (channel off): " .. tostring(erre))
      end
    end
    if not R.journalOkLogged then R.journalOkLogged = true; log("journal: addMessage ok (ManagementScreen message log)") end
    log("journal event=" .. tostring(q.id) .. " owner=" .. q.owner .. " text=" .. q.msg)
  end
end
local function journalAdd(id, who, place, text, day)
  if not CFG.JOURNAL_ON or R.journalOff then return end
  if chronicled(id) then log("journal skip event=" .. tostring(id) .. " reason=chronicled"); return end
  if R.jday.day ~= day then R.jday.day, R.jday.n = day, 0 end
  if R.jday.n >= CFG.JOURNAL_MAX_DAY then log("journal skip event=" .. tostring(id) .. " reason=day_cap"); return end
  R.jday.n = R.jday.n + 1
  local L = T[CFG.LANG] or T.en
  local t = text
  if #t > CFG.JOURNAL_MAX_CHARS then t = t:sub(1, CFG.JOURNAL_MAX_CHARS - 3):gsub("[\128-\191]+$", ""):gsub("[\192-\255]$", "") .. "..." end
  local msg = place and string.format(L.journal_day, day, place, t) or string.format(L.journal_day0, day, t)
  local owner = cleanName(who, L.journal_owner)
  R.jq[#R.jq + 1] = { id = id, owner = owner, msg = msg, day = day }
  while #R.jq > CFG.JOURNAL_QUEUE do table.remove(R.jq, 1) end
  journalFlush()
end
-- T-015 L1: can a journal-only line of this event still be filed (journalAdd would not skip it)? Silent; id nil = day cap and switches only
local function journalRoom(id, day)
  if not CFG.JOURNAL_ON or R.journalOff then return false end
  if id ~= nil and chronicled(id) then return false end
  return not (R.jday.day == day and R.jday.n >= CFG.JOURNAL_MAX_DAY)
end

local function warBacked(e, quiet)   -- war news only with a squad, a campaign or a moved engine relation behind it; held until then
  local C = rawget(_G, "KMM_Conductor")
  if not (C and type(C.war_backed) == "function") then return true end
  local ok, yes, why = pcall(C.war_backed, e)
  if not ok or yes ~= false then return true end
  if not quiet then
    R.warHeld = R.warHeld or {}
    if not R.warHeld[e.id] then
      R.warHeld[e.id] = true
      R.vstat.war_held = (R.vstat.war_held or 0) + 1
      local g = rawget(_G, "KMM_Gov")
      if g and g.why then pcall(g.why, "rumors", "war news held: " .. tostring(why) .. " " .. tostring(e.type)) end
    end
  end
  return false
end

----------------------------------------------------------------------- B1 МЕТРИКА ВИДИМОСТИ
-- Доля событий текущего мира (журнал дирижёра), дошедших до экрана через слухи (say ok), по типам.
-- Строка в rumors.log: VISIBILITY day=D events=M shown=N merged=K pct=P journal=J smalltalk=S roadj=R src=... types=type:shown/total,...
-- shown — сказано пузырём (say ok); merged — слито в сказанный слух (видно как часть его); pct = 100*(shown+merged)/events.
-- roadj — T-015 L1: события, ушедшие на дороге только в журнал (без говорящего); в shown/pct не входят.
-- types — все типы мира, по убыванию total, при равенстве по имени; shown в типе считает shown+merged.
-- T-016: pct counts over ready events (told, or tellable, allowed and past its news delay at the player's last position; a herald
-- makes the delay 0): on game day 2 every event was still on its way and pct 0 read as a fault. events= stays all events.
local function visibility()
  local idx = toldIndex()
  local byT, M, N, K, J, D = {}, 0, 0, 0, 0, 0
  local h = gameHours()
  local dayNow, lp = h and h / 24 or nil, R.lastXZ
  local silent = sameLoss(idx)
  for _, id in ipairs(R.order) do
    local e = R.events[id]
    if e then
      local ty = tostring(e.type)
      local b = byT[ty] or { t = 0, s = 0 }
      byT[ty] = b
      b.t = b.t + 1; M = M + 1
      local v = idx[tostring(id)]
      if v == "say" then N = N + 1; b.s = b.s + 1 elseif v == "merged" then K = K + 1; b.s = b.s + 1
      elseif v == "journal" then J = J + 1 end   -- T-015 L1: road line in the journal only — counted apart, not in pct
      local ready = v == "say" or v == "merged"
      if not ready and dayNow and lp and tellable(e) and not silent(e) and warBacked(e, true) then   -- review T-016: no captureAllowed here (it counts skips and logs)
        local ex, ez = eventXZ(e)
        local delay = R.heard[tostring(id)] and 0 or newsDelay(e, ex, ez, lp[1], lp[2])
        ready = dayNow - (e.day or 0) >= delay
      end
      if ready then D = D + 1 end
    end
  end
  local list = {}
  for ty, b in pairs(byT) do list[#list + 1] = { ty, b } end
  table.sort(list, function(a, b) if a[2].t ~= b[2].t then return a[2].t > b[2].t end return a[1] < b[1] end)
  local parts = {}
  for _, p in ipairs(list) do parts[#parts + 1] = string.format("%s:%d/%d", p[1], p[2].s, p[2].t) end
  local pct = D > 0 and (100 * (N + K) / D) or 0
  return { events = M, ready = D, shown = N, merged = K, roadj = J, pct = pct, types = table.concat(parts, ","), by = byT }
end
local function visLog(force)
  if not R.src then   -- T-003: no read of the conductor journal in this session (module off or not started): no zeros in the metric
    if force and not R.visSkip then R.visSkip = true; log("VISIBILITY skipped: no read of the world journal in this session (runtime_off or not started)") end
    return
  end
  local okV, v = pcall(visibility)
  if not okV then log("visibility failed: " .. tostring(v)); return end
  local h = gameHours()
  local sig = string.format("%d|%d|%d|%d|%d|%d|%d", v.events, v.ready, v.shown, v.merged, R.vstat.journal, R.vstat.small, v.roadj)
  if not force and sig == R.visSig then return end
  R.visSig = sig
  log(string.format("VISIBILITY day=%d events=%d shown=%d merged=%d pct=%.1f ready=%d journal=%d smalltalk=%d roadj=%d src=%s types=%s",
    h and math.floor(h / 24) or -1, v.events, v.shown, v.merged, v.pct, v.ready, R.vstat.journal, R.vstat.small, v.roadj, tostring(R.src), v.types))
end
R.visibility = visibility
R.muted = function(t) return CFG.MODEL_ONLY_MUTED[tostring(t)] == true end   -- Nemesis chronicle asks: a muted type is not written to the player's messages
R.journaled = function(id) return R.jdone[tostring(id)] == true end   -- для хроники Nemesis: слух уже в журнале
R.told_within = function(sec) return R.lastTellClock ~= nil and os.clock() - R.lastTellClock < (tonumber(sec) or 0) end   -- T-010: Rumors decides what the town tells; Nemesis town talk keeps silent after a rumour

----------------------------------------------------------------------- V4 МЕЛОЧЬ ГОРОДА: в визите не прозвучало новостей — житель говорит о местном
-- Только чтение модели: хозяин города (KMM_Conductor.town_mood/name), полки (KMM_Stock.level), разыскиваемые рядом
-- (KMM_Outlaws.wanted: o.st == "a", o.x/o.z, o.n, o.b), путники рядом (KMM_Traces.travelers). Ничего нет — «тихая неделя».
local function townSid(town)
  local ok, sid = pcall(function() local gd = town:getGameData() or town.data; return gd and gd.stringID end)
  return ok and sid or nil
end
local function townOwnerFid(town)   -- T-010 (20): live engine owner of the town the player stands in (Reactive World truth)
  if not town then return nil end
  local ok, fid = pcall(function()
    local f = town:getFaction()
    local gd = f and (f:getData() or f.data)
    return gd and gd.stringID
  end)
  return (ok and type(fid) == "string" and fid ~= "") and fid or nil
end
local function captureAllowed(e)   -- T-010 (20): capture news vs Reactive World towns — only tell when confirmed in engine/LINKN
  local ty = e and e.type
  if ty ~= "town_captured" and ty ~= "revolt" and ty ~= "town_rejoined" then return true end
  local C = rawget(_G, "KMM_Conductor")
  if not (C and type(C.capture_confirmed) == "function") then return true end
  local ok, yes, why = pcall(C.capture_confirmed, e)
  if not ok or yes ~= false then return true end
  R.capSkip = R.capSkip or {}
  if not R.capSkip[e.id] then
    R.capSkip[e.id] = true
    R.vstat.cap_skip = (R.vstat.cap_skip or 0) + 1
    log("skip event=" .. tostring(e.id) .. " reason=capture_unconfirmed why=" .. tostring(why) .. " town=" .. tostring(e.town_sid))
  end
  return false
end
local function pickOne(pool) return pool[math.random(#pool)] end
local function smallLines(tsid, lx, lz, town)
  local L = T[CFG.LANG] or T.en
  local S = L.small
  local opts = {}
  local function esc(x) return (tostring(x):gsub("%%", "%%%%")) end
  local C = rawget(_G, "KMM_Conductor")
  local food, unrest, short = nil, 0, false   -- состояние города для весов бытовой болтовни
  local owner = townOwnerFid(town)
  if tsid and C and C.town_mood then
    local okm, mood = pcall(C.town_mood, tsid)
    owner = owner or (okm and type(mood) == "table" and mood.owner)
    if okm and type(mood) == "table" then
      if type(mood.food) == "number" and mood.food == mood.food then food = mood.food end
      unrest = tonumber(mood.unrest) or 0
    end
  end
  local pf
  if C then pcall(function() pf = C.cfg().player_faction end) end
  local namefn = C and (C.name_known or C.name)
  if owner and owner ~= pf and namefn then
    local okn, on = pcall(namefn, owner)
    local nm = okn and cleanName(on, nil)
    if nm and nm ~= owner then opts[#opts + 1] = { "owner", (pickOne(S.owner):gsub("%%OWNER%%", esc((nm:gsub("^The ", "the "))))) } end
  end
  local K = rawget(_G, "KMM_Stock")
  if tsid and K and K.level then
    local cats = L.cats or {}
    for _, cat in ipairs({ "food", "metal", "weapons", "med", "drugs" }) do
      local okl, lv = pcall(K.level, tsid, cat)
      if okl and type(lv) == "number" and lv == lv and lv >= 0 then
        local word = cats[cat] or cat
        if cat == "food" and food == nil then food = lv end
        if lv < CFG.STOCK_LOW then short = true end
        if lv < CFG.STOCK_LOW then opts[#opts + 1] = { "stock_low", (pickOne(S.low):gsub("%%CAT%%", esc(word))) }
        elseif lv > CFG.STOCK_HIGH then opts[#opts + 1] = { "stock_high", (pickOne(S.high):gsub("%%CAT%%", esc(word))) } end
      end
    end
  end
  local O = rawget(_G, "KMM_Outlaws")
  if lx and O and O.wanted then
    local okw, list = pcall(O.wanted)
    if okw and type(list) == "table" then
      local best, bd
      for _, o in ipairs(list) do
        if type(o) == "table" and o.st == "a" and tonumber(o.x) and tonumber(o.z) then
          local d = (o.x - lx) ^ 2 + (o.z - lz) ^ 2
          if d <= CFG.NEAR_OUTLAW_R ^ 2 and (not bd or d < bd) then best, bd = o, d end
        end
      end
      local nm = best and cleanName(best.n, nil)
      if nm then
        local near = S.outlaw_at and nearestTown(best.x, best.z)   -- «seen around <the nearest town>»: only a named town of the data, no coordinates
        local pool = near and S.outlaw_at or S.outlaw
        local s = pickOne(pool):gsub("%%NAME%%", esc(nm)):gsub("%%BOUNTY%%", esc(tonumber(best.b) or "a few hundred")):gsub("%%TOWN%%", esc(near or ""))
        opts[#opts + 1] = { "outlaw", s }
      end
    end
  end
  local TR = rawget(_G, "KMM_Traces")
  if lx and TR and TR.travelers then
    local okt, list = pcall(TR.travelers)
    if okt and type(list) == "table" then
      for _, t in ipairs(list) do
        local x, z = type(t) == "table" and (t.lx or t.sx), type(t) == "table" and (t.lz or t.sz)
        if x and z and (x - lx) ^ 2 + (z - lz) ^ 2 <= CFG.NEAR_TRAVELER_R ^ 2 then
          local pool = S[tostring(t.kind)] or S.traveler
          local fac = L.some_faction
          if t.fid and C and C.name then local okn, fn = pcall(C.name, t.fid); fac = (okn and cleanName(fn, nil)) or fac end
          opts[#opts + 1] = { "traveler", (pickOne(pool):gsub("%%FAC%%", esc(fac))) }
          break
        end
      end
    end
  end
  for _, o in ipairs(opts) do o[3] = (o[1] == "owner") and 2 or 3 end   -- местное из модели — весомее болтовни
  -- B1 бытовая болтовня: всегда есть, вес по состоянию города; годовому учёту форм не подлежит (может повторяться)
  local function chat(kind, w) if w > 0 and S[kind] then opts[#opts + 1] = { "chat_" .. kind, pickOne(S[kind]), w } end end
  chat("weather", 1)
  chat("work", (food and food < CFG.STOCK_LOW) and 0.5 or 1)
  if unrest >= 0.5 then chat("tense", 3) else chat("guard", 1) end
  if food and food < CFG.STOCK_LOW then chat("hunger", 3) end
  if short then chat("prices", 2) end
  chat("quiet", (#opts <= 3) and 1 or 0.3)
  return opts
end
local function smallTalk(listener, tkey, tsid, now, lx, lz, town)
  local opts = smallLines(tsid, lx, lz, town)
  local L = T[CFG.LANG] or T.en
  local last = R.smallLast and R.smallLast[tkey]
  local pickFrom, tot = {}, 0
  for _, o in ipairs(opts) do if o[1] ~= last then pickFrom[#pickFrom + 1] = o; tot = tot + (o[3] or 1) end end
  if #pickFrom == 0 then pickFrom = opts; for _, o in ipairs(opts) do tot = tot + (o[3] or 1) end end
  local o
  local r = math.random() * tot
  for _, x in ipairs(pickFrom) do r = r - (x[3] or 1); if r <= 0 then o = x; break end end
  o = o or pickFrom[#pickFrom] or { "quiet", pickOne(L.small.quiet) }
  local speaker = findSpeaker(listener)
  if not speaker then return nil end   -- никого рядом — повтор на следующей проверке
  local text = cleanText(o[2])
  local okSay, errSay = pcall(function() speaker:say(text) end)
  R.smallHour[tkey] = now
  R.smallLast = R.smallLast or {}
  R.smallLast[tkey] = o[1]
  if okSay then R.vstat.small = R.vstat.small + 1 end
  log(string.format("smalltalk town=%s kind=%s speaker=%s options=%d say=%s text=%s", tkey, o[1], speakerName(speaker), #opts,
    okSay and "ok" or tostring(errSay), text))
  return okSay
end

-- T-015 L1: candidate list shared by the town and the road. o.maxDist / o.maxAge cut the list for the road (heralds are exempt from the distance cut)
local function collectCands(lx, lz, dayNow, o)
  o = o or {}
  local idx = toldIndex()
  local cands, groups = {}, {}
  local silent = sameLoss(idx)
  for i = #R.order, 1, -1 do                       -- свежие события первыми
    local e = R.events[R.order[i]]
    if e and not idx[tostring(e.id)] and not silent(e) and tellable(e) and captureAllowed(e) and warBacked(e) then
      local ex, ez = eventXZ(e)
      local delay, dist = newsDelay(e, ex, ez, lx, lz)
      local herald = R.heard[tostring(e.id)] and true or false
      if herald then delay = 0 end
      local ageDays = dayNow - (e.day or 0)
      local inReach = (not o.maxDist) or herald or (dist and dist <= o.maxDist)
      if inReach and ageDays >= delay and ageDays <= (o.maxAge or CFG.MAX_AGE_DAYS) then
        local noisy = CFG.NOISY[e.type]
        local gkey = noisy and table.concat({ e.type, e.att or "", e.def or "", tostring(e.kind or ""), tostring(e.by_player or ""),
                                              tostring(math.floor((e.day or 0) / CFG.MERGE_DAYS)) }, "|")
        if gkey and groups[gkey] then
          local g = groups[gkey].members
          g[#g + 1] = e.id                           -- V6: старшее однотипное событие той же пары — в группу свежего
        elseif not (noisy and not e.by_player and (R.noisyDay.n[e.type] or 0) >= noisy.cap) then
          local w = (noisy and not e.by_player) and noisy.weight or (CFG.BIG_SPEED_MULT[e.type] and CFG.BIG_WEIGHT) or 1
          if herald then w = w * CFG.HERALD_WEIGHT end
          if e.met then w = w * CFG.MET_WEIGHT end
          local score = w / (1 + math.max(0, ageDays) / CFG.FRESH_DAYS) * (dist and 1 / (1 + dist / CFG.NEAR_SCALE) or 0.5)
          local c = { e = e, dist = dist, herald = herald, dir = (dist and direction(lx, lz, ex, ez)) or nil, ord = #cands, score = score,
                      members = { e.id } }
          cands[#cands + 1] = c
          if gkey then groups[gkey] = c end
        end
      end
    end
  end
  table.sort(cands, function(p, q)                 -- вес x свежесть x близость; тай-брейк — ближе, потом свежее
    if p.score ~= q.score then return p.score > q.score end
    local dp, dq = p.dist or 1e9, q.dist or 1e9
    if dp ~= dq then return dp < dq end
    return p.ord < q.ord
  end)
  return cands
end

-- T-015 L1: say / journal one candidate. ctx = { tkey, place (name for the journal or nil), clk, dayNow, dayI, visit (town only),
-- speaker (nil = journal only), lx, lz }. -> true when the event was used (told or filed), false otherwise
local function deliverCand(c, ctx)
  local e, dist, dir, speaker = c.e, c.dist, c.dir, ctx.speaker
  local level, role, rkind = CFG.DEFAULT_LEVEL, "journal", "default"
  if not speaker and not journalRoom(e.id, ctx.dayI) then return false end   -- journal-only: no room for the line = the event stays unused
  if speaker then local _; level, _, role, rkind = roleOf(speaker) end
  if dist and dist > CFG.FAR_DISTANCE then level = level + 1 end
  local text, kind, fkey = compose(e, level, dist, dir, #c.members, rkind, ctx.dayNow)
  if not text and kind == "forms_used" then   -- B1: все формы типа заняты — берём другое событие (или мелочь города)
    R.formSkip = R.formSkip or {}
    if not R.formSkip[e.id] then R.formSkip[e.id] = true; log("skip event=" .. tostring(e.id) .. " reason=forms_used type=" .. tostring(e.type)) end
  end
  if not text then return false end
  if c.herald then text = ((T[CFG.LANG] or T.en).herald or "") .. text end
  local tkey, clk, visit = ctx.tkey, ctx.clk, ctx.visit
  local okSay, errSay, who = true, nil, "journal"
  if speaker then
    okSay, errSay = pcall(function() speaker:say(text) end)
    who = speakerName(speaker)
    if CFG.SHOW_IN_MESSAGE_LOG and rawget(_G, "ManagementScreen") then   -- прежний дубль строкой сверху (по умолчанию выкл.; журнал — V3)
      local L = T[CFG.LANG] or T.en
      local msg = L.msg:gsub("%%WHO%%", (tostring(who):gsub("%%", "%%%%"))):gsub("%%TEXT%%", (text:gsub("%%", "%%%%")))
      pcall(function() getGameWorld():showPlayerAMessage_withLog(msg, true) end)
    end
  end
  local jmark = speaker and "" or "~"   -- journal-only delivery has its own marker: "id|~road" (not counted as shown)
  local key = e.id .. "|" .. (okSay and "" or "!") .. jmark .. tkey
  R.told[key] = true
  for i = 2, #c.members do R.told[c.members[i] .. "|" .. (speaker and "=" or "~") .. tkey] = true end
  R.lastTellClock = clk
  if visit then
    R.townCount[tkey] = (R.townCount[tkey] or 0) + 1
    visit.told = visit.told + 1
    visit.spk[who] = (visit.spk[who] or 0) + 1
  end
  if speaker then R.spk.n[who] = (R.spk.n[who] or 0) + 1 end
  if CFG.NOISY[e.type] and not e.by_player then R.noisyDay.n[e.type] = (R.noisyDay.n[e.type] or 0) + 1 end
  local okF, f = pcall(io.open, CFG.TOLD_PATH, "a")
  if okF and f then f:write(key .. "\n"); f:close() end
  log(string.format("told event=%s town=%s speaker=%s role=%s level=%d dist=%s herald=%s kind=%s merged=%d score=%.3f form=%s say=%s text=%s",
    e.id, tkey, who, role, level, dist and string.format("%.0f", dist) or "?", tostring(c.herald), kind, #c.members - 1, c.score, tostring(fkey),
    speaker and (okSay and "ok" or tostring(errSay)) or "journal", text))
  if #c.members > 1 then log(string.format("merge kind=%s n=%d event=%s", tostring(e.type), #c.members, e.id)) end
  if okSay then
    if fkey then R.forms[fkey] = ctx.dayNow end   -- B1: форма прозвучала — не повторять до конца её срока
    journalAdd(e.id, speaker and who or nil, ctx.place, text, ctx.dayI)   -- V3: услышанное остаётся в журнале
  end
  return true
end

local function dayState(dayNow, dayI)
  if not (R.spk and R.spk.day == dayI) then R.spk = { day = dayI, n = {} } end
  if not (R.noisyDay and R.noisyDay.day == dayI) then R.noisyDay = { day = dayI, n = {} } end
end

-- T-015 L1 road: the first living player character, in town or not
local function anyPlayer()
  local ok, chars = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
  if not ok or not chars then return nil end
  for _, c in pairs(chars) do
    local okD, dead = pcall(function() return c:isDead() end)
    if not (okD and dead) then return c end
  end
  return nil
end

-- T-015 L1 road speaker: the best free NPC outside towns (a traveller squad first, then role, then distance) within ROAD_TALK_RADIUS.
-- A member of a squad stands for its leader: no getSquadLeader call (no in-game trace). Down, fighting and animal characters never speak.
local function roadScore(ch, d, pkey)
  local pen = speakerPenalty(ch)
  if not pen then return nil end
  local _, prefer = roleOf(ch)
  return prefer * 10000 - d - pen + ((pkey and pkey ~= "" and R.heraldNear[pkey]) and 50000 or 0)
end
local function findRoadSpeaker(lx, lz)
  local best, bestScore
  local g = rawget(_G, "KMM_Gov")
  local okS, snap = false, nil
  if g and g.snapshot then okS, snap = pcall(g.snapshot, 5) end
  if okS and snap and snap.list then
    for _, r in ipairs(snap.list) do
      if not r.dead then
        local d = math.sqrt((r.x - lx) ^ 2 + (r.z - lz) ^ 2)
        if d <= CFG.ROAD_TALK_RADIUS and not r.down and not r.combat and not r.town then   -- distance first: r.town is lazy
          local alive = true
          local okd, dd = pcall(function() return r.ch:isDead() end)   -- the snapshot may be stale
          if okd and dd then alive = false end
          local oka, an = pcall(function() return r.ch:isAnimal() end)
          if oka and an then alive = false end
          local sc = alive and roadScore(r.ch, d, r.pkey)
          if sc and (not bestScore or sc > bestScore) then best, bestScore = r.ch, sc end
        end
      end
    end
    return best
  end
  local ok, list = pcall(function() return getGameWorld():getCharacterUpdateList() end)
  if not ok or not list then return nil end
  for c in pairs(list) do
    pcall(function()
      if c:isPlayerCharacter() or c:isDead() then return end
      local x, z = vec(c:getPosition())
      if not x then return end
      local d = math.sqrt((x - lx) ^ 2 + (z - lz) ^ 2)
      if d > CFG.ROAD_TALK_RADIUS then return end
      if c:getCurrentTownLocation() then return end   -- position first: the town lookup only for characters in reach
      for _, nm in ipairs({ "isAnimal", "isDown", "isUnconcious" }) do
        local okf, v = pcall(function() return c[nm](c) end)
        if okf and v then return end
      end
      local okc, fight = pcall(function() return c:isInCombatMode(true, true) end)   -- same call as the Gov snapshot
      if okc and fight then return end
      local sc = roadScore(c, d, nil)
      if sc and (not bestScore or sc > bestScore) then best, bestScore = c, sc end
    end)
  end
  return best
end

-- T-015 L1: the player is outside towns. An NPC close by tells one fresh event near the player; with nobody around a near event goes
-- into the journal. Same candidate list, same lines, same journal path as in a town.
local function roadTell(pc, now)
  local lx, lz = vec(pc:getPosition())
  if not lx then return end
  local clk = os.clock()
  local dayNow = now / 24
  local dayI = math.floor(dayNow)
  dayState(dayNow, dayI)
  if not (R.roadDay and R.roadDay.day == dayI) then R.roadDay = { day = dayI, n = 0 } end
  if R.roadDay.n >= CFG.ROAD_MAX_DAY then return end
  if clk - (R.lastRoadClock or -1e9) < CFG.ROAD_GAP_SEC or clk - (R.lastTellClock or -1e9) < CFG.RUMOR_GAP_SEC then return end
  local speaker = findRoadSpeaker(lx, lz)
  local ctx = { tkey = "road", place = nil, clk = clk, dayNow = dayNow, dayI = dayI, speaker = speaker, lx = lx, lz = lz }
  if not speaker then
    if not CFG.JOURNAL_ON or R.journalOff or clk - (R.lastRoadJournal or -1e9) < CFG.ROAD_JOURNAL_GAP_SEC then return end
    for _, c in ipairs(collectCands(lx, lz, dayNow, { maxDist = CFG.ROAD_JOURNAL_RADIUS, maxAge = CFG.ROAD_JOURNAL_DAYS })) do
      if deliverCand(c, ctx) then
        R.lastRoadJournal, R.lastRoadClock = clk, clk; R.roadDay.n = R.roadDay.n + 1
        R.vstat.road_journal = (R.vstat.road_journal or 0) + 1
        return
      end
    end
    return
  end
  for _, c in ipairs(collectCands(lx, lz, dayNow, { maxDist = CFG.ROAD_EVENT_RADIUS, maxAge = CFG.ROAD_FRESH_DAYS })) do
    if deliverCand(c, ctx) then
      R.lastRoadClock = clk; R.roadDay.n = R.roadDay.n + 1
      R.vstat.road_said = (R.vstat.road_said or 0) + 1
      return
    end
  end
end

local function tryTell()
  local now = gameHours()
  if not now then return end
  journalFlush()
  local listener, town = playerInTown()
  local pcAny = listener or anyPlayer()   -- T-015 L1: heralds are read wherever the player is, not only inside a town
  if pcAny then
    local ax, az = vec(pcAny:getPosition())
    if ax then R.lastXZ = { ax, az }; pcall(scanHeralds, ax, az) end   -- T-016: the place the visibility count measures delays from
  end
  if not listener then
    R.visit = nil
    if CFG.ROAD_ON and pcAny then
      local okR, errR = pcall(roadTell, pcAny, now)
      if not okR then log("road tell failed: " .. tostring(errR)) end
    end
    return
  end
  local tkey = townKey(town)
  local clk = os.clock()
  if not (R.visit and R.visit.town == tkey) then R.visit = { town = tkey, t0 = clk, told = 0, small = false, spk = {} } end
  local visit = R.visit
  local dayNow = now / 24
  local dayI = math.floor(dayNow)
  dayState(dayNow, dayI)
  if not R.townLastHour[tkey] or now - R.townLastHour[tkey] >= CFG.TOWN_COOLDOWN_HOURS or now < R.townLastHour[tkey] then
    R.townLastHour[tkey], R.townCount[tkey] = now, 0          -- новое окно города
  end
  local lx, lz = vec(listener:getPosition())
  local canTell = (R.townCount[tkey] or 0) < CFG.MAX_PER_TOWN and clk - (R.lastTellClock or -1e9) >= CFG.RUMOR_GAP_SEC
  local told, nospk = 0, false
  if canTell then
    local ctx = { tkey = tkey, place = cleanName(tkey, nil), clk = clk, dayNow = dayNow, dayI = dayI, visit = visit, lx = lx, lz = lz }
    for _, c in ipairs(collectCands(lx, lz, dayNow)) do
      local speaker = findSpeaker(listener)
      if not speaker then nospk = true; break end
      ctx.speaker = speaker
      if deliverCand(c, ctx) then
        told = told + 1
        if told >= CFG.MAX_PER_CHECK then break end
      end
    end
  end
  if nospk and told == 0 and CFG.ROAD_ON then   -- T-016: no speaker in this town (an emptied camp): the road branch and its journal still run
    local okR, errR = pcall(roadTell, listener, now)
    if not okR then log("road tell failed: " .. tostring(errR)) end
  end
  -- V4: в этом визите новостей не прозвучало — через ENTRY_DELAY_SEC после входа житель скажет о местном
  if told == 0 and CFG.SMALLTALK_ON and visit.told == 0 and not visit.small and clk - visit.t0 >= CFG.ENTRY_DELAY_SEC
     and (not R.smallHour[tkey] or now - R.smallHour[tkey] >= CFG.SMALLTALK_CD_HOURS or now < R.smallHour[tkey]) then
    local tsid = townSid(town)
    -- приветствие Nemesis в этом визите: уже сказал — мелочь не нужна; ещё может прозвучать — ждём. Нет модуля/функции — как раньше
    local gsaid, gpend = false, false
    local NM = rawget(_G, "KMM_Nemesis")
    if tsid and type(NM) == "table" and NM.greet_said then
      local okg, s1, s2 = pcall(NM.greet_said, tsid)
      if okg then gsaid, gpend = s1 == true, s2 == true end
    end
    if gsaid then
      visit.small = true
      log("smalltalk skip town=" .. tkey .. " reason=greet_said")
    elseif not gpend then
      local okT, said = pcall(smallTalk, listener, tkey, tsid, now, lx, lz, town)
      if not okT then log("smalltalk failed: " .. tostring(said)) end
      if not okT or said ~= nil then visit.small = true end
    end
  end
end

----------------------------------------------------------------------- ТИК
-- Числа из правил: KMM_Conductor.cfg().params.rumors = { KEY = значение } (ключи CFG верхнего уровня, тот же тип). Нет — DEF выше.
local function applyOverrides()
  if R.cfgApplied then return end
  local C = rawget(_G, "KMM_Conductor")
  if not (C and C.cfg) then return end
  R.cfgApplied = true
  local ok, ov = pcall(function() local c = C.cfg(); return c and c.params and c.params.rumors end)
  if not (ok and type(ov) == "table") then return end
  local n = 0
  for k, v in pairs(ov) do
    if CFG[k] ~= nil and type(CFG[k]) == type(v) and type(v) ~= "table" then CFG[k] = v; n = n + 1
    elseif CFG[k] ~= nil and type(v) == "table" and type(CFG[k]) == "table" then for k2, v2 in pairs(v) do CFG[k][k2] = v2 end; n = n + 1 end
  end
  log("config: " .. n .. " overrides from conductor params.rumors")
end
-- чистка R.told / R.heard (см. TOLD_KEEP_DAYS / TOLD_MAX). Источник не дирижёр или журнал пуст — не трогаем (нечем проверить)
local function pruneTold(dayNow)
  if R.src ~= "conductor" or #R.order == 0 then return 0 end
  local gone, old, cap = 0, 0, 0
  local function bad(id)
    local e = R.events[id]
    if not e then gone = gone + 1; return true end
    if dayNow and (e.day or 0) < dayNow - CFG.TOLD_KEEP_DAYS then old = old + 1; return true end
    return false
  end
  for k in pairs(R.told) do
    local id = tostring(k):match("^([^|]*)")
    if bad(id) then R.told[k] = nil end
  end
  for id in pairs(R.heard) do if bad(tostring(id)) then R.heard[id] = nil end end
  local keys = {}
  for k in pairs(R.told) do keys[#keys + 1] = { k = k, t = true, n = tonumber(tostring(k):match("^([^|]*)")) or 0 } end
  for k in pairs(R.heard) do keys[#keys + 1] = { k = k, t = false, n = tonumber(k) or 0 } end
  if #keys > CFG.TOLD_MAX then
    table.sort(keys, function(a, b) if a.n ~= b.n then return a.n < b.n end return tostring(a.k) < tostring(b.k) end)
    for i = 1, #keys - CFG.TOLD_MAX do
      if keys[i].t then R.told[keys[i].k] = nil else R.heard[keys[i].k] = nil end
      cap = cap + 1
    end
  end
  local n = gone + old + cap
  if n > 0 then log(string.format("told prune: removed=%d gone=%d old=%d cap=%d kept=%d", n, gone, old, cap, math.min(#keys, CFG.TOLD_MAX))) end
  return n
end
R.prune = pruneTold   -- офлайн-тест

local bindState   -- R2: defined at the save section, used by the tick
local function resetWorld()
  R.told, R.townLastHour, R.heard, R.townCount, R.smallHour = {}, {}, {}, {}, {}
  R.visit, R.spk, R.noisyDay, R.smallLast, R.lastTellClock, R.visSig = nil, nil, nil, nil, nil, nil
  R.jq, R.jday, R.jdone, R.pruneDay = {}, { day = -1, n = 0 }, {}, nil
  R.forms, R.formSkip, R.capSkip, R.warHeld = {}, nil, {}, {}   -- B1: учёт форм и пропусков — свой у каждого мира
end

local function onTick()
  if h_live(R, "disabled", "KMM_Rumors.tick") then return end
  pcall(bindState)   -- R2: the lists of the current world (cheap when already bound)
  local t = os.clock()
  if t - R.lastCheck < CFG.CHECK_INTERVAL_SEC then return end
  R.lastCheck = t
  pcall(applyOverrides)
  local h = gameHours()
  if h and R.lastHours and h + 12 < R.lastHours then   -- время пошло назад: новая игра / другой мир
    resetWorld()
    log(string.format("game time went back (%.1f < %.1f h) — told list reset", h, R.lastHours))
  end
  if h then R.lastHours = h end
  if R.disabled then return end
  local ok, err = pcall(function()
    if not readConductor() then readChronicle() end
    local d = h and math.floor(h / 24)
    if d and R.pruneDay ~= d then R.pruneDay = d; pruneTold(h / 24); pruneForms(h / 24) end   -- раз в игровой день
    tryTell()
  end)
  if ok and t - (R.visT or -1e9) >= CFG.VIS_LOG_SEC then R.visT = t; pcall(visLog, false) end   -- B1: метрика видимости
  if not ok then
    local m = h_msg("tick", h_down(R, "disabled", "KMM_Rumors.tick", err), err)
    log(m)
    local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/debug.log"), "a")
    if okf and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Rumors] ", m, "\n"); f:close() end
  else h_done("KMM_Rumors.tick") end
end

-- guard (как у остальных KMM-модулей): первая ошибка отключает только этот обработчик, причина → debug.log
local GUARD_OFF = {}
local function guarded(gname, fn)
  return function(...)
    if h_live(GUARD_OFF, gname, "KMM_Rumors." .. gname) then return end
    local ok, err = pcall(fn, ...)
    if not ok then
      local m = h_msg(gname, h_down(GUARD_OFF, gname, "KMM_Rumors." .. gname, err), err)
      log(m)
      local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/debug.log"), "a")
      if okf and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Rumors] ", m, "\n"); f:close() end
    else h_done("KMM_Rumors." .. gname) end
  end
end

if R.tickHandler then pcall(Events.off, R.tickHandler) end   -- повторная загрузка скрипта не дублирует обработчик
R.disabled = nil
R.tickHandler = Events.on("GameWorld::charsUpdate", guarded("tick_hook", function(...)
  local ok, err = pcall(function(...) local G = rawget(_G, "KMM_Gov"); if G and G.run then return G.run("rumors", onTick, ...) else return onTick(...) end end, ...)
  if not ok and not R.disabled then
    local m = h_msg("tick", h_down(R, "disabled", "KMM_Rumors.tick", err), err)
    log(m)
    local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/debug.log"), "a")
    if okf and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Rumors] ", m, "\n"); f:close() end
  end
end))

-- Список рассказанного живёт в сейве мира (как журнал KMM_Conductor): новая игра = пустой список, загрузка = список этого сейва.
-- T-003 review 2 R2: one save owner. gd.sdata strings are cut at 4095 bytes when read in KenshiLua (the cut string also skipped
-- the file fallback), so R.told / R.heard / R.forms live in the conductor state: C.state().ext.rumors = { v, told, heard, forms }
-- (the same tables, saved in parts by KMM_Conductor). bindState() ties them to the current world: a new world with ext.rumors ->
-- its lists are taken; without it (an older save) -> the lists read once from the old keys at load move in. Without the conductor
-- the old path stays (sdata key + state/<save>.rumors).
local TOLD_KEY = "kmm_rumors_told"
local FORMS_KEY = "kmm_rumors_forms"   -- B1: годовой учёт форм «тип#номер<TAB>день»; необязательное поле: старый сейв без него = пустой учёт
if R.saveHandler then pcall(Events.off, R.saveHandler) end
if R.loadHandler then pcall(Events.off, R.loadHandler) end
function R.save_ids()
  local ids = {}
  pcall(function()
    local sm = SaveManager and SaveManager.getSingleton and SaveManager.getSingleton()
    if not sm then return end
    for _, key in ipairs({ "name", "currentGame" }) do
      local okv, v = pcall(function() return sm[key] end)
      if okv and type(v) == "string" and v ~= "" then
        local id = v:gsub("[^%w%-_ ]", "_")
        if not ids[id] then ids[#ids + 1] = id; ids[id] = true end
      end
    end
  end)
  return ids
end
function bindState()   -- -> "kept" | "adopted" | "moved" | nil (no conductor state)
  local okc, S = pcall(function() local C = rawget(_G, "KMM_Conductor"); return C and C.state and C.state() end)
  if not (okc and type(S) == "table") then return nil end
  if type(S.ext) ~= "table" then S.ext = {} end
  local e, how = S.ext.rumors, "kept"
  if R.boundS ~= S and type(e) == "table" and type(e.told) == "table" then
    R.told, R.heard, R.forms = e.told, type(e.heard) == "table" and e.heard or {}, type(e.forms) == "table" and e.forms or {}
    local nk = {}   -- review 3 N3: number keys of an earlier build become strings (one key form)
    for k in pairs(R.heard) do if type(k) ~= "string" then nk[#nk + 1] = k end end
    for _, k in ipairs(nk) do R.heard[k] = nil; R.heard[tostring(k)] = true end
    how = "adopted"
    local n = 0
    for _ in pairs(R.told) do n = n + 1 end
    log("told list taken from the conductor state: " .. n)
  elseif R.boundS ~= S then
    how = "moved"
    local n = 0
    for _ in pairs(R.told) do n = n + 1 end
    log("told list moved into the conductor state: " .. n .. " (older save or new world)")
  end
  if type(e) ~= "table" then e = {}; S.ext.rumors = e end
  e.v, e.told, e.heard, e.forms = 1, R.told, R.heard, R.forms   -- a reset (time went back) replaces the tables: ext follows
  R.boundS = S
  return how
end
R.saveHandler = Events.on("PlayerInterface::serialise", guarded("save", function(_, gd)
  pcall(function() local h = gameHours(); pruneTold(h and h / 24) end)   -- в сейв — только нужное
  local okb, bound = pcall(bindState)
  if okb and bound == "kept" then   -- the conductor saves the lists; the old keys are emptied (read only once, at the load of an older save)
    pcall(function() gd.sdata[TOLD_KEY] = "" end)
    pcall(function() gd.sdata[FORMS_KEY] = "" end)
    pcall(visLog, true)
    return
  end   -- no conductor, or the first bind of this world happens in this save (the conductor may have saved before): old path too
  local keys = {}
  for k in pairs(R.told) do keys[#keys + 1] = k end
  for id in pairs(R.heard) do keys[#keys + 1] = "@" .. tostring(id) end   -- NEWS: старый код прочтёт это как безвредный ключ told
  local str = table.concat(keys, "\n")
  local ok, err = pcall(function() gd.sdata[TOLD_KEY] = str end)
  if not ok then log("serialise told list failed: " .. tostring(err)) end
  pcall(visLog, true)   -- B1: метрика видимости на каждом сохранении
  pcall(function() local h = gameHours(); pruneForms(h and h / 24) end)
  local fl = {}
  for k, d in pairs(R.forms) do if type(d) == "number" then fl[#fl + 1] = k .. "\t" .. string.format("%.2f", d) end end
  table.sort(fl)
  local fstr = table.concat(fl, "\n")
  local okF, errF = pcall(function() gd.sdata[FORMS_KEY] = fstr end)
  if not okF then log("serialise forms failed: " .. tostring(errF)) end
  for _, id in ipairs(R.save_ids()) do   -- PERSIST 2026-11-13: запасная копия (загрузка sdata в игре вернула пусто)
    local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/state/") .. id .. ".rumors", "w")
    if okf and f then pcall(function() f:write(str) end); f:close() end
    local okg, g = pcall(io.open, KMM_ROOT("C:/KenshiModMap/state/") .. id .. ".rumorforms", "w")
    if okg and g then pcall(function() g:write(fstr) end); g:close() end
  end
end))
R.loadHandler = Events.on("PlayerInterface::loadFromSerialise", guarded("load", function(_, gd)
  resetWorld(); R.lastHours = nil
  R.boundS = nil   -- the next bind (tick or save) takes the lists of the loaded world, whichever load handler ran first
  local ok, v = pcall(function() return gd.sdata[TOLD_KEY] end)
  local how = "index"
  if not (ok and type(v) == "string" and v ~= "") then
    local okt, t = pcall(function() return gd.sdata:toTable() end)
    if okt and type(t) == "table" and type(t[TOLD_KEY]) == "string" then ok, v, how = true, t[TOLD_KEY], "toTable" end
  end
  if not (ok and type(v) == "string" and v ~= "") then
    for _, id in ipairs(R.save_ids()) do
      local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/state/") .. id .. ".rumors", "r")
      if okf and f then
        local okr, fs = pcall(function() return f:read("*a") end); f:close()
        if okr and type(fs) == "string" then ok, v, how = true, fs, "file:" .. id; break end
      end
    end
  end
  local n = 0
  if ok and type(v) == "string" then
    for k in v:gmatch("[^\n]+") do
      if k:sub(1, 1) == "@" then R.heard[k:sub(2)] = true else R.told[k] = true; n = n + 1 end
    end
  end
  log("told list loaded from save: " .. n .. " via " .. how)
  -- B1: учёт форм (нет поля — старый сейв: пусто)
  local okv, fv = pcall(function() return gd.sdata[FORMS_KEY] end)
  local fhow = "index"
  if not (okv and type(fv) == "string" and fv ~= "") then
    local okt, t = pcall(function() return gd.sdata:toTable() end)
    if okt and type(t) == "table" and type(t[FORMS_KEY]) == "string" then okv, fv, fhow = true, t[FORMS_KEY], "toTable" end
  end
  if not (okv and type(fv) == "string" and fv ~= "") and how:sub(1, 5) == "file:" then   -- сейв читался из файла — и формы оттуда
    local okf, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/state/") .. how:sub(6) .. ".rumorforms", "r")
    if okf and f then local okr, fs = pcall(function() return f:read("*a") end); f:close(); if okr and type(fs) == "string" then okv, fv, fhow = true, fs, how end end
  end
  local nf = 0
  if okv and type(fv) == "string" then
    for k, d in fv:gmatch("([^\t\n]+)\t([%d%.%-]+)") do
      local dn = tonumber(d)
      if dn then R.forms[k] = dn; nf = nf + 1 end
    end
  end
  log("forms ledger loaded from save: " .. nf .. " via " .. fhow)
end))

-- Отладка из консоли KenshiLua (Ctrl+Shift+L):
--   KMM_Rumors.test("text")   — ближайший NPC в городе скажет текст
--   KMM_Rumors.status()       — сколько событий знаем и рассказали
R.test = function(text)
  local listener = playerInTown()
  if not listener then return "player not in a town" end
  local s = findSpeaker(listener)
  if not s then return "no NPC within " .. CFG.TALK_RADIUS end
  local ok, err = pcall(function() s:say(text or "Testing rumours.") end)
  pcall(function() getGameWorld():showPlayerAMessage_withLog("KMM_Rumors test: " .. tostring(text), true) end)
  return ok and ("said by " .. tostring(s:getName())) or tostring(err)
end
R.status = function()
  local n = 0
  for _ in pairs(toldIndex()) do n = n + 1 end
  return string.format("events=%d told=%d towns=%d", #R.order, n, (function() local k = 0 for _ in pairs(TOWNS) do k = k + 1 end return k end)())
end
R.CFG = CFG

R.news = { townXZ = townXZ, eventXZ = eventXZ, delay = newsDelay, heralds = scanHeralds }
R.fn = { bind = bindState, tellable = tellable, compose = compose, small = smallLines, told = toldIndex, journal = journalFlush, vislog = visLog }   -- B1: офлайн-тест
R.T = T   -- тексты (только читать; офлайн-тест форм)
log("loaded v1: chronicle=" .. CFG.CHRONICLE_PATH .. " news_speed=" .. CFG.NEWS_SPEED .. " max_days=" .. CFG.NEWS_MAX_DAYS .. " lang=" .. CFG.LANG .. 
  " town_window_h=" .. CFG.TOWN_COOLDOWN_HOURS .. " per_town=" .. CFG.MAX_PER_TOWN .. " journal=" .. tostring(CFG.JOURNAL_ON) .. " smalltalk=" .. tostring(CFG.SMALLTALK_ON))
