"""Offline test Y3 (package 7): the defeated window in KMM_Self - an override of MedicalSystem::canGetUpWakeUp on stubs.
Who won - only Character.lastGuyWhoDefeatedMe (hand -> getCharacter); we hold those defeated by the player and in Nemesis rivals' fights;
the winner is alive and near, the defeated was seen standing in this fight (freshness); keys - hand:toString(), not tostring(hand);
the ko_hold_s limit (30) in real seconds at 1x speed (game hours x getLengthOfHourInRealSeconds), the first scan does not release;
a fallback real-time limit in the override itself;
the handler exists only while someone is held; an error -> all released, the handler removed, the window off. Surrendered B3 are not extended.
python -I -X utf8 build/KMM_Conductor/_dev/test_y3_ko_hold.py -> ALL OK / FAIL, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import re
import sys
import tempfile
sys.path.insert(0, (KMM_ROOT + r"\tools\test")); import log_sandbox; log_sandbox.install()  # noqa: E402,E702  KMM_Self writes to debug.log at load, before cfg -> a log sandbox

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
CLOCK = 100; os.clock = function() return CLOCK end
rawset(_G, "KMM_Gov", { captive = function(ch) local ok, v = pcall(function() return ch.isChained == true end); if ok then return { chained = v } end end })   -- the one reader (R12), here the stub field
GH = 1000; SPEED = 1; NOTIME = false; CAPI = 0; DOWNAPI = {}; LH = 150; NOLH = false; TSN = 0
EVS = {}; RUNAWAY = {}; KO = {}
local plats = {}
function PLAT(key)
  local p = plats[key]
  if p then return p end
  p = { key = key }
  function p:getPlatoonStringID() return key end
  function p:getBlackboard() return { runAway = function() RUNAWAY[key] = (RUNAWAY[key] or 0) + 1 end } end
  function p:getSquadLeader() return p.leader end
  plats[key] = p
  return p
end
local function fac(name) return { getData = function() return { stringID = name, name = name } end } end
GONE = {}
function HAND(nm, c)
  -- tostring(hand) as in sol2: the address of a new copy (different on every getHandle); the stable key - hand:toString()
  return setmetatable({ nm = nm }, { __tostring = function() TSN = TSN + 1; return "userdata: 0x" .. TSN end,
    __index = { getCharacter = function() CAPI = CAPI + 1; if GONE[nm] then return nil end; return c end,
                toString = function() CAPI = CAPI + 1; return "h_" .. nm end } })
end
BY = {}
-- opt: down, combat, fac, leader, by (the winning character), dead, animal
function MK(nm, key, opt)
  opt = opt or {}
  local c = { O = opt, nm = nm }
  local pl = PLAT(key)
  function c:getPosition() return { x = opt.x or 100, y = 0, z = opt.z or 100 } end
  function c:isDead() return opt.dead or false end
  function c:isDown() CAPI = CAPI + 1; DOWNAPI[key] = (DOWNAPI[key] or 0) + 1; return opt.down or false end
  function c:isUnconcious() CAPI = CAPI + 1; DOWNAPI[key] = (DOWNAPI[key] or 0) + 1; return false end
  function c:isUnique() return false end
  function c:isPlayerCharacter() return opt.player or false end
  function c:isInCombatMode() if opt.combat ~= nil then return opt.combat end; return not opt.down end
  function c:getHandle() CAPI = CAPI + 1; return HAND(nm, c) end
  function c:getName() return nm end
  function c:getFaction() return fac(opt.fac or "Bandits") end
  function c:getPlatoon() return { me = pl } end
  function c:isAnimal() if opt.animal then return { animal = true } end return nil end
  function c:getRace() return { robot = false, data = { name = "Greenlander" } } end
  function c:getMedical() return { knockoutTimer = opt.kt or 0, knockoutForceTimer = function(self, sec) KO[#KO + 1] = nm .. ":" .. tostring(sec); self.knockoutTimer = sec; opt.down = true end } end
  function c:getInventory() return { getAllItems = function() return {} end } end
  if opt.by then c.lastGuyWhoDefeatedMe = HAND(opt.by.nm, opt.by) end
  if opt.leader then pl.leader = c end
  BY[nm] = c
  return c
end
-- MedicalSystem: field me (access = an engine call)
function MED(c, broken)
  return setmetatable({}, { __index = function(_, k) CAPI = CAPI + 1; if broken then error("me broken") end; if k == "me" then return c end end })
end
CHARS = {}
PC = MK("Hero", "player_squad", { player = true, fac = "player", x = 0, z = 0 })
OTHER_PC = PC
function getPlayerInterface() return { getAllPlayerCharacters = function() return { PC } end } end
function getGameWorld() return { getTimeStamp = function() return CLOCK end,
  getTimeStamp_inGameHours = function() if NOTIME then error("no time") end; return { getTotalHours = function() return GH end } end,
  getLengthOfHourInRealSeconds = function() if NOLH then error("unbound") end; return LH end,
  getCharacterUpdateList = function() local t = {}; for _, c in ipairs(CHARS) do t[c] = true end; return t end } end
HID, HANDLERS, ONS, OFFS = 0, {}, 0, 0
Events = {
  on = function(name, fn) HID = HID + 1; HANDLERS[HID] = { name = name, fn = fn }; if name == "MedicalSystem::canGetUpWakeUp" then ONS = ONS + 1 end; return HID end,
  off = function(id) if HANDLERS[id] then HANDLERS[id] = nil; OFFS = OFFS + 1 end end }
function OVR(med, dv)   -- like the core: all override handlers in turn, the first non-nil
  for _, h in pairs(HANDLERS) do
    if h.name == "MedicalSystem::canGetUpWakeUp" then local v = h.fn(med, dv); if v ~= nil then return v end end
  end
  return nil
end
function NHOOK() local n = 0; for _, h in pairs(HANDLERS) do if h.name == "MedicalSystem::canGetUpWakeUp" then n = n + 1 end end; return n end
PARAMS = { enabled = true, scan_seconds = 3, cooldown_seconds = 60, faction_avoid = false, surrender_factions_ftype = {} }
STATE = {}
RIVALS = {}
KMM_Nemesis = { rivals = function() return RIVALS end }
KMM_Conductor = {
  cfg = function() return { params = { self = PARAMS, guard = { debug_log = "TMPDIR/debug.log" } }, factions = { Bandits = { ftype = 8 } }, player_faction = "player" } end,
  read_json = function() return { item_tiers = {} } end,
  emit = function(ev) EVS[#EVS + 1] = ev end,
  state = function() return STATE end,
}
function TICK(sec) sec = sec or 3; CLOCK = CLOCK + sec; GH = GH + sec * SPEED / LH; KMM_Self._tick() end   -- a game hour = LH real s at 1x
-- warm-up: those who lie down by the scenario first stand in the fight (freshness mark KO.up), then lie down
function WARM() local d = {}; for _, c in ipairs(CHARS) do if c.O.down then d[#d + 1] = c; c.O.down = false end end; TICK(); for _, c in ipairs(d) do c.O.down = true end end
function KOS() return KMM_Self.ko() end
function HELD(nm) return KOS().hold["h_" .. nm] ~= nil end
function DIS() local d = {}; for k in pairs(KMM_Self.disabled()) do d[#d + 1] = k end; table.sort(d); return table.concat(d, ",") end
'''


def scenario(setup, params="", warm=True):
    tmp = tempfile.mkdtemp(prefix="kmm_y3_").replace("\\", "/")
    run, get = make_state()
    run(STUBS.replace("TMPDIR", tmp), "stubs")
    run(open(SELF, encoding="utf-8").read(), "Self")
    run(params, "params")
    run(setup, "setup")
    run("WARM(); TICK()" if warm else "TICK()", "tick")
    return run, get, tmp


def log_of(tmp):
    try:
        return open(tmp + "/debug.log", encoding="utf-8").read()
    except OSError:
        return ""


# 1. The player knocked a bandit down: the window is open, the override holds only him and only when the core allows him to get up; the hot path is cheap.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
check(get("KOS().n") == "1" and get('HELD("b2")') == "true", "the one defeated by the player is taken into the window (n=%s)" % get("KOS().n"))
check(get("ONS") == "1" and get("NHOOK()") == "1", "override registered once (on=%s)" % get("ONS"))
check(get('OVR(MED(BY.b2), true)') == "false", "we hold: the core says 'get up' -> false")
check(get('OVR(MED(BY.b2), false)') == "nil", "the core holds anyway -> nil (vanilla)")
check(get('OVR(MED(BY.b1), true)') == "nil", "another character -> the vanilla answer")
run("CAPI = 0; OVR(MED(BY.b1), false); C0 = CAPI; CAPI = 0; OVR(MED(BY.b2), true); C1 = CAPI")
check(get("C0") == "0", "hot path at defaultVal=false: 0 engine calls (%s)" % get("C0"))
check(int(get("C1")) <= 3, "hold hot path: <=3 calls (me, getHandle, handle->string) (%s)" % get("C1"))
check("KO hold: b2 (Bandits) by Hero why=player" in log_of(tmp), "the 'KO hold:' marker in debug.log")
check(get("DIS()") in ("", None), "nothing disabled (%s)" % get("DIS()"))

# 2. Timeout in real seconds at 1x (game hours x hour length): the first scan does not release; window 22.5..30 s; when sped up - the same
#    converted to 1x (fewer real seconds); then release, the handler removed, we do not take again.
for speed in (1, 3, 5):
    run, get, tmp = scenario('''SPEED = %d; CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''' % speed)
    run("TICK()")
    check(get('HELD("b2")') == "true", "speed %d: the first scan after taking does not release (H1)" % speed)
    run("G0 = GH; C0 = CLOCK - 3; for i = 1, 40 do if not HELD('b2') then break end; TICK() end; HELDS = (GH - G0) * LH + 3 * SPEED; REAL = CLOCK - C0")
    held, real = float(get("HELDS")), float(get("REAL"))
    check(get('HELD("b2")') == "false" and 22 <= held <= 30.5, "speed %d: released by timeout, held %.1f s at 1x (22..30), real %.0f" % (speed, held, real))
    m = re.search(r"KO release: b2 why=timeout held=(\d+)s", log_of(tmp))
    check(bool(m) and 20 <= int(m.group(1)) <= 30, "speed %d: the 'KO release: ... why=timeout' marker (%s)" % (speed, m and m.group(0)))
    check("game hour = 150.0 real s" in log_of(tmp), "speed %d: the hour length from the core in debug.log" % speed)
    run("TICK(); TICK()")
    check(get("NHOOK()") == "1" and get("OFFS") == "0", "speed %d: the override stays since load when there is nobody to hold (off=%s)" % (speed, get("OFFS")))   # 2026-11-15: registration at load
    check(get('HELD("b2")') == "false" and get("ONS") == "1", "speed %d: the same character is not taken again" % speed)
    check(get('OVR(MED(BY.b2), true)') == "nil", "speed %d: after the release - vanilla" % speed)

# 2b. No hour length -> the window by real clock (os.clock), the same 22..30 s.
run, get, tmp = scenario('''NOLH = true; SPEED = 3; CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("C0 = CLOCK; for i = 1, 40 do if not HELD('b2') then break end; TICK() end; REAL = CLOCK - C0")
real = float(get("REAL"))
check("window on real clock" in log_of(tmp) and 22 <= real <= 33, "without hour length: window by os.clock, %.0f real s" % real)

# 2c. Freshness (M2): the defeated was not seen standing in the fight / the winner is dead / the winner is far -> we do not hold.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''', warm=False)
check(get("KOS().n") == "0" and get("ONS") == "1", "lay down before the fight (an old winner in the core's field): we do not hold")
run, get, tmp = scenario('''local dead = MK("Hero2", "player_squad", { player = true, fac = "player", dead = true })
CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = dead }) }''')
check(get("KOS().n") == "0", "the winner is dead: we do not hold")
run, get, tmp = scenario('''local far = MK("Hero3", "player_squad", { player = true, fac = "player", x = 9000, z = 9000 })
CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = far }) }''')
check(get("KOS().n") == "0", "the winner is far from the defeated: we do not hold")
check(get("TSN") == "0", "tostring(hand) is not used as a key (%s)" % get("TSN"))

# 3. The winner is neither the player nor a rival / there is no winner -> the window does not open, the handler is not registered.
run, get, tmp = scenario('''local npc = MK("thug", "other", { fac = "Guards" })
CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = npc }), MK("b3", "bs", { down = true }) }''')
check(get("KOS().n") == "0" and get("ONS") == "1", "another's victory / no winner: we do not hold, the override is not set")

# 4. A rivals' fight with the player present: the winner or the defeated is from a Nemesis rival's squad (o.pk).
run, get, tmp = scenario('''RIVALS = { { pk = "rsq", n = "Gor" } }
local gor = MK("Gor", "rsq")
CHARS = { gor, MK("t1", "town", { fac = "Guards" }), MK("t2", "town", { fac = "Guards", down = true, by = gor }),
          MK("r2", "rsq", { down = true, by = BY.t1 or MK("t9", "town2", { fac = "Guards" }) }) }''')
check(get('HELD("t2")') == "true" and get('HELD("r2")') == "true", "a rival won / a rival was defeated - both in the window")
lg = log_of(tmp)
check("why=rival_win" in lg and "why=rival_down" in lg, "the reasons rival_win and rival_down in the log")

# 5. Release: bound (isChained), finished off, got up himself, the player left, vanished from the world.
for why, act in (("tied", "BY.b2.isChained = true"), ("dead", "BY.b2.O.dead = true"), ("up", "BY.b2.O.down = false"),
                 ("left", "PC.O.x = 90000"), ("gone", "GONE.b2 = true")):
    run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
    run(act + "; TICK()")
    check(get('HELD("b2")') == "false" and ("KO release: b2 why=" + why) in log_of(tmp), "release why=%s" % why)

# 6. An error in the override: the vanilla answer, all released, the window off, the handler removed in the next tick, the scan alive.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
check(get('OVR(MED(BY.b2, true), true)') == "nil", "broken MedicalSystem: the override returned nil (vanilla)")
check(get("KOS().off") == "true" and get("KOS().n") == "0" and "ko_override" in get("DIS()"), "window off, held ones released (%s)" % get("DIS()"))
run("TICK()")
check(get("NHOOK()") == "0", "override removed in the tick")
check("scan" not in get("DIS()"), "the Self scan is not disabled")
lg = log_of(tmp)
check("KO hold disabled until restart" in lg and "why=off" in lg, "the reason and the release in debug.log")
run('CHARS[#CHARS + 1] = MK("b3", "bs", { down = true, by = PC }); TICK()')
check(get("KOS().n") == "0" and get("ONS") == "1", "no new holds after switching off")

# 7. No game time -> no window (without a timeout in game seconds we do not hold).
run, get, tmp = scenario('''NOTIME = true; CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
check(get("KOS().n") == "0" and get("ONS") == "1" and "no game time" in log_of(tmp), "without game time the window does not open")

# 8. The ko_hold_max ceiling (default 6).
run, get, tmp = scenario('''CHARS = { MK("s0", "big") }
for i = 1, 10 do CHARS[#CHARS + 1] = MK("d" .. i, "big", { down = true, by = PC }) end''')
check(get("KOS().n") == "6", "no more than 6 at once (n=%s)" % get("KOS().n"))

# 10. Fallback real-time limit: the scan stalled - the override stops holding by itself.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("CLOCK = CLOCK + 100")
check(get('OVR(MED(BY.b2), true)') == "nil", "after ko_hard_real_s the override gives vanilla without a scan")

# 11. A world change (another save): all released.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("STATE = {}; TICK()")
check("KO release: b2 why=world" in log_of(tmp), "world change: the previous holds are released why=world")

# 12. One's own (the player's faction) is not held; a stranger squad without a fight is not polled (0 isDown calls).
run, get, tmp = scenario('''RIVALS = { { pk = "rsq" } }; local gor = MK("Gor", "rsq")
CHARS = { gor, MK("p2", "player_squad", { fac = "player", down = true, by = gor }),
          MK("v1", "village", { fac = "Villagers", combat = false }), MK("v2", "village", { fac = "Villagers", down = true, combat = false, by = PC }) }''')
check(get('HELD("p2")') == "false", "a character of the player's faction is not held")
check(get('HELD("v2")') == "false" and get("DOWNAPI.village") == "nil", "a squad without a fight: not a candidate, isDown is not called (%s)" % get("DOWNAPI.village"))

# 13. The whole squad lay down: the window holds by the fight mark (ko_fight_window_s), later - no longer candidates.
run, get, tmp = scenario('''CHARS = { MK("w1", "ws"), MK("w2", "ws") }''')
run("BY.w1.O.down = true; BY.w1.lastGuyWhoDefeatedMe = HAND('Hero', PC); BY.w2.O.down = true; TICK()")
check(get('HELD("w1")') == "true", "the squad lay down entirely - the defeated is in the window by the recent fight mark")
run("for i = 1, 15 do TICK() end; BY.w2.lastGuyWhoDefeatedMe = HAND('Hero', PC); TICK()")
check(get('HELD("w2")') == "false", "after the fight window the squad is no longer a candidate")

# 14. ko_hold = false: nothing is registered.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''', "PARAMS.ko_hold = false")
check(get("KOS().n") == "0" and get("ONS") == "1", "ko_hold=false: the window is off")

# 15. The Self scan was disabled with held ones: the tick switches the window off and removes the override.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("KMM_Self.disabled().scan = true; TICK()")
check(get("KOS().off") == "true" and get("NHOOK()") == "0" and get("KOS().n") == "0", "scan off -> window off, override removed")

# 16. S1: one hold per character per fight - even if the seen entry vanished (cleanup/failure), a repeat no sooner than ko_once_s (120 s);
#     the "KO hold:" line carries the key tail (same-named ones are distinguishable); one line per hold.
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
check("key=h_b2" in log_of(tmp), "the KO hold line has key=<key hand:toString()>")
run("for i = 1, 40 do if not HELD('b2') then break end; TICK() end; KOS().seen = {}; KOS().up['h_b2'] = CLOCK; TICK(); KOS().up['h_b2'] = CLOCK; TICK()")
check(get('HELD("b2")') == "false", "S1: after the release the same character is not taken again within 120 s (seen cleared)")
check(log_of(tmp).count("KO hold: b2 ") == 1, "S1: one KO hold line per character per fight (%d)" % log_of(tmp).count("KO hold: b2 "))
run("CLOCK = CLOCK + 130; KOS().seen = {}; BY.b2.O.down = false; TICK(); BY.b2.O.down = true; TICK()")
check(get('HELD("b2")') == "true" and log_of(tmp).count("KO hold: b2 ") == 2, "S1: a new fight after 120 s - a new hold")

# 23.11: the plugin answers the hold (canGetUpWakeUp on the worker thread does not reach Lua): ko_hold(medical, window) on taking,
#        ko_release on release, in "KO release:" native=<hook answers>, via=native; without the plugin - the fallback knockoutForceTimer (via=timer)
NAT = '''NH = {}; NREL = 0; NASK = 0; NCALL = 0; NMISS = 0; NRASK = nil; NNEAR = nil
KMM_Native = { ko_hold = function(med, s) NH[med] = s; return true end,
               ko_release = function(med) NREL = NREL + 1; if med then NH[med] = nil else NH = {}; return true end; return true, NRASK, NNEAR end,
               ko_stats = function() return { hook = 1, calls = NCALL, asks = NASK, miss = NMISS, held = 0 } end }
rawset(_G, "KMM_Native", KMM_Native)'''
run, get, tmp = scenario(NAT + '''
CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("NHN = 0; NHS = nil; for _, s in pairs(NH) do NHN = NHN + 1; NHS = s end")
check(get('HELD("b2")') == "true" and get("NHN") == "1" and get("NHS") == "30", "plugin: ko_hold(medical, 30) on taking (%s x%s)" % (get("NHS"), get("NHN")))
check("via=native+timer " in log_of(tmp) and get("#KO") == "1", "the plugin is not proven in this session (no hook answer): the core timer lever stays (via=native+timer)")
run("NASK = 7; NCALL = 12; NMISS = 5; for i = 1, 40 do if not HELD('b2') then break end; TICK() end")
lg = log_of(tmp)
run("NHN = 0; for _ in pairs(NH) do NHN = NHN + 1 end")
check(get('HELD("b2")') == "false" and get("NHN") == "0" and int(get("NREL")) >= 1, "plugin: the release removes the hold in the plugin")
check("native=7 via=native" in lg and "asks=7" in lg and "hook_calls=12 hook_miss=5" in lg, "plugin: 'KO release:' carries hook answers, calls/miss (native=7)")
check("KO native hold confirmed" in lg, "T-015 L2 review: the first release with hook answers (asks>0) marks the plugin as proven")
run("CLOCK = CLOCK + 130; KOS().seen = {}; BY.b2.O.down = false; TICK(); BY.b2.O.down = true; TICK()")
check(get('HELD("b2")') == "true" and log_of(tmp).count("KO hold: b2 ") == 2 and log_of(tmp).count("limit=30s via=native key=") == 1 and get("#KO") == "1",
      "T-015 L2 review: after a proven hook answer the next hold is by the plugin only (via=native), knockoutForceTimer is not called")
run, get, tmp = scenario(NAT + '''
CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''')
run("NCALL = 3; for i = 1, 40 do if not HELD('b2') then break end; TICK() end")
check("native=0 via=native-idle+timer hook_calls=3 hook_miss=0" in log_of(tmp), "the plugin was silent: via=native-idle, calls/miss in the line")
run, get, tmp = scenario('''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }''', "PARAMS.ko_native = false")
check(get('HELD("b2")') == "true" and "via=timer" in log_of(tmp), "ko_native=false: the window is held by the core timer (via=timer)")

# T-008 review: per-entry asks and near from the plugin, old DLL ("-"), pcall of ko_stats, core timer only when shorter than the window
NAT2 = '''NH = {}; NRASK = 4; NNEAR = 16; STERR = false; OLD = false
KMM_Native = { ko_hold = function(med, s) NH[med] = s; return true end,
               ko_release = function(med) if med then NH[med] = nil; if OLD then return true end; return true, NRASK, NNEAR end; return true end,
               ko_stats = function() if STERR then error("stats boom") end
                 if OLD then return { hook = 1, calls = 9, asks = 2, held = 0 } end
                 return { hook = 1, calls = 9, asks = 2, miss = 3, near = 16, held = 0 } end }
rawset(_G, "KMM_Native", KMM_Native)'''
SC = '''CHARS = { MK("b1", "bs"), MK("b2", "bs", { down = true, by = PC }) }'''
DRAIN = "for i = 1, 40 do if not HELD('b2') then break end; TICK() end"
run, get, tmp = scenario(NAT2 + "\n" + SC)
run(DRAIN)
check("asks=4 native=4 via=native" in log_of(tmp) and "near=16" in log_of(tmp), "S2/S3: asks and near from the plugin's record (asks=4, near=16)")
run, get, tmp = scenario(NAT2 + "\nOLD = true\n" + SC)
run(DRAIN)
check("hook_miss=- near=-" in log_of(tmp) and "native=0 via=native-idle" in log_of(tmp), "S1: old DLL, hook_miss/near are printed as '-', asks by difference (native=0)")
run, get, tmp = scenario(NAT2 + "\nSTERR = true\n" + SC)
run(DRAIN)
check(get('HELD("b2")') == "false" and "native=4 via=native+timer hook_calls=- hook_miss=-" in log_of(tmp), "N1: ko_stats fails, pcall, window released, asks from the plugin's record")
run, get, tmp = scenario(SC.replace('MK("b2", "bs", { down = true, by = PC })', 'MK("b2", "bs", { down = true, by = PC, kt = 50 })'))
check("timer=50.0->50.0" in log_of(tmp) and get("#KO") == "0", "S4: the core timer is longer than the window, knockoutForceTimer is not called")

print("\nFAIL: %d" % len(FAILS) if FAILS else "\nALL OK")
sys.exit(1 if FAILS else 0)
