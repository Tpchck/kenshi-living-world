"""Offline test X3-hook: blows in a fair duel (KMM_Diplo.duel) give no player_raid/attack_on_player and no Nemesis memory.
python -I -X utf8 build/KMM_Conductor/_dev/test_x3_hit_skip.py -> OK N."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile, glob

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_x3h_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local KC = KMM_C_INT
local pf = KC.CFG.player_faction
local vf; for fid in pairs(KC.S.F) do if fid ~= pf then vf = fid; break end end
check(pf ~= nil and vf ~= nil, "factions present")
local function ch(isp, fid)
  local f = { getData = function() return { stringID = fid } end }
  return { isPlayerCharacter = function() return isp end, getFaction = function() return f end }
end
local EV = {}
C.subscribe("player_raid", function(e) EV[#EV + 1] = e.type end)
C.subscribe("attack_on_player", function(e) EV[#EV + 1] = e.type end)
local hits = 0
KMM_Nemesis = { on_player_hit = function() hits = hits + 1 end, on_player_attacked = function() hits = hits + 1 end }
local DUEL = true
KMM_Diplo = { duel = function() return DUEL and { fid = vf } or nil end }
-- duel: the player hits the leader and the leader hits the player
KC.last_hit = {}
KC.on_hit(ch(false, vf), nil, nil, ch(true, pf))
KC.on_hit(ch(true, pf), nil, nil, ch(false, vf))
check(#EV == 0, "duel hits emit nothing: " .. #EV)
check(hits == 0, "duel hits skip Nemesis: " .. hits)
-- not a duel: the usual behaviour
DUEL = false; KC.last_hit = {}
KC.on_hit(ch(false, vf), nil, nil, ch(true, pf))
KC.on_hit(ch(true, pf), nil, nil, ch(false, vf))
check(#EV == 2, "normal hits emit raid+attack: " .. #EV)
check(hits == 2, "normal hits reach Nemesis: " .. hits)
-- Diplo with an error: the usual behaviour, no failure
KMM_Diplo = { duel = function() error("boom") end }; EV = {}; KC.last_hit = {}
C.subscribe("player_raid", function(e) EV[#EV + 1] = e.type end)
KC.on_hit(ch(false, vf), nil, nil, ch(true, pf))
check(#EV >= 1, "diplo error -> normal path")
KMM_Diplo = nil
check(KC.duel(vf) == false, "no Diplo -> not a duel")
KMM_Diplo = { duel = function() return { fid = vf } end }
check(KC.duel(vf) == true, "active duel for the faction")
check(KC.duel(pf) == false, "active duel does not match another faction")
KMM_Diplo.duel = function() return nil end
check(KC.duel(vf) == false, "no active duel")
KMM_Diplo.duel = nil
check(KC.duel(vf) == false, "missing duel accessor")
KMM_Diplo = nil
'''
run(TEST.replace("TMPDIR", TMP), "test")
run("RES = N .. '|' .. table.concat(FAILS, ' ;; ')", "res")
run("io.write('')")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RES")
res = L.lua_tolstring(st, -1, None).decode("utf-8")
n, fails = res.split("|", 1)
if fails:
    for f in fails.split(" ;; "):
        print("FAIL:", f)
    sys.exit(1)
print("OK", n)
