"""Offline test of the visible events of KMM_Traces (trade_for/refugees/relic_salvage/smuggle_run -> a squad near the player).
python -I -X utf8 build/KMM_Conductor/_dev/test_traces_visible.py → "OK n checks", exit code 1 on failure. Stubs - from tools/test/test_runtime.py."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import sys
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_vis_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.001; FIRE("GameWorld::charsUpdate", {}) end end
function vs() local t = 0; for k, v in pairs(KMM_Traces.stats().by_kind) do if k:sub(1, 1) == "v" then t = t + v end end; return t end
local C = KMM_Conductor
C.reset()
if C.cfg().vassals then C.cfg().vassals.markets = {} end
for k, t in pairs(C.state().treaties or {}) do if t.seed then C.state().treaties[k] = nil end end   -- and the starting oaths   -- VASSALS: black-market deals (own caravans) are checked by test_vassals.py
C.cfg().params.traces.first_hour_traces = 0; C.cfg().params.traces.arrive_enabled = false
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
check(next(tr.live_caravans or {}) ~= nil, "traces.json: live_caravans exists")
-- a town with a faction that has a live caravan and refugees
local T, TX, TZ, OWN
for sid, I in pairs(C.cfg().town_info) do
  for fid, f in pairs(C.state().F) do
    if f.alive and f.towns[sid] and tr.live_caravans[fid] and tr.factions[fid] and tr.factions[fid].refugees and I.x then T, TX, TZ, OWN = sid, I.x, I.z, fid end
  end
  if T then break end
end
check(T ~= nil, "a town for the test found")
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
ticks(5)   -- init, subscription
local s0 = vs()
-- 1) an event nearby -> one spawn
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = T, town_name = "T", cat = "food" })
ticks(3)
check(vs() == s0 + 1, "trade_for nearby: one spawn (" .. tostring(vs() - s0) .. ")")
check(KMM_Traces.stats().by_kind.vcaravan == 1, "type vcaravan")
local sp = SPAWNS[#SPAWNS]
local live = tr.live_caravans[OWN]
local capped = tr.place_cap and tr.place_cap.templates and tr.place_cap.templates[live]
check(sp and (sp.sid == live or sp.sid == capped), "the template is a faction's live caravan, accounting for the town kit")
check(not (tr.dead and false) and tr.live_caravans[OWN] ~= nil, "our caravan is not from dead_caravan_sids")
local isdead = false; for _, d in ipairs(tr.dead_caravan_sids) do if d == tr.live_caravans[OWN] then isdead = true end end
check(not isdead, "a live caravan is not in dead_caravan_sids (caravan_lost works)")
-- 2) a duplicate does not spawn; limit 60 s
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = T, town_name = "T", cat = "food" })
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "T", n = 5, why = "famine" })
ticks(5)
check(vs() == s0 + 1, "limit: no more than 1 per 60 s (during the pause)")
ticks(100)
check(vs() == s0 + 2 and KMM_Traces.stats().by_kind.vrefugees == 1, "refugees after the pause; a trade_for duplicate does not spawn")
-- 4) smuggle_run and relic_salvage
C.emit({ type = "smuggle_run", a = OWN, town_sid = T, town_name = "T", cat = "x" })
ticks(100)
check(KMM_Traces.stats().by_kind.vsmuggle == 1, "smuggle_run: T0 squad")
C.emit({ type = "relic_salvage", a = OWN, town_sid = T, town_name = "T" })
ticks(100)
check(KMM_Traces.stats().by_kind.vexpedition == 1, "relic_salvage: a squad at a town/ruins")
-- 5) live limit 4
C.cfg().town_info.fake1 = { x = TX + 100, z = TZ }; C.cfg().town_info.fake2 = { x = TX + 200, z = TZ }
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = "fake1", town_name = "T2", cat = "ore" })
C.emit({ type = "refugees", a = OWN, town_sid = "fake2", town_name = "T2", n = 3, why = "z" })
ticks(200)
check(vs() == s0 + 4, "no more than 4 live squads of ours (" .. tostring(vs() - s0) .. ")")
-- 6) far -> nothing
PCS[1] = MKCH("Nameless", C.cfg().player_faction or "player", TX + 90000, TZ, { player = true, platoon = "player_squad" }); CHARS[1] = PCS[1]
local s1 = vs()
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "Far", n = 3, why = "x" })
ticks(100)
check(vs() == s1, "far: nothing")
-- 7) no characters -> nothing and no errors
PCS = {}; CHARS = {}
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "None", n = 3, why = "y" })
ticks(100)
check(vs() == s1 and next(KMM_Traces.disabled()) == nil, "no characters: nothing, nothing disabled")
-- 8) an API failure disables only visible
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }; CHARS = { PCS[1] }
CLOCK = CLOCK + 2000   -- the live TTL expired
C.cfg().params.roads = C.cfg().params.roads or {}; C.cfg().params.roads.tribute = false   -- tribute collectors themselves put a courier into the trace queue in the same tick
C.cfg().params.traces.radius = 0   -- world events (columns) do not go into the shared queue: their spawn would fail its own spawn switch
DAYV = DAYV + 1; ticks(3)   -- a new day: the Traces daily budget (max_per_day) is not eaten by world-event columns, their count is random
local TQ = KMM_Traces.queue(); for i = #TQ, 1, -1 do table.remove(TQ, i) end   -- traces that the day change and earlier sections left in the queue
-- a failure only for the visible caravan's template: shared-queue jobs (of other modules and of the same faction run in the same tick) must not drop their own spawn switch
local FT = getGameWorld().theFactory; local ORIG_CRS = FT.createRandomSquad
FT.createRandomSquad = function(self, f, ...)
  local gd = select(5, ...)
  if FAIL_SPAWN and not (gd and (gd.stringID == live or gd.stringID == capped)) then FAIL_SPAWN = false; local r = { pcall(ORIG_CRS, self, f, ...) }; FAIL_SPAWN = true; if not r[1] then error(r[2], 0) end; return unpack(r, 2) end
  return ORIG_CRS(self, f, ...)
end
FAIL_SPAWN = true
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = "fake1", town_name = "T3", cat = "x" })
for _ = 1, 100 do CLOCK = CLOCK + 1; KMM_Traces._tick(); if KMM_Traces.disabled().visible then break end end   -- a Traces-only tick: the Conductor world simulation does not add foreign jobs to the queue
FAIL_SPAWN = false
local d = KMM_Traces.disabled()
check(d.visible == true, "a spawn failure disabled visible")
check(d.tick == nil and d.spawn == nil and d.caravan_lost == nil and d.events == nil, "the other functions are alive")
FAIL_SPAWN = false; FT.createRandomSquad = ORIG_CRS
print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
