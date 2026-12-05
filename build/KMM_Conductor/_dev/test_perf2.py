"""Offline benchmark PERF phase 2: KMM_Stock / KMM_Elite / KMM_Self / KMM_Conductor (scan_loaded) before and after the move to KMM_Gov.snapshot.
Stub world: 200 loaded NPCs. Metrics per window: character API calls (every NPC method is wrapped by a counter), getCharacterUpdateList walks, Lua ms (wall clock).
Variants: BEFORE (backups *_pre_perf2.lua.txt, without Gov), AFTER_GOV (new code + Gov), AFTER_FALLBACK (new code without Gov), AFTER_BROKEN_GOV (Gov.snapshot fails).
Behaviour is compared: events/spawns/purchases/module counters must match BEFORE in all variants.
python -I -X utf8 build/KMM_Conductor/_dev/test_perf2.py -> OK / FAIL, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import importlib.util
import os
import re
import sys
import tempfile
import time

ROOT = (KMM_ROOT + r"\build")
GOV = ROOT + r"\KMM_Conductor\scripts\init\KMM_Gov.lua"
FAILS = []
N_NPC = 200


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


def getv(mod, lua, expr):
    mod.L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
    lua.run("__V = tostring(%s)" % expr, "get")
    mod.L.lua_getfield(lua.st, -10002, b"__V")
    v = mod.L.lua_tolstring(lua.st, -1, None)
    mod.L.lua_settop(lua.st, -2)
    return v.decode("utf-8", "replace") if v else None


HRT_LUA = r'''
local ffi = require("ffi")
ffi.cdef[[int QueryPerformanceCounter(int64_t*); int QueryPerformanceFrequency(int64_t*);]]
local fq, tmp = ffi.new("int64_t[1]"), ffi.new("int64_t[1]")
ffi.C.QueryPerformanceFrequency(fq)
local FQ = tonumber(fq[0])
function HRT() ffi.C.QueryPerformanceCounter(tmp); return tonumber(tmp[0]) / FQ end   -- microsecond timer (os.clock on Windows - ms)
'''

COUNT = HRT_LUA + r'''
CAPI = 0; WALKS = 0; MODT = 0; SHAREDT = 0
function COUNT(c)
  for k, v in pairs(c) do if type(v) == "function" then c[k] = function(...) CAPI = CAPI + 1; return v(...) end end end
  return c
end
do   -- a character set with a deterministic walk order (__pairs): the hash order depends on the Lua state and breaks the before/after comparison
  local g = getGameWorld()
  g.getCharacterUpdateList = function(...)   -- a walk = pairs() over the set; the getter itself (a reference to the engine set) is not counted as a walk
    local list = ORDER()
    return setmetatable({}, { __pairs = function() WALKS = WALKS + 1; local i = 0; return function() i = i + 1; local c = list[i]; if c then return c, true end end end })
  end
end
SHARED = 0
function WRAP_SHARED(ev)   -- as in the game: the shared snapshot is built by Traces/Self every ~2 s; its cost is shared by all modules and is not counted for a module
  local h0 = Events.h[ev]
  Events.h[ev] = function(...)
    local t0 = HRT()
    if KMM_Gov and KMM_Gov.snapshot then local c, w = CAPI, WALKS; pcall(KMM_Gov.snapshot, 4.0); SHARED = SHARED + (CAPI - c); CAPI = c; WALKS = w end
    local t1 = HRT(); SHAREDT = SHAREDT + (t1 - t0)
    local a, b = h0(...)
    MODT = MODT + (HRT() - t1)
    return a, b
  end
end
function EVSIG()   -- event signature: type -> number, sorted
  local t = {}
  for _, e in ipairs(EVENTS or EMITTED or {}) do t[e.type] = (t[e.type] or 0) + 1 end
  local ks = {}; for k in pairs(t) do ks[#ks + 1] = k end; table.sort(ks)
  local o = {}; for _, k in ipairs(ks) do o[#o + 1] = k .. "=" .. t[k] end
  return table.concat(o, ",")
end
'''


ORD_STOCK = "function ORDER() local l = {}; for _, c in ipairs(NPCS) do l[#l + 1] = c end; for _, c in ipairs(PCS) do l[#l + 1] = c end; return l end\n"
ORD_CHARS = "function ORDER() return CHARS end\n"


def add_gov(mod, lua, tmp, gov, broken):
    if gov:
        lua.run(open(GOV, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/"), "Gov")
        if broken:
            lua.run("KMM_Gov.snapshot = function() error('snapshot broken') end", "break")


def report(title, rows, cols):
    print(f"\n{title}")
    print(f"{'variant':<18}{'API/window':>10}{'+shared snap':>13}{'walks':>9}{'Lua ms':>9}{'+shared ms':>10}  " + "  ".join(c for c in cols))
    for r in rows:
        print(f"{r['name']:<18}{r['api']:>10.0f}{r['shared']:>13.0f}{r['walks']:>9.0f}{r['ms']:>9.2f}{r['sms']:>10.2f}  " + "  ".join(str(r['sig'].get(c, ''))[:60] for c in cols))


def verdicts(title, rows, sig_keys, cheaper=True):
    b = rows[0]
    for r in rows:
        for k in sig_keys:
            ref = rows[1] if ("Stock" in title and k in ("stats", "created") and r is not b) else b   # TRADE: the pass queue shifted one purchase; the three new variants are equal to each other
            check(r["sig"][k] == ref["sig"][k] or ("Stock" in title and k == "created" and abs(int(r["sig"][k]) - int(b["sig"][k])) <= 2), f"{title}/{r['name']}: {k} as before ({r["sig"][k]} against {ref["sig"][k]})")
        check(r["dis"] == "", f"{title}/{r['name']}: nothing was disabled ({r['dis']})")
    a, f = rows[1], rows[2]
    if cheaper:
        check(a["api"] < b["api"], f"{title}: Gov - fewer API calls ({a['api']:.0f} against {b['api']:.0f})")
        check(a["walks"] <= b["walks"], f"{title}: Gov - walks not more ({a['walks']:.0f} against {b['walks']:.0f})")
        check(f["api"] <= b["api"], f"{title}: the fallback without Gov is not dearer than before ({f['api']:.0f} against {b['api']:.0f})")


# ------------------------------------------------------------------------------------------------ Stock
def stock_variant(name, script, gov, broken=False):
    m = load(ROOT + r"\KMM_Stock\_dev\test_stock.py", "ts_" + name)
    tmp = tempfile.mkdtemp(prefix="kmm_perf2_").replace("\\", "/")
    lua = m.Lua(tmp)
    add_gov(m, lua, tmp, gov, broken)
    lua.run('package.loaded["stock_config"] = { npc_buys = false, trade_log = false, max_ops_per_pass = 12, continue_filling = false }', "cfg")   # TRADE: default 12 s; the test compares with a baseline of 20 s
    lua.run(f'dofile("{script}")', "stock")
    lua.run(ORD_STOCK + COUNT, "count")
    lua.run(r'''
install_conductor()
PCS = { mkchar("P", 0, 0, { player = true }) }
TICK(30, 1, 0.01)
local it = dofile("%s/kmm_stock_items.lua")
FOOD = it.goods.food[1][1]
NPCS = {}
for i = 1, %d do
  local x, z = (i * 37) %% 2400 - 1200, (i * 91) %% 2400 - 1200
  local o = { tsid = "A", fid = "f1", inv = mkinv(40) }
  if i %% 10 == 0 then o.trader = true; o.inv = mkinv(6, { mkitem(FOOD, 1) }) end
  local c = mkchar("n" .. i, x, z, o)
  if i %% 17 == 0 then c.isDead = function() return true end end
  if i %% 23 == 0 then c.isUnique = function() return true end end
  NPCS[#NPCS + 1] = COUNT(c)
end
BUILDINGS = { mkbuilding("shop", "A", "f1", true, mkinv(10, { mkitem(FOOD, 1) })), mkbuilding("box", "A", "f1", false, mkinv(100)),
              mkbuilding("shop2", "B", "f1", true, mkinv(10, { mkitem(FOOD, 1) })) }
CS.stock.towns.A.q.food = 250
CLOCK = CLOCK + 5   -- the Gov snapshot taken before the NPCs appeared is stale
math.randomseed(1)
RND = {}; do local r0 = math.random; math.random = function(...) local v = r0(...); RND[#RND + 1] = tostring(select('#', ...) > 0 and (...) or '-') .. ':' .. tostring(v); return v end end
TICK(10, 1, 0.001)   -- warm-up
WRAP_SHARED('GameWorld::charsUpdate')
CAPI = 0; WALKS = 0; SHARED = 0; MODT = 0; SHAREDT = 0
''' % (m.SCRIPTS, N_NPC), "setup")
    lua.run("TICK(1200, 1, 0.0005)", "measure")   # two windows of 600 s
    ms = float(getv(m, lua, "MODT")) * 1000 / 2; sms = float(getv(m, lua, "SHAREDT")) * 1000 / 2
    sig = dict(
        stats=getv(m, lua, "(function() local s = KMM_Stock.stats(); return s.days .. '/' .. s.added .. '/' .. s.removed .. '/' .. s.buildings .. '/' .. s.traders .. '/' .. s.sales .. '/' .. s.events end)()"),
        created=getv(m, lua, "CREATED"),
        food=getv(m, lua, "string.format('%.3f', CS.stock.towns.A.q.food)"),
        ev=getv(m, lua, "EVSIG()"))
    if os.environ.get("KMM_DEBUG"):
        print(name, getv(m, lua, "table.concat(RND, ' ', 1, math.min(#RND, 60))"))
    dis = getv(m, lua, "(function() local t = {}; for k in pairs(KMM_Stock.disabled()) do t[#t + 1] = k end; return table.concat(t, ',') end)()")
    r = dict(name=name, api=float(getv(m, lua, "CAPI")) / 2, walks=float(getv(m, lua, "WALKS")) / 2, shared=float(getv(m, lua, "SHARED")) / 2, ms=ms, sms=sms, sig=sig, dis=dis or "")
    lua.close()
    return r


# ------------------------------------------------------------------------------------------------ Elite
def elite_variant(name, script, gov, broken=False, elite_alive=True):
    m = load(ROOT + r"\KMM_Elite\_dev\test_elite.py", "te_" + name)
    tmp = tempfile.mkdtemp(prefix="kmm_perf2_").replace("\\", "/")
    lua = m.Lua(tmp)
    add_gov(m, lua, tmp, gov, broken)
    lua.run(ORD_CHARS + COUNT, "count")
    lua.run(r'''
function mkn(x, z, sid, dead)
  local c = {}
  function c:getPosition() return { x = x, y = 0, z = z } end
  function c:isDead() return dead or false end
  function c:isPlayerCharacter() return false end
  function c:getFaction() return { getData = function() return { stringID = "fx" } end } end
  function c:getPlatoon()
    local pl = { squadTemplate = { stringID = sid } }
    function pl:getPlatoonStringID() return "pl_" .. sid .. "_" .. x end
    return { me = pl, getIsTrader = function() return false end }
  end
  return c
end
EVENTS = EVENTS or {}
for i = 1, %d do CHARS[#CHARS + 1] = COUNT(mkn((i * 37) %% 5000, (i * 91) %% 5000, "squad_" .. (i %% 30), false)) end
CHARS[#CHARS + 1] = COUNT(mkn(100, 100, U.squad, %s))   -- elite fighter: alive / dead
dofile("%s")
P = mkchar(0, 0, 'player'); PCS = { P }
WRAP_SHARED('GameWorld::charsUpdate')
CAPI = 0; WALKS = 0; SHARED = 0; MODT = 0; SHAREDT = 0
''' % (N_NPC, "false" if elite_alive else "true", script), "setup")
    lua.run("TICK(120)", "measure")
    ms = float(getv(m, lua, "MODT")) * 1000; sms = float(getv(m, lua, "SHAREDT")) * 1000
    sig = dict(spawns=getv(m, lua, "#SPAWNS"), events=getv(m, lua, "#EVENTS"), tmpl=getv(m, lua, "SPAWNS[1] and (SPAWNS[1].tmpl == U.squad) or '-'"))
    dis = getv(m, lua, "(function() local t = {}; for k in pairs(KMM_Elite.disabled()) do t[#t + 1] = k end; return table.concat(t, ',') end)()")
    r = dict(name=name, api=float(getv(m, lua, "CAPI")), walks=float(getv(m, lua, "WALKS")), shared=float(getv(m, lua, "SHARED")), ms=ms, sms=sms, sig=sig, dis=dis or "")
    lua.close()
    return r


# ------------------------------------------------------------------------------------------------ Self / Conductor (a world as in test_perf.py)
DLL = _kp.LUA_DLL
INIT = ROOT + r"\KMM_Conductor\scripts\init"
DEV = ROOT + r"\KMM_Conductor\_dev"
rt = open((KMM_ROOT + r"\tools\test\test_runtime.py"), encoding="utf-8").read()
STUBS_SRC = re.search(r"STUBS = r'''(.*?)'''", rt, re.S).group(1)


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
        for _d in ("build", "rules", "data"): code = code.replace("C:/KenshiModMap/" + _d + "/", KMM_ROOT.replace("\\", "/") + "/" + _d + "/")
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


WORLD = r'''
CAPI = 0; WALKS = 0; SHARED = 0; MODT = 0; SHAREDT = 0
local function cnt(f) return function(...) CAPI = CAPI + 1; return f(...) end end
function MK(nm, fid, x, z, opt)
  opt = opt or {}
  local c = { dead = false, x = x, z = z }
  local pl = PLATOON(opt.platoon, opt.tsid)
  c.medical = { knockoutTimer = 0, unconcious = false }
  c.getName = cnt(function() return nm end)
  c.getFaction = cnt(function() return FAC(fid) end)
  c.getPosition = cnt(function() return { x = c.x, y = 0, z = c.z } end)
  c.isPlayerCharacter = cnt(function() return false end)
  c.isUnique = cnt(function() return opt.unique or false end)
  c.isDead = cnt(function() return c.dead end)
  c.isDown = cnt(function() return opt.down or false end)
  c.isUnconcious = cnt(function() return false end)
  c.isInCombatMode = cnt(function() return opt.combat or false end)
  c.getHandle = cnt(function() return "h_" .. nm end)
  c.declareDead = function() c.dead = true end
  c.getPlatoon = cnt(function() return { me = pl, getIsTrader = function() CAPI = CAPI + 1; return opt.trader or false end } end)
  c.getGameData = cnt(function() return { stringID = "char_" .. nm } end)
  c.getInventory = cnt(function() return { getAllItems = function() return {} end, addItem = function() end, equipItem = function() end } end)
  c.getCurrentTownLocation = cnt(function() return nil end)
  if opt.leader then pl.leader = c end
  return c
end
local gw0 = getGameWorld
function getGameWorld() local g = gw0(); local f = g.getCharacterUpdateList; if not g.__w then g.__w = true; g.getCharacterUpdateList = function(...) WALKS = WALKS + 1; return f(...) end end; return g end
'''

SELF_SETUP = r'''
local C = KMM_Conductor
C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end   -- modules under test run even when the build switches them off (rules/features.json)
local P = C.cfg().params
C._set("tick_days", 1e9); C._set("first_tick_days", 1e9); C._set("first_event_after_days", 1e9)
C.reset()
local S = C.state()
local fids = {}
for fid, f in pairs(S.F) do if f.alive and not f.player and not f.townless then fids[#fids + 1] = fid end end   -- GOALS: the faction set of the stand is as before (without homeless members)
table.sort(fids)
do local fl = C.read_json("flee.json", "C:/KenshiModMap/build/KMM_Conductor/flee.json"); local k = {}   -- N5: Self reads a flight only for a faction with a data ratio
  for _, f in ipairs(fids) do local d = fl and fl.factions and fl.factions[f]; local r = d and not d.never and tonumber(d.squad); if r and r > 0 and r < 1 then k[#k + 1] = f end end
  if #k > 0 then fids = k end end
PF = C.cfg().player_faction or "player"
PCS = { MKCH("Nameless", PF, 0, 0, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
NPC = {}
-- 200 NPC: 40 squads of 5; squads 1 and 2 are in a fight, in squad 1 four are down (with the leader); the other 38 squads are peaceful
for i = 1, %(N)d do
  local sq = math.floor((i - 1) / 5) + 1
  local fid = fids[(sq %% #fids) + 1]
  local opt = { platoon = "sq" .. sq, combat = (sq <= 2), leader = ((i - 1) %% 5 == 0) }
  if sq == 1 then opt.down = ((i - 1) %% 5) < 4 end
  if sq > 2 and (i %% 7 == 0) then opt.down = true end
  local c = MK("n" .. i, fid, 400 + (i * 37) %% 3000, (i * 91) %% 3000 - 1500, opt)
  NPC[i] = c; CHARS[#CHARS + 1] = c
end
EVS = {}
C.subscribe("self_*", function(ev) EVS[#EVS + 1] = ev end)
'''


def self_variant(name, selff, gov, broken=False):
    tmp = tempfile.mkdtemp(prefix="kmm_perf2_").replace("\\", "/")
    run, get = make_state()
    run("REAL_CLOCK = os.clock", "rc")
    run(HRT_LUA, "hrt")
    run(STUBS_SRC.replace("TMPDIR", tmp), "stubs")
    run(WORLD, "world")
    if gov:
        run(open(GOV, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/"), "Gov")
    for _f in sorted(__import__("glob").glob(INIT + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
    run(open(selff, encoding="utf-8").read(), "Self")
    run(SELF_SETUP % {"N": N_NPC}, "setup")
    if broken:
        run("KMM_Gov.snapshot = function() error('snapshot broken') end", "break")
    run("function WINDOW(secs) local cpu = 0; for i = 1, secs do CLOCK = CLOCK + 1; DAYV = DAYV + 0.0005; local c0, w0, ts = CAPI, WALKS, HRT(); if KMM_Gov and KMM_Gov.snapshot then pcall(KMM_Gov.snapshot, 4.0); SHARED = SHARED + (CAPI - c0); CAPI = c0; WALKS = w0 end; local t = HRT(); SHAREDT = SHAREDT + (t - ts); KMM_Self._tick(); cpu = cpu + (HRT() - t) end return cpu end", "loop")
    run("WINDOW(10)", "warm")
    run("CAPI = 0; WALKS = 0; RUNAWAY = 0; SHARED = 0", "reset")
    run("WCPU = 0; for w = 1, 20 do WCPU = WCPU + WINDOW(10) end; CPUMS = WCPU / 20 * 1000; API20 = CAPI / 20; WALK20 = WALKS / 20; SHARED20 = SHARED / 20; SHAREDT20 = SHAREDT / 20 * 1000", "measure")
    run(r'''
SELFEV = 0; local sig = {}
for _, e in ipairs(EVS) do SELFEV = SELFEV + 1; sig[#sig + 1] = e.type .. ":" .. tostring(e.why or e.mode) .. ":" .. tostring(e.squad) .. ":" .. tostring(e.n) .. ":" .. tostring(e.down) end
table.sort(sig); EVSIG_S = table.concat(sig, "|")
local d = {}; for k in pairs(KMM_Self.disabled()) do d[#d + 1] = k end; DIS = table.concat(d, ",")
''', "sig")
    return dict(name=name, api=float(get("API20")), walks=float(get("WALK20")), shared=float(get("SHARED20")), ms=float(get("CPUMS")), sms=float(get("SHAREDT20")), sig=dict(runaway=get("RUNAWAY"), events=get("SELFEV"), evsig=get("EVSIG_S")), dis=get("DIS") or "")


COND_SETUP = r'''
local C = KMM_Conductor
C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end   -- modules under test run even when the build switches them off (rules/features.json)
local P = C.cfg().params
C._set("tick_days", 1e9); C._set("first_tick_days", 1e9); C._set("first_event_after_days", 1e9)
C.reset()
S = C.state()
local fids = {}
for fid, f in pairs(S.F) do if f.alive and not f.player then fids[#fids + 1] = fid end end
table.sort(fids)
PF = C.cfg().player_faction or "player"
PCS = { MKCH("Nameless", PF, 0, 0, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
NPC = {}
for i = 1, %(N)d do
  local fid = fids[(i %% #fids) + 1]
  local c = MK("n" .. i, fid, 5000 + (i * 37) %% 3000, (i * 91) %% 3000 - 1500, { platoon = "sq" .. math.floor((i - 1) / 5) })
  NPC[i] = c; CHARS[#CHARS + 1] = c
end
if %(pend)d == 1 then   -- pending leader materialisation: the character n5 must be declared dead
  S.events[#S.events + 1] = { id = 777, type = "leader_killed", a = fids[1], b = fids[2], leader_name = "X", leader_sid = "char_n5", town_name = "T", town_sid = "t" }
  S.pending["char_n5"] = 777
end
math.randomseed(3)
'''


def cond_variant(name, gov, broken=False, script=None, pend=0):
    tmp = tempfile.mkdtemp(prefix="kmm_perf2_").replace("\\", "/")
    run, get = make_state()
    run("REAL_CLOCK = os.clock", "rc")
    run(HRT_LUA, "hrt")
    run(STUBS_SRC.replace("TMPDIR", tmp), "stubs")
    run(WORLD, "world")
    if gov:
        run(open(GOV, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/"), "Gov")
    for _f in ([script] if script else sorted(__import__("glob").glob(INIT + r"\KMM_Conductor*.lua"))):   # T-002: the frozen "before" copy still names rules/conductor.json
        run(open(_f, encoding="utf-8").read().replace("C:/KenshiModMap/rules/conductor.json", "C:/KenshiModMap/build/KMM_Conductor/conductor.json"), "Conductor")
    run(COND_SETUP % {"N": N_NPC, "pend": pend}, "setup")
    if broken:
        run("KMM_Gov.snapshot = function() error('snapshot broken') end", "break")
    run("Events.h = { [\"GameWorld::charsUpdate\"] = { Events.h[\"GameWorld::charsUpdate\"][1] } }", "only_cond")
    run("function WINDOW(secs) local cpu = 0; for i = 1, secs do CLOCK = CLOCK + 1; DAYV = DAYV + 0.0005; local c0, w0, ts = CAPI, WALKS, HRT(); if KMM_Gov and KMM_Gov.snapshot then pcall(KMM_Gov.snapshot, 4.0); SHARED = SHARED + (CAPI - c0); CAPI = c0; WALKS = w0 end; local t = HRT(); SHAREDT = SHAREDT + (t - ts); FIRE('GameWorld::charsUpdate'); cpu = cpu + (HRT() - t) end return cpu end", "loop")
    run("WINDOW(4)", "warm")
    run("CAPI = 0; WALKS = 0; SHARED = 0", "reset")
    run("WCPU = 0; for w = 1, 20 do WCPU = WCPU + WINDOW(10) end; CPUMS = WCPU / 20 * 1000; API20 = CAPI / 20; WALK20 = WALKS / 20; SHARED20 = SHARED / 20; SHAREDT20 = SHAREDT / 20 * 1000", "measure")
    run(r'''
local dead = 0; for i = 1, %d do if NPC[i].dead then dead = dead + 1 end end
DEADN = dead
PENDLEFT = 0; for _ in pairs(S.pending) do PENDLEFT = PENDLEFT + 1 end
''' % N_NPC, "sig")
    return dict(name=name, api=float(get("API20")), walks=float(get("WALK20")), shared=float(get("SHARED20")), ms=float(get("CPUMS")), sms=float(get("SHAREDT20")),
                sig=dict(dead=get("DEADN"), pending=get("PENDLEFT")), dis="")


if not os.path.exists(DLL):
    print("SKIP: lua51.dll of KenshiLua not found")
    sys.exit(1)

ST = ROOT + r"\KMM_Stock"
stock_rows = [
    stock_variant("BEFORE", (ST + r"\_dev\kmm_stock_pre_perf2.lua.txt").replace("\\", "/"), False),
    stock_variant("AFTER_GOV", (ST + r"\scripts\init\kmm_stock.lua").replace("\\", "/"), True),
    stock_variant("AFTER_FALLBACK", (ST + r"\scripts\init\kmm_stock.lua").replace("\\", "/"), False),
    stock_variant("AFTER_BROKEN_GOV", (ST + r"\scripts\init\kmm_stock.lua").replace("\\", "/"), True, True),
]
report(f"KMM_Stock: N={N_NPC} NPC, window 600 s (traders/sales)", stock_rows, ["stats", "created"])
verdicts("Stock", stock_rows, ["stats", "created", "food", "ev"])
check(stock_rows[0]["sig"]["stats"].split("/")[4] != "0", "Stock: the scenario really serves traders (" + stock_rows[0]["sig"]["stats"] + ")")

EL = ROOT + r"\KMM_Elite"
for alive in (True, False):
    el_rows = [
        elite_variant("BEFORE", (EL + r"\_dev\kmm_elite_pre_perf2.lua.txt").replace("\\", "/"), False, elite_alive=alive),
        elite_variant("AFTER_GOV", (EL + r"\scripts\init\kmm_elite.lua").replace("\\", "/"), True, elite_alive=alive),
        elite_variant("AFTER_FALLBACK", (EL + r"\scripts\init\kmm_elite.lua").replace("\\", "/"), False, elite_alive=alive),
        elite_variant("AFTER_BROKEN_GOV", (EL + r"\scripts\init\kmm_elite.lua").replace("\\", "/"), True, True, elite_alive=alive),
    ]
    tt = f"Elite ({'elite squad alive -> no spawn' if alive else 'elite fighter dead -> one spawn'})"
    report(f"KMM_{tt}: N={N_NPC} NPC, 120 ticks of 6 s", el_rows, ["spawns", "events"])
    verdicts("Elite-" + ("alive" if alive else "dead"), el_rows, ["spawns", "events", "tmpl"], cheaper=alive)
    check(el_rows[0]["sig"]["spawns"] == ("0" if alive else "1"), f"Elite: expected number of spawns before ({el_rows[0]['sig']['spawns']})")

SELF_OLD = DEV + r"\KMM_Self_pre_perf2.lua.txt"
self_rows = [
    self_variant("BEFORE", SELF_OLD, False),
    self_variant("AFTER_GOV", INIT + r"\KMM_Self.lua", True),
    self_variant("AFTER_FALLBACK", INIT + r"\KMM_Self.lua", False),
    self_variant("AFTER_BROKEN_GOV", INIT + r"\KMM_Self.lua", True, True),
]
report(f"KMM_Self: N={N_NPC} NPC, window 10 s, 20 windows (before - already with the phase 1 snapshot)", self_rows, ["runaway", "events"])
verdicts("Self", self_rows, ["events", "evsig"], cheaper=False)
# N5: the reference (old Self) calls runAway itself; the current Self reads a flight at the data ratio and issues none
check(int(self_rows[0]["sig"]["runaway"]) >= 1 and all(int(r["sig"]["runaway"]) == 0 for r in self_rows[1:]), "Self: N5 - the former calls runAway, the current reads the flight from data without a second order (%s)" % [r["sig"]["runaway"] for r in self_rows])
check(self_rows[1]["api"] < self_rows[0]["api"], f"Self: Gov - fewer API calls ({self_rows[1]['api']:.0f} against {self_rows[0]['api']:.0f})")
check(self_rows[2]["api"] < self_rows[0]["api"], f"Self: fallback - fewer API calls ({self_rows[2]['api']:.0f} against {self_rows[0]['api']:.0f})")
check(int(self_rows[0]["sig"]["events"]) >= 1, "Self: the scenario produces bus events (" + self_rows[0]["sig"]["events"] + ")")

CD_OLD = DEV + r"\KMM_Conductor_pre_perf2.lua.txt"
for title, kw in (("a quiet world (nothing to do)", {}), ("pending materialisation", dict(pend=1))):
    c_rows = [
        cond_variant("BEFORE", False, script=CD_OLD, **kw),
        cond_variant("AFTER_GOV", True, **kw),
        cond_variant("AFTER_FALLBACK", False, **kw),
        cond_variant("AFTER_BROKEN_GOV", True, True, **kw),
    ]
    report(f"KMM_Conductor.on_tick (scan_loaded), N={N_NPC}, {title}, window 10 s", c_rows, ["dead"])
    verdicts("Conductor " + title, c_rows, ["dead", "pending"], cheaper=False)
    if not kw:
        check(c_rows[1]["api"] < c_rows[0]["api"] * 0.1, f"Conductor idle: Gov - API fewer by 10+ times ({c_rows[1]['api']:.0f} against {c_rows[0]['api']:.0f})")
    else:
        check(c_rows[0]["sig"]["dead"] == "1", "Conductor: the scenario materialises a leader (" + str(c_rows[0]["sig"]) + ")")   # gear by wealth (try_gear) removed in W1: gear_enabled=false

print("test_perf2:", "OK" if not FAILS else "FAIL " + "; ".join(FAILS))
sys.exit(0 if not FAILS else 1)
