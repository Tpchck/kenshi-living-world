"""R-bridge (scripts/init/kmm_bridge.lua) on stubs, real lua51.dll of KenshiLua:
self-check ok/fail, force-read gate, weak states set and cleared through ws_set, ripple to allies with the engine call
and its multiplier, re-entry guard, ripple fail switches ripple off, LOAD GATE / runtime_off, a reload checks again.
python -I -X utf8 build/KMM_Native/_dev/test_bridge.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import ctypes
import os
import sys
import tempfile

DLL = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860\3817000612\lua51.dll"
B = (KMM_ROOT + r"\build\KMM_Native\scripts")
TMP = tempfile.mkdtemp(prefix="kmm_bridge_").replace("\\", "/")

L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]), ("lua_settop", [ctypes.c_void_p, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p


def run(st, code, name, ret=False):
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 1 if ret else 0, 0):
        msg = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
        L.lua_settop(st, 0)
        raise RuntimeError(name + ": " + msg)
    if ret:
        v = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, 0)
        return v.decode("utf-8", "replace") if v else ""


STUBS = r'''
LOG = {}
KenshiLua = { log = function(m) LOG[#LOG + 1] = m end }
local real_open = io.open
io.open = function(p, m) if p:find("debug.log", 1, true) then return real_open("TMPDIR/debug.log", m) end return real_open(p, m) end
EV = {}
Events = { on = function(name, fn) EV[name] = fn end }
OV, FORCE, NATIVE_OK, OWN_OK = {}, {}, true, true
local Nat = {}
function Nat.is_own_ws(s) return OWN_OK end
function Nat.ws_set(s, v) OV[s] = v; return true end
function Nat.ws_get(s) return OV[s] end
function Nat.getFactionForce(f) return FORCE[f] end
setmetatable(Nat, { __index = function(t, k) if k == "available" then return NATIVE_OK end end })
rawset(_G, "KMM_Native", Nat)
REL, CALLS, AFFECT_FAIL = {}, {}, false
local function fac(id)
  local f = { data = { stringID = id, name = id } }
  function f:getData() return self.data end
  f.relations = { me = f }
  function f.relations:getFactionRelation(o) return (REL[id] or {})[o.data.stringID] or 0 end
  function f.relations:affectRelations(o, et, mult)
    if AFFECT_FAIL then error("no binding") end
    CALLS[#CALLS + 1] = { id, o.data.stringID, et, mult }
    if EV["FactionRelations::affectRelations"] then EV["FactionRelations::affectRelations"](self, o, et, mult) end
  end
  return f
end
FAC = { P = fac("204-gamedata.base"), HN = fac("HN"), UC = fac("UC"), TG = fac("TG") }
local byid = { ["204-gamedata.base"] = FAC.P, HN = FAC.HN, UC = FAC.UC, TG = FAC.TG }
function getGameWorld() return { factionMgr = { getFactionByStringID = function(_, id) return byid[id] end } } end
BUSY, OFF = false, {}
FOUGHT = true
rawset(_G, "KMM_Deeds", { fought = function(a, b, since) return FOUGHT and a == "204-gamedata.base" and since < os.clock() end })
PROBES, PROBE_OFF = {}, false
rawset(_G, "KMM_Gov", { busy = function() return BUSY end, off = function(n) return OFF[n] end,
                        probe_call = function(k, fn) PROBES[#PROBES + 1] = k; if PROBE_OFF then return false, "off" end return pcall(fn) end,
                        run = function(n, fn, ...) if OFF[n] then return end return fn(...) end })
'''

DATA = r'''
KMM_Bridge._set_data({ probe = "1-KMM_Fix.mod", player_faction = "204-gamedata.base",
  weak = { G1 = { ws = "2-KMM_Fix.mod", name = "Gang One" }, G2 = { ws = "3-KMM_Fix.mod", name = "Gang Two" } },
  weak_params = { enabled = true, period_s = 0, ratio = 0.5, min_total = 4 },
  ripple = { enabled = true, ally_min = 50, mult = 0.5, cooldown_s = 0, harm_events = { 0, 4 },
             factions = { HN = "Holy Nation", UC = "United Cities", TG = "Traders Guild" } } })
'''

N, FAILS = 0, []


def check(c, what):
    global N
    N += 1
    if not c:
        FAILS.append(what)


def q(st, expr):
    return run(st, "return tostring(" + expr + ")", "q", ret=True)


def fresh(force_player=True):
    st = L.luaL_newstate()
    L.luaL_openlibs(st)
    run(st, STUBS.replace("TMPDIR", TMP), "stubs")
    run(st, open(os.path.join(B, "init", "kmm_bridge.lua"), encoding="utf-8").read(), "kmm_bridge.lua")
    run(st, DATA, "data")
    if force_player:
        run(st, 'FORCE["204-gamedata.base"] = { squads = 2, chars = 6, dead_squads = 0 }', "player force")
    return st


def tick(st):
    run(st, 'EV["GameWorld::charsUpdate"]()', "tick")


# self-check ok; weak states from the live force read
st = fresh()
run(st, 'FORCE.G1 = { squads = 2, dead_squads = 3 }; FORCE.G2 = { squads = 5, dead_squads = 1 }', "force")
tick(st)
check(q(st, "KMM_Bridge.ok()") == "true", "self-check ok")
check(any("ws bridge ok" in x for x in q(st, "table.concat(LOG, '|')").split("|")), "log ws bridge ok")
check(q(st, 'OV["1-KMM_Fix.mod"]') == "true", "probe set")
check(q(st, 'OV["2-KMM_Fix.mod"]') == "true", "G1 weak (3 dead of 5)")
check(q(st, 'OV["3-KMM_Fix.mod"]') == "false", "G2 not weak (1 dead of 6)")
run(st, 'FORCE.G1 = { squads = 4, dead_squads = 1 }', "recovered")
tick(st)
check(q(st, 'OV["2-KMM_Fix.mod"]') == "false", "G1 recovered -> state off")
check("bridge weak Gang One = false" in q(st, "table.concat(LOG, '|')"), "weak change logged")
# amount overload looks like event 4, but the player hit nobody: no ripple
run(st, 'FOUGHT = false; REL.HN = { UC = 60 }; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 1); FOUGHT = true', "no fight")
tick(st)
check(q(st, "#CALLS") == "0", "no ripple without a hit by the player")
# ripple: player harms HN; UC is HN's ally, TG is not
run(st, 'REL.HN = { UC = 60, TG = 10 }; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2)', "ripple")
check(q(st, "#CALLS") == "0", "no engine call inside the callback")
tick(st)
check(q(st, "#CALLS") == "1", "one ally hears it (engine call, no recursion)")
check("relation 0 -> 0" in q(st, "table.concat(LOG, '|')"), "ripple logs the relation before and after")
run(st, 'BUSY_SEEN = nil; local o = FAC.UC.relations.affectRelations; FAC.UC.relations.affectRelations = function(self, ...) BUSY_SEEN = KMM_Bridge.busy(); return o(self, ...) end; REL.HN = { UC = 60 }; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2); EV["GameWorld::charsUpdate"](); FAC.UC.relations.affectRelations = o', "busy during ripple")
check(q(st, "tostring(BUSY_SEEN)") == "true" and q(st, "tostring(KMM_Bridge.busy())") == "false", "T-010 (7): KMM_Bridge.busy() is true while the ripple calls the engine, false after")
check(q(st, "CALLS[1][1] .. '>' .. CALLS[1][2] .. ':' .. CALLS[1][3] .. ':' .. CALLS[1][4]") == "UC>204-gamedata.base:4:1", "UC gets event 4 at mult 2*0.5")
run(st, 'CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 7, 2)', "help event")
tick(st)
check(q(st, "#CALLS") == "0", "help events do not ripple")
run(st, 'CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.UC, 4, 2)', "npc vs npc")
tick(st)
check(q(st, "#CALLS") == "0", "only the player's harm ripples")
run(st, 'OFF.bridge = true; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2); OFF.bridge = false', "off")
tick(st)
check(q(st, "#CALLS") == "0", "runtime_off silences ripple")
run(st, 'AFFECT_FAIL = true; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2); EV["GameWorld::charsUpdate"](); AFFECT_FAIL = false', "fail")
check("ripple fail" in q(st, "table.concat(LOG, '|')"), "ripple fail logged")
run(st, 'CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2)', "after fail")
tick(st)
check(q(st, "#CALLS") == "0", "ripple off after a failed engine call")
# reload: check again, recompute
run(st, 'OV = {}; EV["PlayerInterface::loadFromSerialise"]()', "load")
tick(st)
check(q(st, 'OV["1-KMM_Fix.mod"]') == "true" and q(st, 'OV["3-KMM_Fix.mod"]') == "false", "reload: probe and states again")
# LOAD GATE
run(st, 'OV = {}; BUSY = true; EV["PlayerInterface::loadFromSerialise"]()', "busy")
tick(st)
check(q(st, 'OV["1-KMM_Fix.mod"]') == "nil", "nothing while loading")

# the probe path: the engine call goes under the key ripple_affect; a crash lock switches the ripple off without a call
st = fresh()
tick(st)
run(st, 'REL.HN = { UC = 60 }; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2)', "probe")
tick(st)
check(q(st, "PROBES[1]") == "ripple_affect" and q(st, "#CALLS") == "1", "the first call goes under the probe key")
run(st, 'PROBE_OFF = true; CALLS = {}; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2)', "locked")
tick(st)
check(q(st, "#CALLS") == "0" and "ripple off: crash lock" in q(st, "table.concat(LOG, '|')"), "a crash lock: no call, said plainly")

# self-check fail: plugin missing -> silent
st = fresh()
run(st, 'NATIVE_OK = false; FORCE.G1 = { squads = 1, dead_squads = 9 }', "no native")
tick(st)
check(q(st, "KMM_Bridge.ok()") == "false", "self-check fail")
check("ws bridge fail" in q(st, "table.concat(LOG, '|')"), "log ws bridge fail")
check(q(st, 'OV["2-KMM_Fix.mod"]') == "nil", "silent bridge sets nothing")
run(st, 'CALLS = {}; REL.HN = { UC = 60 }; EV["FactionRelations::affectRelations"](FAC.HN.relations, FAC.P, 4, 2)', "ripple silent")
tick(st)
check(q(st, "#CALLS") == "0", "silent bridge: no ripple")

# force read gate: player platoons unseen -> weak states stay vanilla
st = fresh(force_player=False)
run(st, 'FORCE.G1 = { squads = 1, dead_squads = 9 }', "g1")
tick(st)
check(q(st, "KMM_Bridge.ok()") == "true", "bridge ok without force read")
check("force read fail" in q(st, "table.concat(LOG, '|')"), "force read fail logged")
check(q(st, 'OV["2-KMM_Fix.mod"]') == "nil", "no weak state without a trusted force read")

if FAILS:
    print("FAIL", FAILS)
    sys.exit(1)
print("OK %d checks" % N)
