"""Offline test: bounty -> hunters (reward present -> job after cooldown, none -> no job, limit, self-disable). python -I -X utf8 build/KMM_Conductor/_dev/test_bounty.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_bounty_").replace("\\", "/")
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
local REW = {}   -- fid -> amount
ch.crimes = {
  _getHighestBountyFaction = function(self) local bf, ba; for f, a in pairs(REW) do if not ba or a > ba then bf, ba = f, a end end; return bf and FAC(bf) end,
  getActualBounty = function(self, fo) return REW[fo:getData().stringID] or 0 end,
}
PCS[1] = ch; CHARS[1] = ch
TP.bounty = { chance = 1.0, check_hours = 1, cooldown_hours = 10, threshold = 5000, max_active = 2 }
local T = KMM_Traces
local function adv(h) DAYV = DAYV + h / 24; C.state().last_day = (C.state().last_day or 0) + h / 24 end
local function pump(n) for i = 1, n do CLOCK = CLOCK + 1; FIRE("GameWorld::charsUpdate", {}) end end
local function count() local n = 0; for _, j in ipairs(T.queue()) do if j.kind == "bounty_hunt" then n = n + 1 end end; return n end
local function step() adv(2); CLOCK = CLOCK + 25; T.bounty().last_chk = nil; T.bounty().step() end
pump(3)
-- 1. no rewards -> no work
for i = 1, 3 do adv(2); T.bounty().step() end
check(count() == 0 and T.stats().by_kind.bounty_hunt == nil, "no reward, no hunters")
-- 2. reward below the threshold
REW[F] = 1000; adv(2); T.bounty().step(); check(count() == 0, "below the threshold: none")
-- 3. a reward exists -> job
REW[F] = 30000; adv(2); T.bounty().step(); check(count() == 1, "reward -> job")
check(T.bounty().tier(30000) == 3 and T.bounty().tier(100) == 1 and T.bounty().tier(90000) == 4, "tiers by reward")
-- 4. cooldown
adv(2); T.bounty().step(); check(count() == 1, "cooldown holds")
-- 5. after the cooldown, but the limit (jobs in the queue + active)
adv(12); T.bounty().step(); check(count() == 2, "after the cooldown a second job")
adv(12); T.bounty().step(); check(count() == 2, "limit max_active")
-- 6. execution: spawn + emit
local n0 = #SPAWNS
local evs0 = #C.state().events
for i = 1, 200 do if count() == 0 then break end; CLOCK = CLOCK + 80; DAYV = DAYV + 0.0001; pump(1) end
check(#SPAWNS > n0, "hunters spawned")
local found = false
for _, ev in ipairs(C.state().events) do if ev.type == "bounty_hunters" and ev.fid == F then found = true end end
check(found, "chronicle bounty_hunters")
-- 6b. T-010 (1): a living hunter squad (vanilla row) near the player -> Traces adds no hunt of its own
do
  local hc = MKCH("VanillaHunter", F, 1500, 1500, { platoon = "p_vh" })
  local pl0 = hc:getPlatoon().me
  pl0.squadTemplate = { stringID = "5337-gamedata.base" }   -- the vanilla bounty hunters row; its package is a generic one
  function pl0:getBlackboard() return { getCurrentAIPackageName = function() return "hang out in a bar" end } end
  CHARS[#CHARS + 1] = hc
  T.bounty().last_chk = nil; T.bounty().last_hunt = nil; T.bounty().act = {}
  for i = #T.queue(), 1, -1 do if T.queue()[i].kind == "bounty_hunt" then table.remove(T.queue(), i) end end
  local sk0 = T.stats().hunters_near_skip or 0
  adv(30); CLOCK = CLOCK + 60; T.bounty().step()
  check((T.stats().hunters_near_skip or 0) == sk0 + 1 and count() == 0, "living hunters near -> no Traces hunt")
  CHARS[#CHARS] = nil
end
-- 6c. T-010 review: dead hunter corpse near the player does NOT suppress Traces hunts
do
  local hc = MKCH("DeadHunter", F, 1500, 1500, { platoon = "p_dh" })
  hc:declareDead()
  local pl0 = hc:getPlatoon().me
  pl0.squadTemplate = { stringID = "5337-gamedata.base" }
  CHARS[#CHARS + 1] = hc
  T.bounty().last_chk = nil; T.bounty().last_hunt = nil; T.bounty().act = {}
  for i = #T.queue(), 1, -1 do if T.queue()[i].kind == "bounty_hunt" then table.remove(T.queue(), i) end end
  adv(30); CLOCK = CLOCK + 60; T.bounty().step()
  check(count() == 1, "dead hunter near does NOT suppress hunt")
  check(T.bounty().living_near() == 0, "BNT.living_near returns 0 for dead hunters")
  CHARS[#CHARS] = nil
  for i = #T.queue(), 1, -1 do if T.queue()[i].kind == "bounty_hunt" then table.remove(T.queue(), i) end end
end
-- 6d. T-010 review: Nemesis hunter text: first hunt has no 'again', subsequent hunt has 'again'
do
  local NM = rawget(_G, "KMM_Nemesis")
  if NM and NM.on_hunt then
    local dummy_leader = { setName = function() end }
    local dummy_pl = { getSquadLeader = function() return dummy_leader end }
    local r1 = NM.on_hunt(dummy_pl, F, F, 10000)
    check(r1 and not r1.text:find("again", 1, true), "first hunt does not say again")
    local r2 = NM.on_hunt(dummy_pl, F, F, 10000)
    check(r2 and r2.text:find("again", 1, true), "second hunt says again")
  end
end
-- 7. self-disable on an API error
ch.crimes = { _getHighestBountyFaction = function() error("boom") end }
T.bounty().last_hunt = nil; T.bounty().act = {}
for i = 1, 3 do adv(2); T.bounty().step() end
check(not T.disabled().bounty, "a read error is absorbed by pcall on the character")
ch.crimes = nil
check(next(T.bounty().read()) == nil, "no crimes -> empty")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
''', "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
