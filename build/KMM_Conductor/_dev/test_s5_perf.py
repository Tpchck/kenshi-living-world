"""S5: in-game bench of the tick cost of KMM_Traces / KMM_Self / KMM_Stock (frames as in the game).
In the game the KMM_Gov snapshot lives ONE frame (getTimeStamp stamp, crash 2026-11-13), so every snapshot call in a new frame = a full
rebuild (a walk over all NPCs, ~5 API calls per character), and Gov.run charges its cost to the module that called first.
The offline benches test_perf/test_perf2 do not see this (without a stamp the snapshot lives ttl seconds). Here: 10 frames per second of game time,
getTimeStamp grows per frame, charsUpdate handlers go through KMM_Gov.run, each module has its own count:
  API/10s   - NPC method calls by the module itself (without snapshot rebuilds),
  snaps/10s - frames in which the module asked for the snapshot (alone = that many rebuilds),
  API peak  - maximum API calls in one handler call TOGETHER with the rebuild it paid for (what Gov sees as a peak),
  ms/10s    - wall time of the handlers (microsecond timer), with the rebuilds they paid for.
"Combined" - the union of frames with a snapshot over all three modules (in the game they share the snapshot if they call it in one frame).
Variants: BEFORE (*_pre_s5.lua.txt - the code before S5), AFTER (current). Behaviour is compared (runAway, events, purchases).
T2 (2026-11-15): the getCharacterUpdateList set with has() as ogre_unordered_set in the game - the Gov snapshot lives up to ttl_rt with a has() check in a new
frame; a module's "snapshot" = frames where it paid for the build OR the check (their API calls are in the snapshot column). Gov cost - test_t2_gov.py.
python -I -X utf8 build/KMM_Conductor/_dev/test_s5_perf.py -> OK / FAIL, exit code 1 on failure."""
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

ROOT = (KMM_ROOT + r"\build")
INIT = ROOT + r"\KMM_Conductor\scripts\init"
DEV = ROOT + r"\KMM_Conductor\_dev"
GOV = INIT + r"\KMM_Gov.lua"
ST = ROOT + r"\KMM_Stock"
DLL = _kp.LUA_DLL
rt = open((KMM_ROOT + r"\tools\test\test_runtime.py"), encoding="utf-8").read()
STUBS_SRC = re.search(r"STUBS = r'''(.*?)'''", rt, re.S).group(1)
N_NPC = 200
FPS = 10
T0 = 1000          # common start of the measuring window (seconds of game os.clock) - the same for both rigs
WIN = 120          # window length, s
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


HRT_LUA = r'''
local ffi = require("ffi")
ffi.cdef[[int QueryPerformanceCounter(int64_t*); int QueryPerformanceFrequency(int64_t*);]]
local fq, tmp = ffi.new("int64_t[1]"), ffi.new("int64_t[1]")
ffi.C.QueryPerformanceFrequency(fq)
local FQ = tonumber(fq[0])
function HRT() ffi.C.QueryPerformanceCounter(tmp); return tonumber(tmp[0]) / FQ end
'''

# per-module accounting: handler wrapper; the Gov snapshot rebuild is picked out by the builds counter
METER = r'''
FRAME = 0; MEAS = false
M = {}
SNAPF = {}   -- module name -> { [frame] = true }
local function bstat() local g = rawget(_G, "KMM_Gov"); if g and g.snapshot_stats then local s = g.snapshot_stats(); return s.builds + (s.vals or 0) end; return 0 end
function METER_WRAP(name, f)
  M[name] = M[name] or { api = 0, build_api = 0, req = 0, peak = 0, t = 0, calls = 0 }
  SNAPF[name] = SNAPF[name] or {}
  local m = M[name]
  return function(...)
    local c0, b0, w0, ba0, t0 = CAPI, bstat(), WALKS, BUILD_API or 0, HRT()
    local a, b = f(...)
    local dt = HRT() - t0
    if MEAS then
      local dc = CAPI - c0
      local built = bstat() - b0
      local walked = WALKS - w0
      if built > 0 or walked > 0 then SNAPF[name][FRAME] = true; m.req = m.req + 1 end
      m.calls = m.calls + 1; m.t = m.t + dt
      if dc > m.peak then m.peak = dc end
      m.api = m.api + dc
      m.build_api = m.build_api + ((BUILD_API or 0) - ba0)
    end
    return a, b
  end
end
-- snapshot rebuild: its API calls separately (for the "module API without snapshot" column)
function METER_GOV()
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.snapshot) then return end
  local s0 = g.snapshot
  g.snapshot = function(...)
    local s = g.snapshot_stats()
    local b0, v0, c0 = s.builds, s.vals or 0, CAPI
    local r = s0(...)
    local s2 = g.snapshot_stats()
    if s2.builds > b0 or (s2.vals or 0) > v0 then BUILD_API = (BUILD_API or 0) + (CAPI - c0); BUILD_LAST = CAPI - c0 end   -- T2: and the has() check in a new frame
    return r
  end
end
function SNAPLIST(name) local o = {}; for f in pairs(SNAPF[name] or {}) do o[#o + 1] = f end; table.sort(o); return table.concat(o, ",") end
'''


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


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
            L.lua_settop(st, 0)
            raise RuntimeError(f"{name}: {msg.decode('utf-8', 'replace') if msg else '?'}")

    def get(var):
        run("__V = tostring(%s)" % var, "get")
        L.lua_getfield(st, -10002, b"__V")
        v = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, -2)
        return v.decode("utf-8", "replace") if v else None
    return run, get


# ------------------------------------------------------------------------------------------------ Traces + Self (world of test_perf)
WORLD = r'''
CAPI = 0; WALKS = 0; FRAME_C0 = 0; FPEAK = 0
APIM = {}
SET_MT = { __index = { has = function(self, c) CAPI = CAPI + 1; APIM.has = (APIM.has or 0) + 1; return rawget(self, c) == true end } }
local function cnt(nm, f) return function(...) CAPI = CAPI + 1; APIM[nm] = (APIM[nm] or 0) + 1; return f(...) end end
function MK(nm, fid, x, z, opt)
  opt = opt or {}
  local c = { dead = false, x = x, z = z }
  local pl = PLATOON(opt.platoon, opt.tsid)
  c.medical = { knockoutTimer = 0, unconcious = false }
  c.getName = cnt("getName", function() return nm end)
  c.getFaction = cnt("getFaction", function() return FAC(fid) end)
  c.getPosition = cnt("getPosition", function() return { x = c.x, y = 0, z = c.z } end)
  c.isPlayerCharacter = cnt("isPlayerCharacter", function() return false end)
  c.isUnique = cnt("isUnique", function() return opt.unique or false end)
  c.isDead = cnt("isDead", function() return c.dead end)
  c.isDown = cnt("isDown", function() return opt.down or false end)
  c.isUnconcious = cnt("isUnconcious", function() return false end)
  c.isInCombatMode = cnt("isInCombatMode", function() return opt.combat or false end)
  c.isAnimal = cnt("isAnimal", function() return nil end)
  c.getRace = cnt("getRace", function() return { data = { name = "Greenlander" } } end)
  c.getHandle = cnt("getHandle", function() return "h_" .. nm end)
  c.declareDead = function() c.dead = true end
  c.getPlatoon = cnt("getPlatoon", function() return { me = pl, getIsTrader = function() CAPI = CAPI + 1; APIM.getIsTrader = (APIM.getIsTrader or 0) + 1; return opt.trader or false end } end)
  c.getGameData = cnt("getGameData", function() return { stringID = "char_" .. nm } end)
  c.getInventory = cnt("getInventory", function() return { getAllItems = function() return {} end, addItem = function() end, equipItem = function() end } end)
  c.getCurrentTownLocation = cnt("getCurrentTownLocation", function() return nil end)
  c.is_trader = opt.trader
  if opt.leader then pl.leader = c end
  return c
end
local gw0 = getGameWorld
function getGameWorld()
  local g = gw0()
  local f = g.getCharacterUpdateList
  g.getCharacterUpdateList = function(...)
    WALKS = WALKS + 1
    local s = f(...)
    if HAS ~= false then setmetatable(s, SET_MT) end   -- as ogre_unordered_set in the game: set:has(ch) (ContainersReference)
    return s
  end
  g.getTimeStamp = function() return FRAME end   -- as in the game: the frame stamp
  return g
end
'''

TS_SETUP = r'''
local C = KMM_Conductor
C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end   -- modules under test run even when the build switches them off (rules/features.json)
local P = C.cfg().params
C._set("tick_days", 1e9); C._set("first_tick_days", 1e9); C._set("first_event_after_days", 1e9)
P.traces.first_hour_traces = 0
C.reset()
local S = C.state()
local fids = {}
for fid, f in pairs(S.F) do if f.alive and not f.player and not f.townless then fids[#fids + 1] = fid end end
table.sort(fids)
do local fl = C.read_json("flee.json", "C:/KenshiModMap/build/KMM_Conductor/flee.json"); local k = {}   -- N5: Self reads a flight only for a faction with a data ratio
  for _, f in ipairs(fids) do local d = fl and fl.factions and fl.factions[f]; local r = d and not d.never and tonumber(d.squad); if r and r > 0 and r < 1 then k[#k + 1] = f end end
  if #k > 0 then fids = k end end
PF = C.cfg().player_faction or "player"
PCS = { MKCH("Nameless", PF, 0, 0, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
NPC = {}
-- 200 NPCs: 40 squads of 5; every 4th is a trader; squads 1-2 in combat (in the 1st four lie down with the leader); among the peaceful every 7th lies down
for i = 1, %(N)d do
  local sq = math.floor((i - 1) / 5) + 1
  local fid = fids[(sq %% #fids) + 1]
  local opt = { platoon = "sq" .. sq, trader = (sq %% 4 == 0), combat = (sq <= 2), leader = ((i - 1) %% 5 == 0) }
  if sq == 1 then opt.down = ((i - 1) %% 5) < 4 end
  if sq > 2 and (i %% 7 == 0) then opt.down = true end
  local c = MK("n" .. i, fid, 400 + (i * 37) %% 3000, (i * 91) %% 3000 - 1500, opt)
  NPC[i] = c; CHARS[#CHARS + 1] = c
end
local AMB = KMM_Traces.ambush()
AMB.perf = { a = fids[1], b = fids[2], x = 1000, z = 0, t0 = 0, mode = "wait" }
EVS = {}
C.subscribe("self_*", function(ev) EVS[#EVS + 1] = ev end)
C.subscribe("caravan_lost", function(ev) EVS[#EVS + 1] = ev end)
'''


def ts_variant(name, traces, selff, gov=GOV, pre="", extra=(), post=""):
    tmp = tempfile.mkdtemp(prefix="kmm_s5_").replace("\\", "/")
    run, get = make_state()
    run(HRT_LUA, "hrt")
    run(STUBS_SRC.replace("TMPDIR", tmp), "stubs")
    run(WORLD, "world")
    if pre: run(pre, "pre")
    run(METER, "meter")
    run(open(gov, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/"), "Gov")
    run("METER_GOV()", "metergov")
    for _f in sorted(__import__("glob").glob(INIT + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
    run("H0 = #(Events.h['GameWorld::charsUpdate'] or {})", "h0")
    run(open(traces, encoding="utf-8").read(), "Traces")
    run("H1 = #(Events.h['GameWorld::charsUpdate'] or {})", "h1")
    run(open(selff, encoding="utf-8").read(), "Self")
    run(r'''
local hs = Events.h['GameWorld::charsUpdate']
local nh = {}
for i = H0 + 1, H1 do nh[#nh + 1] = METER_WRAP("traces", hs[i]) end
for i = H1 + 1, #hs do nh[#nh + 1] = METER_WRAP("self", hs[i]) end
Events.h['GameWorld::charsUpdate'] = nh   -- only Traces and Self (the conductor and others do not disturb the count)
''', "wrap")
    if post: run(post, "post")
    run(TS_SETUP % {"N": N_NPC}, "setup")
    run(r'''
function FRAMES(secs)
  for i = 1, secs * %(FPS)d do
    FRAME = FRAME + 1; CLOCK = CLOCK + 1 / %(FPS)d; DAYV = DAYV + 0.00005
    FRAME_C0 = CAPI
    FIRE("GameWorld::charsUpdate")
    if MEAS and CAPI - FRAME_C0 > FPEAK then FPEAK = CAPI - FRAME_C0 end
  end
end
CLOCK = %(T0)d - 30
FRAMES(30)   -- warm-up: init, first scans
CLOCK = %(T0)d; FRAME = %(T0)d * %(FPS)d
CAPI = 0; WALKS = 0; BUILD_API = 0; APIM = {}; MEAS = true
FRAMES(%(WIN)d)
MEAS = false
''' % {"FPS": FPS, "T0": T0, "WIN": WIN}, "measure")
    run(r'''
for i = 1, %(N)d do local c = NPC[i]; if c.is_trader then c.dead = true end end
FRAMES(12)
LOST = 0; SELFEV = 0
local sig = {}
for _, e in ipairs(EVS) do
  if e.type == "caravan_lost" then LOST = LOST + 1 else SELFEV = SELFEV + 1; sig[#sig + 1] = e.type .. ":" .. tostring(e.why or e.mode) .. ":" .. tostring(e.squad) end
end
table.sort(sig); EVSIG = table.concat(sig, "|")
local d = {}; for k in pairs(KMM_Traces.disabled()) do d[#d + 1] = "T:" .. k end; for k in pairs(KMM_Self.disabled()) do d[#d + 1] = "S:" .. k end
DIS = table.concat(d, ",")
local ks = {}; for k, v in pairs(APIM) do ks[#ks + 1] = k end; table.sort(ks)
local o = {}; for _, k in ipairs(ks) do o[#o + 1] = k .. "=" .. APIM[k] end; APIMS = table.concat(o, " ")
''' % {"N": N_NPC}, "sig")
    out = {}
    for mod in ("traces", "self"):
        out[mod] = dict(api=float(get(f"M.{mod}.api")), build_api=float(get(f"M.{mod}.build_api")), req=float(get(f"M.{mod}.req")), peak=float(get(f"M.{mod}.peak")),
                        ms=float(get(f"M.{mod}.t")) * 1000, frames=set(int(x) for x in (get(f'SNAPLIST("{mod}")') or "").split(",") if x))
    out["sig"] = dict(runaway=get("RUNAWAY"), lost=get("LOST"), selfev=get("SELFEV"), evsig=get("EVSIG"))
    out["dis"] = get("DIS") or ""
    out["apim"] = get("APIMS")
    out["x"] = {e: get(e) for e in extra}
    out["tmp"] = tmp
    return out


# ------------------------------------------------------------------------------------------------ Stock (world of test_perf2)
COUNT = r'''
CAPI = 0; WALKS = 0; FRAME_C0 = 0; FPEAK = 0
function COUNT(c)
  for k, v in pairs(c) do if type(v) == "function" then c[k] = function(...) CAPI = CAPI + 1; return v(...) end end end
  return c
end
do
  local g = getGameWorld()
  g.getCharacterUpdateList = function(...)
    WALKS = WALKS + 1
    local list, mem = {}, {}; for _, c in ipairs(NPCS) do list[#list + 1] = c; mem[c] = true end; for _, c in ipairs(PCS) do list[#list + 1] = c; mem[c] = true end
    local idx = (HAS ~= false) and { has = function(self, c) CAPI = CAPI + 1; return mem[c] == true end } or {}   -- T2: as ogre_unordered_set:has in the game
    return setmetatable({}, { __index = idx, __pairs = function() local i = 0; return function() i = i + 1; local c = list[i]; if c then return c, true end end end })
  end
  function g:getTimeStamp() return FRAME end
end
'''


def stock_variant(name, script, gov=GOV, pre="", extra=()):
    m = load(ST + r"\_dev\test_stock.py", "ts5_" + name)
    tmp = tempfile.mkdtemp(prefix="kmm_s5_").replace("\\", "/")
    lua = m.Lua(tmp)
    run = lua.run

    def get(expr):
        m.L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
        run("__V = tostring(%s)" % expr, "get")
        m.L.lua_getfield(lua.st, -10002, b"__V")
        v = m.L.lua_tolstring(lua.st, -1, None)
        m.L.lua_settop(lua.st, -2)
        return v.decode("utf-8", "replace") if v else None
    run(HRT_LUA, "hrt")
    if pre: run(pre, "pre")
    run(METER, "meter")
    run(open(gov, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/"), "Gov")
    run("METER_GOV()", "metergov")
    run('package.loaded["stock_config"] = { npc_buys = false, trade_log = false, max_ops_per_pass = 12, continue_filling = false }', "cfg")
    run(f'dofile("{script}")', "stock")
    run(COUNT, "count")
    run(r'''
Events.h["GameWorld::charsUpdate"] = METER_WRAP("stock", Events.h["GameWorld::charsUpdate"])
install_conductor()
PCS = { mkchar("P", 0, 0, { player = true }) }
CLOCK = %(T0)d - 60
for _ = 1, 30 do FRAME = FRAME + 1; CLOCK = CLOCK + 1; DAY = DAY + 0.01; Events.h["GameWorld::charsUpdate"]({}) end
local it = dofile("%(scripts)s/kmm_stock_items.lua")
FOOD = it.goods.food[1][1]
NPCS = {}
for i = 1, %(N)d do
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
math.randomseed(1)
function FRAMES(secs)
  for i = 1, secs * %(FPS)d do
    FRAME = FRAME + 1; CLOCK = CLOCK + 1 / %(FPS)d; DAY = DAY + 0.0005 / %(FPS)d
    FRAME_C0 = CAPI
    Events.h["GameWorld::charsUpdate"]({})
    if MEAS and CAPI - FRAME_C0 > FPEAK then FPEAK = CAPI - FRAME_C0 end
  end
end
FRAMES(30)
CLOCK = %(T0)d; FRAME = %(T0)d * %(FPS)d
CAPI = 0; WALKS = 0; BUILD_API = 0; MEAS = true
FRAMES(%(WIN)d)
MEAS = false
''' % {"T0": T0, "N": N_NPC, "FPS": FPS, "WIN": WIN, "scripts": m.SCRIPTS}, "setup")
    sig = dict(stats=get("(function() local s = KMM_Stock.stats(); return s.added .. '/' .. s.removed .. '/' .. s.buildings .. '/' .. s.traders .. '/' .. s.sales end)()"),
               created=get("CREATED"), food=get("string.format('%.3f', CS.stock.towns.A.q.food)"))
    dis = get("(function() local t = {}; for k in pairs(KMM_Stock.disabled()) do t[#t + 1] = k end; return table.concat(t, ',') end)()") or ""
    r = dict(api=float(get("M.stock.api")), build_api=float(get("M.stock.build_api")), req=float(get("M.stock.req")), peak=float(get("M.stock.peak")), ms=float(get("M.stock.t")) * 1000,
             frames=set(int(x) for x in (get('SNAPLIST("stock")') or "").split(",") if x))
    x = {e: get(e) for e in extra}
    lua.close()
    return dict(stock=r, sig=sig, dis=dis, x=x, tmp=tmp)


def main():
    if not os.path.exists(DLL):
        print("SKIP: lua51.dll of KenshiLua not found")
        sys.exit(1)

    PER = WIN / 10.0
    B_ts = ts_variant("BEFORE", DEV + r"\KMM_Traces_pre_s5.lua.txt", DEV + r"\KMM_Self_pre_s5.lua.txt")
    A_ts = ts_variant("AFTER", INIT + r"\KMM_Traces.lua", INIT + r"\KMM_Self.lua")
    B_st = stock_variant("BEFORE", (ST + r"\_dev\kmm_stock_pre_s5.lua.txt").replace("\\", "/"))
    A_st = stock_variant("AFTER", (ST + r"\scripts\init\kmm_stock.lua").replace("\\", "/"))

    bn = sum(v[m]["req"] for v, m in ((B_ts, "traces"), (B_ts, "self"), (B_st, "stock")))
    bcost = sum(v[m]["build_api"] for v, m in ((B_ts, "traces"), (B_ts, "self"), (B_st, "stock"))) / max(1, bn)
    print(f"\nN={N_NPC} NPC, {FPS} frames/s, window {WIN} s, frame stamp getTimeStamp, has() on the set (Gov snapshot up to ttl_rt); rebuild ~{bcost:.0f} API")
    print(f"{'module':<8}{'variant':<8}{'API/10s':>9}{'snaps/10s':>13}{'full API/10s':>15}{'API peak':>9}{'ms/10s':>9}")
    rows = []
    for mod, bv, av in (("traces", B_ts, A_ts), ("self", B_ts, A_ts), ("stock", B_st, A_st)):
        for nm, v in (("BEFORE", bv), ("AFTER", av)):
            r = v[mod]
            own = r["api"] - r["build_api"]   # calls of the module itself, without snapshot rebuilds
            full = r["api"]                   # with the rebuilds the module would pay for in the game alone
            rows.append((mod, nm, own / PER, r["req"] / PER, full / PER, r["peak"], r["ms"] / PER))
            print(f"{mod:<8}{nm:<8}{own / PER:>9.0f}{r['req'] / PER:>13.2f}{full / PER:>15.0f}{r['peak']:>9.0f}{r['ms'] / PER:>9.2f}")
    ub = len(B_ts["traces"]["frames"] | B_ts["self"]["frames"] | B_st["stock"]["frames"]) / PER
    ua = len(A_ts["traces"]["frames"] | A_ts["self"]["frames"] | A_st["stock"]["frames"]) / PER
    sb = (B_ts["traces"]["req"] + B_ts["self"]["req"] + B_st["stock"]["req"]) / PER
    sa = (A_ts["traces"]["req"] + A_ts["self"]["req"] + A_st["stock"]["req"]) / PER
    print(f"combined: frames with a snapshot/10s (= rebuilds in the game) {ub:.2f} -> {ua:.2f}; requests {sb:.2f} -> {sa:.2f}")
    print("API by method before: ", B_ts["apim"])
    print("API by method after: ", A_ts["apim"])

    R = {(r[0], r[1]): r for r in rows}
    for mod in ("traces", "self", "stock"):
        b, a = R[(mod, "BEFORE")], R[(mod, "AFTER")]
        check(a[4] < b[4], f"{mod}: fewer full API calls per window ({a[4]:.0f} vs {b[4]:.0f})")
        check(a[3] <= b[3], f"{mod}: no more snapshot rebuilds per window ({a[3]:.2f} vs {b[3]:.2f})")
    check(ua < ub, f"combined: fewer snapshot rebuilds ({ua:.2f} vs {ub:.2f})")
    # behaviour
    for k in ("lost", "selfev", "evsig"):
        check(A_ts["sig"][k] == B_ts["sig"][k], f"Traces+Self: {k} as before ({A_ts['sig'][k]} vs {B_ts['sig'][k]})")
    check(int(B_ts["sig"]["runaway"]) >= 1 and int(A_ts["sig"]["runaway"]) == 0, f"N5: the old Self calls runAway, the current one reads flight from data ({B_ts['sig']['runaway']} / {A_ts['sig']['runaway']})")
    check(int(B_ts["sig"]["selfev"]) >= 1 and int(B_ts["sig"]["lost"]) >= 1, f"the scenario produces events (self={B_ts['sig']['selfev']}, lost={B_ts['sig']['lost']})")
    check(A_ts["dis"] == "" and B_ts["dis"] == "", f"Traces/Self: nothing disabled ({A_ts['dis']}|{B_ts['dis']})")
    check(A_st["dis"] == "" and B_st["dis"] == "", f"Stock: nothing disabled ({A_st['dis']}|{B_st['dis']})")
    sb_, sa_ = B_st["sig"]["stats"].split("/"), A_st["sig"]["stats"].split("/")
    check(sa_[2:4] == sb_[2:4], f"Stock: buildings/traders as before ({A_st['sig']['stats']} vs {B_st['sig']['stats']})")
    print("test_s5_perf:", "OK" if not FAILS else "FAIL " + "; ".join(FAILS))
    sys.exit(0 if not FAILS else 1)


if __name__ == "__main__":
    main()
