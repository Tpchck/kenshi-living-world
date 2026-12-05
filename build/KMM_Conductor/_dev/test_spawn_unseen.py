"""Offline test: spawn only out of sight (Traces all kinds, ambush wait/track, no point -> no spawn). python -I -X utf8 build/KMM_Conductor/_dev/test_spawn_unseen.py -> OK."""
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
TMP = tempfile.mkdtemp(prefix="kmm_unseen_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
run("math.randomseed(20261112)", "seed")   # determinism: without a seed the test occasionally failed
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.001; FIRE("GameWorld::charsUpdate", {}) end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
C.cfg().params.roads.scouts = false   -- ROADS: forerunners are checked in test_roads.py
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false   -- the queue does not crowd out kinds (GOALS events), arrive is outside the test
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pf = C.cfg().player_faction
TARGETS = {}
local gw0 = getGameWorld
function getGameWorld()
  local g = gw0(); local orig = g.theFactory.createRandomSquad
  g.theFactory.createRandomSquad = function(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, mult, sqt, rf)
    orig(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, mult, sqt, rf)
    local n = #SPAWNS; TARGETS[n] = target
    local pl = PLATOON("sq" .. n, gd and gd.stringID)
    pl.leader = { getHandle = function() return "lead" .. n end }
    return pl
  end
  return g
end
local T, TX, TZ, B, A
local function sorted(t) local k = {}; for x in pairs(t) do k[#k + 1] = x end; table.sort(k); return k end   -- the choice does not depend on the pairs order
local FK = sorted(C.state().F)
-- victim B: it has a ruined caravan template (tr.caravans; the caravan trace spawns it) and a live caravan (the visible vcaravan)
for _, sid in ipairs(sorted(C.cfg().town_info)) do
  local I = C.cfg().town_info[sid]
  for _, fid in ipairs(FK) do
    local f = C.state().F[fid]
    if not T and f.alive and f.towns[sid] and tr.caravans[fid] and tr.live_caravans[fid] and tr.factions[fid] and tr.factions[fid].refugees and tr.factions[fid].tiers and next(tr.factions[fid].tiers) and I.x and not f.player then T, TX, TZ, B = sid, I.x, I.z, fid end
  end
  if T then break end
end
for _, fid in ipairs(FK) do local f = C.state().F[fid]; if not A and f.alive and not f.player and fid ~= B and tr.factions[fid] and tr.factions[fid].tiers and next(tr.factions[fid].tiers) then A = fid end end   -- empty tiers (Fogmen) = {} is truthy in Lua: such a robber fields no squads
check(T and A and B, "a town, a victim and a robber were found")
local function setpcs(list)
  PCS = {}; CHARS = {}
  for i, p in ipairs(list) do PCS[i] = MKCH("PC" .. i, pf or "player", p[1], p[2], { player = true, platoon = "player_squad" }); CHARS[i] = PCS[i] end
end
local function far_ok(from)   -- all spawns from index from: >= 3500 from every player character, <= 6000 from the nearest
  local worst, wmax = 1e9, 0
  for i = from, #SPAWNS do
    local s = SPAWNS[i]; local near = 1e9
    for _, p in ipairs(PCS) do
      local pos = p:getPosition(); local d = math.sqrt((s.x - pos.x) ^ 2 + (s.z - pos.z) ^ 2)
      if d < worst then worst = d end
      if d < near then near = d end
    end
    if near > wmax then wmax = near end
  end
  return worst >= 3500 and wmax <= 6000, worst, wmax
end
setpcs({ { TX + 2500, TZ }, { TX - 1000, TZ + 3000 } })
ticks(5)

-- 1) all trace kinds (the queue) and visible events: not closer than 3500 to any character
C.cfg().params.traces.base_near = 1e9   -- REV2: a raid on the base waits for the player at the base (see test_rev2); only the spawn point is checked here
C.cfg().params.traces.column_at_gate = false   -- T-007: this test covers the player-ring spawn point of every kind; the gate path is in test_u1_native
local s0 = #SPAWNS
local kinds = { { kind = "refugees", fid = A }, { kind = "column", fid = A, enemy = B, tx = TX, tz = TZ }, { kind = "band", fid = A, n = 2 },
                { kind = "garrison", fid = A, tx = TX, tz = TZ }, { kind = "base_raid", fid = A, enemy = "player" }, { kind = "caravan", fid = B } }
if tr.daemons and tr.daemons.faction and #(tr.daemons.squads or {}) > 0 then kinds[#kinds + 1] = { kind = "daemons", fid = tr.daemons.faction } end
for round = 1, 3 do
  for _, j in ipairs(kinds) do
    local jj = {}; for k, v in pairs(j) do jj[k] = v end; jj.ev = round; jj.mine = true
    KMM_Traces._enqueue(jj)
    local q = KMM_Traces.queue(); for i = #q, 1, -1 do if not q[i].mine then table.remove(q, i) end end   -- world events (columns, couriers) do not crowd out the kinds under test
    DAYV = DAYV + 1; CLOCK = CLOCK + 100; ticks(2)
  end
end
for _ = 1, 40 do
  local q = KMM_Traces.queue(); for i = #q, 1, -1 do if not q[i].mine then table.remove(q, i) end end
  if #q == 0 then break end; DAYV = DAYV + 1; CLOCK = CLOCK + 100; ticks(2)
end   -- drain the queue: the task order depends on table addresses (pairs), kinds must not get lost
check(#SPAWNS - s0 >= #kinds, "traces of all kinds spawn (" .. (#SPAWNS - s0) .. ")")
local ok1, w1, m1 = far_ok(s0 + 1)
check(ok1, string.format("traces: all >= 3500 and <= 6000 (min %.0f, max %.0f)", w1, m1))
local bk = KMM_Traces.stats().by_kind
check(bk.base_raid and bk.band and bk.refugees and bk.column and bk.garrison and bk.caravan, "all kinds counted: " .. (function() local o = "" for k, v in pairs(bk) do o = o .. k .. "=" .. v .. " " end local st = KMM_Traces.stats(); return o .. "dis=" .. tostring(next(KMM_Traces.disabled())) .. " sdead=" .. tostring(st.skipped_dead) .. " slow=" .. tostring(st.skipped_low) .. " Q=" .. (function() local o = "" for _, j in ipairs(KMM_Traces.queue()) do o = o .. j.kind .. ":" .. tostring(j.fid == A) .. ":" .. tostring(j.tries) .. "," end return o end)() .. " A=" .. tostring(A) end)())
local br; for i = s0 + 1, #SPAWNS do if TARGETS[i] ~= nil then br = i end end
check(br ~= nil, "base_raid targets the player")

local VK = { { "trade_for", { cat = "food" } }, { "refugees", { n = 4, why = "x" } }, { "relic_salvage", {} }, { "smuggle_run", { cat = "x" } } }
for k = 1, 3 do
  for n, v in ipairs(VK) do
    local s1 = #SPAWNS
    local ev = { type = v[1], a = B, town_sid = T, town_name = "T" .. k .. n }
    for kk, vv in pairs(v[2]) do ev[kk] = vv end
    if v[1] == "trade_for" then ev.b = B end
    CLOCK = CLOCK + 2000; C.emit(ev); for _ = 1, 60 do CLOCK = CLOCK + 100; ticks(1) end
    if #SPAWNS > s1 then local ok, w = far_ok(s1 + 1); check(ok, string.format("visible %s: >= 3500 (min %.0f)", v[1], w)) end
  end
end
local dd = ""; for k, v in pairs(KMM_Traces.disabled()) do dd = dd .. k .. "," end
local vb = "dis=" .. dd .. " "; for k, v in pairs(bk) do vb = vb .. k .. "=" .. v .. " " end
check((bk.vcaravan or 0) >= 1 and (bk.vrefugees or 0) >= 1, "visible events spawn out of sight: " .. vb)

-- 2) no valid point -> no spawn (and no closer one), the task stays
TP.unseen_max = 3400
local s2 = #SPAWNS
local function only_mine() local q = KMM_Traces.queue(); for i = #q, 1, -1 do if not q[i].mine then table.remove(q, i) end end end
only_mine()
KMM_Traces._enqueue({ kind = "band", fid = A, n = 2, ev = 777, mine = true })
for i = 1, 5 do CLOCK = CLOCK + 100; DAYV = DAYV + 1; only_mine(); ticks(3) end
check(#SPAWNS == s2, "no valid point: no spawn (" .. (#SPAWNS - s2) .. ")")
check(#KMM_Traces.queue() >= 1, "the task stays in the queue (retry later)")
TP.unseen_max = 6000
CLOCK = CLOCK + 5000; DAYV = DAYV + 5; only_mine(); ticks(3)
check(#SPAWNS > s2, "a point appeared: the spawn happened after the retry" .. (function() if #SPAWNS > s2 then return "" end; local o = " Q="; for _, j in ipairs(KMM_Traces.queue()) do o = o .. tostring(j.kind) .. ":" .. tostring(j.at and j.at - CLOCK) .. ":" .. tostring(j.tries) .. "," end; local nn = KMM_Traces.native(); return o .. " nat=" .. tostring(nn and nn.live) end)())
local ok2, w2 = far_ok(s2 + 1); check(ok2, "after the retry also >= 3500")

-- 3) ambush. World: the victim has a town T and a far point D; mode wait if the route has a valid point
local function world(towns)
  C.reset(); DAYV = 10; C.state().last_day = 10; C.state().F[B].towns = towns
  local am, aq = KMM_Traces.ambush(); for k in pairs(am) do am[k] = nil end; for i = #aq, 1, -1 do aq[i] = nil end
  for _ = 1, 40 do CLOCK = CLOCK + 100; ticks(1) end   -- the trace queue is drained, the spawn pause passes
  CLOCK = CLOCK + 5000
  local st = C.stock_state(); st.towns = {}
  local s = { q = {}, tn = {}, lv = {} }
  for _, c in ipairs({ "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }) do s.q[c] = 200; s.tn[c] = 100; s.lv[c] = 2 end
  st.towns[T] = s
end
local function force_waylay()
  local p0 = C.ambush_pending()
  for seed = 1, 300 do
    math.randomseed(seed); C.state().F[A].last_waylay = nil
    C._waylay(A, B)
    if C.ambush_pending() > p0 then return seed end
  end
end
C.cfg().town_info.fakeD = { x = TX + 9000, z = TZ, name = "Dest" }
world({ [T] = true, fakeD = true })
setpcs({ { TX + 4000, TZ + 4200 } }); ticks(1)
local s3 = #SPAWNS
check(force_waylay() ~= nil, "ambush decided (wait)")
ticks(3)
local _, aq0 = KMM_Traces.ambush()
check(#SPAWNS == s3 + 2, "wait: the pair spawns (" .. (#SPAWNS - s3) .. ") AQ=" .. #aq0 .. " pend=" .. C.ambush_pending() .. " dis=" .. tostring(next(KMM_Traces.disabled())))
if #SPAWNS ~= s3 + 2 then print(table.concat(FAILS, " | ")); error("stop") end
local am = KMM_Traces.ambush(); local id, e = next(am)
check(e and e.mode == "wait", "mode wait: the ambush is ahead on the route")
check(TARGETS[s3 + 2] == nil or not tostring(TARGETS[s3 + 2]):find("^lead"), "wait: the robbers stand (no target; a null hand is allowed)")
check(SPAWNS[s3 + 1].fid == B and SPAWNS[s3 + 2].fid == A, "the caravan first, then the robbers")
local okw, ww = far_ok(s3 + 1); check(okw, string.format("wait: both >= 3500 (min %.0f)", ww))
check(math.abs(SPAWNS[s3 + 2].z - TZ) < 1 and SPAWNS[s3 + 2].x > TX + 2000 and SPAWNS[s3 + 2].x < TX + 7000, "the robbers are on the T-D route")
check(SPAWNS[s3 + 1].x < SPAWNS[s3 + 2].x and math.abs(SPAWNS[s3 + 1].z - TZ) < 1, "the caravan starts behind the ambush point, on the same route")
world({ [T] = true })   -- no second point: tracking
setpcs({ { TX + 4000, TZ + 4200 } }); ticks(1)
local s4 = #SPAWNS
check(force_waylay() ~= nil, "ambush decided (track)")
ticks(3)
check(#SPAWNS == s4 + 2, "track: the pair spawns")
am = KMM_Traces.ambush(); id, e = next(am)
check(e and e.mode == "track", "mode track: tracking")
check(TARGETS[s4 + 2] == "lead" .. (s4 + 1), "track: the robbers' target is the caravan leader")
local okt, wt = far_ok(s4 + 1); check(okt, string.format("track: both >= 3500 (min %.0f)", wt))

-- no valid point -> the ambush does not spawn
world({ [T] = true, fakeD = true })
setpcs({ { TX + 4000, TZ + 4200 } }); ticks(1)
TP.unseen_max = 3400
local s5 = #SPAWNS
force_waylay(); ticks(5)
check(#SPAWNS == s5, "ambush: no valid point, no spawn")
TP.unseen_max = 6000

print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
