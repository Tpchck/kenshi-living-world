"""Offline test: a caravan lost on the road leaves its destination short (C.road_lost): mark S.stock.towns[to].short[cat] (10..14 days),
event caravan_short, no second write-off of the destination stock; no destination / not a caravan / short_enabled=false: nothing.
python -I -X utf8 tools/test/log_sandbox.py build/KMM_Conductor/_dev/test_caravan_short.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import glob
import os
import tempfile

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_caravan_short_").replace("\\", "/")
L, st = _lh.open_lua(_lh.DLL)
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261127)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), os.path.basename(_f))
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
local function MAIN()
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what; print("FAIL " .. what) end end
local C = KMM_Conductor
C.reset()
C.advance(10); C.advance(16)
local S = C.state()
local sids = {}; for sid, I in pairs(C.cfg().town_info) do if I.x then sids[#sids + 1] = sid end end; table.sort(sids)
S.stock.towns = {}
for _, sid in ipairs(sids) do
  local s = { q = {}, tn = {}, lv = {} }
  for _, c in ipairs({ "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }) do s.q[c] = 100; s.tn[c] = 100; s.lv[c] = 1 end
  S.stock.towns[sid] = s
end
local src, dst = sids[1], sids[2]
local function journal_count(ty) local n = 0; for _, e in ipairs(S.events) do if e.type == ty then n = n + 1 end end; return n end
local function any_short() for _, s in pairs(S.stock.towns) do if s.short ~= nil then return true end end; return false end
local function put(id, e) e.id = id; C.road_state().tr[id] = e; return id end

-- 1) a lost caravan: mark on the destination category, event, no second write-off
local d0 = S.last_day or 0
local q0 = S.stock.towns[dst].q.metal
local id = put(9001, { k = "caravan", f = "x", from = src, to = dst, c = "metal", n = 12, d0 = d0, eta = d0 + 3 })
check(C.road_lost(id) == true and not C.road_state().tr[id], "road_lost removes the record")
local sh = S.stock.towns[dst].short
check(type(sh) == "table" and type(sh.metal) == "number", "mark short.metal set on the destination")
check(sh and sh.metal >= d0 + 10 and sh.metal <= d0 + 15, "mark lasts 10..14 days: " .. tostring(sh and sh.metal) .. " from " .. d0)
check(sh and sh.food == nil and S.stock.towns[src].short == nil, "only the destination category is marked")
check(S.stock.towns[dst].q.metal == q0, "destination stock is not written off a second time")
local ev
for _, e in ipairs(S.events) do if e.type == "caravan_short" then ev = e end end
check(ev and ev.town_sid == dst and ev.cat == "metal" and ev.n == 12, "event caravan_short carries town_sid, cat, n")
check(ev and ev.sender == "x", "event caravan_short names the sender (Rumors: one rumour per loss): " .. tostring(ev and ev.sender))
check(C.road_off().short == nil, "road_short did not disable itself")

-- 2) a second loss in the same category extends, never shortens
local m1 = sh.metal
put(9002, { k = "caravan", f = "x", from = src, to = dst, c = "metal", n = 5, d0 = d0, eta = d0 + 3 })
C.road_lost(9002)
check(S.stock.towns[dst].short.metal >= m1, "second loss does not shorten the mark")
check(journal_count("caravan_short") == 1, "a second loss under a live mark adds no news (one piece of news per mark)")

-- 3) no destination, not a caravan, unknown town or category: only the old behaviour (record removed, stat), no mark, no event
for _, s in pairs(S.stock.towns) do s.short = nil end
local ne = journal_count("caravan_short")
local lost0 = C.road_state().st.lost or 0
put(9003, { k = "caravan", f = "x", from = src, c = "metal", n = 7 })
put(9004, { k = "wanderer", f = "x", from = src, to = dst, n = 7 })
put(9005, { k = "caravan", f = "x", from = src, to = "nowhere", c = "metal", n = 7 })
put(9006, { k = "caravan", f = "x", from = src, to = dst, c = "bogus", n = 7 })
for _, i in ipairs({ 9003, 9004, 9005, 9006 }) do check(C.road_lost(i) == true and not C.road_state().tr[i], "record " .. i .. " removed") end
check(not any_short() and journal_count("caravan_short") == ne, "no destination / not a caravan / unknown town or cat: no mark, no event")
check((C.road_state().st.lost or 0) == lost0 + 4, "stat lost still counted")
check(C.road_lost(9003) == false and C.road_lost(424242) == false, "unknown or repeated id: false")

-- 4) switch
C.cfg().params.roads.short_enabled = false
put(9007, { k = "caravan", f = "x", from = src, to = dst, c = "food", n = 7 })
C.road_lost(9007)
check(not any_short() and journal_count("caravan_short") == ne, "short_enabled=false: no mark, no event")
C.cfg().params.roads.short_enabled = nil

print(N .. " checks, fails: " .. #FAILS)
if #FAILS > 0 then error("FAILS " .. #FAILS) end
end
local okm, em = xpcall(MAIN, debug.traceback)
if not okm then error(em, 0) end
''', "tests")
print("OK")
