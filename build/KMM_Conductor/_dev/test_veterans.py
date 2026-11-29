"""Offline test KMM_Veterans (T-003): a battle event settles veterans in the town pool (capped, aged out); the module
opens the town's own veterans state through KMM_Native.ws_set while the pool is not empty and closes it when the pool
empties; towns without a gate (no bar) take nobody; nothing spawns from Lua; every gate of traces.json is a town_info town.
python -I -X utf8 build/KMM_Conductor/_dev/test_veterans.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import glob, sys, tempfile  # noqa: E401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_vet_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261123)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Veterans.lua", encoding="utf-8").read(), "KMM_Veterans.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
WS = {}; SETS = 0
KMM_Native = { ws_set = function(sid, v) if not tostring(sid):match("%-KMM_Traces%.mod$") then return false end; WS[sid] = v; SETS = SETS + 1; return true end,
               ws_get = function(sid) return WS[sid] end }
local C, V = KMM_Conductor, KMM_Veterans
C.reset()
V.cfg.log = "TMPDIR/veterans.log"
local pf = C.cfg().player_faction
local TW, T2
for _, t in ipairs(C.towns()) do
  if t.owner and t.owner ~= pf then if not TW then TW = t elseif not T2 then T2 = t end end
end
check(TW and T2, "two towns")
V._set_gates({ [TW.sid] = "901-KMM_Traces.mod" })   -- T2 has no bar: no gate
local spawns0 = #SPAWNS
local function pump(n) for i = 1, n do CLOCK = CLOCK + 40; DAYV = DAYV + 0.01; FIRE("GameWorld::charsUpdate", {}) end end
pump(2)
V.cfg.chance.raid = 1; V.cfg.leave_chance = 0
local x = V.state()
check(x and next(x.towns) == nil, "empty pool")
check(WS["901-KMM_Traces.mod"] == nil and SETS == 0, "no call while the pool is empty (data keeps the gate closed): " .. SETS)
for i = 1, 10 do C.emit({ type = "raid", a = pf, b = TW.owner, town_sid = TW.sid, town_name = TW.name, text = "t" }) end
check(x.towns[TW.sid] and #x.towns[TW.sid] == V.cfg.pool_max, "pool capped: " .. tostring(x.towns[TW.sid] and #x.towns[TW.sid]))
C.emit({ type = "raid", a = pf, b = T2.owner, town_sid = T2.sid, town_name = T2.name, text = "t" })
check(x.towns[T2.sid] == nil, "town without a bar takes nobody")
check(V.add("no_such_town", "raid", 1) == false, "unknown town rejected")
local S = C.state()
local ev0 = 0; for _, e in ipairs(S.events) do if e.type == "veteran_settled" then ev0 = ev0 + 1 end end
check(ev0 == 1, "one settled rumour (gap): " .. ev0)
pump(2)
check(WS["901-KMM_Traces.mod"] == true, "gate open while the pool keeps veterans")
local s0 = SETS; pump(20)
check(SETS == s0, "no ws_set without a change: " .. (SETS - s0))
WS["901-KMM_Traces.mod"] = nil; pump(20)   -- after a load the override is gone: re-synced
check(WS["901-KMM_Traces.mod"] == true, "gate re-synced after the override was lost")
V.cfg.max_age = 3
for d = 1, 6 do DAYV = math.floor(DAYV) + 1.01; pump(3) end
check(x.towns[TW.sid] == nil, "pool aged out")
check(WS["901-KMM_Traces.mod"] == false, "gate closed when the pool is empty")
V.cfg.max_age = 45
C.emit({ type = "raid", a = pf, b = TW.owner, text = "t" })   -- R7: a field battle names no town
check(x.towns[TW.sid] and #x.towns[TW.sid] == 1, "field battle: survivors go to the beaten side's bar town")
check(#SPAWNS == spawns0, "no spawn from Lua: " .. (#SPAWNS - spawns0))
check(not V.disabled(), "not disabled")
local ser = C.serialize()
check(type(ser) == "string" and #ser > 0, "serialize")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
# review S7: a gate only for a town of the conductor's town_info (others never get a battle event, the gate would never open)
import json  # noqa: E402
_tj = _kp_os.path.join(KMM_ROOT, "build", "KMM_Conductor", "traces.json")
if _kp_os.path.exists(_tj):
    _kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "build"))
    _ti = __import__("conductor_data").load().get("town_info", {})
    _gates = json.load(open(_tj, encoding="utf-8")).get("veteran_ws", {})
    _bad = sorted(k for k in _gates if k not in _ti)
    if not _gates or _bad:
        r = f"FAIL: veteran gates outside town_info: {_bad[:5]} (gates {len(_gates)})" if r.startswith("OK") else r
print(r)
sys.exit(0 if r.startswith("OK") else 1)
