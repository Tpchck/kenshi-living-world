"""Offline test: a gang racket raises the town prices of lux and food. KMM_Outlaws marks S.stock.towns[t].racket (last day) / racket_by,
KMM_Stock.price_x applies x1.1 (food, metal, lux) inside tgm.max and adds "|R" to the sig; the mark goes with the outlaw (M.remove) or on expiry;
no stock: nothing; both switches.
python -I -X utf8 tools/test/log_sandbox.py build/KMM_Conductor/_dev/test_racket_price.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import glob
import importlib.util
import os
import tempfile

# A) the mark: KMM_Outlaws
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_racket_").replace("\\", "/")
L, st = _lh.open_lua(_lh.DLL)
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261127)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), os.path.basename(_f))
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Outlaws.lua", encoding="utf-8").read(), "KMM_Outlaws.lua")
run(r'''
local function MAIN()
local C, O = KMM_Conductor, KMM_Outlaws._M
C.reset()
C.advance(10)
local S = C.state()
local cfg = { racket_price_enabled = true, racket_price_days = 15 }
local saved = S.stock
S.stock = nil
O.racket_mark(cfg, { i = 1 }, "A", 20); O.racket_unmark({ i = 1 })   -- no stock: nothing, no error
S.stock = saved or {}
S.stock.towns = { A = { q = {} }, B = { q = {} } }
S.stock.last_day = 18
O.racket_mark(cfg, { i = 1 }, "A", 20)
assert(S.stock.towns.A.racket == 35 and S.stock.towns.A.racket_by == 1, "mark = day + 15: " .. tostring(S.stock.towns.A.racket))
O.racket_mark(cfg, { i = 1 }, "nowhere", 20)
assert(S.stock.towns.nowhere == nil, "unknown town is not created")
O.racket_mark(cfg, { i = 2 }, "B", 20)
O.remove({ L = {} }, { i = 1 })
assert(S.stock.towns.A.racket == nil and S.stock.towns.A.racket_by == nil, "outlaw gone: his mark is removed")
assert(S.stock.towns.B.racket == 35, "another outlaw's mark stays")
O.racket_mark({ racket_price_enabled = false }, { i = 3 }, "A", 20)
assert(S.stock.towns.A.racket == nil, "switch off: no mark")
assert(O.cfg().racket_price_enabled == true and O.cfg().racket_price_days == 15, "defaults")
end
local ok, e = xpcall(MAIN, debug.traceback)
if not ok then error(e, 0) end
''', "mark")
print("A ok")

# B) the price: KMM_Stock.price_x on the stock runtime (stubs of test_stock.py)
spec = importlib.util.spec_from_file_location("kmm_test_stock", (KMM_ROOT + r"\build\KMM_Stock\_dev\test_stock.py"))
TS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TS)
lua = TS.Lua(tempfile.mkdtemp(prefix="kmm_racket_stock_").replace("\\", "/"))
try:
    lua.load_runtime()
    lua.run(r'''
      install_conductor()
      PCS = { mkchar("P", 0, 0, { player = true }) }
      TICK(30, 1, 0.01); DRAIN()
      local st = CS.stock
      local T = st.towns.A
      for c, n in pairs(T.tn or {}) do T.q[c] = n end
      local p0 = KMM_Stock.price_x("A")
      assert(p0 and not p0.sig:find("|R", 1, true), "no mark: no |R")
      T.racket, T.racket_by = (st.last_day or 0) + 15, 1
      local p = KMM_Stock.price_x("A")
      assert(p.sig == p0.sig .. "|R", "sig changes once: " .. p0.sig .. " -> " .. p.sig)
      assert(KMM_Stock.price_x("A").sig == p.sig, "sig stable while the mark lives")
      local n = 0
      for c, v in pairs(p.x) do
        local want = p0.x[c]
        if c == "food" or c == "lux" or c == "metal" then want = math.min(1.8, want * 1.1); n = n + 1 end
        assert(math.abs(v - want) < 1e-6, c .. ": " .. v .. " want " .. want)
      end
      assert(n >= 1, "food or lux priced")
      T.q.food = 0; T.siege = (st.last_day or 0) + 3
      assert(KMM_Stock.price_x("A").x.food == 1.8, "capped at tgm.max")
      T.siege = nil
      for c, k in pairs(T.tn or {}) do T.q[c] = k end
      T.racket = (st.last_day or 0) - 1
      local p2 = KMM_Stock.price_x("A")
      assert(p2.sig == p0.sig and T.racket == nil and T.racket_by == nil, "expired mark dropped, sig back")
      assert(count(KMM_Stock.disabled()) == 0, "nothing disabled")
    ''', "racket price")
    print("B ok")
finally:
    lua.close()
print("OK")
