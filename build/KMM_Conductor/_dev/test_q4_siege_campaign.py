"""Offline test Q4: KMM_Siege on the native engine campaign (FactionWarMgr:triggerCampaign + CampaignInstance.currentPhase).
python -I -X utf8 build/KMM_Conductor/_dev/test_q4_siege_campaign.py -> OK N."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_q4_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Siege.lua", encoding="utf-8").read(), "KMM_Siege.lua")
TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, SG, T = KMM_Conductor, KMM_Siege, KMM_Traces
C.reset()
local P = C.cfg().params
local TP = P.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false; TP.bounty = { enabled = false }
P.campaign.sdir = "TMPDIR/"
P.campaign.p_raid, P.campaign.p_capture = 0, 0          -- the conductor itself is not run in the campaign test
C._set("first_event_after_days", 1e9)   -- T-015: big events (from day 2, every 15) do not touch the siege towns of this test
C._set("first_tick_days", nil)   -- T-015: world steps on multiples of tick_days, as the siege windows below (day 24..27) assume
SG.cfg.log = "TMPDIR/siege.log"; SG.cfg.native_alarm = false
SG.cfg.start_chance = 0; SG.cfg.min_days = 3; SG.cfg.max_days = 3
local S = C.state()
local pf = C.cfg().player_faction
local D = C.read_json("campaigns.json", "C:/KenshiModMap/build/KMM_Conductor/campaigns.json")
local function usable(fid) local e = D.factions[fid]; if not e then return false end
  for _, k in ipairs({ "assault", "raid" }) do for _, sid in ipairs(e[k] or {}) do local c = D.campaigns[sid]; if c and c.ws == 0 and c.forces <= 30 then return true end end end end
-- B: >= 2 towns with coordinates, TW is not a capital; A: has a native assault/raid campaign
local A, Bf, TW
local towns = C.towns()
local ids = {}; for fid in pairs(S.F) do ids[#ids + 1] = fid end; table.sort(ids)
for _, fid in ipairs(ids) do
  local f = S.F[fid]
  if not Bf and f.alive and not f.player and fid ~= pf and C.fpos(fid) then
    local cap = C.cfg().factions[fid] and C.cfg().factions[fid].capital
    local l = {}; for _, t in ipairs(towns) do if t.owner == fid and t.kind == "city" and t.x then l[#l + 1] = t end end
    if #l >= 2 then for _, t in ipairs(l) do if t.sid ~= cap and not TW then TW = t end end; if TW then Bf = fid end end
  end
end
for _, fid in ipairs(ids) do local f = S.F[fid]; if not A and f.alive and not f.player and fid ~= pf and fid ~= Bf and C.fpos(fid) and usable(fid) then A = fid end end
check(A and Bf and TW, "test factions found")
-- engine: triggerCampaign puts a CampaignInstance into activeCampaigns (if QUEUE_OK), the phase is set by the test
TRIG, UID, QUEUE_OK = {}, 100, true
local function wm(id) local f = FAC(id); f.warMgr.activeCampaigns = f.warMgr.activeCampaigns or {}; return f.warMgr end
local wa = wm(A); wm(Bf)
wa.triggerCampaign = function(self, target, gd, mn, mx, home, dup, tf)
  TRIG[#TRIG + 1] = { gd = gd, target = target, home = home, tf = tf }
  if QUEUE_OK then UID = UID + 1; local inst = { uniqueID = UID, enemy = FAC(Bf), currentPhase = 0, manPowerLastCount = 24 }; wa.activeCampaigns[#wa.activeCampaigns + 1] = inst; LAST = inst end
end
local function drop(inst) for i, v in ipairs(wa.activeCampaigns) do if v == inst then table.remove(wa.activeCampaigns, i); return end end end
REQ = {}
local treq = T.request
T.request = function(r) REQ[#REQ + 1] = r.tag; return treq(r) end
local function sreq() local n = 0; for _, t in ipairs(REQ) do if t == "siege_besiegers" or t == "siege_storm" or t == "siege_defenders" then n = n + 1 end end; return n end
local near = MKCH("PC1", pf or "player", TW.x + 500, TW.z + 500, { player = true, platoon = "player_squad" })
local far = MKCH("PC2", pf or "player", TW.x + 900000, TW.z, { player = true, platoon = "player_squad" })
PCS = { near }; CHARS = { near }
local function pump(n) for i = 1, n do CLOCK = CLOCK + 80; DAYV = DAYV + 0.02; FIRE("GameWorld::charsUpdate", {}) end end
local function nextday() DAYV = math.floor(DAYV) + 1.01; pump(2) end
local function evs(ty, f) local l = {}; for _, e in ipairs(S.events) do if e.type == ty and e.town_sid == TW.sid and (not f or f(e)) then l[#l + 1] = e end end; return l end
local function slog() local f = io.open("TMPDIR/siege.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function reset_pair(sa)
  S.ncamp = nil; for _, f in pairs(S.F) do if f.towns then f.towns[TW.sid] = nil end end; S.F[Bf].towns[TW.sid] = true
  S.F[A].alive, S.F[Bf].alive = true, true
  S.F[A].strength = sa; S.F[Bf].strength = 200; C.add_rel(A, Bf, -80)
  local x = SG.state(); x.active = {}; x.cd = {}
  S.events = {}
end
local x = SG.state()
pump(3)
-- 1. VICTORY of the native campaign -> the town fell, although the strength roll would have given a retreat (the attacker is weak)
reset_pair(1)
check(SG.begin_manual(A, Bf, TW.sid), "siege 1 started")
local s = SG.state().active[TW.sid]
local r0 = sreq()
nextday()
check(#TRIG == 1 and TRIG[1].tf == FAC(A) and TRIG[1].gd.t == 93 and TRIG[1].target and TRIG[1].home, "campaign fired via conductor path: " .. #TRIG)
check(s.nat == "bound" and s.cid == LAST.uniqueID, "bound to CampaignInstance: " .. tostring(s.nat))
check(S.ncamp and S.ncamp.f[A], "conductor world limits noted (CA.note)")
local attacker_towns = S.F[A].towns
S.F[A].towns = {}; S.F[A].townless = true; s.supply = TW.sid   -- townless: the economy tick (day 2 now) does not collapse the townless weak attacker
nextday()
check(SG.state().active[TW.sid] == s and s.nat == "bound" and s.supply == nil, "lost supply does not terminate a live native campaign")
S.F[A].towns = attacker_towns; S.F[A].townless = nil
LAST.currentPhase = 1
for d = 1, 4 do C.add_rel(A, Bf, -80); S.F[A].strength = 1; nextday() end
check(SG.state().active[TW.sid] == s, "bound siege outlives day_end (no roll): " .. tostring(SG.state().active[TW.sid]))
check(sreq() == r0, "no own Traces squads while native campaign holds the field: " .. (sreq() - r0))
local pr = evs("siege_progress", function(e) return e.native end)
local assaulting = false
for _, e in ipairs(pr) do if e.phase == "ASSAULTING" then assaulting = true end end
check(assaulting, "progress carries campaign phase")
LAST.currentPhase = 3
pump(2)
local cap = evs("town_captured", function(e) return e.siege end)
check(#cap == 1, "VICTORY -> town_captured: " .. #cap)
check(SG.state().active[TW.sid] == nil, "siege 1 finished")
check(slog():find("outcome from campaign " .. TW.sid .. ": storm", 1, true), "log marker: outcome from campaign")
drop(LAST)
-- 2. RETREATING -> siege lifted, although the attacker is strong
reset_pair(5000)
check(SG.begin_manual(A, Bf, TW.sid), "siege 2 started")
s = SG.state().active[TW.sid]
nextday()
check(s.nat == "bound", "siege 2 bound")
LAST.currentPhase = 2
pump(2)
check(#evs("siege_lifted", function(e) return e.native and e.why == "withdraw" end) == 1 and #evs("town_captured") == 0, "RETREATING -> lifted, no capture")
drop(LAST)
-- 3. the campaign vanished in the middle of the assault -> the siege is over (ended)
reset_pair(5000)
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
nextday(); LAST.currentPhase = 1; pump(2); drop(LAST); pump(2)
check(#evs("siege_lifted", function(e) return e.why == "ended" end) == 1, "vanished campaign -> ended")
-- 4. VICTORY, vanished before the phase poll -> by the last seen phase
reset_pair(1)
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
nextday(); LAST.currentPhase = 3; pump(2)
check(#evs("town_captured", function(e) return e.siege end) == 1, "VICTORY seen -> captured")
drop(LAST)
-- 5. the queue gave no instance -> after bind_days a fallback to the roll, Traces squads are set again
reset_pair(5000); QUEUE_OK = false
local nt = #TRIG
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
r0 = sreq()
for d = 1, 5 do C.add_rel(A, Bf, -80); S.F[A].strength = 5000; nextday() end
check(#TRIG == nt + 1, "fired once")
check(s.nat == "lost" and SG.state().active[TW.sid] == nil, "not started -> lost -> finished by roll: " .. tostring(s.nat))
check(slog():find("fallback roll " .. TW.sid, 1, true), "log marker: fallback roll")
check(sreq() > r0, "fallback: own Traces squads")
QUEUE_OK = true
-- 6. player far away -> not started, a roll with a reason
reset_pair(5000); PCS = { far }; CHARS = { far }
nt = #TRIG
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
for d = 1, 5 do C.add_rel(A, Bf, -80); nextday() end
check(#TRIG == nt and s.nat == nil, "far from player: no campaign")
check(slog():find("(campaign: player far)", 1, true), "fallback reason logged")
PCS = { near }; CHARS = { near }
-- 7. engine error when reading activeCampaigns -> fallback, the module is alive
reset_pair(5000)
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
local saved = wa.activeCampaigns
wa.activeCampaigns = setmetatable({}, { __len = function() error("boom") end })
nextday()
check(s.nat == "lost" and not SG.disabled(), "engine error -> lost, module alive: " .. tostring(s.nat))
wa.activeCampaigns = saved
for d = 1, 4 do nextday() end
check(SG.state().active[TW.sid] == nil, "error case finished by roll")
-- 8. the conductor already started a campaign (event native=true) -> the siege binds to it without a second start
reset_pair(5000)
UID = UID + 1; local pre = { uniqueID = UID, enemy = FAC(Bf), currentPhase = 0 }; wa.activeCampaigns[#wa.activeCampaigns + 1] = pre
nt = #TRIG
SG.cfg.start_chance = 1
C.emit({ type = "attack_repelled", a = A, b = Bf, town_sid = TW.sid, town_name = TW.name, native = true, text = "t" })
SG.cfg.start_chance = 0
s = SG.state().active[TW.sid]
check(s and s.nat == "fired", "native attack -> siege waits for conductor's campaign")
pump(2)
check(s and s.nat == "bound" and s.cid == pre.uniqueID and #TRIG == nt, "bound to existing campaign, no second trigger")
-- 9. native=false -> the old model entirely
reset_pair(5000); SG.cfg.native = false
nt = #TRIG
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
for d = 1, 5 do C.add_rel(A, Bf, -80); S.F[A].strength = 5000; nextday() end
check(#TRIG == nt and SG.state().active[TW.sid] == nil, "native=false: roll only")
SG.cfg.native = true
-- 10. exit wave 4: hook_camp_end (no campaign id) only makes the poll immediate; an unbound fired siege keeps its fallback roll
reset_pair(5000); QUEUE_OK = false
SG.begin_manual(A, Bf, TW.sid); s = SG.state().active[TW.sid]
nextday()
check(s.nat == "fired", "hook case: fired, no instance: " .. tostring(s.nat))
local hk0 = SG.hk.calls
C.emit({ type = "hook_camp_end", n = 1, hook = true })
check(SG.hk.pend == 1, "hook_camp_end counted (pend 1): " .. tostring(SG.hk.pend))
nextday()
check(SG.state().active[TW.sid] ~= nil and SG.hk.calls == hk0 + 1, "camp_end polls once; the unbound siege is not ended by a foreign campaign")
check(slog():find("hook camp_end:", 1, true) and slog():find("polled at once", 1, true), "decision and acted lines logged")
QUEUE_OK = true
-- 11. b_built raises the player's base value once per finished building, capped; set_base keeps the bonus
C.set_base(1000, 1000, 50, 20)
local B0 = S.base.value
C.emit({ type = "hook_b_built", n = 2, hook = true })
check(S.base.value == B0 + 12 and S.base.built_bonus == 12, "b_built +12: " .. tostring(S.base.value))
C.emit({ type = "hook_b_built", n = 9, hook = true })
check(S.base.built_bonus == 12 + 12, "day cap of 4 buildings: " .. tostring(S.base.built_bonus))
C.set_base(1000, 1000, 50, 20)
check(S.base.value == 50 + S.base.built_bonus, "set_base keeps the built bonus")
S.base.known = false
local bb = S.base.built_bonus
C.emit({ type = "hook_b_built", n = 1, hook = true })
check(S.base.built_bonus == bb, "unknown base: no change")
-- 12. hook_day: the next tick marks who saw the new day first
local HK = C.hk(); local hc = HK.calls
C.emit({ type = "hook_day", n = 1, hook = true })
check(HK.day_pend == true, "hook_day sets the flag")
nextday()
check(HK.day_pend == false and HK.calls == hc + 1 and HK.edge_first + HK.poll_first == HK.calls, "day edge marked once on the next tick")
check(#C.serialize() > 0, "serialize")
check(not SG.disabled(), "module not disabled")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ") .. " | log: " .. slog():sub(-600))
'''
run(TEST.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
print(r)
sys.exit(0 if r.startswith("OK") else 1)
