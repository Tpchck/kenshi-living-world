"""Offline test REV2 (vision revision 2026-11-12): towns (garrison on revolt/return), reactions (traitor reputation, opportunism on collapse),
the weak avoid the strong (model + KMM_Self between factions + Traces do not send columns of the lying-low and the fallen), joint raids of allies,
a raid on the player's base (waiting for the return, outcome "repelled"/"empty"), evolution (a fallen faction fields no squads).
python -I -X utf8 build/KMM_Conductor/_dev/test_rev2.py -> OK, exit code 1 on failure."""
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
TMP = tempfile.mkdtemp(prefix="kmm_rev2_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Self.lua", encoding="utf-8").read(), "KMM_Self.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.001; FIRE("GameWorld::charsUpdate", {}) end end
local C = KMM_Conductor
local P = C.cfg().params
C._set("tick_days", 1e9); C._set("first_tick_days", 1e9); C._set("first_event_after_days", 1e9)   -- no random world steps: the events are only ours
P.traces.first_hour_traces = 0; P.traces.arrive_enabled = false; P.traces.max_per_day = 1000; P.traces.column_at_gate = false   -- T-007: these checks cover the old travel path; the gate path is in test_u1_native
C.reset()
C.cfg().params.roads.scouts = false   -- ROADS: forerunners are checked in test_roads.py
local S = C.state()
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pf = C.cfg().player_faction
DAYV = 10
local function drain(k) for _ = 1, k or 4 do CLOCK = CLOCK + 100; ticks(2) end end   -- one spawn per min_gap
local function evs(ty) local n = 0; for _, e in ipairs(C.state().events) do if e.type == ty then n = n + 1 end end; return n end
local function lastev(ty) local r; for _, e in ipairs(C.state().events) do if e.type == ty then r = e end end; return r end
local function setrel(a, b, v) S.rel[a] = S.rel[a] or {}; S.rel[b] = S.rel[b] or {}; S.rel[a][b] = v; S.rel[b][a] = v; end
local function trust(a, b) return S.F[a].trust[b] or 0 end
-- platoons with a leader and a target (as in test_link15) + target accounting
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
local function mkchar(nm, fid, x, z, key, opt)
  opt = opt or {}
  local c = MKCH(nm, fid, x, z, { platoon = key, combat = opt.combat })
  local pl = PLATOON(key)
  function c:getPlatoon() return setmetatable({ me = pl }, { __index = { getIsTrader = function() return false end } }) end
  return c
end
local function setp(x, z) PCS[1] = MKCH("Nameless", pf or "player", x, z, { player = true, platoon = "player_squad" }); CHARS = { PCS[1] } end
-- factions: who has Traces templates, towns, neighbours
local cand = {}
for fid, f in pairs(S.F) do
  local e = tr.factions[fid]
  local nt = 0; for _ in pairs(f.towns) do nt = nt + 1 end
  if f.alive and not f.player and not f.relic and e and e.tiers and nt > 0 then cand[#cand + 1] = fid end
end
table.sort(cand)
check(#cand >= 5, "there are factions with Traces templates (" .. #cand .. ")")
local function town_of(fid) for t in pairs(S.F[fid].towns) do local I = C.cfg().town_info[t]; if I and I.x then return t, I.x, I.z end end end
local A, O, L, V = cand[1], cand[2], cand[3], cand[4]
local TA, AX, AZ = town_of(A)
setp(AX + 2500, AZ)
ticks(6)

-- 1) towns: a revolt returns the town to the former owner -> it gets a garrison; town_rejoined too
CLOCK = CLOCK + 5000
local g0 = (KMM_Traces.stats().by_kind.garrison or 0)
C.emit({ type = "revolt", a = A, b = O, town_sid = TA, town_name = "T" })
drain()
check((KMM_Traces.stats().by_kind.garrison or 0) == g0 + 1, "revolt: the garrison of the new owner (a) is materialised")
local gfound = false; for _, sp in ipairs(SPAWNS) do if sp.fid == A then gfound = true end end
check(gfound, "garrison is a squad of the owner faction")
CLOCK = CLOCK + 5000
C.emit({ type = "town_rejoined", a = A, town_sid = TA, town_name = "T" })
drain()
check((KMM_Traces.stats().by_kind.garrison or 0) == g0 + 2, "town_rejoined: garrison")
CLOCK = CLOCK + 5000
C.emit({ type = "revolt", b = O, town_sid = TA, town_name = "T" })   -- a free town (no a): no garrison
drain()
check((KMM_Traces.stats().by_kind.garrison or 0) == g0 + 2, "revolt without an owner (free town): no garrison")

-- 2) evolution: a fallen and a lying-low faction field no columns/squads; the lying-low one still goes to the base
CLOCK = CLOCK + 5000
local n0 = #SPAWNS
S.F[A].alive = false
KMM_Traces._enqueue({ kind = "column", fid = A, enemy = O, tx = AX, tz = AZ, why = "t" })
drain(2)
check(#SPAWNS == n0 and (KMM_Traces.stats().skipped_dead or 0) == 1, "fallen faction: no column fielded")
S.F[A].alive = true
CLOCK = CLOCK + 5000
S.F[A].low_until = S.last_day + 10
KMM_Traces._enqueue({ kind = "column", fid = A, enemy = O, tx = AX, tz = AZ, why = "t" })
drain(2)
check(#SPAWNS == n0 and (KMM_Traces.stats().skipped_low or 0) == 1, "lying-low faction: no column fielded")
check(C.low(A) == true and C.alive(A) == true, "API low/alive")
S.F[A].low_until = nil
CLOCK = CLOCK + 5000
KMM_Traces._enqueue({ kind = "column", fid = A, enemy = O, tx = AX, tz = AZ, why = "t" })
drain(2)
check(#SPAWNS > n0, "after the lull the column goes out again")

-- 3) reactions: traitor reputation
local nb
for _, e in ipairs(C.cfg().factions[A].near or {}) do if S.F[e[1]] and S.F[e[1]].alive and not S.F[e[1]].player and e[1] ~= O and e[2] <= P.bus.radius then nb = e[1]; break end end
check(nb ~= nil, "the faction has a neighbour within the bus radius")
S.F[nb].trust[A] = 0; setrel(nb, A, 0); setrel(nb, O, 30)
S.treaties[900] = { id = 900, type = "defense", a = nb, b = O, active = true, since = 0, term = 1e9 }
local t0, r0 = trust(nb, A), C.rel(nb, A)
C.emit({ type = "betrayal", a = A, b = O, treaty = "trade", text = "t" })
check(trust(nb, A) < t0, "betrayal: the neighbour loses trust in the traitor (" .. t0 .. " -> " .. trust(nb, A) .. ")")
check(C.rel(nb, A) < r0, "betrayal: the victim's ally is colder to the traitor (" .. r0 .. " -> " .. C.rel(nb, A) .. ")")
check((S.stats.rep_hits or 0) == 1, "rep_hits=1")
S.treaties[900] = nil

-- 4) reactions: collapse of a power -> opportunism of its foes
local V2 = O
local nb2
for _, e in ipairs(C.cfg().factions[V2].near or {}) do if S.F[e[1]] and S.F[e[1]].alive and not S.F[e[1]].player and e[1] ~= V and e[1] ~= V2 and e[2] <= P.bus.radius then nb2 = e[1]; break end end
check(nb2 ~= nil, "the weakened power has a neighbour")
nb = nb2
S.F[V2].strength = 10; S.F[nb].strength = 200; setrel(nb, V2, -40); S.F[nb].opp = {}
C.emit({ type = "faction_split", a = V, b = V2, text = "t" })
check(S.F[nb].opp[V2] ~= nil and S.F[nb].opp[V2] > S.last_day, "faction_split: a foe of the weakened power gets an opportunism window")
S.F[nb].opp = {}
C.emit({ type = "warlord_rose", a = V, b = V2, text = "t" })
check(S.F[nb].opp[V2] ~= nil, "warlord_rose: opportunism")
S.F[nb].opp = {}
setrel(nb, V2, 30)
C.emit({ type = "revolt", a = V, b = V2, text = "t" })
check(S.F[nb].opp[V2] == nil, "a friend of the weakened power gets no opportunism")

-- 5) the weak avoid the strong: model
do
  local W, Sg = cand[1], cand[2]
  for fid, f in pairs(S.F) do f.opp = {} ; f.wronged = nil end
  S.base = nil   -- a raid on the player's base does not disturb the choice here
  S.F[W].strength = 100; S.F[W].wealth = 10; S.F[Sg].strength = 400; S.F[W].ambition = "expansion"
  for _, e in ipairs(C.cfg().factions[W].near or {}) do setrel(W, e[1], 0); if e[1] ~= Sg and S.F[e[1]] then S.F[e[1]].wealth = 0 end end
  setrel(W, Sg, -25)
  -- neighbourhood
  local near = C.cfg().factions[W].near
  local have = false; for _, e in ipairs(near or {}) do if e[1] == Sg then have = true end end
  if not have then table.insert(near, { Sg, 1000 }) end
  local real = math.random
  math.randomseed(77)
  local function trial(n)
    local bad = 0
    for _ = 1, n do
      local a, arg = C.choose(W)
      if (a == "raid" or a == "capture" or a == "waylay") and arg == Sg then bad = bad + 1 end
    end
    return bad
  end
  local avoided = trial(400)
  check(avoided == 0, "a weak faction does not raid/capture/ambush a clearly strong one (" .. avoided .. ")")
  P.rev2.avoid_ratio = 0
  local control = trial(400)
  check(control > 0, "control (avoidance off): the same raids happen (" .. control .. ")")
  P.rev2.avoid_ratio = 0.4
  S.F[W].wronged = { [Sg] = S.last_day }
  local rev = trial(400)
  check(rev > 0, "an offender the weak one avenges is not avoided (" .. rev .. ")")
  S.F[W].wronged = nil
  -- lie low
  S.F[W].low_until = nil
  local e0 = evs("lie_low")
  C._act(W, "hide", Sg)
  check(evs("lie_low") == e0 + 1 and C.low(W), "hide: event lie_low, the faction lay low")
  C._act(W, "hide", Sg)
  check(evs("lie_low") == e0 + 1, "a repeated hide does not duplicate the event")
  S.last_day = S.last_day + 50
  check(not C.low(W), "after low_days the lull ends")
  S.last_day = S.last_day - 50
  S.F[W].low_until = nil
end

-- 6) the weak avoid the strong: KMM_Self between factions in a loaded zone
do
  local W, Sg = cand[1], cand[2]
  S.F[W].strength = 10; S.F[Sg].strength = 400
  S.F[W].mode, S.F[Sg].mode = nil, nil
  setrel(W, Sg, -60)
  setp(AX, AZ)
  local function arena(wfid, sfid)
    local w, s = {}, {}
    for i = 1, 3 do w[i] = mkchar("w" .. i, wfid, AX + 100 + i, AZ, "wsq", { combat = true }); s[i] = mkchar("s" .. i, sfid, AX + 600 + i, AZ, "ssq", { combat = true }) end
    CHARS = { PCS[1], w[1], w[2], w[3], s[1], s[2], s[3] }
  end
  arena(W, Sg)
  local r0, st0 = RUNAWAY, KMM_Self.stats().faction_avoid
  CLOCK = CLOCK + 100; ticks(4)
  check(KMM_Self.stats().faction_avoid == st0 + 1 and RUNAWAY >= r0 + 1, "Self: a weak squad fighting a strong faction retreats (runAway)")
  local r1 = RUNAWAY
  ticks(4)
  check(RUNAWAY == r1, "Self: per-squad cooldown, not driven again")
  -- equal strength: they do not flee
  S.F[W].strength = 400
  PLATOONS["wsq"], PLATOONS["ssq"] = nil, nil
  arena(W, Sg); CLOCK = CLOCK + 100
  local r2 = RUNAWAY
  ticks(4)
  check(RUNAWAY == r2, "Self: with equal faction strength nobody retreats")
  -- weak, but the enemy is not hostile: they do not flee
  S.F[W].strength = 10; setrel(W, Sg, 10)
  PLATOONS["wsq"], PLATOONS["ssq"] = nil, nil
  arena(W, Sg); CLOCK = CLOCK + 100
  local r3 = RUNAWAY
  ticks(4)
  check(RUNAWAY == r3, "Self: a neutral/friendly strong one is no reason to flee")
  CHARS = { PCS[1] }
  setrel(W, Sg, -60)
end

-- 7) joint raids of allies
do
  local A2, Lally, Tgt = cand[1], cand[3], cand[4]
  for fid, f in pairs(S.F) do f.opp = {}; f.wronged = nil; f.last_war = nil end
  for k in pairs(S.treaties) do S.treaties[k] = nil end
  S.treaties[1] = { id = 1, type = "military", a = A2, b = Lally, active = true, since = 0, term = 1e9 }
  S.F[A2].strength, S.F[Lally].strength, S.F[Tgt].strength = 100, 100, 100
  setrel(Lally, Tgt, -30); setrel(A2, Tgt, -40)
  local real = math.random
  math.random = function(n) if n then return 1 end; return 0.01 end
  local j0, w0, str0, tr0 = evs("joint_raid"), S.F[Lally].wealth, S.F[Lally].strength, trust(A2, Lally)
  C._act(A2, "raid", Tgt)
  local je = lastev("joint_raid")
  check(evs("joint_raid") == j0 + 1 and je and je.a == Lally and je.b == Tgt and je.lead == A2, "raid: an ally by a military treaty joined (joint_raid)")
  check(S.F[Lally].strength < str0, "the ally pays strength for taking part")
  check(S.F[Lally].wealth > w0, "the ally gets a share of the loot on a successful raid")
  check(trust(A2, Lally) > tr0, "trust between allies grows")
  check((S.treaties[1].last_joint or -1e9) >= S.last_day, "treaty cooldown is set")
  C._act(A2, "raid", Tgt)
  check(evs("joint_raid") == j0 + 1, "cooldown: the second raid in a row without the ally")
  -- no joining: a treaty with the target, no military one, a weak ally
  S.treaties[1].last_joint = nil
  S.treaties[2] = { id = 2, type = "nonaggression", a = Lally, b = Tgt, active = true, since = 0, term = 1e9 }
  C._act(A2, "raid", Tgt)
  check(evs("joint_raid") == j0 + 1, "an ally with a treaty with the target does not join")
  S.treaties[2] = nil
  S.treaties[1].type = "defense"
  C._act(A2, "raid", Tgt)
  check(evs("joint_raid") == j0 + 1, "a defensive pact is not an offensive one: no joining")
  S.treaties[1].type = "military"
  S.F[Lally].strength = 5
  C._act(A2, "raid", Tgt)
  check(evs("joint_raid") == j0 + 1, "a too weak ally does not join")
  S.F[Lally].strength = 100
  -- capture: joint_raid with a town, the chance grows
  local T2; for t in pairs(S.F[Tgt].towns) do T2 = t; break end
  S.F[A2].strength = 300; S.F[Tgt].strength = 100
  local c0 = evs("town_captured")
  C._act(A2, "capture", Tgt)
  local je2 = lastev("joint_raid")
  check(evs("joint_raid") == j0 + 2 and je2.town_sid ~= nil and je2.success == true, "capture: the ally joins the capture, the outcome is in the event")
  check(evs("town_captured") == c0 + 1, "the capture happened")
  -- bus: joint_raid as an attack (the victim's allies get obligations)
  math.random = real
  -- Traces: the ally's column to the target
  CLOCK = CLOCK + 5000
  setp(AX + 2500, AZ)
  S.F[Lally].alive = true
  local x1, z1 = C.fpos(Tgt)   -- the event is tied to the raid target's place
  setp((x1 or AX) + 2500, z1 or AZ)
  drain(10)   -- the events of previous steps are already handled
  local n1 = #SPAWNS
  C.emit({ type = "joint_raid", a = Lally, b = Tgt, lead = A2, text = "t" })
  drain(6)
  local got = false; for i = n1 + 1, #SPAWNS do if SPAWNS[i].fid == Lally then got = true end end
  check(got, "joint_raid: the ally's column materialises separately from the leader")
end

-- 8) a raid on the player's base: waits for the return, outcome "repelled" / "empty"
do
  for k in pairs(S.treaties) do S.treaties[k] = nil end
  local R = cand[2]
  local bx, bz = 500, 500   -- the PLATOON stub puts the player's squad home at (500,500): base_track writes the base itself
  setp(bx + 30000, bz); ticks(2); CLOCK = CLOCK + 100; ticks(40)   -- the base is known, the trace queue is empty
  drain(8)
  C.set_base(bx, bz, 100, 10)
  S.base.last_raid = nil
  S.F[R].strength = 120
  local f0 = S.F[R].wealth
  setp(bx + 30000, bz)   -- the player is far from the base
  CLOCK = CLOCK + 5000; ticks(2)
  local n0 = #SPAWNS
  local NN0 = KMM_Traces.native() or {}; NP0 = (NN0.persist or 0) + (NN0.persist_fail or 0)
  C.emit({ type = "base_raid", a = R, b = pf, why = "greed", day = S.last_day, text = "t" })
  drain(2)
  check(#SPAWNS == n0, "the player is not at the base: raiders do not spawn (they wait)")
  local function nbr() local n = 0; for _, j in ipairs(KMM_Traces.queue()) do if j.kind == "base_raid" then n = n + 1 end end; return n end
  check(nbr() == 1, "the raid waits in the queue")
  CLOCK = CLOCK + 5000
  ticks(3)
  check(#SPAWNS == n0, "waiting goes on")
  -- the player returned to the base
  setp(bx + 1000, bz)
  CLOCK = CLOCK + 5000
  drain(2)
  check(#SPAWNS == n0 + 2 and SPAWNS[#SPAWNS].fid == R, "the player is at the base: two raider squads")
  check(TARGETS[#SPAWNS] and TARGETS[#SPAWNS]:toString() == "h_Nameless", "raiders go for the player's character")
  local NN = KMM_Traces.native() or {}
  check((NN.persist or 0) + (NN.persist_fail or 0) - NP0 == 2, "review 2 R6: the fallback raid asks the engine for persistent squads (module pool), not temporary")
  local ux, uz = SPAWNS[#SPAWNS].x, SPAWNS[#SPAWNS].z
  check(math.sqrt((ux - (bx + 1000)) ^ 2 + (uz - bz) ^ 2) >= 3500 - 1, "raiders out of the player's sight (>= 3500)")
  -- the raiders were beaten
  local k1, k2 = "sq" .. (#SPAWNS - 2), "sq" .. (#SPAWNS - 1)
  local r1 = mkchar("rd1", R, ux, uz, k1); local r2 = mkchar("rd2", R, ux + 50, uz, k2)
  CHARS = { PCS[1], r1, r2 }
  CLOCK = CLOCK + 10; ticks(6)
  check(evs("base_raid_repelled") == 0, "while the raiders live, there is no outcome")
  local str0 = S.F[R].strength
  r1.dead = true; r2.dead = true
  ticks(7)
  check(evs("base_raid_repelled") == 1, "raiders dead, base alive: base_raid_repelled")
  check(S.F[R].strength < str0, "the raider loses strength")
  check((S.base.def_bonus or 0) > 0, "the base defence gets a bonus for a repelled raid")
  -- the bonus affects the greed motive: higher defence
  -- "empty": the player never returned within hold_days
  CHARS = { PCS[1] }
  S.base.last_raid = nil
  setp(bx + 30000, bz)
  CLOCK = CLOCK + 5000; ticks(2)
  local n1 = #SPAWNS
  local w1 = S.F[R].wealth
  C.emit({ type = "base_raid", a = R, b = pf, why = "need", day = S.last_day, text = "t" })
  ticks(3)
  check(nbr() == 1 and #SPAWNS == n1, "the second raid waits")
  DAYV = DAYV + 12
  CLOCK = CLOCK + 5000; ticks(3)
  check(evs("base_raid_unattended") == 1 and #SPAWNS == n1 and nbr() == 0, "not awaited: base_raid_unattended, no spawn")
  check(S.F[R].wealth > w1, "raiders carry off loot in the abstract")
  check((S.stats.base_unattended or 0) == 1 and (S.stats.base_repelled or 0) == 1, "base statistics")
  -- the raider is unknown to the base: the API does not fall
  check(C.base_result("repelled", "no_such_fid") == false, "base_result with an unknown faction does not fall")
end

print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
