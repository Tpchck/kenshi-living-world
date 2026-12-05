"""Offline test R1: town stock (KMM_Stock) -> native goods prices Town.tradeGoodsMults (KMM_Traces TGM.apply).
A) KMM_Stock.price_x / cat_items on the stock runtime (stubs of test_stock.py): a deficit costs more, a surplus less, a siege makes weapons dear, limits.
B) KMM_Traces: a write only after «TGM probe OK» and a check of the first write («TGM write OK/FAIL»), limits 0.6..1.8, a step once per game hour,
   a stock event - at once («TGM town ... stock changed»), without double counting (the original priceMultWhenITrade), a fallback to the general multiplier,
   the native item multiplier does not accumulate («TGM persist»).
python -I -X utf8 build/KMM_Conductor/_dev/test_r1_tgm_stock.py -> OK"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, importlib.util, re, sys, tempfile

FAILS = []

# ---------------------------------------------------------------- A: KMM_Stock API
spec = importlib.util.spec_from_file_location("kmm_test_stock", (KMM_ROOT + r"\build\KMM_Stock\_dev\test_stock.py"))
TS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TS)
lua = TS.Lua(tempfile.mkdtemp(prefix="kmm_r1_stock_").replace("\\", "/"))
try:
    lua.load_runtime()
    lua.run(r'''
      assert(KMM_Stock.price_x("A") == nil and KMM_Stock.cat_items("A", "food") == nil, "API safe before start")
      install_conductor()
      PCS = { mkchar("P", 0, 0, { player = true }) }
      TICK(30, 1, 0.01); DRAIN()
      assert(KMM_Stock._rt.ready and CS.stock and CS.stock.towns.A, "stock ready")
      local st = CS.stock
      local p = KMM_Stock.price_x("A")
      assert(p and p.x and type(p.sig) == "string", "price_x shape")
      for c, v in pairs(p.x) do assert(v >= 0.6 and v <= 1.8, "limits " .. c .. "=" .. v) end
      local T = st.towns.A
      T.q.food = 0
      p = KMM_Stock.price_x("A")
      assert(math.abs(p.x.food - 1.6) < 1e-6 and p.sig:find("food" .. "d"), "empty food -> 1.6, deficit bucket: " .. p.x.food .. " " .. p.sig)
      T.q.food = 1e9; KMM_Stock.add("A", "food", 1e9)
      p = KMM_Stock.price_x("A")
      assert(p.x.food < 0.8 and p.sig:find("foodg"), "glut food cheaper: " .. p.x.food .. " " .. p.sig)
      local w0 = p.x.weapons
      T.siege = (st.last_day or 0) + 3
      p = KMM_Stock.price_x("A")
      assert(p.siege and p.sig:find("|S", 1, true) and p.x.weapons > w0 and p.x.weapons <= 1.8, "siege: weapons dearer " .. w0 .. " -> " .. p.x.weapons)
      T.q.weapons = 0
      p = KMM_Stock.price_x("A")
      assert(p.x.weapons == 1.8, "siege + empty armoury capped at 1.8: " .. p.x.weapons)
      local f = KMM_Stock.cat_items("A", "food")
      assert(f and #f > 0 and f[1][2] == 4, "food items with ITEM type")
      local wl = KMM_Stock.cat_items("A", "weapons")
      local seen = {}
      for _, it in ipairs(wl) do assert(not seen[it[1]] and it[2] == 2, "weapons unique, WEAPON type"); seen[it[1]] = true end
      assert(#wl > 0 and #wl <= 40, "weapons capped: " .. #wl)
      assert(KMM_Stock.cat_items("nope", "food") == nil and KMM_Stock.price_x("nope") == nil, "unknown town -> nil")
      assert(count(KMM_Stock.disabled()) == 0, "nothing disabled")
    ''', "stock api")
    print("A ok")
except AssertionError as e:
    FAILS.append("A: " + str(e))
finally:
    lua.close()

# ---------------------------------------------------------------- B: KMM_Traces TGM.apply
DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_r1_tgm_").replace("\\", "/")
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
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.arrive_enabled = false; TP.bounty = { enabled = false }; TP.enabled = true; TP.price_enabled = true
C.price_mult = function() return 1.1 end           -- owner faction: war/famine
C.price_mult_town = function() return 1.3 end      -- the previous general multiplier (fallback)
local function dbg() local f = io.open("TMPDIR/debug.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function cnt(s, pat) local n = 0; for _ in s:gmatch(pat) do n = n + 1 end; return n end

-- town: price map (as in the binding - live, GameData key), isTown() -> itself
local function mktown(sid, map)
  local t = { tradeGoodsMults = map or {} }
  function t:isTown() return self end
  function t:getGameData() return { name = "Town" .. sid, stringID = sid } end
  function t:getLocalTradePriceMult(gd) return self.tradeGoodsMults[gd] or 1 end
  return t
end
TOWN = mktown("A")
-- KMM_Stock-stub: category and item prices
SX, SIG = { food = 1.5, metal = 0.8, weapons = 1.0 }, "foodn,metaln,weaponsn"
ITEMS_ = { food = { { "bread", 4 }, { "meat", 4 } }, metal = { { "iron", 4 } }, weapons = { { "sword", 2 } } }
KMM_Stock = { CATS = { "food", "metal", "weapons" },
  town_of = function(ch) return ch.TSID end,
  price_x = function(t) if t ~= "A" then return nil end; local x = {}; for k, v in pairs(SX) do x[k] = v end; return { x = x, sig = SIG } end,
  cat_items = function(t, c) return ITEMS_[c] end,
  stock = function(t) return { owner = "own" } end }
local TGM = KMM_Traces.tgm
local BREAD = { stringID = "bread" }
TGM.GD["bread#4"] = BREAD
TOWN.tradeGoodsMults[BREAD] = 1.2                   -- native town culture: bread x1.2
local function gd(s, ty) return TGM.GD[s .. "#" .. ty] end

PCS = { MKCH("Nameless", "player", 0, 0, { player = true, platoon = "player_squad" }) }
local tr = MKCH("trader", "own", 200, 100, { platoon = "traders1" })
tr.TSID = "A"; tr.getCurrentTownLocation = function() return TOWN end
CHARS = { PCS[1], tr }
local PL = PLATOONS["traders1"]
DAYV = 500
local function pass(dh) DAYV = DAYV + (dh or 0) / 24; CLOCK = CLOCK + 25; FIRE("GameWorld::charsUpdate", {}) end

-- 1) first pass: probe OK -> write check OK -> the town is written at once (first visit), the trader gets the original multiplier
pass(0)
local d = dbg()
check(d:find("TGM probe OK: src=char_here town TownA") ~= nil, "probe OK marker: " .. d)
check(d:find("TGM write OK: town TownA item bread set 1.980 read 1.98") ~= nil, "write OK marker (1.2 x 1.5 x 1.1): " .. d)
check(d:find("TGM town TownA %(A%) first: food=1%.65 metal=0%.88 weapons=1%.10 fac=1%.10 writes=6") ~= nil, "first town marker (+2 ore items in metal): " .. d)
check(math.abs(TOWN.tradeGoodsMults[gd("1866-gamedata.base", 4)] - 0.88) < 1e-6 and math.abs(TOWN.tradeGoodsMults[gd("42158-gamedata.base", 4)] - 0.88) < 1e-6, "ORE4: Raw Iron and Copper priced as metal")
check(math.abs(TOWN.tradeGoodsMults[BREAD] - 1.98) < 1e-6, "bread = native 1.2 x 1.65")
check(math.abs(TOWN.tradeGoodsMults[gd("meat", 4)] - 1.65) < 1e-6 and math.abs(TOWN.tradeGoodsMults[gd("iron", 4)] - 0.88) < 1e-6, "meat/iron")
check(math.abs(PL.priceMultWhenITrade - 1.0) < 1e-6, "no double count: trader keeps original mult, got " .. PL.priceMultWhenITrade)
local S = C.state()
check(S.tgm and S.tgm.o.A and S.tgm.o.A.bread == 1.2 and S.tgm.o.A.meat == nil and S.tgm.w.A == true, "native mults remembered (only != 1)")

-- 2) limits: food x1.7 x faction 1.1 = 1.87 -> 1.8; but without a basket change and before an hour - not touched
SX.food = 1.7
pass(0.5)
check(math.abs(TOWN.tradeGoodsMults[gd("meat", 4)] - 1.65) < 1e-6, "within an hour, same bucket: no rewrite")
pass(0.6)   -- > 1 game hour: a step of 0.5 toward the target 1.8
check(math.abs(TOWN.tradeGoodsMults[gd("meat", 4)] - 1.725) < 1e-6, "hourly smoothing step: " .. TOWN.tradeGoodsMults[gd("meat", 4)])
pass(1.1); pass(1.1); pass(1.1)
check(math.abs(TOWN.tradeGoodsMults[gd("meat", 4)] - 1.8) < 1e-6 and math.abs(TOWN.tradeGoodsMults[BREAD] - 2.16) < 1e-6, "capped at 1.8 (bread 1.2 x 1.8)")

-- 3) stock event (siege: the basket changes) - at once to the target, a marker
SX.weapons = 1.6; SIG = "foodn,metaln,weaponsn|S"
local mm0 = C.metal_mult
C.metal_mult = function(fid) return 2 end   -- ORE4: expensive world metal -> ore and ingots dearer, the ceiling tgm_metal_max (2.5), not 1.8
pass(0.1)
check(math.abs(TOWN.tradeGoodsMults[gd("iron", 4)] - 1.76) < 1e-6 and math.abs(TOWN.tradeGoodsMults[gd("42158-gamedata.base", 4)] - 1.76) < 1e-6, "ORE4: metal x metal_mult: " .. tostring(TOWN.tradeGoodsMults[gd("iron", 4)]))
C.metal_mult = function(fid) return 4 end
TGM.T[next(TGM.T)].sig = "force"
pass(0.1)
check(math.abs(TOWN.tradeGoodsMults[gd("iron", 4)] - 2.5) < 1e-6, "ORE4: metal capped at tgm_metal_max 2.5: " .. tostring(TOWN.tradeGoodsMults[gd("iron", 4)]))
C.metal_mult = mm0
check(math.abs(TOWN.tradeGoodsMults[gd("sword", 2)] - 1.76) < 1e-6, "siege: sword jumps to 1.6 x 1.1 at once: " .. tostring(TOWN.tradeGoodsMults[gd("sword", 2)]))
check(dbg():find("TGM town TownA %(A%) stock changed: .*weapons=1%.76") ~= nil, "stock changed marker")
check(math.abs(PL.priceMultWhenITrade - 1.0) < 1e-6, "still no double count")

-- 4) new session, the engine kept our prices: the native multiplier is taken from S.tgm, bread does not pile up; marker TGM persist kept
TGM.T, TGM.S = {}, nil
pass(0)
check(math.abs(TOWN.tradeGoodsMults[BREAD] - 2.16) < 1e-6, "bread stays 1.2 x 1.8 (no compounding): " .. TOWN.tradeGoodsMults[BREAD])
check(cnt(dbg(), "TGM persist: town TownA engine kept our prices") == 1, "persist marker (kept): " .. dbg())

-- 5) fallback: P.tgm_write = false -> the general town multiplier
TP.tgm_write = false
pass(0)
check(math.abs(PL.priceMultWhenITrade - 1.3) < 1e-6, "tgm_write=false -> priceMultWhenITrade x1.3, got " .. PL.priceMultWhenITrade)
TP.tgm_write = nil
pass(0)
check(math.abs(PL.priceMultWhenITrade - 1.0) < 1e-6, "back on: original mult")

-- 6) the write does not hold (a map copy without a write) -> TGM write FAIL, fallback, the town is not touched any more
local ro = setmetatable({}, { __newindex = function() end })
TOWN.tradeGoodsMults = ro
TGM.T, TGM.S, TGM.wok = {}, nil, nil
pass(0)
check(dbg():find("TGM write FAIL: town TownA item bread") ~= nil and TGM.wok == false, "write FAIL marker: " .. dbg())
check(math.abs(PL.priceMultWhenITrade - 1.3) < 1e-6, "write fail -> fallback x1.3, got " .. PL.priceMultWhenITrade)
check(TGM.set(TOWN, BREAD, 1.0) == false, "no writes after FAIL")

-- 7) probe failed -> no write at all, fallback
TGM.wok, TGM.ok = nil, false
TOWN.tradeGoodsMults = {}
pass(0)
check(next(TOWN.tradeGoodsMults) == nil and math.abs(PL.priceMultWhenITrade - 1.3) < 1e-6, "probe not OK: no writes, fallback")
-- 8) trader outside the stock town -> fallback
TGM.ok = true; tr.TSID = nil
pass(0)
check(math.abs(PL.priceMultWhenITrade - 1.1) < 1e-6, "no town: faction mult x1.1, got " .. PL.priceMultWhenITrade)
check(next(KMM_Traces.disabled()) == nil, "traces: nothing disabled")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
if not r.startswith("OK"):
    FAILS.append("B: " + r)
print("B", r)
print("OK" if not FAILS else "FAIL\n" + "\n".join(FAILS))
sys.exit(0 if not FAILS else 1)
