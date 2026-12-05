"""Offline test KMM_Predators: a nest on a hot stretch, caravan losses, patrol, clearing, limits, materialisation. python -I -X utf8 build/KMM_Conductor/_dev/test_predators.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_predators_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261116)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Predators.lua", encoding="utf-8").read(), "KMM_Predators.lua")
run('KMM_Predators.P.sdir = "%s/"' % TMP, "sdir")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
C.advance(10); C.advance(16); DAYV = 16
local S = C.state()
local P = KMM_Predators.P
P.daily_chance = 1; P.tick_gap = 0
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false; TP.bounty = { enabled = false }
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pf = C.cfg().player_faction
-- a pair of towns of one owner + a bandit
local tl = C.towns()
local A, B
for _, a in ipairs(tl) do if a.owner and a.x and a.owner ~= pf and not A then
  for _, b in ipairs(tl) do if b.sid ~= a.sid and b.x and math.abs(b.x - a.x) + math.abs(b.z - a.z) < 60000 and math.abs(b.x - a.x) + math.abs(b.z - a.z) > 8000 then A, B = a, b; break end end
end end
check(A and B, "a pair of towns")
local bandit
for fid, c in pairs(C.cfg().factions) do if c.arch == "bandit" and tr.factions[fid] and C.alive(fid) and C.fpos(fid) and fid ~= A.owner then bandit = fid; break end end
check(bandit, "bandit faction")
S.rel[bandit] = S.rel[bandit] or {}; S.rel[bandit][A.owner] = -60
local ox, oz = C.fpos(bandit)
-- player far away: the simulation is purely remote
PCS = {}; CHARS = {}
local ch = MKCH("PC1", pf or "player", ox + 9e6, oz + 9e6, { player = true, platoon = "player_squad" })
PCS[1] = ch; CHARS[1] = ch
local function inject(n)
  local r = C.road_state()
  for i = 1, n do r.tr[9000 + r.nid] = { k = "caravan", f = A.owner, from = A.sid, to = B.sid, c = "metal", n = 10, d0 = S.last_day, eta = S.last_day + 400, id = 9000 + r.nid }; r.nid = r.nid + 1 end
end
local function pump(n) for i = 1, n do CLOCK = CLOCK + 80; DAYV = DAYV + 0.0001; FIRE("GameWorld::charsUpdate", {}) end end
local function setday(d) DAYV = d; S.last_day = d; pump(1) end
setday(17); inject(6)
local e = KMM_Predators.slot()
check(e == nil or next(e.nests) == nil, "slot: no nest before day 18")
setday(18)
e = KMM_Predators.slot()
local nn = 0; for _ in pairs(e.nests) do nn = nn + 1 end
check(nn == 1, "a nest appeared: " .. nn)
local k, nest = next(e.nests)
check(nest and C.cfg().factions[nest.fid].arch == 'bandit' and nest.owner, "faction/owner")
-- losses
local before = 0; for _ in pairs(C.road_state().tr) do before = before + 1 end
P.loss_base = 1; P.loss_cap = 1
setday(19)
local after = 0; for _ in pairs(C.road_state().tr) do after = after + 1 end
check(after < before and (e.stat.caravans_lost or 0) > 0, "caravans lost " .. before .. "->" .. after)
check(#C.loot_of(nest.fid) > 0, "bandit loot")
-- rumour/chronicle
local ev = {}
for _, x in ipairs(S.events) do ev[x.type] = (ev[x.type] or 0) + 1 end
check(ev.predator_nest == 1 and ev.predator_raid and ev.predator_raid >= 1, "nest/raid events")
-- visibility: player nearby
ch = MKCH('PC1', pf or 'player', nest.x + 300, nest.z, { player = true, platoon = 'player_squad' }); PCS[1] = ch; CHARS[1] = ch
local n0 = #SPAWNS
pump(30)
check((KMM_Traces.stats().by_tag or {}).predator_ambush >= 1, "an ambush was requested and spawned: " .. tostring((KMM_Traces.stats().by_tag or {}).predator_ambush))
check(#SPAWNS > n0, "squads in SPAWNS")
-- patrol and clearing
local kcool = nil
for d = 20, 45 do setday(d); if not e.nests[k] and kcool == nil then kcool = (e.cool[k] or -1) > S.last_day end; if next(e.nests) == nil then break end end
check(next(e.nests) == nil, "the nest disappeared")
check((e.stat.cleared or 0) + (e.stat.moved_on or 0) >= 1, "clearing or leaving")
ev = {}; for _, x in ipairs(S.events) do ev[x.type] = (ev[x.type] or 0) + 1 end
check((ev.predator_patrol or 0) >= 1 and (ev.predator_cleared or 0) >= 1, "patrol+cleared events: " .. tostring(ev.predator_patrol) .. "/" .. tostring(ev.predator_cleared))
check(kcool == true, "the stretch cools down (at the moment the nest disappears)")
-- limits: <=6, <=1 per stretch
P.loss_base = 0.15; P.loss_cap = 0.6; e.cool = {}
for d = 46, 80 do setday(d); inject(3); local c = 0; for _ in pairs(e.nests) do c = c + 1 end; check(c <= 6, "limit 6"); end
-- state size
local function sz(t, d) d = d or 0; if d > 6 then return 0 end local n = 0; for k, v in pairs(t) do n = n + #tostring(k) + (type(v) == "table" and sz(v, d + 1) or #tostring(v)) end; return n end
check(sz(e) < 20000, "size < 20KB: " .. sz(e))
-- addOrder crash guard
local PD = KMM_Predators.P; PD.sdir = "TMPDIR/"
TaskType = { HOLD_POSITION = 30, PATROL_TOWN = 36 }
local CALLS, LOCKSEEN = {}, false
local function mkpl() local ldr = { addOrder = function(self, d, tt, sub, sh, cl, loc) CALLS[#CALLS + 1] = { tt = tt, cl = cl, x = loc.x, z = loc.z }
  local f = io.open(PD.sdir .. "probe_addOrder.lock", "r"); if f then LOCKSEEN = true; f:close() end end }
  return { getSquadLeader = function() return ldr end } end
check(KMM_Predators.order_squad({ mkpl(), mkpl() }, 10, 20, "hold") == 2, "order hold x2")
check(CALLS[1].tt == 30 and CALLS[1].x == 10 and CALLS[1].z == 20 and CALLS[1].cl == true, "HOLD_POSITION called with a point")
check(LOCKSEEN, "the lock exists during the call")
check(io.open(PD.sdir .. "probe_addOrder.lock", "r") == nil, "the lock is removed after success")
KMM_Predators.order_squad({ mkpl() }, 1, 2, "patrol"); check(CALLS[3].tt == 36, "PATROL_TOWN")
check(not KMM_Predators.disabled(), "not disabled")
-- simulation of a crashed session: a lock exists at start -> the method is disabled, .off is created, the call is not made
local fh = io.open(PD.sdir .. "probe_addOrder.lock", "w"); fh:write("x"); fh:close()
local Pnew = assert(loadfile("PREDPATH"))()
KMM_Predators.P.sdir = PD.sdir
local before = #CALLS
check(KMM_Predators.order_squad({ mkpl() }, 1, 2, "hold") == 0 and #CALLS == before, "after a crashed session addOrder is not called")
check(io.open(PD.sdir .. "probe_addOrder.off", "r") ~= nil, ".off created")
check(io.open(PD.sdir .. "probe_addOrder.lock", "r") == nil, "lock removed")
KMM_Predators.P.sdir = PD.sdir
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP).replace("PREDPATH", (B + "/KMM_Predators.lua").replace("\\", "/")), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
