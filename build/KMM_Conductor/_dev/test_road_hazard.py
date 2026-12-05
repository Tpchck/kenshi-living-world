"""Offline test: road hazard memory (wait, escort after losses) and assassin orders. python -I -X utf8 build/KMM_Conductor/_dev/test_road_hazard.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_hazard_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pf = C.cfg().player_faction
local F
for fid, f in pairs(C.state().F) do if f.alive and not f.player and fid ~= pf and tr.factions[fid] and tr.factions[fid].tiers and next(tr.factions[fid].tiers) then F = fid; break end end
check(F, "faction found")
PCS = {}; CHARS = {}
local ch = MKCH("PC1", pf or "player", 1000, 1000, { player = true, platoon = "player_squad" })
ch.crimes = { _getHighestBountyFaction = function() return nil end, getActualBounty = function() return 0 end }
PCS[1] = ch; CHARS[1] = ch
local T = KMM_Traces
local R = T.road()
local function adv(h) DAYV = DAYV + h / 24; C.state().last_day = (C.state().last_day or 0) + h / 24 end
local function pump(n) for i = 1, n do CLOCK = CLOCK + 1; FIRE("GameWorld::charsUpdate", {}) end end
pump(3)
-- hazard memory and gate
local to, I
for k, v in pairs(C.cfg().town_info or {}) do if v.x then to, I = k, v; break end end
check(to ~= nil, "a town with a position")
local plan = { to = to }
local sx, sz = I.x - 20000, I.z
check(R.gate("caravan", F, sx, sz, plan, {}) == "go", "no hazard: go")
R.add(I.x - 10000, I.z, 2, "test"); R.add(I.x - 10000, I.z, 2, "test")
local job = {}
check(R.gate("caravan", F, sx, sz, plan, job) == "wait" and job.hz == 1, "closed road: wait")
job.hz = 2
check(R.gate("caravan", F, sx, sz, plan, job) == "escort", "after the waits: escort")
check(R.gate("caravan", F, sx, sz + 30000, plan, {}) == "go", "a road far from the cell is open")
adv(24 * 7)
check(R.gate("caravan", F, sx, sz, plan, {}) == "go", "old cells are dropped")
R.loss(F, 90000, 90000); R.loss(F, 70000, 70000)
check(R.losses(F) == 2 and R.gate("caravan", F, sx, sz, plan, {}) == "escort", "two losses: escort")
-- assassin orders
TP.assassin = { chance = 1.0, check_hours = 0 }
R.ASN.on_ev({ type = "leader_killed", by_player = true, b = F, leader_name = "X" })
check(#C.state().ext.traces_road.asn == 1, "order from a leader killed by the player")
R.ASN.last_chk = nil; R.ASN.step()
local n = 0; for _, j in ipairs(T.queue()) do if j.kind == "assassin" and j.target == "player" then n = n + 1 end end
check(n == 1, "assassin job queued")
local n0 = #SPAWNS
for i = 1, 200 do local q = 0; for _, j in ipairs(T.queue()) do if j.kind == "assassin" then q = q + 1 end end; if q == 0 then break end; CLOCK = CLOCK + 80; DAYV = DAYV + 0.0001; pump(1) end
check(#SPAWNS > n0 and (T.stats().assassin or 0) == 1, "assassin squad spawned")
check(C.state().ext.traces_road.asn[1].n == 1, "order counts the send")
-- assassin outcome: followed by platoon key; wiped, killed (target by name), gave up
local function evs(res) local n = 0; for _, e in ipairs(C.state().events) do if e.type == "assassin_done" and e.result == res then n = n + 1 end end; return n end
local function rec(key, dead) return { pkey = key, fid = F, dead = dead, x = 10, z = 10, ch = MKCH("A" .. key .. tostring(dead), F, 10, 10, {}) } end
local function snapOf(list) return { list = list, by_pkey = {} } end
R.ASN.live = {}
R.ASN.follow_add("K1", F, { why = "bounty", target = "player" }, "NoSuchName", 10, 10)
CLOCK = CLOCK + 10; R.ASN.follow(snapOf({ rec("K1", false) }))
check(#R.ASN.live == 1 and R.ASN.live[1].seen, "followed squad seen alive")
CLOCK = CLOCK + 10; R.ASN.follow(snapOf({ rec("K1", true) }))
check(evs("wiped") == 1 and #R.ASN.live == 0, "all assassins dead: wiped, once")
R.ASN.follow_add("K2", F, { why = "avenge", target = "player" }, ch:getName(), 10, 10)
CLOCK = CLOCK + 10; R.ASN.follow(snapOf({ rec("K2", false) }))
ch.isDead = function() return true end
CLOCK = CLOCK + 10; R.ASN.follow(snapOf({ rec("K2", false) }))
local killed; for _, e in ipairs(C.state().events) do if e.type == "assassin_done" and e.result == "killed" then killed = e end end
check(killed and killed.leader_name == nil, "target dead by the character: killed, player target unnamed")
ch.isDead = function() return false end
R.ASN.follow_add("K3", F, { why = "bounty", target = "player" }, "Nobody", 10, 10)
CLOCK = CLOCK + 10; R.ASN.follow(snapOf({ rec("K3", false) }))
CLOCK = CLOCK + 2000; R.ASN.follow(snapOf({ rec("K3", false) }))
check(evs("gave_up") == 1, "time limit: gave up")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
''', "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
