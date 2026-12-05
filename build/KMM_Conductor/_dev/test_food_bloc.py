"""Food blocs on the roads (hunger-world 3.4): UC and the Slave Traders feed friends and skip hostile towns, the Holy Nation feeds only its own, a gang-held food town stops the old holder. python -I -X utf8 build/KMM_Conductor/_dev/test_food_bloc.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_roads_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
local function MAIN()
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what; print("FAIL " .. what) end end
function ticks(n, dt) for i = 1, n do CLOCK = CLOCK + (dt or 1); DAYV = DAYV + 0.0005; FIRE("GameWorld::charsUpdate", {}) end end
local C = KMM_Conductor
local function dist(ax, az, bx, bz) if not (ax and az and bx and bz) then error(debug.traceback("nil dist"), 2) end return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end
local function skeys(t) local k = {}; for x in pairs(t) do k[#k + 1] = x end; table.sort(k); return k end
C.reset()
local CFGP = C.cfg().params
CFGP.traces.first_hour_traces = 0; CFGP.traces.arrive_enabled = false; CFGP.traces.max_per_day = 1000; CFGP.traces.max_queue = 1000; CFGP.ws_slice = 1e9; CFGP.rng_fixed = true; CFGP.traces.column_at_gate = false   -- T-007: old travel path; gate path is in test_u1_native
CFGP.first_tick_days = nil; CFGP.first_event_after_days = 1e9   -- T-015: world steps on multiples of tick_days, no big events (they enqueue their own road jobs)
local TP, RPAR = CFGP.traces, CFGP.roads
check(RPAR and RPAR.enabled and RPAR.refugees and RPAR.caravans and RPAR.wanderers and RPAR.scouts and RPAR.couriers and RPAR.tribute and RPAR.grid ~= nil, "params.roads flags present")
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pf = C.cfg().player_faction

-- bus: all ROADS events are ephemeral (they do not go to the journal)
local BUS = {}
C.subscribe("*", function(ev) if ev.type == "traveler_arrived" or ev.type == "raid_scout" or ev.type == "courier" then BUS[#BUS + 1] = ev end end)
local function bus_count(ty) local n = 0; for _, e in ipairs(BUS) do if e.type == ty then n = n + 1 end end; return n end
local function journal_count(ty) local n = 0; for _, e in ipairs(C.state().events) do if e.type == ty then n = n + 1 end end; return n end

-- ===================================================================== A. conductor: road journal and numbers
C.advance(10); C.advance(16)
local S = C.state()
local function stock_all(food_lv)
  S.stock.towns = {}
  for sid in pairs(C.cfg().town_info) do
    local s = { q = {}, tn = {}, lv = {} }
    for _, c in ipairs({ "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }) do s.q[c] = 100 * food_lv; s.tn[c] = 100; s.lv[c] = food_lv end
    S.stock.towns[sid] = s
  end
end
stock_all(1.5)

local function fid_by(name) for fid, c in pairs(C.cfg().factions) do if c.name == name then return fid end end end
local UC, ST, HN = fid_by("United Cities"), fid_by("Slave Traders"), fid_by("The Holy Nation")
check(UC and ST and HN, "bloc factions found by name")
local function two_towns(fid, skip)
  local ts = {}
  for t in pairs(S.F[fid].towns) do local I = C.cfg().town_info[t]; if I and I.x and S.stock.towns[t] and t ~= skip then ts[#ts + 1] = t end end
  table.sort(ts); return ts
end
local function setfood(t, lv) S.stock.towns[t].q.food = 100 * lv; S.stock.towns[t].lv.food = lv end
local function plan_from(src) local I = C.cfg().town_info[src]; return C.road_plan("caravan", S.stock and nil, { x = I.x, z = I.z }) end
-- a hostile non-bloc town in need is skipped by UC, a friend is served
local ucs = two_towns(UC)
local other
for fid, f in pairs(S.F) do if f.alive and not f.player and fid ~= UC and fid ~= ST and fid ~= HN and #two_towns(fid) > 0 then other = fid; break end end
check(#ucs >= 1 and other, "UC town and a third faction")
for t in pairs(S.stock.towns) do setfood(t, 0.8) end
local src, dst = ucs[1], nil
do local bd; for _, t in ipairs(two_towns(other)) do local d = C.town_dist and C.town_dist(src, t) or dist(C.cfg().town_info[src].x, C.cfg().town_info[src].z, C.cfg().town_info[t].x, C.cfg().town_info[t].z); if d >= 2500 and d <= 70000 and (not bd or d < bd) then dst, bd = t, d end end end
if not dst then for fid, f in pairs(S.F) do if f.alive and not f.player and fid ~= UC and fid ~= ST and fid ~= HN then for _, t in ipairs(two_towns(fid)) do local d = dist(C.cfg().town_info[src].x, C.cfg().town_info[src].z, C.cfg().town_info[t].x, C.cfg().town_info[t].z); if d >= 2500 and d <= 70000 then other, dst = fid, t end end end end end
check(dst ~= nil, "destination in range")
setfood(src, 2.0); setfood(dst, 0.1)
S.rel[UC] = S.rel[UC] or {}; S.rel[UC][other] = -10
local p = C.road_plan("caravan", UC, {})
check(not (p and p.c == "food" and p.to == dst), "hostile town gets no food from UC")
S.rel[UC][other] = 40
p = C.road_plan("caravan", UC, {})
check(p and p.c == "food" and p.to == dst, "friend town can be served " .. tostring(p and p.to) .. "/" .. tostring(dst))
check((C.road_state().st.food_skip_hostile or 0) >= 1, "skip counted")
-- the Holy Nation feeds only its own
local hns = two_towns(HN)
if #hns >= 1 then
  for t in pairs(S.stock.towns) do setfood(t, 0.8) end
  setfood(hns[1], 2.0); setfood(dst, 0.1)
  S.rel[HN] = S.rel[HN] or {}; S.rel[HN][other] = 60
  local ph = C.road_plan("caravan", HN, {})
  check(not (ph and ph.c == "food" and ph.owner ~= HN), "Holy Nation food does not leave its towns")
  check((C.road_state().st.food_skip_closed or 0) >= 1, "closed skip counted")
end
-- a gang takes the destination's turf: the old holder's caravans stop
for t in pairs(S.stock.towns) do setfood(t, 0.8) end
setfood(src, 2.0); setfood(dst, 0.1)
S.F[other].towns[dst] = true
local KCI = rawget(_G, "KMM_C_INT")
KCI.TF.taker = function(t) if t == dst then return "gang_x" end end
p = C.road_plan("caravan", UC, {})
check(not (p and p.c == "food" and p.to == dst), "gang-held town: no food from the old holder")
check((C.road_state().st.food_skip_gang or 0) >= 1, "gang skip counted")

print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
end
local okm, em = xpcall(MAIN, debug.traceback)
if not okm then error(em, 0) end
''', "tests")
print("OK")
