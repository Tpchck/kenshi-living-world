"""Offline test KMM_Rumors B1 формы речи: у каждого типа ≥4 формы разной манеры; T-015 L1: форма (тип#номер@действующий) не звучит дважды
за FORM_COOLDOWN_DAYS игровых дней, у другого действующего — свободна; story_* — годовой замок без действующего; все формы типа заняты —
берётся другое событие или мелочь города; бытовая болтовня повторяется свободно;
вес формы по роли рассказчика; учёт в сейве (старый сейв без поля читается), чистка старше года и потолок размера.
python -I -X utf8 tools/test/log_sandbox.py build/KMM_Rumors/_dev/test_forms.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, glob, os, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build")
TMP = tempfile.mkdtemp(prefix="kmm_forms_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261116)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor\scripts\init\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), os.path.basename(_f))
SRC = open(B + r"\KMM_Rumors\scripts\init\KMM_Rumors.lua", encoding="utf-8").read()
run(SRC, "KMM_Rumors.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, R = KMM_Conductor, KMM_Rumors
local hs = Events.h["GameWorld::charsUpdate"]; Events.h["GameWorld::charsUpdate"] = { hs[#hs] }
C.reset()
C.war_backed = nil   -- events here carry no mark in the save; the war news gate is checked in test_q5_relsync
local TI = C.cfg().town_info
local sids = {}; for sid in pairs(TI) do sids[#sids + 1] = sid end; table.sort(sids)
local A
for _, sa in ipairs(sids) do if TI[sa].x and TI[sa].kind == "city" then A = { sid = sa, x = TI[sa].x, z = TI[sa].z }; break end end
check(A, "town picked")
SAID = {}
local TOWNNAME = "TownA"
local town = { getName = function() return TOWNNAME end, getGameData = function() return { stringID = A.sid } end }
local pc = MKCH("PC1", "player", A.x, A.z, { player = true })
local bar = MKCH("Barman", "x", A.x + 100, A.z, {}); bar.data = { name = "barman" }
function bar:say(t) SAID[#SAID + 1] = t end
function bar:getCurrentTownLocation() return town end
function pc:getCurrentTownLocation() return town end
PCS = { pc }; CHARS = { pc, bar }
local function logtext() local f = io.open("C:/KenshiModMap/logs/rumors.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function reset_state()
  R.told, R.townLastHour, R.heard, R.lastHours, R.townCount, R.smallHour = {}, {}, {}, nil, {}, {}
  R.visit, R.spk, R.noisyDay, R.lastTellClock, R.jq, R.jday, R.forms, R.formSkip = nil, nil, nil, nil, {}, { day = -1, n = 0 }, {}, nil
  SAID = {}
end
local function setevents(list) local S = C.state(); S.events = {}; for i, e in ipairs(list) do e.id = i; e.town_sid = e.town_sid or A.sid; S.events[#S.events + 1] = e end end
-- такт без окна города и потолка рассказчика: проверяем только годовой учёт форм
local function tick() CLOCK = CLOCK + 100; R.lastCheck = -1e9; R.townLastHour = {}; R.spk = nil; FIRE("GameWorld::charsUpdate", {}) end
local function at(day) DAYV = day end
local function formsOf(ty) local n = 0; for k in pairs(R.forms) do if k:sub(1, #ty + 1) == ty .. "#" then n = n + 1 end end; return n end
R.CFG.SMALLTALK_ON = false

-- 1. у каждого типа с шаблоном ≥4 разных форм; обёртка для готового текста ≥4; без иероглифов и без незаменённых %МЕТОК%
do
  local n, short = 0, {}
  local types = {}
  for k, v in pairs(R.T.en) do types[k] = v end
  check(next(types) ~= nil, "таблица форм доступна")
  for ty, pool in pairs(types) do
    if type(pool) == "table" and not ({ cats = 1, dirs = 1, hedge = 1, small = 1 })[ty] then
      n = n + 1
      local seen, dif = {}, 0
      for _, f in ipairs(pool) do if not seen[f] then seen[f] = true; dif = dif + 1 end end
      if dif < 4 then short[#short + 1] = ty .. ":" .. dif end
    end
  end
  table.sort(short)
  check(n >= 60 and #short == 0, "формы >= 4 у каждого типа (типов " .. n .. "): " .. table.concat(short, ","))
end
local ev0 = { leader = "Lady Sanda", town = "Bark", att = "Raiders", def = "Folk", cat = "food", text = "Somebody did something near Bark." }
local bad = {}
for ty, pool in pairs(R.T.en) do
  if type(pool) == "table" and not ({ cats = 1, dirs = 1, hedge = 1, small = 1, wrap = 1 })[ty] then
    for i = 1, #pool * 3 do
      R.forms = {}
      local e = {}; for k, v in pairs(ev0) do e[k] = v end; e.type = ty
      local s = R.fn.compose(e, 0, 1000, "n", 1, "default", 10)
      if not s or s:find("%", 1, true) then bad[#bad + 1] = ty .. "=" .. tostring(s) end
    end
  end
end
check(#bad == 0, "compose всех форм без остатков меток: " .. table.concat(bad, " | "))

-- 2. T-015 L1: одна форма одного действующего — не дважды за срок: 5 событий одного типа и одного действующего (4 формы) -> 4 разные формы, пятое молчит
reset_state()
local list = {}
for i = 1, 5 do list[#list + 1] = { type = "revolt", day = 100, attacker = "A", defender = "D" .. i, town_name = "Town" .. i } end
setevents(list)
at(100.2); for _ = 1, 7 do tick() end
check(#SAID == 4 and formsOf("revolt") == 4, "4 формы revolt для одного действующего, пятого нет: said=" .. #SAID .. " forms=" .. formsOf("revolt"))
check(R.forms["revolt#1@A"] or R.forms["revolt#2@A"], "ключ формы с действующим: тип#номер@действующий")
local uniq = {}; for _, s in ipairs(SAID) do uniq[s] = true end
local nu = 0; for _ in pairs(uniq) do nu = nu + 1 end
check(nu == 4, "все 4 фразы разные")
check(logtext():find("reason=forms_used type=revolt", 1, true), "маркер skip reason=forms_used")
-- через 3 дня ещё занято, через 5 — свободно (срок FORM_COOLDOWN_DAYS=4)
at(100.2 + 3); tick()
check(#SAID == 4, "через 3 дня форма ещё занята")
at(100.2 + 5); tick()
check(#SAID == 5, "через 5 дней форма свободна: " .. #SAID)
-- другие действующие: те же формы свободны для каждого
reset_state()
list = {}
for i = 1, 5 do list[#list + 1] = { type = "revolt", day = 100, attacker = "A" .. i, defender = "D" .. i, town_name = "Town" .. i } end
setevents(list)
at(100.2); for _ = 1, 7 do tick() end
check(#SAID == 5, "5 действующих — пять слухов одного типа: " .. #SAID)
-- без действующего в событии (поле пустое) ключ берётся из города; story_*: годовой замок без действующего
check(R.formsfn.actor({ type = "outlaw_new", leader = "Bob Knife" }) == "Bob Knife", "действующий: имя вожака, когда нет фракции")
check(R.formsfn.actor({ type = "story_famine", att = "X" }) == "" and R.formsfn.key("story_famine", 2, "X") == "story_famine#2", "story_*: без действующего")
R.forms = { ["story_scramble#1"] = 300, ["raid#1@A"] = 300 }
check(not R.formsfn.free("story_scramble#1", 300 + 364) and R.formsfn.free("story_scramble#1", 300 + 366), "story_*: годовой замок 365 дней")
check(not R.formsfn.free("raid#1@A", 303) and R.formsfn.free("raid#1@A", 305) and R.formsfn.free("raid#1@B", 301), "обычный тип: срок 4 дня, другой действующий свободен")
reset_state()
list = {}
local nst = #R.T.en.story_scramble
for i = 1, nst + 1 do list[#list + 1] = { type = "story_scramble", day = 300, attacker = "S" .. i } end
setevents(list); at(300.2); for _ = 1, nst + 3 do tick() end
check(#SAID == nst and formsOf("story_scramble") == nst, "story_scramble: все формы за год и ни одной сверх, при разных атакующих: " .. #SAID .. "/" .. nst)
-- все формы заняты -> другое событие
reset_state()
for i = 1, 4 do R.forms["revolt#" .. i .. "@A"] = 200 end
setevents({ { type = "revolt", day = 200, attacker = "A", defender = "D", town_name = "Town1" }, { type = "famine", day = 200, attacker = "Hungry", town_name = "Bread" } })
at(200.3); for _ = 1, 3 do tick() end
check(#SAID == 1 and (SAID[1]:find("Bread", 1, true) or SAID[1]:find("Hungry", 1, true)), "формы revolt заняты — сказано другое событие: " .. tostring(SAID[1]))
at(205); tick()
check(#SAID == 2 and SAID[2]:find("Town1", 1, true) or (SAID[2] and SAID[2]:find("D", 1, true)), "срок вышел — revolt сказан: " .. tostring(SAID[2]))
-- 4. исчерпание -> мелочь города (новостей больше нет)
reset_state(); R.CFG.SMALLTALK_ON = true; TOWNNAME = "Exhausted"
for i = 1, 4 do R.forms["revolt#" .. i .. "@X"] = 500 end
setevents({ { type = "revolt", day = 500, attacker = "X", defender = "Y", town_name = "Z" } })
at(500.2); tick(); CLOCK = CLOCK + R.CFG.ENTRY_DELAY_SEC; tick()
check(#SAID == 1 and logtext():find("smalltalk town=Exhausted", 1, true), "формы заняты — мелочь города: " .. tostring(SAID[1]))
-- 5. готовый текст (fate_*): 4 формы-обёртки, пятое событие того же типа молчит
reset_state(); R.CFG.SMALLTALK_ON = false; TOWNNAME = "TownA"
list = {}
for i = 1, 5 do list[#list + 1] = { type = "fate_death", day = 600, text = "Hero" .. i .. " was killed near Bark." } end
setevents(list); at(600.2); for _ = 1, 7 do tick() end
check(#SAID == 4 and formsOf("fate_death") == 4, "fate_death: 4 обёртки за год: " .. #SAID)
local wrapped = false; for _, s in ipairs(SAID) do if s:find("Word on the road", 1, true) then wrapped = true end end
check(wrapped, "обёртка «Word on the road» встречается")

-- 6. бытовая болтовня повторяется свободно и в учёт форм не попадает
reset_state(); R.CFG.SMALLTALK_ON = true; setevents({})
local kinds = {}
for v = 1, 12 do
  TOWNNAME = "Chat" .. (v % 2)          -- два города по очереди, кулдаун SMALLTALK_CD_HOURS прошёл
  at(700 + v); tick(); CLOCK = CLOCK + R.CFG.ENTRY_DELAY_SEC; tick()
end
check(#SAID == 12 and next(R.forms) == nil, "12 реплик болтовни подряд, учёт форм пуст: " .. #SAID)
local rep = {}; local dup = false; for _, s in ipairs(SAID) do if rep[s] then dup = true end; rep[s] = true end
check(dup, "болтовня может повторяться")
local opts = R.fn.small(A.sid, A.x, A.z)
local ck = {}; for _, o in ipairs(opts) do ck[o[1]] = o[3] end
check(ck.chat_weather and (ck.chat_guard or ck.chat_tense), "болтовня по ситуации: погода, стража")
rawset(_G, "KMM_Stock", { level = function(sid, cat) if cat == "food" then return 0.1 end return 1 end })
opts = R.fn.small(A.sid, A.x, A.z); ck = {}; for _, o in ipairs(opts) do ck[o[1]] = o[3] end
check(ck.chat_hunger == 3 and ck.chat_prices == 2, "голод в городе -> болтовня о голоде и ценах с весом")
rawset(_G, "KMM_Stock", nil)
R.CFG.SMALLTALK_ON = false

-- 7. вес формы по роли: стражник чаще прямо (1) и грубо (3), бармен — слухом (2) и с оценкой (4)
local cnt = { guard = { 0, 0, 0, 0 }, barman = { 0, 0, 0, 0 } }
R.forms = {}
for _, role in ipairs({ "guard", "barman" }) do for _ = 1, 4000 do local i = R.formsfn.pick(4, "x", role, nil); cnt[role][i] = cnt[role][i] + 1 end end
check(cnt.guard[1] > cnt.guard[2] and cnt.guard[3] > cnt.guard[4] and cnt.barman[2] > cnt.barman[1] and cnt.barman[4] > cnt.barman[3],
      string.format("веса манер: guard %d/%d/%d/%d barman %d/%d/%d/%d", cnt.guard[1], cnt.guard[2], cnt.guard[3], cnt.guard[4], cnt.barman[1], cnt.barman[2], cnt.barman[3], cnt.barman[4]))
R.forms = { ["x#1"] = 10, ["x#2"] = 10, ["x#3"] = 10 }
check(R.formsfn.pick(4, "x", "guard", 11) == 4, "свободна только 4-я форма")
R.forms["x#4"] = 10
check(R.formsfn.pick(4, "x", "guard", 11) == nil and R.formsfn.pick(4, "x", "guard", 376) ~= nil, "все заняты -> nil; через 366 дней свободны")

-- 8. сейв: учёт пишется отдельным полем; старый сейв без поля читается; файл-копия
reset_state(); at(800)
R.forms = { ["raid#1"] = 799.5, ["fate_death#3"] = 790 }
R.told = {}
R.fn.bind()   -- review 2 R2: the ledger lives in the conductor state
local gd = { sdata = {} }
FIRE("PlayerInterface::serialise", nil, gd)
check(C.state().ext.rumors.forms == R.forms and gd.sdata.kmm_rumors_forms == "", "учёт форм в состоянии дирижёра, старый ключ пуст")
FIRE("PlayerInterface::loadFromSerialise", nil, gd)
R.fn.bind()
check(R.forms["raid#1"] == 799.5 and R.forms["fate_death#3"] == 790, "учёт форм восстановлен")
FIRE("PlayerInterface::loadFromSerialise", nil, { sdata = { kmm_rumors_told = "1|TownA\n@2" } })
R.fn.bind()
check(next(R.forms) == nil and R.told["1|TownA"] and R.heard["2"], "старый сейв без поля форм читается")
check(logtext():find("forms ledger loaded from save: 0", 1, true), "маркер forms ledger loaded")

-- 9. чистка: старше года — долой; потолок размера — остаются свежие
R.forms = { ["story_a#1"] = 100, ["story_b#1"] = 400, ["story_c#1"] = 466, ["b#1@X"] = 460, ["c#1@X"] = 466, ["d#1"] = 400 }
R.formsfn.prune(466.5)
check(R.forms["story_a#1"] == nil and R.forms["story_b#1"] == 400 and R.forms["story_c#1"] == 466, "story_*: старше 365 дней удалено")
check(R.forms["b#1@X"] == nil and R.forms["c#1@X"] == 466 and R.forms["d#1"] == nil, "обычные: старше срока и ключи без действующего прежней сборки удалены")
R.forms = {}
for i = 1, 2600 do R.forms["t" .. i .. "#1@A"] = 398 + i * 0.001 end
local cut = R.formsfn.prune(400)
local nk = 0; for _ in pairs(R.forms) do nk = nk + 1 end
check(nk == R.CFG.FORMS_MAX and cut == 600 and R.forms["t2600#1@A"] and not R.forms["t1#1@A"], "потолок: " .. nk .. " cut=" .. tostring(cut))
-- время назад (новый мир) — учёт сброшен
R.forms = { ["raid#1"] = 900 }; R.lastHours = 900 * 24; at(5); tick()
check(next(R.forms) == nil, "новый мир — учёт форм пуст")

-- caravan_short (a caravan to the town was lost): told from the journal event with the destination town and the cargo; ru branch composes too
reset_state()
setevents({ { type = "caravan_short", day = 100, town_name = "Bark", cat = "metal", n = 12 } })
at(100.2); for _ = 1, 3 do tick() end
check(#SAID == 1 and SAID[1]:find("Bark", 1, true) and not SAID[1]:find("%", 1, true), "caravan_short is told with the destination town: " .. tostring(SAID[1]))
local lang0 = R.CFG.LANG
R.CFG.LANG = "ru"; R.forms = {}
local sru = R.fn.compose({ type = "caravan_short", town = "Bark", cat = "metal" }, 0, 1000, "n", 1, "default", 10)
R.CFG.LANG = lang0
check(type(sru) == "string" and sru:find("Bark", 1, true) and not sru:find("%", 1, true), "caravan_short ru branch composes: " .. tostring(sru))

-- one loss, one rumour: caravan_lost and caravan_short of one sender on one day
do
  local function lostEv(day) return { type = "caravan_lost", day = day, a = "f1", attacker = "Traders Guild", x = A.x, z = A.z } end
  local function shortEv(day, who) return { type = "caravan_short", day = day, sender = who, a = "f2", town_name = "Bark", cat = "metal" } end
  local function run_ticks() for _ = 1, 5 do tick() end end
  local function said(word) local n = 0; for _, t in ipairs(SAID) do if t:find(word, 1, true) then n = n + 1 end end; return n end
  for _, order in ipairs({ "lost first", "short first" }) do
    reset_state()
    local l, s = lostEv(100), shortEv(100, "f1")
    setevents(order == "lost first" and { l, s } or { s, l })
    at(101); run_ticks()
    check(#SAID == 1 and said("Bark") == 0 and said("Traders Guild") == 1, "pair (" .. order .. "): only the loss is told: " .. table.concat(SAID, " / "))
  end
  -- the shortage line was already told when the wreck is seen: the loss stays silent
  reset_state()
  setevents({ shortEv(100, "f1") }); at(100.2); run_ticks()
  check(#SAID == 1 and said("Bark") == 1, "short alone is told")
  setevents({ shortEv(100, "f1"), lostEv(100) }); at(101); run_ticks()
  check(#SAID == 1, "the loss after a told shortage is not told again: " .. table.concat(SAID, " / "))
  -- another sender or another day: two losses, two rumours
  for _, case in ipairs({ { 100, "f9", "another sender" }, { 99, "f1", "another day" }, { 100, nil, "unknown sender" } }) do
    reset_state()
    setevents({ lostEv(100), shortEv(case[1], case[2]) }); at(101); run_ticks()
    check(#SAID == 2 and said("Bark") == 1, case[3] .. ": both told: " .. table.concat(SAID, " / "))
  end
end

-- caravan_lost: the address (nearest town + side, no coordinates), the killer only from the event field, far/garbled rumour keeps no town
reset_state()
do
  local tname = TI[A.sid].name
  local kf, kn
  for fid in pairs(C.state().F) do local ok, n = pcall(C.name_known, fid); if ok and type(n) == "string" and n ~= "" and not kf then kf, kn = fid, n end end
  check(type(tname) == "string" and kf, "caravan_lost test inputs: town name and a named faction")
  local lost = { type = "caravan_lost", att = "Traders Guild", a = "none", town_sid = A.sid, x = A.x + 1700, z = A.z, killer = kf }
  local bad_l, seen_dir, seen_kill = {}, false, false
  for i = 1, 12 do
    R.forms = {}
    local s = R.fn.compose(lost, 0, 1000, "n", 1, "default", 10)
    if not s or s:find("%", 1, true) or s:find("%d") or not s:find(tname, 1, true) then bad_l[#bad_l + 1] = tostring(s) end
    if s and s:find("on the east road", 1, true) then seen_dir = true end
    if s and s:find("work of", 1, true) and s:find((kn:gsub("^The ", "the ")), 1, true) then seen_kill = true end
  end
  check(#bad_l == 0, "caravan_lost names the nearest town, no digits or leftovers: " .. table.concat(bad_l, " | "))
  check(seen_dir, "caravan_lost gives the side of the road (east of the town)")
  check(seen_kill, "caravan_lost names the killer faction from the killer field")
  local nok = { type = "caravan_lost", att = "Traders Guild", x = A.x + 100, z = A.z, town_sid = A.sid }
  R.forms = {}
  local s2 = R.fn.compose(nok, 0, 1000, "n", 1, "default", 10)
  check(s2 and s2:find(tname, 1, true) and not s2:find("work of", 1, true) and not s2:find("road,", 1, true) and not s2:find(" on the ", 1, true), "no killer: no culprit; close to the town: no side: " .. tostring(s2))
  R.forms = {}
  local s3 = R.fn.compose(lost, 2, 1000, "w", 1, "default", 10)
  check(s3 and s3:find("far to the west", 1, true) and not s3:find(tname, 1, true) and not s3:find("work of", 1, true), "a garbled rumour has no town and no killer: " .. tostring(s3))
  R.forms = {}
  local s4 = R.fn.compose({ type = "caravan_lost", att = "Traders Guild" }, 0, 1000, "n", 1, "default", 10)
  check(s4 and s4:find("out on the road", 1, true) and not s4:find("%", 1, true), "no place data: out on the road: " .. tostring(s4))
  R.CFG.LANG = "ru"; R.forms = {}
  local s5 = R.fn.compose(lost, 0, 1000, "n", 1, "default", 10)
  R.CFG.LANG = lang0
  check(type(s5) == "string" and s5:find(tname, 1, true) and not s5:find("%", 1, true), "caravan_lost ru branch composes: " .. tostring(s5))
end

-- outlaw smalltalk: the reward line adds "seen around <the nearest town>" for a living wanted man only
do
  local tname = TI[A.sid].name
  rawset(_G, "KMM_Outlaws", { wanted = function() return { { n = "Bob Knife", b = 2500, st = "a", x = A.x + 500, z = A.z }, { n = "Dead Dan", b = 900, st = "d", x = A.x, z = A.z } } end })
  local bad_o, got = {}, 0
  for i = 1, 8 do
    for _, o in ipairs(R.fn.small(A.sid, A.x, A.z)) do
      if o[1] == "outlaw" then
        got = got + 1
        if not (o[2]:find("Bob Knife", 1, true) and o[2]:find("2500", 1, true) and o[2]:find(tname, 1, true)) or o[2]:find("Dead Dan", 1, true) or o[2]:find("%", 1, true) then bad_o[#bad_o + 1] = o[2] end
      end
    end
  end
  check(got == 8 and #bad_o == 0, "outlaw small talk: reward and the nearest town, living only: " .. table.concat(bad_o, " | "))
  rawset(_G, "KMM_Outlaws", nil)
end

io.write(string.format("checks=%d fails=%d\n", N, #FAILS))
for _, f in ipairs(FAILS) do io.write("FAIL: " .. f .. "\n") end
FAILED = #FAILS
''', "test")
run("if FAILED ~= 0 then error('forms test failed') end", "result")
print("OK")
