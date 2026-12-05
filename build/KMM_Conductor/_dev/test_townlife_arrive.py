"""Offline test TOWNLIFE (Traces): a gradual arrival in a town during the first 3 game days of the district. Stubs are as in test_traces_visible.py.
python -I -X utf8 build/KMM_Conductor/_dev/test_townlife_arrive.py -> «OK»."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import re

src = open((KMM_ROOT + r"\build\KMM_Conductor\_dev\test_traces_visible.py"), encoding="utf-8").read()
head = src[:src.index("run(r'''\nN, FAILS")]
body = r"""run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.0005; FIRE("GameWorld::charsUpdate", {}) end end
local C = KMM_Conductor
C.reset()
C.cfg().params.traces.first_hour_traces = 0
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local T, TX, TZ, OWN
for _, t in ipairs(C.towns()) do
  if t.kind == "city" and t.owner and tr.live_caravans[t.owner] and tr.factions[t.owner] and t.x then T, TX, TZ, OWN = t.sid, t.x, t.z, t.owner; break end
end
check(T ~= nil, "an owner town for the test was found")
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 3000, TZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
local function arr() local n = 0; for k, v in pairs(KMM_Traces.stats().by_kind) do if k:sub(1, 7) == "arrive_" then n = n + v end end; return n end
ticks(10)
check(arr() == 0 or arr() == 1, "not in a bunch at the start")
ticks(2000)
local a = arr()
check(a >= 2 and a <= (C.cfg().params.traces.arrive_max or 6), "gradually, no more than arrive_max: " .. a)
local k = KMM_Traces.stats().by_kind
check((k.arrive_vagrant or 0) >= 1 and ((k.arrive_trader or 0) + (k.arrive_caravan or 0)) >= 1, "vagrants and traders/caravan")
for _, sp in ipairs(SPAWNS) do check(sp.sid ~= nil, "a template is set (no guards/owners)") end
check(next(KMM_Traces.disabled()) == nil, "nothing disabled")
-- after 3+ days there are no new arrivals in the same district
DAYV = DAYV + 5; local b = arr(); ticks(2000)
check(arr() == b, "after arrive_days the district is not replenished")
-- far from towns (>9000): nothing
PCS[1] = MKCH("Nameless", C.cfg().player_faction or "player", TX + 9000000, TZ, { player = true, platoon = "player_squad" }); CHARS[1] = PCS[1]
ticks(2000); check(arr() == b, "far from a town: nothing (" .. arr() .. " vs " .. b .. ")")
-- an API failure turns off only arrive. The engine refusal is fed to this one spawn only (a call from arrive_materialize): a general refusal
-- also hit the trace queue when a world event happened in the same window, and "spawn" got switched off by cause
PCS[1] = MKCH("Nameless", C.cfg().player_faction or "player", TX + 3000, TZ, { player = true, platoon = "player_squad" }); CHARS[1] = PCS[1]
local world, refused = getGameWorld, 0
getGameWorld = function()
  local w = world()
  local make = w.theFactory.createRandomSquad
  w.theFactory.createRandomSquad = function(...)
    for level = 2, 12 do
      local f = debug.getinfo(level, "S")
      if not f then break end
      if f.linedefined == ARRIVE_LINE and f.source:find("local function arrive_materialize(", 1, true) then
        refused = refused + 1; error("engine refused squad")
      end
    end
    return make(...)
  end
  return w
end
CLOCK = CLOCK + 5000; b = arr()
local q = KMM_Traces.queue()
for i = 1, 4000 do   -- the queue is empty: a job waiting in it postpones the arrival
  for j = #q, 1, -1 do q[j] = nil end
  ticks(1)
  if KMM_Traces.disabled().arrive then break end
end
check(refused == 1, "the engine refusal reached the arrival spawn: " .. refused)
check(KMM_Traces.disabled().arrive == true and arr() == b, "spawn failure: arrive disabled, the arrival is not counted")
ticks(500)
check(refused == 1, "a disabled arrive does not spawn: " .. refused)
check(KMM_Traces.disabled().tick == nil and KMM_Traces.disabled().spawn == nil, "the rest is alive")
print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
"""
lua = open(KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Traces.lua", encoding="utf-8").read().splitlines()
arrive_line = next(i for i, l in enumerate(lua, 1) if l.startswith("local function arrive_materialize("))
body = body.replace("ARRIVE_LINE", str(arrive_line))
exec(compile(head + body, "test_townlife_arrive", "exec"))
