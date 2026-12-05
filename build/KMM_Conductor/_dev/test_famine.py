"""Offline test FAMINE (town famine -> refugees); based on test_roads: targets and number transfer, despawn, forerunners before a raid, couriers/tribute, player grid with decay and ambush choice, all out of sight,
no point -> defer. python -I -X utf8 build/KMM_Conductor/_dev/test_roads.py -> OK."""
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
TMP = tempfile.mkdtemp(prefix="kmm_famine_").replace("\\", "/")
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
local C = KMM_Conductor
local function skeys(t) local k = {}; for x in pairs(t) do k[#k + 1] = x end; table.sort(k); return k end
C.reset()
local CFGP = C.cfg().params
CFGP.traces.first_hour_traces = 0; CFGP.traces.arrive_enabled = false; CFGP.ws_slice = 1e9; CFGP.rng_fixed = true
local FP = CFGP.famine
check(FP and FP.enabled and FP.below and FP.days and FP.cooldown and FP.max_groups, "params.famine with defaults in code")
FP.chance = 1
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
local FE = {}   -- own list: the chronicle keeps 300 entries and a busy world (tick_days 2) rotates a group out within 20 days
C.subscribe("*", function(ev) if ev.type == "famine_refugees" then FE[#FE + 1] = ev end end)
local function famine_events() return FE end
-- owner X with a town and a fed town Y of his own
local X, A, Y
for _, fid in ipairs(skeys(S.F)) do
  local f = S.F[fid]
  if f.alive and not f.player and not f.relic and not X then
    local ts = {}
    for _, t in ipairs(skeys(f.towns)) do local I = C.cfg().town_info[t]; if I and I.x then ts[#ts + 1] = t end end
    if #ts >= 2 then A, X, Y = fid, ts[1], ts[2] end
  end
end
check(X and Y, "two towns of one faction found")
-- 1) a fed world: no refugees
stock_all(1.5)
local base = #famine_events()
for i = 1, 6 do C.advance(S.last_day + 5) end
check(#famine_events() == base, "a fed world: no famine refugees")
-- 2) X starves, Y is fed: after a few days refugees from X to Y (or another fed own/friendly town)
S.stock.towns[X].lv.food = 0.1
S.town[X].pop = math.max(S.town[X].pop, S.town[X].pop0)
local pop0 = S.town[X].pop
C.advance(S.last_day + 3)   -- under F.days (6) of deficit: too early
check(#famine_events() == base, "the first tick of the deficit: too early (several days in a row are needed)")
for i = 1, 30 do   -- day by day (tick_days is 2): stop at the first group, while its walk is still in the road journal
  S.stock.towns[X].lv.food = 0.1; C.advance(S.last_day + 1)
  if #famine_events() > base then break end
end
local evs = famine_events()
check(#evs == base + 1, "a hungry town: one refugee group set (" .. (#evs - base) .. ")")
local e = evs[#evs]
check(e and e.a == A and e.town_sid == X, "the owner faction and the source are right")
local dest = e and e.to
check(dest and dest ~= X and S.F[A].towns[dest] or (dest and (S.rel[A] and (S.rel[A][S.F[A] and dest] or 0) >= 0)), "the target is an own/friendly town")
check(dest and (S.stock.towns[dest].lv.food or 0) >= 0.8, "the target is a fed town")
check(S.town[X].pop < pop0, "the source population is debited at once")
local rs = C.road_state(); local found
for id, r in pairs(rs.tr) do if r.k == "refugees" and r.from == X and r.to == dest then found = r end end
check(found ~= nil, "the ROADS refugee entry exists (Traces will take it through road_claim)")
check(e and e.text and e.text:find("Hunger"), "the chronicle text is clear")
-- 3) cooldown: the deficit goes on, no new groups from X
local n1 = #famine_events()
local d_ev = e.day
while S.last_day - d_ev < 20 do S.stock.towns[X].lv.food = 0.1; C.advance(S.last_day + 5) end
local fromX = 0; for _, ev in ipairs(famine_events()) do if ev.town_sid == X then fromX = fromX + 1 end end
check(fromX == 1, "cooldown: only one group from X within 20 days after the first (" .. fromX .. ")")
-- 4) after the cooldown a group is possible again
while S.last_day - d_ev < 45 do S.stock.towns[X].lv.food = 0.1; S.town[X].pop = S.town[X].pop0; C.advance(S.last_day + 5) end
fromX = 0; for _, ev in ipairs(famine_events()) do if ev.town_sid == X then fromX = fromX + 1 end end
check(fromX == 2, "after the cooldown a second group is possible (" .. fromX .. ")")
-- 5) switching off by a flag and an old save without S.famine
S.famine = nil; FP.enabled = false
for i = 1, 6 do S.stock.towns[X].lv.food = 0.1; C.advance(S.last_day + 5) end
check(S.famine == nil, "enabled=false: the subsystem is silent, creates no state")
FP.enabled = true
C.advance(S.last_day + 5)
check(type(S.famine) == "table", "an old save without S.famine: the state is created lazily")
print("FAMINE_RESULT " .. N .. " checks, " .. #FAILS .. " fails")
end
local ok, err = xpcall(MAIN, debug.traceback)
if not ok then print("TESTERROR " .. tostring(err)); FAILS[#FAILS + 1] = "error" end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "test")
print("OK")
