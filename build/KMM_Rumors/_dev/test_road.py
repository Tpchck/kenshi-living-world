"""Offline test KMM_Rumors T-015 L1 road delivery: outside towns a free NPC within ROAD_TALK_RADIUS tells one fresh event near the player
(same lines, key id|road); with nobody around a near event goes into the journal only (key id|~road, counted apart from shown;
not used up when the journal day cap or the chronicle refuses the line); far, old, fighting and down characters are skipped;
heralds are read outside towns too and their squad speaks first; the road has its own gap and day cap.
python -I -X utf8 tools/test/log_sandbox.py build/KMM_Rumors/_dev/test_road.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import glob, os, tempfile  # noqa: E401

B = (KMM_ROOT + r"\build")
TMP = tempfile.mkdtemp(prefix="kmm_road_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261126)", "seed")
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
SAID, JOUR = {}, {}
rawset(_G, "ManagementScreen", { getSingleton = function() return { addMessage = function(self, owner, msg) JOUR[#JOUR + 1] = msg end } end })
-- the player stands 5000 units from the town, outside any town
local PX, PZ = A.x + 5000, A.z
local pc = MKCH("PC1", "player", PX, PZ, { player = true })
local function walker(nm, dx, opt)
  local c = MKCH(nm, "x", PX + dx, PZ, opt or {}); c.data = { name = "drifter" }
  function c:say(t) SAID[#SAID + 1] = nm .. ": " .. t end
  return c
end
PCS = { pc }; CHARS = { pc }
local function logtext() local f = io.open("C:/KenshiModMap/logs/rumors.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function reset_state()
  R.told, R.townLastHour, R.heard, R.lastHours, R.townCount, R.smallHour = {}, {}, {}, nil, {}, {}
  R.visit, R.spk, R.noisyDay, R.lastTellClock, R.jq, R.jday, R.forms, R.formSkip = nil, nil, nil, nil, {}, { day = -1, n = 0 }, {}, nil
  R.roadDay, R.lastRoadClock, R.lastRoadJournal, R.heraldNear, R.jdone = nil, nil, nil, {}, {}
  SAID, JOUR = {}, {}
end
local function setevents(list) local S = C.state(); S.events = {}; for i, e in ipairs(list) do e.id = i; e.town_sid = e.town_sid or A.sid; S.events[#S.events + 1] = e end end
local function tick() CLOCK = CLOCK + 200; R.lastCheck = -1e9; R.spk = nil; FIRE("GameWorld::charsUpdate", {}) end
local function at(day) DAYV = day end
R.CFG.SMALLTALK_ON = false
local function raid(i, day, att) return { type = "raid", day = day, attacker = att or ("Raiders" .. i), defender = "Folk", town_name = "Town" .. i } end

-- 1. a walker within the talk radius tells a near event; key id|road; the journal gets the line (no town name)
reset_state()
local w = walker("Walker", 400)
CHARS = { pc, w }
setevents({ raid(1, 99) })
at(100.2); tick()
check(#SAID == 1 and SAID[1]:find("Walker:", 1, true), "road: the walker tells the event: " .. tostring(SAID[1]))
check(R.told["1|road"], "told key id|road")
check(logtext():find("told event=1 town=road speaker=Walker", 1, true), "told line of the road")
check(#JOUR == 1 and JOUR[1]:find("^Day 100: "), "the journal line has no place: " .. tostring(JOUR[1]))
-- 2. gap: the next tick right after (20 s) tells nothing more; after the gap the next event
setevents({ raid(1, 99), raid(2, 99) })
CLOCK = CLOCK + 20; R.lastCheck = -1e9; FIRE("GameWorld::charsUpdate", {})
check(#SAID == 1, "road gap: nothing within ROAD_GAP_SEC")
tick()
check(#SAID == 2, "after the gap the second event is told")

-- 3. nobody around: a near event goes into the journal only
reset_state()
local farw = walker("Far", 3000)
CHARS = { pc, farw }
setevents({ raid(1, 99) })
at(100.2); tick()
check(#SAID == 0 and #JOUR == 1 and JOUR[1]:find("^Day 100: "), "nobody near: journal line only: said=" .. #SAID .. " journal=" .. #JOUR)
check(R.told["1|~road"] and not R.told["1|road"] and logtext():find("speaker=journal", 1, true), "journal-only has its own marker id|~road, log keeps town=road")
check(logtext():find("told event=1 town=road speaker=journal", 1, true), "journal-only told line keeps the town=road speaker=journal tokens")
tick(); check(#JOUR == 1, "no repeat of the told event")
-- S10a: a journal-only delivery is not "shown": VISIBILITY counts it apart (roadj), pct stays 0
local V = R.visibility()
check(V.shown == 0 and V.merged == 0 and V.roadj == 1 and V.pct == 0, "journal-only: shown=" .. V.shown .. " roadj=" .. tostring(V.roadj) .. " pct=" .. V.pct)
check(R.fn.told()["1"] == "journal", "told index value journal")
R.fn.vislog(true)
check(logtext():find("pct=0.0 ready=%d+ journal=%d+ smalltalk=%d+ roadj=1 src=", 1) ~= nil, "VISIBILITY line keeps pct=, gets ready= (T-016) and roadj=")
check(V.ready ~= nil and V.ready >= 0, "T-016: ready count present: " .. tostring(V.ready))
-- a spoken road line stays "say" (shown) and wins over a journal marker of the same id
R.told["1|road"] = true
check(R.fn.told()["1"] == "say" and R.visibility().shown == 1 and R.visibility().roadj == 0, "say beats the journal marker")
R.told["1|road"] = nil
-- merged members of a journal-only line are journal too, not merged
reset_state()
CHARS = { pc, farw }
setevents({ { type = "loot_carried", day = 99, att = "A", def = "B", town_name = "Z" }, { type = "loot_carried", day = 99, att = "A", def = "B", town_name = "Z" } })
at(100.2); tick()
local V2 = R.visibility()
check(V2.merged == 0 and V2.roadj >= 1 and V2.shown == 0, "merged into a journal-only line is not shown: merged=" .. V2.merged .. " roadj=" .. V2.roadj)

-- 4. a far event (beyond ROAD_EVENT_RADIUS) and an old one (beyond ROAD_FRESH_DAYS) are not told on the road
reset_state()
CHARS = { pc, walker("Walker", 300) }
local fsid, fd = nil, 0
for _, sid in ipairs(sids) do
  local x, z = R.news.townXZ(sid)
  if x then local d = math.sqrt((x - PX) ^ 2 + (z - PZ) ^ 2); if d > R.CFG.ROAD_EVENT_RADIUS + 20000 and d < 60000 then fsid, fd = sid, d; break end end
end
check(fsid ~= nil, "a far town for the test exists")
setevents({ { type = "raid", day = 99, attacker = "R", defender = "F", town_name = "Z", town_sid = fsid } })
at(100.2); tick()
check(#SAID == 0 and #JOUR == 0, "far event is not told on the road (" .. string.format("%.0f", fd) .. " units): " .. tostring(SAID[1]))
reset_state()
setevents({ raid(1, 70) })
at(100.2); tick()
check(#SAID == 0 and #JOUR == 0, "an event older than ROAD_FRESH_DAYS stays silent")

-- 5. fighting, down and animal characters never speak; a free one does
reset_state()
local fighter = walker("Fighter", 200, { combat = true })
local downed = walker("Downed", 150, { down = true })
local beast = walker("Beast", 100); function beast:isAnimal() return true end
CHARS = { pc, fighter, downed, beast }
setevents({ raid(1, 99) })
at(100.2); tick()
check(#SAID == 0, "fighting, down and animal characters stay silent: " .. tostring(SAID[1]))
check(#JOUR == 1, "...and the event goes to the journal")
reset_state()
CHARS = { pc, fighter, downed, beast, walker("Free", 500) }
setevents({ raid(1, 99) })
tick()
check(#SAID == 1 and SAID[1]:find("Free:", 1, true), "the free character speaks: " .. tostring(SAID[1]))

-- 6. an NPC inside a town is not a road speaker (the town path owns it)
reset_state()
local intown = walker("Local", 200); function intown:getCurrentTownLocation() return { getName = function() return "T" end } end
CHARS = { pc, intown }
setevents({ raid(1, 99) })
tick()
check(#SAID == 0, "a town resident is not a road speaker")

-- 7. snapshot path: KMM_Gov.snapshot list; the herald squad speaks first
reset_state()
local plain, herald = walker("Plain", 100), walker("Herald", 450)
CHARS = { pc, plain, herald }
rawset(_G, "KMM_Gov", { snapshot = function() return { list = {
  { ch = plain, x = PX + 100, z = PZ, dead = false, town = false, down = false, combat = false, pkey = "sqP" },
  { ch = herald, x = PX + 450, z = PZ, dead = false, town = false, down = false, combat = false, pkey = "sqH" } } } end })
rawset(_G, "KMM_Traces", { travelers = function() return { { kind = "refugees", fid = "x", key = "sqH", sx = PX + 2500, sz = PZ, lx = PX + 450, lz = PZ, from = A.sid } } end })
setevents({ raid(1, 99) })
at(100.2); tick()
check(R.heard["1"], "the herald scan runs outside towns: heard=" .. tostring(R.heard["1"]))
check(#SAID == 1 and SAID[1]:find("Herald:", 1, true), "the herald squad speaks first: " .. tostring(SAID[1]))
check(SAID[1] and SAID[1]:find("Newcomers off the road say: ", 1, true), "herald line is marked: " .. tostring(SAID[1]))
rawset(_G, "KMM_Gov", nil); rawset(_G, "KMM_Traces", nil)

-- 8. the day cap of the road
reset_state()
CHARS = { pc, walker("Walker", 300) }
local many = {}
for i = 1, 14 do many[#many + 1] = raid(i, 99) end
setevents(many)
at(100.2)
for _ = 1, 14 do tick() end
check(#SAID == R.CFG.ROAD_MAX_DAY, "road day cap: " .. #SAID .. " of " .. R.CFG.ROAD_MAX_DAY)

-- 8b. S10b: the journal day cap / a chronicled event: a journal-only delivery leaves the event unused (not told) and the next one is tried
reset_state()
CHARS = { pc, farw }
setevents({ raid(1, 99), raid(2, 99) })
at(100.2)
R.jday = { day = 100, n = R.CFG.JOURNAL_MAX_DAY }
tick(); tick()
check(#JOUR == 0 and next(R.told) == nil, "day cap: nothing filed, nothing marked told: " .. tostring(next(R.told)))
R.jday = { day = 100, n = 0 }
tick()
check(#JOUR == 1 and (R.told["1|~road"] or R.told["2|~road"]), "after the cap clears the event is still available")
reset_state()
rawset(_G, "KMM_Nemesis", { chronicled = function(id) return tonumber(id) == 1 end })
setevents({ raid(1, 99), raid(2, 99) })
at(100.2); tick()
check(not R.told["1|~road"] and R.told["2|~road"] and #JOUR == 1, "chronicled event is not used up by a journal-only delivery")
rawset(_G, "KMM_Nemesis", nil)

-- 8c. lazy town lookup: characters out of reach never ask getCurrentTownLocation (both paths)
reset_state()
local ASKED = 0
local lazy = walker("Lazy", 9000); function lazy:getCurrentTownLocation() ASKED = ASKED + 1; return nil end
CHARS = { pc, lazy }
setevents({ raid(1, 99) })
at(100.2); tick()
check(ASKED == 0, "fallback path: no town lookup for a character beyond ROAD_TALK_RADIUS (asked " .. ASKED .. ")")
local TL = 0
local lz2 = setmetatable({ ch = lazy, x = PX + 9000, z = PZ, dead = false, down = false, combat = false, pkey = "sqL" },
  { __index = function(t, k) if k == "town" then TL = TL + 1; return false end end })
rawset(_G, "KMM_Gov", { snapshot = function() return { list = { lz2 } } end })
reset_state(); setevents({ raid(1, 99) }); at(100.2); tick()
check(TL == 0, "snapshot path: r.town not read for a record beyond ROAD_TALK_RADIUS (read " .. TL .. ")")
rawset(_G, "KMM_Gov", nil)

-- 9. the switch
reset_state(); R.CFG.ROAD_ON = false
CHARS = { pc, walker("Walker", 300) }
setevents({ raid(1, 99) }); tick()
check(#SAID == 0 and #JOUR == 0, "ROAD_ON=false: silent outside towns")
R.CFG.ROAD_ON = true

io.write(string.format("checks=%d fails=%d\n", N, #FAILS))
for _, f in ipairs(FAILS) do io.write("FAIL: " .. f .. "\n") end
FAILED = #FAILS
''', "test")
run("if FAILED ~= 0 then error('road test failed') end", "result")
print("OK")
