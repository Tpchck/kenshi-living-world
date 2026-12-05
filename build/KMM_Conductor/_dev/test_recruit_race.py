"""Offline test KMM_RecruitRace (V1): choice of a bar recruit, hints, transfer to a rival faction (setFaction + a persistent squad + a package),
cancellation by the player's hiring (hook and fallback path), the weekly limit, a probe failure -> self-disable, crash guard, misses, a world change.
T-004: persistence, the ceiling (the recruit pool), release and losses are run by the KMM_Traces registry (here its stub claim/release/find/pool_free/free);
the module is checked as a client: claim on transfer, pool full -> the race waits and the oldest is released, an empty squad found -> release.
The stubs are its own (without the conductor). python -I -X utf8 build/KMM_Conductor/_dev/test_recruit_race.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, os, sys, tempfile

DLL = _lh.DLL
MOD = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_RecruitRace.lua")
TMP = tempfile.mkdtemp(prefix="kmm_rrace_").replace("\\", "/") + "/"
L, st = _lh.open_lua(DLL)


def run(code, name="chunk"):
    code = code.replace('"TMP"', '"' + TMP + '"')
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0):
        msg = L.lua_tolstring(st, -1, None)
        raise RuntimeError(f"{name}: {msg.decode('utf-8', 'replace') if msg else '?'}")


STUBS = r'''
math.randomseed(20261115)
EV = {}
Events = { on = function(name, fn) EV[name] = fn; return #name end }
itemType = { SQUAD_TEMPLATE = 52, AI_PACKAGE = 72 }
HOURS = 100
EVENTS = {}
NPK = 0
FAIL_SETFACTION = false
-- platoons and factions
function MKPL(fac, key)
  NPK = NPK + 1
  local pl = { key = key or ("PK" .. NPK), persistent = false, chars = {}, fac = fac, isDead = false, pkg = nil }
  pl.ap = { me = pl }
  pl.getPlatoonStringID = function(self) return self.key end
  pl.isPersistentSquad = function(self) return self.persistent end
  pl.setPersistentSquad = function(self, on) self.persistent = on end
  pl.getActivePlatoon = function(self) return self.ap end
  pl.getBlackboard = function(self) return { replaceAIPackage = function(_, gd) self.pkg = gd end } end
  pl.getCharacterCount = function(self) local n = 0; for _ in pairs(self.chars) do n = n + 1 end; return n end
  return pl
end
FACS = {}
function MKFAC(id)
  local f = { id = id, active = {}, unloaded = {} }
  f.getData = function(self) return { stringID = self.id } end
  f.getActivePlatoons = function(self) return self.active end
  f.getUnloadedPlatoons = function(self) return self.unloaded end
  f.createNewEmptyActivePlatoon = function(self, tpl, perm, pos)
    local pl = MKPL(self); pl.tpl = tpl; pl.permanent = perm; self.active[#self.active + 1] = pl; LAST_PL = pl; return pl
  end
  FACS[id] = f
  return f
end
DRIFT = MKFAC("51707-rebirth.mod"); MKFAC("1233-gamedata.base"); MKFAC("BAR"); MKFAC("PF")
GD = { ["2206-gamedata.base"] = { stringID = "2206-gamedata.base" }, ["2675-gamedata.base"] = { stringID = "2675-gamedata.base" } }
WORLD = {
  getTimeStamp_inGameHours = function() return { getTotalHours = function() return HOURS end } end,
  factionMgr = { getFactionByStringID = function(_, id) return FACS[id] end },
  gamedata = { getData = function(_, sid, t) return GD[sid] end },
}
function getGameWorld() return WORLD end
-- characters
-- M6: the handle by value - a new userdata object on every call; the key only via :toString(), tostring() - the address (as in the game)
HMT = { __index = { toString = function(self) return self.s end } }
function HND(s) if s == nil then return nil end; return setmetatable({ s = s }, HMT) end
CHARS = {}
TOWN = { getName = function() return "Squin" end }
function MKCH(o)
  local ch = { name = o.name, h = o.h, fac = FACS[o.fac or "BAR"], x = o.x or 0, z = o.z or 0, dead = false, skill = o.skill or 30,
               unique = o.unique or false, slave = o.slave or 0, player = false, said = {}, tname = o.tname or "Recruits list", town = (o.town ~= false) and TOWN or false,
               down = false, combat = false }
  ch.pl = MKPL(ch.fac, o.pkey); ch.pl.squadTemplate = { name = ch.tname }; ch.ap = ch.pl.ap; ch.pl.chars[ch] = true
  ch.getName = function(self) return self.name end
  ch.getHandle = function(self) return HND(self.h) end
  ch.isDead = function(self) return self.dead end
  ch.isPlayerCharacter = function(self) return self.player end
  ch.isUnique = function(self) return self.unique end
  ch.isSlave = function(self) return self.slave end
  ch.getStats = function(self) return { getOverallSkillLevel_0_100 = function() return self.skill end } end
  ch.say = function(self, s) self.said[#self.said + 1] = s end
  ch.getPosition = function(self) return { x = self.x, y = 0, z = self.z } end
  ch.getFaction = function(self) return self.fac end
  ch.getPlatoon = function(self) return self.ap end
  ch.setFaction = function(self, f, ap)
    if SF_THROW then error("setFaction boom") end
    if FAIL_SETFACTION then return end
    self.fac = f
    if DELAY_AP then return end
    if self.ap and self.ap.me then self.ap.me.chars[self] = nil end
    self.ap = ap; ap.me.chars[self] = true
  end
  CHARS[#CHARS + 1] = ch
  return ch
end
-- player
PC = { player = true, h = "PC1", intown = true }
PC.getPosition = function(self) return { x = 100, y = 0, z = 100 } end
PC.getCurrentTownLocation = function(self) if self.intown then return TOWN end return nil end
PC.getHandle = function(self) return HND(self.h) end
PCS = { PC }
function getPlayerInterface() return { getAllPlayerCharacters = function() return PCS end } end
-- Gov snapshot
SNAP_ERR = false
KMM_Gov = { run = function(name, fn, ...) return fn(...) end, snapshot = function()
  if SNAP_ERR then error("snapshot boom") end
  local list, by = {}, {}
  for _, ch in ipairs(CHARS) do
    if not ch.player then
      local fd = ch.fac and ch.fac:getData()
      local r = { ch = ch, x = ch.x, z = ch.z, fid = fd and fd.stringID, dead = ch.dead, pkey = ch.ap.me.key, tsid = "T:" .. ch.tname, pl = ch.ap.me,
                  town = ch.town, down = ch.down, unique = ch.unique, h = HND(ch.h):toString(), combat = ch.combat }
      list[#list + 1] = r
      by[r.pkey] = by[r.pkey] or {}; table.insert(by[r.pkey], r)
    end
  end
  return { list = list, by_pkey = by, n = #list }
end }
-- Traces registry (stub): claim -> a persistent squad by key, release/find/pool_free/free as in the real one
TREG, RELEASED, GONE, TCAP, GEAR_CAPPED = {}, {}, {}, 6, nil
function tused() local n = 0; for _, e in pairs(TREG) do if not e.rel then n = n + 1 end end; return n end
KMM_Traces = {
  claim = function(pl, fid, kind, pool)
    if pool ~= "recruit" then return nil, "bad pool" end
    if tused() >= TCAP then return nil, "cap recruit " .. tused() end
    local k = pl:getPlatoonStringID()
    pl:setPersistentSquad(true); TREG[k] = { pl = pl, fid = fid }
    return k
  end,
  release = function(k) local e = TREG[k]; if not e then return false end; RELEASED[#RELEASED + 1] = k; e.rel = true
    if e.pl.loaded ~= false and not e.pl.unl then e.pl.persistent = false; TREG[k] = nil end; return true end,
  find = function(k) local e = TREG[k]; if e then return e.pl, not e.pl.unl, "ok" end; return nil, nil, GONE[k] or "gone" end,
  pool_free = function(pool) return tused(), TCAP end,
  persistent = function(k) return TREG[k] ~= nil end,
  free = function(pl) pl:setPersistentSquad(false); return true end,
  gear_cap_character = function(ch, x, z) GEAR_CAPPED = { ch = ch, x = x, z = z }; return 1 end,
}
-- conductor
S = { ext = {} }
KMM_Conductor = { state = function() return S end, emit = function(ev) EVENTS[#EVENTS + 1] = ev end, day = function() return HOURS / 24 end,
  name = function(fid) if fid == "51707-rebirth.mod" then return "Drifters" end return fid end, cfg = function() return { player_faction = "PF" } end }
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function readlog() local f = io.open(TMP .. "recruitrace.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
function has(s, pat) return s:find(pat, 1, true) ~= nil end
function evn(t) local n = 0; for _, e in ipairs(EVENTS) do if e.type == t then n = n + 1 end end; return n end
'''.replace("TMP .. ", f'"{TMP}" .. ')
run(STUBS, "stubs")
run(open(MOD, encoding="utf-8").read(), "KMM_RecruitRace.lua")
run(r'''
local M = KMM_RecruitRace
local P = M.P
P.log = "TMP" .. "recruitrace.log"; P.sdir = "TMP"
P.start_s, P.tick_s, P.pick_s, P.house_s = 0, 0, 0, 0
local tick = function() M.last = nil; M.rt.pick = nil; M.rt.house = nil; EV["GameWorld::charsUpdate"]() end
check(EV["GameWorld::charsUpdate"] ~= nil, "charsUpdate registered (guarded)")
-- candidates: the best by skill among the eligible
local a = MKCH({ name = "Weak", h = "H1", skill = 20, x = 200, z = 200 })
local b = MKCH({ name = "Kang", h = "H2", skill = 40, x = 300, z = 100 })
MKCH({ name = "Ruka", h = "H3", skill = 90, unique = true, x = 100, z = 300 })
MKCH({ name = "Slave", h = "H4", skill = 80, slave = 1, x = 100, z = 200 })
MKCH({ name = "Drunk", h = "H5", skill = 99, tname = "Bar flies", x = 150, z = 150 })
MKCH({ name = "Far", h = "H6", skill = 95, x = 90000, z = 90000 })
MKCH({ name = "Mine", h = "H7", skill = 97, fac = "PF", x = 120, z = 120 })
MKCH({ name = "NoTown", h = "H8", skill = 96, town = false, x = 130, z = 130 })
MKCH({ name = "Jail", h = "H9", skill = 98, tname = "Recruits list imprisoned", x = 130, z = 130 })
tick()
local R = S.ext.recruitrace
check(R and R.race and R.race.h == "H2", "race on best eligible recruit (got " .. tostring(R and R.race and R.race.name) .. ")")
check(#b.said == 1 and not has(b.said[1], "%"), "start hint said by recruit")
check(R.race.fid == "51707-rebirth.mod", "rival = Drifters")
check(has(readlog(), "race start Kang"), "marker race start")
check(EV["PlayerInterface::recruit"] ~= nil and M.hooked == true, "recruit hook registered lazily")
-- only one race
local r1 = R.race; tick(); check(R.race == r1, "one race at a time")
-- a hint at mid-term
HOURS = (R.race.t0 + R.race.t1) / 2 + 0.1; tick()
check(#b.said == 2 and R.race.half, "half-time hint")
tick(); check(#b.said == 2, "half hint once")
-- expiry -> transfer
DELAY_AP = true   -- the platoon key updates not at once (review batch5 M8b): not a failure but a later confirmation
HOURS = R.race.t1 + 0.1; tick()
check(R.pend and R.race == nil and not has(readlog(), "setFaction ok") and not has(readlog(), "setFaction FAIL"), "setFaction pending confirmation")
check(LAST_PL.permanent == false and LAST_PL.persistent == false, "new platoon temporary until confirmed")
tick(); check(R.pend and R.pend.tries == 1 and M.off == false, "key not yet updated: still pending, module on")
check(GEAR_CAPPED == nil, "T-015 L2: no gear removal before the faction change is confirmed")
DELAY_AP = false; b.ap.me.chars[b] = nil; b.ap = LAST_PL.ap; LAST_PL.chars[b] = true
tick()
local log = readlog()
check(has(log, "setFaction ok Kang") and R.pend == nil, "marker setFaction ok after confirmation")
check(b.fac == DRIFT and b.ap.me == LAST_PL, "recruit moved to Drifters platoon")
check(GEAR_CAPPED and GEAR_CAPPED.ch == b and GEAR_CAPPED.x == b.x and GEAR_CAPPED.z == b.z, "town gear cap applied to the recruit, not only the empty platoon")
check(LAST_PL.persistent and TREG[LAST_PL.key] and TREG[LAST_PL.key].fid == DRIFT.id, "squad persistent after confirmation (claimed in the registry)")
check(LAST_PL.pkg and LAST_PL.pkg.stringID == "2675-gamedata.base" and has(log, "package ok"), "wandering package set")
check(evn("recruit_taken") == 1 and has(EVENTS[#EVENTS].text, "Drifters hired Kang") and has(EVENTS[#EVENTS].text, "Squin"), "recruit_taken event with text")
check(has(b.said[#b.said], "Drifters"), "taken line said")
check(R.race == nil and #R.taken == 1 and R.taken[1].pk == LAST_PL.key and R.last_take_h, "taken record with key")
-- weekly limit: a new race no sooner than last_take + week - race_h[2]
local lt = R.last_take_h
HOURS = lt + 30; tick(); check(R.race == nil, "no race right after loss (cooldown/week)")
HOURS = lt + P.week_h - P.race_h[2] + 1; tick()
check(R.race and R.race.h == "H1" and R.race.t1 >= lt + P.week_h, "next race allowed, ends no earlier than a week after loss")
-- cancellation by the player's hiring (hook)
EV["PlayerInterface::recruit"](nil, a, false); tick()
check(R.race == nil and evn("recruit_kept") == 1 and has(readlog(), "recruit cancel by player Weak"), "cancel by player via hook")
-- fallback path: the recruit is already among the player's characters
R.next_h = nil; R.last_take_h = -1e9; HOURS = HOURS + 1; tick()
check(R.race and R.race.h == "H1", "race again on Weak")
a.player = true; PCS[2] = a; tick()
check(R.race == nil and evn("recruit_kept") == 2, "cancel by roster fallback")
PCS[2] = nil; a.player = false; a.dead = true
-- a taken recruit (already with the seekers) does not become a candidate
R.next_h = nil; R.last_take_h = -1e9; HOURS = HOURS + 1; tick()
check(R.race == nil, "taken recruit (rival faction) not raced again")
-- misses: the recruit is unloaded -> the race waits; back in the snapshot after the term -> taken; did not appear for unseen_h after the term -> cancelled
local c = MKCH({ name = "Gone", h = "H10", skill = 50, x = 110, z = 110 })
R.next_h = nil; tick()
check(R.race and R.race.h == "H10", "race on Gone")
for i, ch in ipairs(CHARS) do if ch == c then table.remove(CHARS, i) end end
for i = 1, P.lapse_miss + 2 do tick() end
check(R.race and R.race.h == "H10" and has(readlog(), "race waits: recruit unloaded"), "race waits while the recruit is unloaded")
HOURS = R.race.t1 + P.unseen_h + 1; tick()
check(R.race == nil and has(readlog(), "race lapsed: recruit not seen again Gone"), "race lapsed when not seen again")
-- T-015 L2: the race outlives the unload: nothing lapses while he is away (hours past the end of the race included), and it is decided when he is seen again;
-- a renumbered platoon key does not hide him
R.race = nil; R.next_h = nil; R.last_take_h = -1e9; HOURS = HOURS + 1
local rn = MKCH({ name = "Renum", h = "H20", skill = 70, x = 100, z = 100 })
tick()
check(R.race and R.race.h == "H20", "race on Renum")
local lapsed0 = M.stats.lapsed
for i, ch in ipairs(CHARS) do if ch == rn then table.remove(CHARS, i); break end end
HOURS = R.race.t1 + 10
for i = 1, P.lapse_miss + 3 do tick() end
check(R.race and R.race.h == "H20" and M.stats.lapsed == lapsed0, "T-015 L2: past the end of the race the unloaded recruit's race is kept (no lapse)")
CHARS[#CHARS + 1] = rn
rn.ap.me.key = "RENUMBERED"
M.rt.fscan = nil; tick()
check(R.race == nil and R.pend ~= nil or has(readlog(), "race follows Renum to platoon key RENUMBERED"), "T-015 L2: seen again under another platoon key: the race follows the handle")
R.pend = nil; R.race = nil
-- the recruit pool is full: the race does not start, the oldest taken one is released through the registry; a squad record without a squad in the world gives up its key
R.taken = {}; TREG = {}
for i = 1, P.persist_max do local pl = MKPL(DRIFT, "OLD" .. i); pl.persistent = true; pl.chars[{}] = true; DRIFT.active[#DRIFT.active + 1] = pl; TREG["OLD" .. i] = { pl = pl, fid = DRIFT.id }; R.taken[i] = { n = "old" .. i, f = DRIFT.id, pk = "OLD" .. i, d = 1 } end
local d = MKCH({ name = "Eighth", h = "H11", skill = 60, x = 105, z = 105 })
R.next_h = nil; R.last_take_h = -1e9; tick()
check(R.race == nil and RELEASED[1] == "OLD1" and has(readlog(), "recruit pool full 6/6"), "pool full: no race, the oldest taken is released through the registry")
check(TREG["OLD1"] == nil and R.taken[1].pk == nil and R.taken[1].rel == nil, "synchronous release clears the taken key immediately")
R.hi = 0; tick()
check(R.taken[1].pk == nil and not R.taken[1].rel, "house: the key is gone from the registry -> the record lets it go")
R.next_h = nil; tick()
check(R.race and R.race.h == "H11", "race starts when the pool has a free place")
HOURS = R.race.t1 + 1; tick(); tick()
check(R.taken[#R.taken].pk ~= nil and tused() == P.persist_max, "the new squad is claimed into the freed place")
-- the pool is full on transfer (claim refused): the squad stays temporary
TCAP = tused()
R.next_h = nil; R.last_take_h = -1e9
local d2 = MKCH({ name = "Ninth", h = "H13", skill = 61, x = 106, z = 106 })
local n_rel = #RELEASED
tick()
check(R.race == nil and #RELEASED == n_rel + 1, "full again: another release, no race")
TCAP = 6
-- releasing an unloaded squad frees the pool counter, but the race waits for its actual unload
local saved_taken, saved_reg, saved_wait_day = R.taken, TREG, R.pool_wait_day
R.taken = {}; TREG = {}; TCAP = 1
local waiting = MKPL(DRIFT, "WAIT")
waiting.unl = true; waiting.persistent = true
TREG.WAIT = { pl = waiting, fid = DRIFT.id, rel = true }
R.taken[1] = { n = "waiting", f = DRIFT.id, pk = "WAIT", rel = true }
local wait_day = math.floor(HOURS / 24)
check(M.pool_ok(R, HOURS) and tused() == 0, "pending release no longer consumes the pool: the race may start")
TREG.FULL = { pl = MKPL(DRIFT, "FULL"), fid = DRIFT.id }
check(tused() == 1, "another recruit squad fills the pool")
local wait_marker = "recruit pool full, waiting for released squads to unload"
local function count_wait_logs()
  local n = 0; for line in readlog():gmatch("[^\n]+") do if has(line, wait_marker) then n = n + 1 end end; return n
end
check(not M.pool_ok(R, HOURS) and count_wait_logs() == 1, "pending release logs once in the day")
check(not M.pool_ok(R, (wait_day + 1) * 24) and count_wait_logs() == 2, "pending release reminder repeats once on a later day")
R.taken, TREG, R.pool_wait_day, TCAP = saved_taken, saved_reg, saved_wait_day, 6
-- a vanished squad of the record -> released through the registry
local t2 = R.taken[2]; local p2 = TREG[t2.pk].pl
p2.chars = {}; R.hi = 1; tick()
check(t2.pk == nil and p2.persistent == false, "empty loaded squad released through the registry")
local t3 = R.taken[3]; local p3 = TREG[t3.pk].pl
p3.isDead = true; p3.unl = true; R.hi = 2; tick()
check(t3.pk ~= nil and p3.persistent == true, "dead unloaded squad deferred until load")
p3.unl = nil
-- the registry gave up the key (died/lost): the record does not hold it
local t4 = R.taken[4]; local k4 = t4.pk
TREG[k4] = nil; GONE[k4] = "lost"; R.hi = 3; tick()
check(t4.pk == nil, "registry: lost key -> the record lets it go")
-- a world change
local S_old = S; S = { ext = {} }; tick()
check(has(readlog(), "world changed"), "world change resets runtime")
S = S_old
-- a tick error -> self-disable
SNAP_ERR = true; R.next_h = nil; R.last_take_h = -1e9; tick(); SNAP_ERR = false
check(M.off == true and has(readlog(), "disabled until restart"), "error disables module")
-- the faction was not confirmed (the call went through) -> off until restart, not for good; an empty squad is temporary
M._reset(); S = { ext = {} }; FAIL_SETFACTION = true
local e = MKCH({ name = "Probe", h = "H12", skill = 70, x = 101, z = 101 })
tick()
HOURS = S.ext.recruitrace.race.t1 + 1; tick()
for i = 1, P.confirm_n do tick() end
check(has(readlog(), "setFaction FAIL Probe -> 51707-rebirth.mod: faction not confirmed") and M.off == true, "unconfirmed setFaction disables until restart")
check(LAST_PL.persistent == false and LAST_PL.permanent == false and e.fac ~= DRIFT, "failed probe leaves no persistent squad")
local f = io.open("TMP" .. "recruitrace.off", "r"); check(f == nil, "no permanent off flag for unconfirmed result"); if f then f:close() end
M._reset(); tick(); check(M.off == false, "module back after restart")
FAIL_SETFACTION = false
-- a saved unfinished transfer from the save -> reset, not counted as a failure
S = { ext = { recruitrace = { pend = { h = "OLDH", fid = "51707-rebirth.mod", name = "Ghost", tries = 0 } } } }; M._reset(); tick()
check(S.ext.recruitrace.pend == nil and M.off == false and has(readlog(), "pending transfer dropped"), "stale pending from save dropped")
-- the setFaction call failed -> off for good
M._reset(); S = { ext = {} }; SF_THROW = true; e.dead = false
tick(); HOURS = S.ext.recruitrace.race.t1 + 1; tick()
check(has(readlog(), "setFaction FAIL Probe -> 51707-rebirth.mod: call failed") and M.off == true, "failed call disables")
check(LAST_PL.persistent == false, "failed call: platoon not persistent")
f = io.open("TMP" .. "recruitrace.off", "r"); check(f ~= nil, "off flag written for failed call"); if f then f:close() end
M._reset(); tick(); check(M.off == true, "off flag keeps module disabled")
os.remove("TMP" .. "recruitrace.off"); SF_THROW = false
-- T-015 L2 review: the town gear cap is retried while the recruit is missing from the snapshot, uses the squad's position for an older entry
-- without one, and gives up with one line after cap_retry ticks
do
  M._reset(); S = { ext = {} }
  local c0 = KMM_Conductor
  local function pend() return { h = "H30", fid = "51707-rebirth.mod", name = "Capt", skill = 40, town = "Town", fidok = true, tries = 3 } end
  local R3 = { taken = {} }
  R3.pend = pend(); GEAR_CAPPED = nil
  M.finalize(c0, R3, nil, 100, false)
  check(R3.pend ~= nil and GEAR_CAPPED == nil and not has(readlog(), "setFaction ok Capt"), "T-015 L2 review: no record in the snapshot: the cap waits, the transfer stays pending")
  M.finalize(c0, R3, { ch = b, x = 555, z = 666 }, 100, false)
  check(R3.pend == nil and GEAR_CAPPED and GEAR_CAPPED.ch == b and GEAR_CAPPED.x == 555 and GEAR_CAPPED.z == 666,
        "T-015 L2 review: the recruit is back next tick: cap applied at his own position (an entry from an older save has no town position)")
  R3.pend = pend(); GEAR_CAPPED = nil
  for _ = 1, P.cap_retry do M.finalize(c0, R3, nil, 100, false) end
  check(R3.pend ~= nil, "T-015 L2 review: still waiting within cap_retry")
  M.finalize(c0, R3, nil, 100, false)
  local lg3 = readlog()
  check(R3.pend == nil and GEAR_CAPPED == nil and has(lg3, "town gear cap skipped for Capt: recruit not in the snapshot") and has(lg3, "setFaction ok Capt"),
        "T-015 L2 review: gives up after cap_retry ticks with one 'skipped' line, the transfer still completes")
end
-- crash guard: a lock of the previous session -> the call is off for good
M._reset(); S = { ext = {} }
local lf = io.open("TMP" .. "probe_rr_setfaction.lock", "w"); lf:write("1"); lf:close()
tick(); HOURS = S.ext.recruitrace.race.t1 + 1; tick()
check(M.off == true and has(readlog(), "native setfaction DISABLED forever"), "crash guard")
''', "test")
run(r'''
if #FAILS > 0 then error("FAIL " .. #FAILS .. "/" .. N .. ":\n  " .. table.concat(FAILS, "\n  ")) end
print("checks " .. N)
''', "result")
print("OK test_recruit_race")
