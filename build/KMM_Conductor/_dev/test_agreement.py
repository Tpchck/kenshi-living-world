"""Offline test T-011: verb agreement and article for a faction name in event texts (KC.plural, KC.verb, KC.their, KC.the, KC.name)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import ctypes, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_agree_").replace("\\", "/")
L, st = _lh.open_lua(DLL)
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local F = C.cfg().factions
F["t_reavers"] = { name = "Reavers" }
F["t_hn"] = { name = "Holy Nation" }
F["t_dust"] = { name = "Dust Bandits" }
F["t_the"] = { name = "The Hive" }
F["t_raw"] = { name = "5007288-Soulbody.mod" }
F["t_cities"] = { name = "United Cities" }
F["t_ss"] = { name = "Nameless" }
check(C.verb("t_reavers", "has", "have") == "have", "Reavers have")
check(C.verb("t_hn", "has", "have") == "has", "Holy Nation has")
check(C.verb("t_dust", "is", "are") == "are", "Dust Bandits are")
check(C.verb("t_cities", "grows", "grow") == "grow", "United Cities grow")
check(C.verb("t_ss", "is", "are") == "is", "Nameless is")
check(C.verb("t_none", "has", "have") == "has", "unnamed band singular")
check(C.verb("t_raw", "has", "have") == "has", "a raw sid is no name: a band, singular")
check(C.their("t_reavers") == "their" and C.their("t_hn") == "its" and C.their("t_none") == "its", "their/its")
check(C.name("t_none") == "a band" and C.name("t_raw") == "a band", "generic phrase, never a sid")
check(C.name_known("t_raw") == nil and C.name_known("t_none") == nil, "no known name")
check(C.the("t_hn") == "the Holy Nation" and C.the("t_the") == "the Hive" and C.the("t_none") == "a band", "article")
F["t_fog"] = { name = "Fogmen", plural = true }
F["t_bones"] = { name = "Band of Bones", plural = false }
check(C.verb("t_fog", "has", "have") == "have", "flag plural: Fogmen have")
check(C.verb("t_bones", "has", "have") == "has", "flag singular: Band of Bones has")
check(C.cfg_name and C.cfg_name("t_hn") == "Holy Nation" and C.cfg_name("t_none") == "", "model name for identity matches")
local pf = C.cfg().player_faction
check(C.name_known(pf) == C.cfg().factions[pf].name, "player faction keeps the model name")
local last
C.subscribe = C.subscribe
local ev = C.emit({ type = "t_agree2", a = "t_none", b = "t_hn", text = "x" })
check(ev and ev.attacker == "" and ev.defender == "Holy Nation", "emit: no name -> empty, not a sid")
local got
local ok = pcall(C.emit, { type = "t_agree", a = "t_reavers", text = "a band went by" })
check(ok, "emit works")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
''', "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
