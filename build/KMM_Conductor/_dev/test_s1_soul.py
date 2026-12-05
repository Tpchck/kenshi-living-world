"""Offline test S1 (T-003): soul echo of KMM_Predators. Deaths from the deed bus (deed killed, ev.n) add up per cell;
nothing by day; at night (engine hours) at a place with >= echo_n deaths and the player 2000..5000 away -> one persistent
Traces request tag=soul_echo (Soulbodies, Faint template, n=1, size 3, from the place); on_spawn -> event predator_soul_echo
with the rumour text and the town; a place once, live groups <= 1, <= 2 a night, a new night again; the player too close or
too far -> none; faction absent -> "soul echo off"; a step error turns off only the echo. No ZoneSmell call at all.
python -I -X utf8 build/KMM_Conductor/_dev/test_s1_soul.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, glob, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_s1_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run(r'''
ZS_CALLS, ZS_LVL = {}, 0
ZONE_NIL = function(v) return false end   -- true -> getZoneMap(v) = nil (zone not loaded)
NO_FAC = {}                               -- fid -> factionMgr returns nil (mod off)
local zs = {}
function zs:addSmell(t, key, pos) ZS_CALLS[#ZS_CALLS + 1] = { t = t, key = key, x = pos.x, z = pos.z }; if t ~= 0 then ZS_LVL = ZS_LVL + 0.5 end end
function zs:getGeneralSmellLevel(t) return ZS_LVL end
local zm = { zoneSmell = zs }
local gw0 = getGameWorld
getGameWorld = function()
  local g = gw0()
  g.zoneMgr = { getZoneMap = function(self, v) if ZONE_NIL(v) then return nil end; return zm end, isZoneLoadedT = function(self, v) return not ZONE_NIL(v) end }
  local fm = g.factionMgr
  g.factionMgr = { getFactionByStringID = function(self, id) if NO_FAC[id] then return nil end; return fm:getFactionByStringID(id) end }
  return g
end
'''.replace("TMPDIR", TMP), "zone stub")
run("math.randomseed(20261115)", "seed")
for f in [p.split("\\")[-1] for p in sorted(glob.glob(B + r"\KMM_Conductor*.lua"))] + ["KMM_Traces.lua", "KMM_Predators.lua"]:
    run(open(B + "\\" + f, encoding="utf-8").read(), f)
run('KMM_Predators.P.sdir = "%s/"' % TMP, "sdir")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, Pr, T = KMM_Conductor, KMM_Predators, KMM_Traces
C.reset()
C.advance(10); C.advance(16); DAYV = 16.5
local P = Pr.P
P.tick_gap = 0; P.daily_chance = 0
local pf = C.cfg().player_faction
local PX, PZ = 100000, 100000
PCS = {}; CHARS = {}
local ch = MKCH("PC1", pf or "player", PX, PZ, { player = true, platoon = "player_squad" })
PCS[1] = ch; CHARS[1] = ch
local function setpos(x, z) ch.getPosition = function() return { x = x, y = 5, z = z } end end
local function pump(n) for i = 1, (n or 1) do CLOCK = CLOCK + 10; DAYV = DAYV + 0.00001; FIRE("GameWorld::charsUpdate", {}) end end
local function rd(p) local f = io.open(p, "r"); if not f then return "" end local s = f:read("*a"); f:close(); return s end
local function lg() return rd("TMPDIR/predators.log") end
local function kill(x, z, n, b) C.emit({ type = "deed", kind = "killed", tone = "harm", a = "fA", b = b or "fB", n = n or 1, x = x, z = z, text = "t" }) end
local REQ = {}
local treq = T.request
T.request = function(j) REQ[#REQ + 1] = j; return true end
local EVS = {}
C.subscribe("predator_soul_echo", function(ev) EVS[#EVS + 1] = ev end)
pump(1)
-- D. echo: deaths at place SX (player at 3000), by day - nothing
local e = Pr.slot()
e.echo = nil
local SX, SZ = PX + 3000, PZ
kill(SX, SZ, 2, "fE1"); kill(SX + 100, SZ, 2, "fE2")
local s = e.echo
local tot = 0; for _, c in pairs(s.c) do for _, r in ipairs(c.h) do tot = tot + r.n end end
check(tot == 4, "D: deaths counted: " .. tot)
check(lg():find("soul echo: death killed x2", 1, true), "D: soul echo marker: death")
DAYV = math.floor(DAYV) + 0.5; pump(2)   -- noon
check(#REQ == 0, "D: no requests by day: " .. #REQ)
-- E. night: one request, parameters
DAYV = math.floor(DAYV) + 0.9; pump(1)   -- 21.6 h
local j = REQ[1] or {}
check(#REQ == 1 and j.tag == "soul_echo" and j.fid == "5007288-Soulbody.mod" and j.sid == "5007709-Soulbody.mod" and j.n == 1 and j.size == 3,
      "E: at night a soul_echo request (fid/sid/n/size): " .. #REQ .. " " .. tostring(j.sid))
check(j.from_x and math.abs(j.from_x - SX) <= 100 and j.on_spawn ~= nil, "E: from the side of the massacre place, on_spawn is present")
check(j.persist == true, "T-003 rule 2: the echo squad is persistent (vanilla AI)")
check(lg():find("soul echo ready: faction 5007288-Soulbody.mod", 1, true) and lg():find("soul echo request: 5007709", 1, true), "E: ready/request markers")
pump(3)
check(#REQ == 1, "E: waiting for the spawn - no second request")
-- F. spawn: a rumour event with the town, an order, a live group
local pl = { getSquadLeader = function() return nil end, getPlatoonStringID = function() return "soul_pl_1" end }
j.on_spawn({ pl })
local ev = EVS[1] or {}
check(#EVS == 1 and type(ev.text) == "string" and (ev.text:lower():find("pale", 1, true) or ev.text:lower():find("glowing", 1, true)) ~= nil, "F: predator_soul_echo event with the rumour text")
check(ev.x == j.from_x and ev.a == "5007288-Soulbody.mod" and (ev.town_name == nil or ev.text:find(ev.town_name, 1, true)), "F: place and town in the event")
check(lg():find("soul echo spawned: 1 squad(s) [soul_pl_1]", 1, true) and (e.stat.soul_echo or 0) == 1, "F: soul echo spawned marker + stat")
-- G. second place the same night: a live group (the squad is found) holds the limit of 1
FAC("5007288-Soulbody.mod").getActivePlatoons = function() return { pl } end
local S2X = PX - 3500
kill(S2X, PZ, 4, "fG1")
CLOCK = CLOCK + 700; pump(1)
check(#REQ == 1, "G: a live group exists -> no new request: " .. #REQ)
-- H. the group vanished -> second place the same night
FAC("5007288-Soulbody.mod").getActivePlatoons = function() return {} end
CLOCK = CLOCK + 700; pump(1)
check(#REQ == 2 and math.abs((REQ[2] or {}).from_x - S2X) <= 100, "H: no group -> request to the second place: " .. #REQ)
REQ[2].on_spawn({})
-- I. third place the same night: cap of 2 per night
FAC("5007288-Soulbody.mod").getActivePlatoons = function() return {} end
P.echo_live_d = 0.0001
kill(PX, PZ + 4000, 4, "fI1")
CLOCK = CLOCK + 700; pump(1)
check(#REQ == 2, "I: cap of 2 per night: " .. #REQ)
-- J. new night: place 3 is possible again; the first place is marked (once per place)
DAYV = math.floor(DAYV) + 1.9; kill(PX, PZ + 4000, 4, "fJ1"); kill(SX, SZ, 4, "fJ2")
CLOCK = CLOCK + 700; pump(1)
local j3 = REQ[3] or {}
check(#REQ == 3 and math.abs((j3.from_z or 0) - (PZ + 4000)) <= 100, "J: new night -> request to a new place, not to the marked one: " .. #REQ)
if j3.on_spawn then j3.on_spawn({}) end
-- K. ring: player right next to it or far away - no
CLOCK = CLOCK + 700
s.nn = 0; s.done = {}; e.echo.c = {}
kill(PX + 500, PZ, 4, "fK1"); kill(PX + 9000, PZ, 4, "fK2")
pump(1)
check(#REQ == 3, "K: place closer than 2000 / farther than 5000 -> no: " .. #REQ)
-- L. Traces refused -> retry in a minute, not after echo_gap
e.echo.c = {}; kill(SX, SZ, 4, "fL1")
T.request = function(jj) REQ[#REQ + 1] = jj; return false end
CLOCK = CLOCK + 700; pump(1)
local nf = #REQ
CLOCK = CLOCK + 65; pump(1)
check(#REQ == nf + 1, "L: Traces refusal -> retry in a minute")
T.request = function(jj) REQ[#REQ + 1] = jj; return true end
-- M. faction not in the game -> quietly switched off
local EC = Pr.ec
EC.ready, EC.chk, EC.chk_t, EC.last = false, 0, -1e9, -1e9
NO_FAC["5007288-Soulbody.mod"] = true
s.nn = 0; s.done = {}; e.echo.c = {}; kill(SX, SZ, 4, "fM1")
local n0 = #REQ
for i = 1, 4 do CLOCK = CLOCK + 70; pump(1) end
check(EC.off == true and #REQ == n0 and lg():find("soul echo off: 5007288-Soulbody.mod not in game", 1, true), "M: no faction -> soul echo off, no requests")
check(not Pr.disabled(), "M: the Predators module is alive")
-- N. a step error switches off only the echo
EC.off, EC.ready = false, true; NO_FAC = {}
local tr = T.request; T.request = function() error("boom") end
s.nn = 0; s.done = {}; e.echo.c = {}; kill(SX, SZ, 4, "fN1")
CLOCK = CLOCK + 700; pump(1)
check(EC.off == true and lg():find("soul echo disabled until restart", 1, true) and not Pr.disabled(), "N: echo error -> only the echo is switched off")
T.request = treq
-- O. the real Traces accepts the request (EXT queue)
check(treq({ tag = "soul_echo", fid = "5007288-Soulbody.mod", sid = "5007709-Soulbody.mod", n = 1, size = 3, from_x = SX, from_z = SZ }) == true, "O: KMM_Traces.request accepts soul_echo")
local sz = 0; for _ in pairs(e.echo.c) do sz = sz + 1 end
check(sz <= P.echo_cells, "state size is bounded")
check(#ZS_CALLS == 0, "T-003: no addSmell at all (ZoneSmell crash 16.11): " .. #ZS_CALLS)
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
