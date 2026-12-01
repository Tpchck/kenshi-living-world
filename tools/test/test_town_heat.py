"""Offline test of the town heat (L18): Deeds queue -> Town heat -> fences flip and restore. Stubs only, logs go to a temp folder.
python -I -X utf8 tools/test/test_town_heat.py -> OK"""
import ctypes
import os
import sys
import tempfile

sys.path.append(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
from paths import ROOT  # noqa: E402

DLL = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860\3817000612\lua51.dll"
B = ROOT + r"\build"
TMP = tempfile.mkdtemp(prefix="kmm_heat_").replace("\\", "/")
L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p
st = L.luaL_newstate()
L.luaL_openlibs(st)


def run(code, name):
    code = code.replace("C:/KenshiModMap/", ROOT.replace("\\", "/") + "/")
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0):
        raise RuntimeError(name + ": " + L.lua_tolstring(st, -1, None).decode("utf-8", "replace"))


STUBS = r'''
KMM_TEST = true
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^[A-Z]:/.-/logs/", "TMPDIR/"):gsub("^[A-Z]:/.-/state/", "TMPDIR/"); return real_open(p, m) end
HANDLERS = {}
Events = { on = function(ev, fn, opt) HANDLERS[ev] = fn; return fn end, off = function() end }
DAYV = 100
getGameWorld = function() return { getTimeStamp_inGameHours = function() return { getTotalDays = function() return DAYV end } end } end
TOWN_SID = nil
PC = { isPlayerCharacter = function() return true end,
       getCurrentTownLocation = function() return { isTown = function() return { getOriginalGameData = function() return { stringID = TOWN_SID } end } end } end }
getPlayerInterface = function() return { getAllPlayerCharacters = function() return { PC } end } end
SLOT = {}
KMM_Conductor = { emit = function() end, town_state = function() return SLOT end }
rawset(_G, "KMM_Conductor", KMM_Conductor)
PROBED = 0
KMM_Gov = { probe_call = function(x, fn, ...) PROBED = PROBED + 1; return pcall(fn, ...) end, busy = function() return false end, off = function() return false end }
rawset(_G, "KMM_Gov", KMM_Gov)
function MKFENCE(name, flag, x)
  local p = { _iBuyStolenGoods = flag }
  local ch = { getPlatoon = function() return p end, getName = function() return name end, getPosition = function() return { x = x, y = 0, z = 0 } end }
  local hd = { isValid = function() return true end, getCharacter = function() return ch end }
  return hd, p
end
'''
TMPX = TMP
tmp_lua = STUBS.replace("TMPDIR", TMP)
run(tmp_lua, "stubs")
run(open(B + r"\KMM_Town\scripts\init\kmm_town.lua", encoding="utf-8").read(), "town")
run(open(B + r"\KMM_Conductor\scripts\init\KMM_Deeds.lua", encoding="utf-8").read(), "deeds")

FAILS = []


def check(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


run(r"""
local T = KMM_Town
local d = loadfile("C:/KenshiModMap/build/KMM_Town/scripts/kmm_town_data.lua")()
for sid in pairs(d.towns) do TOWN_SID = sid; break end
local RT = T._rt
HD1, P1 = MKFENCE("fence one", true, 10)    -- buys stolen goods in data
HD2, P2 = MKFENCE("honest", false, 50)      -- never did: must never be touched
RT.town = TOWN_SID
RT.sc = { out = { shop = { HD1, HD2 }, workers = {}, idle = {}, caravan = {} } }
local D = KMM_Deeds._D
local bm = { me = { isPlayerCharacter = function() return true end } }
KMM_Deeds.on_crime(bm, nil, nil, 0, 3)      -- stealing
KMM_Deeds.on_crime(bm, nil, nil, 0, 3)      -- a second witness of the same theft
KMM_Deeds.on_crime(bm, nil, nil, 0, 14)     -- farm eating: no weight
local R = {}
R.queued = D.hq_n
R.heat0 = T.heat(TOWN_SID)
D.heat_drain({ heat = true })
R.sent = D.st.heat_sent
R.heat = T.heat(TOWN_SID)
R.hot = T.heat_hot(TOWN_SID)
R.dup = RT.stats.heat_dup
T._fence(DAYV)
R.f1, R.f2, R.flipped, R.probed = P1._iBuyStolenGoods, P2._iBuyStolenGoods, RT.stats.fence_flipped, PROBED
T._fence(DAYV)
R.flipped2 = RT.stats.fence_flipped
R.kept = SLOT[TOWN_SID].fence and SLOT[TOWN_SID].fence["fence one@3,0"]
DAYV = DAYV + 3                              -- 1.5 - 0.75 = 0.75 < 1
R.cool = not T.heat_hot(TOWN_SID)
T._fence(DAYV)
R.g1, R.g2, R.restored, R.fence_left = P1._iBuyStolenGoods, P2._iBuyStolenGoods, RT.stats.fence_restored, SLOT[TOWN_SID].fence
local sent = D.st.heat_sent                  -- switch off: the queue is read and dropped
KMM_Deeds.on_crime(bm, nil, nil, 0, 4)
D.heat_drain({ heat = false })
R.off_sent = D.st.heat_sent == sent and D.hq_r == D.hq_n
local keys = {}
for k, v in pairs(R) do keys[#keys + 1] = k .. "=" .. tostring(v) end
table.sort(keys)
local f = io.open("TMPDIR/res.txt", "w"); f:write(table.concat(keys, "\n")); f:close()
""".replace("TMPDIR", TMPX), "scenario")
res = dict(l.split("=", 1) for l in open(TMP + "/res.txt", encoding="utf-8").read().split("\n"))
print(res)
check(res["queued"] == "3" and res["heat0"] == "0", "worker handler only queues; no heat before the drain")
check(res["sent"] == "3" and res["heat"] == "1.5" and res["hot"] == "true", "stealing 1.5 once (second witness is a dup), farm eating weighs nothing")
check(res["dup"] == "1", "witness dup counted")
check(res["f1"] == "false" and res["f2"] == "false" and res["flipped"] == "1" and res["probed"] == "1", "hot: the stolen buyer flipped under probe_call, the honest one untouched")
check(res["flipped2"] == "1", "no second flip")
check(res["kept"] == "true", "the data value is kept for the restore")
check(res["cool"] == "true" and res["g1"] == "true" and res["g2"] == "false" and res["restored"] == "1", "after decay the data value is back, never zeroed")
check("fence_left" not in res, "kept record cleared after restore")
check(res["off_sent"] == "true", "switch off: nothing sent")
if FAILS:
    sys.exit(1)
print("OK")
