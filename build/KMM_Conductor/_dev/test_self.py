"""Offline test of KMM_Self (P2: B6 + B3) on stubs, without the conductor.
B6: fight and "fearlessness" are judged by the squad's humanoids (a pack beast neither decides nor counts); surrender is runAway.
T-003 shelter: after runAway the squad gets a town (its own, otherwise a non-hostile owner's), targetTown and package 14545.
python -I -X utf8 build/KMM_Conductor/_dev/test_self.py -> OK / FAIL, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import sys
import tempfile
sys.path.insert(0, (KMM_ROOT + r"\tools\test")); import log_sandbox; log_sandbox.install()  # noqa: E402,E702  KMM_Self writes to debug.log on load, before cfg -> log sandbox

DLL = _kp.LUA_DLL
SELF = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Self.lua")
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


def make_state():
    L = ctypes.CDLL(DLL)
    L.luaL_newstate.restype = ctypes.c_void_p
    for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
                   ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]),
                   ("lua_settop", [ctypes.c_void_p, ctypes.c_int]),
                   ("lua_getfield", [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p])]:
        getattr(L, fn).argtypes = at
    L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    L.lua_tolstring.restype = ctypes.c_char_p
    st = L.luaL_newstate()
    L.luaL_openlibs(st)

    def run(code, name="chunk"):
        if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0):
            msg = L.lua_tolstring(st, -1, None)
            raise RuntimeError(f"{name}: {msg.decode('utf-8', 'replace') if msg else '?'}")

    def get(var):
        run("__V = tostring(%s)" % var, "get")
        L.lua_getfield(st, -10002, b"__V")
        v = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, -2)
        return v.decode("utf-8", "replace") if v else None
    return run, get


STUBS = r'''
CLOCK = 100; DRIFT = 0; os.clock = function() DRIFT = DRIFT + 0.001; return CLOCK + DRIFT end   -- T-016: real clocks move inside a scan
UP = {}; CALM = {}
EVS = {}; RUNAWAY = {}; KO = {}; MEDW = 0; PKG = {}; TOWNS = {}; CTOWNS = {}; REL = {}; SHELTER = {}; CSTATE = { rel = REL, ext = {} }
local plats = {}
function PLAT(key)
  local p = plats[key]
  if p then return p end
  p = { key = key, squadTemplate = { stringID = "tpl_" .. key } }
  function p:getPlatoonStringID() return key end
  p.bb = { runAway = function() RUNAWAY[key] = (RUNAWAY[key] or 0) + 1 end,
           replaceAIPackage = function(self, gd) PKG[key] = gd.stringID end }
  function p:getBlackboard() return p.bb end
  function p:getSquadLeader() return p.leader end
  plats[key] = p
  return p
end
local function fac(name) return { getData = function() return { stringID = name, name = name } end } end
-- opt: animal, down, robot, race, leader, broken_med, fac
function MK(nm, key, opt)
  opt = opt or {}
  local c = {}
  local pl = PLAT(key)
  local med = setmetatable({}, { __newindex = function(t, k, v) MEDW = MEDW + 1; rawset(t, k, v) end })
  med.knockoutForceTimer = function(self, sec) KO[#KO + 1] = nm .. ":" .. tostring(sec) end
  MEDW = 0
  function c:getPosition() return { x = 100, y = 0, z = 100 } end
  function c:isDead() return false end
  function c:isDown() return (opt.down and not UP[nm]) or false end
  function c:isUnconcious() return false end
  function c:isUnique() return false end
  function c:isPlayerCharacter() return false end
  function c:isInCombatMode() return not CALM[nm] end
  function c:getHandle() return "h_" .. nm end
  function c:getFaction() return fac(opt.fac or "Bandits") end
  function c:getPlatoon() return { me = pl } end
  function c:isAnimal() if opt.animal then return { animal = true } end return nil end
  function c:getRace() return { robot = opt.robot or false, data = { name = opt.race or (opt.animal and "Pack Bull" or "Greenlander") } } end
  function c:getMedical() if opt.broken_med then error("getMedical broken") end return med end
  c.medical = med
  function c:getInventory() return { getAllItems = function() return {} end } end
  if opt.leader then pl.leader = c end
  return c
end
CHARS = {}
local PC = { getPosition = function() return { x = 0, y = 0, z = 0 } end, getHandle = function() return "pc" end,
             getInventory = function() return { getAllItems = function() return {} end } end }
function getPlayerInterface() return { getAllPlayerCharacters = function() return { PC } end } end
function TOWN(name, ty, x, z) return { name = name, getName = function() return name end, townType = ty, getPosition = function() return { x = x, y = 0, z = z } end } end
function getGameWorld() return { getTimeStamp = function() return CLOCK end,
  getCharacterUpdateList = function() local t = {}; for _, c in ipairs(CHARS) do t[c] = true end; return t end,
  factionMgr = { getFactionByStringID = function(_, f) return { warMgr = { getNearestTown = function(_, pos) return TOWNS[f] end } } end },
  gamedata = { getData = function(_, sid) return { stringID = sid } end } } end
Events = { on = function() end }
PARAMS = { enabled = true, scan_seconds = 3, cooldown_seconds = 60, faction_avoid = false }
KMM_Conductor = {
  cfg = function() return { params = { self = PARAMS, guard = { debug_log = "TMPDIR/debug.log" } }, factions = { Bandits = { ftype = 8 } }, player_faction = "player" } end,
  read_json = function(f) if f == "flee.json" then return { factions = { Bandits = { squad = 0.4 }, Holy = { squad = 0.4 }, Drifters = { squad = 0.4 }, Beaks = { squad = 0.4 }, Raiders = { squad = 0.4 }, Nomads = { squad = 0.4 } }, shelter = SHELTER } end return { item_tiers = {} } end,
  state = function() return CSTATE end,
  emit = function(ev) EVS[#EVS + 1] = ev end,
  towns = function() return CTOWNS end,
  rel = function(a, b) return (REL[a] and REL[a][b]) or 0 end,
}
function TICK() CLOCK = CLOCK + 5; DRIFT = 0; KMM_Self._tick() end
function EV(key) for _, e in ipairs(EVS) do if e.squad == key then return e.type .. ":" .. tostring(e.why or e.mode) .. ":" .. e.n .. ":" .. e.down end end return "none" end
function DIS() local d = {}; for k in pairs(KMM_Self.disabled()) do d[#d + 1] = k end; table.sort(d); return table.concat(d, ",") end
'''


def scenario(setup, params=""):
    tmp = tempfile.mkdtemp(prefix="kmm_self_").replace("\\", "/")
    run, get = make_state()
    run(STUBS.replace("TMPDIR", tmp), "stubs")
    run(open(SELF, encoding="utf-8").read(), "Self")
    run(params, "params")
    run(setup, "setup")
    run("TICK()", "tick")
    return run, get, tmp


# 1. A pack bull first in the squad + 4 humans, three down: before it was "(animal) - no retreat", now the squad flees, only humans count.
run, get, tmp = scenario('''
CHARS = { MK("bull", "hn", { animal = true }), MK("p1", "hn", { down = true, leader = true }), MK("p2", "hn", { down = true }),
          MK("p3", "hn", { down = true }), MK("p4", "hn") }''', 'PARAMS.surrender_factions_ftype = {}')
check(get("RUNAWAY.hn") == "nil", "N5: retreat is read from data, no second runAway (runAway=%s)" % get("RUNAWAY.hn"))
check(get('EV("hn")') == "self_retreat:flee:4:3", "B6: losses by humans 3/4, the beast does not count (%s)" % get('EV("hn")'))
check(get("DIS()") in ("", None), "nothing disabled (%s)" % get("DIS()"))

# 2. A pack of only animals is still "fearless".
run, get, tmp = scenario('''
CHARS = { MK("r1", "pack", { animal = true, down = true }), MK("r2", "pack", { animal = true, down = true }), MK("r3", "pack", { animal = true }) }''')
check(get("RUNAWAY.pack") == "nil" and get('EV("pack")') == "none", "an animal pack gets no retreat orders")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("fearless: squad pack (animal)" in log, "log: the pack is marked (animal)")

# 3. Robots are the majority among humans (3/4): fearless; a minority (1/4): the squad fears and flees.
run, get, tmp = scenario('''
CHARS = { MK("s1", "sk", { robot = true, down = true }), MK("s2", "sk", { robot = true, down = true }), MK("s3", "sk", { robot = true }), MK("s4", "sk", { down = true }),
          MK("m1", "mx", { robot = true, down = true }), MK("m2", "mx", { down = true }), MK("m3", "mx"), MK("m4", "mx", { down = true }) }''',
                         'PARAMS.surrender_factions_ftype = {}')
check(get("RUNAWAY.sk") == "nil", "robot majority: fearless")
check(get("RUNAWAY.mx") == "nil" and get('EV("mx")') == "self_retreat:flee:4:3", "one robot does not decide for the humans: retreat")

# 4. T-003 shelter. shelter_delay_s after runAway: the faction's own town -> only targetTown (review 3 B1: the package does not change);
# a homeless faction -> the nearest town of an owner the model knows as non-hostile (S1); a nest (townType 0) is not a shelter;
# a hostile owner is not a shelter; not a shelter template, a Predators ambush, a permanent Traces, a campaign are left alone (B1 a).
SH_SETUP = '''
KMM_Gov = { probe_call = function(x, fn, ...) PROBES[x] = (PROBES[x] or 0) + 1; return pcall(fn, ...) end }
PROBES = {}
PARAMS.surrender_factions_ftype = {}
CHARS = { MK("a1", "own", { down = true, fac = "Holy" }), MK("a2", "own", { down = true, fac = "Holy" }), MK("a3", "own", { fac = "Holy" }),
          MK("b1", "drift", { down = true, fac = "Drifters" }), MK("b2", "drift", { down = true, fac = "Drifters" }), MK("b3", "drift", { fac = "Drifters" }),
          MK("c1", "nest", { down = true, fac = "Beaks" }), MK("c2", "nest", { down = true, fac = "Beaks" }), MK("c3", "nest", { fac = "Beaks" }),
          MK("d1", "foe", { down = true, fac = "Raiders" }), MK("d2", "foe", { down = true, fac = "Raiders" }), MK("d3", "foe", { fac = "Raiders" }),
          MK("e1", "guard", { down = true, fac = "Holy" }), MK("e2", "guard", { down = true, fac = "Holy" }), MK("e3", "guard", { fac = "Holy" }),
          MK("f1", "amb", { down = true, fac = "Holy" }), MK("f2", "amb", { down = true, fac = "Holy" }), MK("f3", "amb", { fac = "Holy" }),
          MK("g1", "nat", { down = true, fac = "Holy" }), MK("g2", "nat", { down = true, fac = "Holy" }), MK("g3", "nat", { fac = "Holy" }),
          MK("h1", "camp", { down = true, fac = "Holy" }), MK("h2", "camp", { down = true, fac = "Holy" }), MK("h3", "camp", { fac = "Holy" }),
          MK("i1", "unk", { down = true, fac = "Nomads" }), MK("i2", "unk", { down = true, fac = "Nomads" }), MK("i3", "unk", { fac = "Nomads" }) }
for _, k in ipairs({ "own", "drift", "nest", "foe", "amb", "nat", "camp", "unk" }) do SHELTER["tpl_" .. k] = k end   -- "guard" is not a shelter template
CSTATE.ext.pred_sq = { { k = "amb" } }
KMM_Traces = { persistent = function(k) return k == "nat" end }
PLAT("camp").hasCampaign = function() return { campaign = true } end
TOWNS.Holy = TOWN("Bad Teeth", 2, 900, 100)
TOWNS.Beaks = TOWN("Beak nest", 0, 300, 100)
TOWNS.Traders = TOWN("Stack", 3, 2000, 2000)
CTOWNS = { { sid = "t_stack", name = "Stack", owner = "Traders", x = 2000, z = 2000 }, { sid = "t_far", name = "Far", owner = "Traders", x = 90000, z = 0 } }
REL.Drifters = { Traders = 10 }; REL.Raiders = { Traders = -40 }; REL.Beaks = { Traders = -40 }
'''
run, get, tmp = scenario(SH_SETUP)
check(get("RUNAWAY.own") == "nil" and get("PKG.own") == "nil", "shelter not at once: flight first (pkg=%s)" % get("PKG.own"))
run("TICK(); TICK()", "ticks")
check(get("PLAT('own').bb.targetTown.name") == "Bad Teeth", "own town: targetTown")
check(get("PLAT('drift').bb.targetTown.name") == "Stack", "homeless: the town of a non-hostile owner")
check(all(get("PKG.%s" % k) == "nil" for k in ("own", "drift", "nest", "foe", "guard", "amb", "nat", "camp", "unk")), "review 3 B1: the package changes for nobody")
check(get("PLAT('nest').bb.targetTown") == "nil", "a nest is not a shelter")
check(all(get("PLAT('%s').bb.targetTown" % k) == "nil" for k in ("foe", "guard", "amb", "nat", "camp", "unk")),
      "not a shelter: hostile owner, not a shelter template, ambush, permanent Traces, campaign, owner outside the model (S1)")
check(get("KMM_Self.stats().shelter_skip") == "4", "review 3 B1: 4 foreign squads skipped (%s)" % get("KMM_Self.stats().shelter_skip"))
check(get("KMM_Self.stats().shelter") == "2" and get("KMM_Self.stats().shelter_none") == "3",
      "shelter counters 2/3 (%s/%s)" % (get("KMM_Self.stats().shelter"), get("KMM_Self.stats().shelter_none")))
check(get("PROBES.shelter_target") == "2" and int(get("PROBES.shelter_town") or 0) >= 3, "engine calls under the crash guard")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("shelter: own -> Bad Teeth (town, 800)" in log and "shelter: drift -> Stack (village, " in log, "log: shelter: <squad> -> <town> (<type>, <dist>)")
check("squad nest has none" in log, "log: no shelter")
check("shelter skip: not a shelter template (squad guard, template tpl_guard)" in log and "by reason: " in log and "campaign squad=1" in log,
      "sign: shelter skips by reason")
run("TICK(); TICK(); TICK()", "more")
check(get("KMM_Self.stats().shelter") == "2", "one shelter per flight")
run("for i = 1, 12 do TICK() end", "walk")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("shelter walk: own d0 800 -> 800 to Bad Teeth after" in log, "review 3 S5: the shelter walk line after 60-120 s")
check("not in the scan after" not in log, "T-016: the walk check does not drop itself in the scan that wrote it (clock moves inside a scan)")

# 5. T-016 regroup watch: a squad that ran and stands again out of combat logs regroup with its packages; nothing is written to it.
run, get, tmp = scenario(SH_SETUP + "PLAT('own').bb.getCurrentAIPackageName = function() return PKGNAME or 'Patrol' end\n")
run("TICK(); TICK()", "flee")
run("UP.a1 = true; UP.a2 = true; CALM.a1 = true; CALM.a2 = true; CALM.a3 = true; PKGNAME = 'KMM Retreat and refresh'; for i = 1, 8 do TICK() end", "stand")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("regroup: own" not in log, "review T-016: standing but still on the retreat package is no regroup")
run("PKGNAME = 'Patrol'; for i = 1, 2 do TICK() end", "back")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("regroup: own Holy back on its feet 3/3 after" in log and "package Patrol -> Patrol" in log,
      "T-016: regroup line once the squad is back on its own package")
check(get("RUNAWAY.own") == "nil", "T-016: the watch gives no orders (runAway=%s)" % get("RUNAWAY.own"))
run("for i = 1, 130 do TICK() end", "lost")
log = open(tmp + "/debug.log", encoding="utf-8").read()
check("regroup: drift Drifters not seen standing within 600 s" in log, "T-016: a squad that never stands is logged once when the watch ends")
check(get("DIS()") in ("", None), "nothing disabled (%s)" % get("DIS()"))

print("\nFAIL: %d" % len(FAILS) if FAILS else "\nALL OK")
sys.exit(1 if FAILS else 0)
