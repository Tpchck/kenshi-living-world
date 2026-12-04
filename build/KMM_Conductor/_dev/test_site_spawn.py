"""Offline test B2 site spawn (KMM_Traces): NAT.site_pick returns a point 300..900 off the event site only inside the proven window
(out of sight, within unseen_max of a player character), else nil (the caller keeps the ring point).
python -I -X utf8 build/KMM_Conductor/_dev/test_site_spawn.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_b2t_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
KMM_Traces.native()
local nat = KMM_Traces._nat
check(type(nat) == "table" and type(nat.site_pick) == "function" and nat.SITE_KIND.refugees and nat.SITE_KIND.garrison, "api present")
local P = C.cfg().params.traces
local px, pz = 0, 0
-- site 5000 from the player: inside the window
local okc, hit = true, 0
for i = 1, 20 do
  local x, z = nat.site_pick({ { px, pz } }, 5000, 0)
  if x then hit = hit + 1; local d = math.sqrt((x - 5000) ^ 2 + z ^ 2); if d < 299 or d > 901 then okc = false end end
end
check(hit > 0 and okc, "in window: points 300..900 off the site, hits " .. hit)
-- a typed town with a real wall radius: the ring starts outside the walls (walls_r+100 is rejected by NAT.walled), so site_pick still lands
C.cfg().town_info = { t1 = { x = 4700, z = 0, type = 1, r = 1200, name = "T1" } }
nat.walled_dirty()
local hit2, ok2 = 0, true
for i = 1, 20 do
  local x, z = nat.site_pick({ { px, pz } }, 4700, 0)
  if x then hit2 = hit2 + 1; local d = math.sqrt((x - 4700) ^ 2 + z ^ 2); if d < 1349 or d > 1901 or nat.walled(x, z) then ok2 = false end end
end
check(hit2 > 0 and ok2, "walled town: points outside the walls, hits " .. hit2)
C.cfg().town_info = {}
nat.walled_dirty()
check(nat.site_pick({ { px, pz } }, 500, 0) == nil, "site beside the player: nil (pop-in)")
check(nat.site_pick({ { px, pz } }, 20000, 0) == nil, "site far outside the window: nil (unproven range)")
check(nat.site_pick({ { px, pz } }, nil, nil) == nil, "no site: nil")
P.site_spawn = false
check(nat.site_pick({ { px, pz } }, 5000, 0) == nil, "switch off: nil")
RESULT = (#FAILS == 0) and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, " | "))
'''.replace("TMPDIR", TMP), "test")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
