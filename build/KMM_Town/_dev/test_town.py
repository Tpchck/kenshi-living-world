"""Offline test of KMM_Town on LuaJIT from KenshiLua (lua51.dll) with stubs of the game API, the store and the conductor. No game, no network, < 5 s.
python -I -X utf8 build/KMM_Town/_dev/test_town.py
The paths C:/KenshiModMap/logs/ are redirected to a temporary folder; the real logs are not touched."""
import ctypes
import os
import sys
import tempfile

sys.path.append(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
sys.path.append(os.path.join(KMM_ROOT, "tools", "test"))
import lua_harness as _lh  # noqa: E402  (T-002 step 11)

_FWD = KMM_ROOT.replace("\\", "/")
SCRIPT = _FWD + "/build/KMM_Town/scripts/init/kmm_town.lua"
SCRIPTS_DIR = _FWD + "/build/KMM_Town/scripts"

STUBS = r"""
TMP = "%(tmp)s"
EVENTS, LOGS, API, BREAK_SCAN, BREAK_STOCK = {}, {}, { scan = 0, stock = 0, pi = 0 }, false, false
ORDERS, NOWALK = {}, false
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", TMP .. "/"):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return __rr(p) end
function read_tmp(name) local f = real_open(TMP .. "/" .. name, "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
CLOCK, DAY = 100, 10.0
os.clock = function() return CLOCK end
package.path = "%(scripts)s/?.lua;" .. package.path
KenshiLua = { log = function(s) LOGS[#LOGS + 1] = s end }
Events = { h = {} }
function Events.on(name, f) Events.h[name] = f; return 1 end
function Events.off(id) end
DATA = dofile("%(scripts)s/kmm_town_data.lua")
TOWN = next(DATA.towns)
for sid, m in pairs(DATA.machines) do if m.item then MACHINE = sid; ITEM = m.item; CAT = m.cat; break end end
-- inventory
function mkinv(cap)
  local inv = { items = {}, cap = cap or 99 }
  local function n() local k = 0; for _, it in ipairs(inv.items) do k = k + 1 end; return k end
  function inv:tryAddItem(it, q) if n() >= self.cap then return false end; table.insert(self.items, it); return true end
  function inv:addItem(it, q, a, b) table.insert(self.items, it); return true end
  function inv:getItem(gd) for _, it in ipairs(self.items) do if it.gd == gd then return it end end; return nil end
  function inv:removeItemDontDestroy_returnsItem(it, k, c) for i, x in ipairs(self.items) do if x == it then table.remove(self.items, i); return x end end; return nil end
  function inv:count() return n() end
  function inv:getAllItems() return self.items end
  return inv
end
local GDS = {}
local gw = { theFactory = {}, gamedata = {} }
function gw.gamedata:getData(sid, ty) GDS[sid] = GDS[sid] or { stringID = sid }; return GDS[sid] end
NITEM = 0
function gw.theFactory:createItem(gd) NITEM = NITEM + 1; local k = "it" .. NITEM; return { gd = gd, getHandle = function() return { toString = function() return k end } end } end
local ts = { getTotalDays = function() return DAY end }
function gw:getTimeStamp_inGameHours() return ts end
CHARS = {}
function gw:getCharacterUpdateList()
  API.scan = API.scan + 1
  if BREAK_SCAN then error("getCharacterUpdateList: binding changed") end
  local set = {}; for _, c in ipairs(CHARS) do set[c] = true end; return set
end
function getGameWorld() return gw end
PCS = {}
local pi = { getAllPlayerCharacters = function() return PCS end }
function getPlayerInterface() API.pi = API.pi + 1; return pi end
local townobj = { getGameData = function() return { stringID = TOWN } end }
local nowhere = nil
local NEXT = 0
function mkchar(o)
  NEXT = NEXT + 1
  local c = { x = o.x or 0, z = o.z or 0, pc = o.pc, trader = o.trader, resident = o.resident, work = o.work, intown = (o.intown ~= false),
              inv = mkinv(), key = "h" .. NEXT }
  function c:isPlayerCharacter() return self.pc or false end
  function c:isDead() return false end
  function c:isAnimal() return nil end
  function c:getPosition() return { x = self.x, y = 0, z = self.z } end
  function c:getCurrentTownLocation() return self.intown and townobj or nowhere end
  function c:getHandle() local k = self.key; return { toString = function() return k end, isValid = function() return not c.gone end,
                                                       getCharacter = function() if c.gone then return nil end; return c end } end
  function c:isATrader() return self.trader or false end
  function c:isResident() return self.resident and townobj or nil end
  function c:isInCombatMode() return false end
  function c:getInventory() return self.inv end
  function c:getBody()
    local ch = self
    return { getCurrentAction = function()
      if not ch.work then return nil end
      local b = ch.work
      local h = { isValid = function() return not b.gone end, getBuilding = function() if b.gone then return nil end; return b end }
      return { subject = h, key = function() return DATA.work_tasks.AUTO_LABOURING_MINES end }
    end }
  end
  function c:addOrder(dest, t, subj, shift, clear, pos)   -- T-003: the vanilla go order; in the test a WALK step per TICK
    ORDERS[#ORDERS + 1] = { k = self.key, t = t, x = pos.x, z = pos.z }
    if not NOWALK then self.dest = { x = pos.x, z = pos.z } end
  end
  function c:reThinkCurrentAIAction() self.rethink = (self.rethink or 0) + 1 end
  table.insert(CHARS, c)
  return c
end
function mkmachine(sid, cap)
  local inv = mkinv(cap)
  return { inv = inv, getGameData = function() return { stringID = sid } end, getInventory = function() return inv end,
           getPosition = function() return { x = 0, y = 0, z = 0 } end }
end
STOCKQ = 50
function install_stock()
  KMM_Stock = {
    level = function(t, c) API.stock = API.stock + 1; if BREAK_STOCK then error("level boom") end; return STOCKQ / 100 end,
    take = function(t, c, v) API.stock = API.stock + 1; if STOCKQ >= v then STOCKQ = STOCKQ - v; return v end; return 0 end,
    add = function(t, c, v) STOCKQ = STOCKQ + v; return v end,
  }
end
TSTATE = {}
KMM_Conductor = { emit = function(ev) EVENTS[#EVENTS + 1] = ev; return ev end, town_state = function() return TSTATE end }
function TICK(n, dclock, dday)
  for _ = 1, n do
    CLOCK = CLOCK + (dclock or 2.5); DAY = DAY + (dday or 0.002)
    for _, c in ipairs(CHARS) do   -- T-003: an NPC walking on an order makes a step of 150 toward the target
      if c.dest and not c.gone then
        local dx, dz = c.dest.x - c.x, c.dest.z - c.z; local d = math.sqrt(dx * dx + dz * dz)
        if d <= 150 then c.x, c.z, c.dest = c.dest.x, c.dest.z, nil else c.x, c.z = c.x + dx / d * 150, c.z + dz / d * 150 end
      end
    end
    Events.h["GameWorld::charsUpdate"]({})
  end
end
-- world change: an object of the previous save: any call of its method = access to freed memory (in the test an error + a counter)
STALE = 0
function poison(o)
  o.gone = true
  for k, v in pairs(o) do if type(v) == "function" then o[k] = function() STALE = STALE + 1; error("stale object of previous world: " .. k) end end end
end
function count_ev(ty) local k = 0; for _, e in ipairs(EVENTS) do if e.type == ty then k = k + 1 end end; return k end
function assert_eq(a, b, msg) if a ~= b then error(msg .. ": expected " .. tostring(b) .. ", got " .. tostring(a), 2) end end
"""


class Lua:
    def __init__(self, tmp):
        self.L, self.st = _lh.open_lua()
        self.L.lua_close.argtypes = [ctypes.c_void_p]
        self.run(STUBS % {"tmp": tmp, "scripts": SCRIPTS_DIR}, "stubs")

    def run(self, code, name="chunk"):
        rc = self.L.luaL_loadstring(self.st, code.encode("utf-8")) or self.L.lua_pcall(self.st, 0, 0, 0)
        if rc:
            msg = self.L.lua_tolstring(self.st, -1, None)
            self.L.lua_settop(self.st, 0)
            raise AssertionError(f"{name}: {msg.decode('utf-8', 'replace') if msg else rc}")

    def close(self):
        self.L.lua_close(self.st)


def compile_only(path):
    L, st = _lh.open_lua()
    L.lua_close.argtypes = [ctypes.c_void_p]
    rc = L.luaL_loadfile(st, path.encode("utf-8"))
    msg = L.lua_tolstring(st, -1, None) if rc else None
    L.lua_close(st)
    if rc:
        raise AssertionError(f"syntax {path}: {msg.decode('utf-8', 'replace')}")


SETUP_TOWN = """
install_stock()
P = mkchar({ pc = true }); PCS = { P }
M = mkmachine(MACHINE, 99)
"""

TESTS = {
    "load_has_no_side_effects": """
dofile(SCRIPT_PATH)
assert_eq(API.pi, 0, "getPlayerInterface on load"); assert_eq(API.scan, 0, "scan on load"); assert_eq(#EVENTS, 0, "events on load")
assert(Events.h["GameWorld::charsUpdate"], "no tick handler")
""",
    "no_player_chars_nothing": """
install_stock(); M = mkmachine(MACHINE, 99); for i = 1, 5 do mkchar({ work = M }) end
dofile(SCRIPT_PATH)
TICK(200, 2.5)
assert_eq(API.scan, 0, "scan without characters"); assert_eq(API.stock, 0, "store without characters"); assert_eq(#EVENTS, 0, "events without characters")
assert_eq(KMM_Town._rt.ready, false, "ready without characters")
""",
    "lazy_start_then_chain": SETUP_TOWN + """
W = mkchar({ work = M }); C = mkchar({}); S = mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
TICK(3, 2.5)
assert_eq(API.scan, 0, "scan before the delay")
TICK(30, 2.5)
assert(count_ev("town_craft") >= 1, "no town_craft")
assert(count_ev("town_haul") >= 1, "no town_haul")
TICK(40, 2.5)
assert(count_ev("town_delivered") >= 1, "no town_delivered")
assert(S.inv:count() >= 1, "the goods did not reach the shop")
assert(STOCKQ <= 50, "the store was not debited")
assert(TSTATE[TOWN] and TSTATE[TOWN].vis.crafted >= 1, "counters are not in S.town")
assert(EVENTS[1].type:sub(1, 5) == "town_", "type without the town_ prefix")
""",
    "worker_limit_per_cycle": SETUP_TOWN + """
for i = 1, 12 do mkchar({ work = mkmachine(MACHINE, 99) }) end
for i = 1, 8 do mkchar({}) end
mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
TICK(14, 2.5)   -- start
local before = KMM_Town._rt.stats.crafted
local cycles0 = KMM_Town._rt.stats.cycles
TICK(12, 2.5)   -- exactly one cycle (30 s)
local c = KMM_Town._rt.stats.cycles - cycles0
assert(c >= 1, "there was no cycle")
local made = KMM_Town._rt.stats.crafted - before
assert(made <= 3 * c, "more masters per cycle than the limit: " .. made .. " per " .. c)
local busy = 0; for _ in pairs(KMM_Town._rt.jobs) do busy = busy + 1 end
assert(busy <= 2, "more porters than the limit: " .. busy)
TICK(200, 2.5)
busy = 0; for _ in pairs(KMM_Town._rt.jobs) do busy = busy + 1 end
assert(busy <= 2, "more porters than the limit (long): " .. busy)
assert(#KMM_Town._rt.crate <= 6, "the crate queue exceeds the limit")
""",
    "no_stock_waits_quietly": """
P = mkchar({ pc = true }); PCS = { P }; M = mkmachine(MACHINE, 99); mkchar({ work = M }); mkchar({}); mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
TICK(200, 2.5)
assert_eq(#EVENTS, 0, "events without a store"); assert_eq(API.scan, 0, "scan without a store")
assert(KMM_Town._rt.stats.waits_stock > 0, "did not wait for the store")
assert(next(KMM_Town.disabled()) == nil, "something got disabled without a store")
install_stock()
TICK(30, 2.5)
assert(count_ev("town_craft") >= 1, "did not start after the store appeared")
""",
    "scan_api_error_disables_only_scan": SETUP_TOWN + """
mkchar({ work = M }); BREAK_SCAN = true
dofile(SCRIPT_PATH)
TICK(60, 2.5)
assert(KMM_Town.disabled().scan, "scan did not get disabled"); assert(not KMM_Town.disabled().tick, "tick got disabled")
assert(read_tmp("debug.log"):find("scan disabled until restart", 1, true), "no reason in debug.log")
local n = API.scan; TICK(60, 2.5); assert_eq(API.scan, n, "scan keeps being called after disable")
""",
    "stock_api_error_disables_link": SETUP_TOWN + """
mkchar({ work = M }); mkchar({}); BREAK_STOCK = true
dofile(SCRIPT_PATH)
TICK(60, 2.5)
assert(KMM_Town.disabled().stock_link, "stock_link did not get disabled"); assert_eq(count_ev("town_craft"), 0, "craft with a broken store")
assert(read_tmp("debug.log"):find("stock_link disabled", 1, true), "no reason in debug.log")
""",
    "outside_town_nothing": """
install_stock(); P = mkchar({ pc = true, intown = false }); PCS = { P }; mkchar({ work = mkmachine(MACHINE, 99) })
dofile(SCRIPT_PATH)
TICK(200, 2.5)
assert_eq(API.scan, 0, "scan outside a town"); assert_eq(#EVENTS, 0, "events outside a town")
""",
    "shortage_once_with_cooldown": SETUP_TOWN + """
STOCKQ = 5; mkchar({ work = M })
dofile(SCRIPT_PATH)
TICK(100, 2.5, 0.0005)
assert_eq(count_ev("town_shortage"), 1, "town_shortage not once")
assert_eq(count_ev("town_craft"), 0, "craft with an empty store")
""",
    "untracked_town_silent": SETUP_TOWN + """
KMM_Stock.level = function(t, c) return nil end; mkchar({ work = M })
dofile(SCRIPT_PATH)
TICK(100, 2.5)
assert_eq(#EVENTS, 0, "events for a town that is not in the store")
""",
    "far_npcs_ignored": SETUP_TOWN + """
mkchar({ work = M, x = 99999 })
dofile(SCRIPT_PATH)
TICK(100, 2.5)
assert_eq(count_ev("town_craft"), 0, "a far NPC worked")
""",
    "delivered_item_credited_to_stock": SETUP_TOWN + """
for sid, m in pairs(DATA.machines) do if m.cat == "armor" then MACHINE = sid; break end end
M = mkmachine(MACHINE, 99)
KMM_Stock.pick_item = function(t, c) return "plate_sid", 3 end
MADE, TAKEN = 0, {}
KMM_Stock.take = function(t, c, v) TAKEN[c] = (TAKEN[c] or 0) + v; return v end
KMM_Stock.made = function(t, c, v) MADE = MADE + v; return v end
W = mkchar({ work = M }); mkchar({}); S = mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
local k = 0
while KMM_Town._rt.stats.crafted == 0 do TICK(1, 2.5); k = k + 1; if k > 200 then error("no craft") end end
assert_eq(KMM_Town._rt.stats.delivered, 0, "delivery before carrying")
assert((TAKEN.metal or 0) >= 1 and not TAKEN.armor, "forges not from metal: " .. (function() local r = {}; for k, v in pairs(TAKEN) do r[#r+1] = k .. "=" .. v end; return table.concat(r, ",") .. MACHINE .. tostring(DATA.machines[MACHINE].cat) end)() .. tostring(TAKEN.metal) .. "/" .. tostring(TAKEN.weapons) .. " crafted=" .. KMM_Town._rt.stats.crafted)
assert_eq(MADE, 0, "counted before delivery")
TICK(60, 2.5)
local d = KMM_Town._rt.stats.delivered
assert(d >= 1, "no delivery")
assert_eq(MADE, d, "delivery -> store +1 per item")
assert_eq(TSTATE[TOWN].vis.stocked, d, "counter stocked")
""",
    "lost_item_not_credited": SETUP_TOWN + """
for sid, m in pairs(DATA.machines) do if m.cat == "armor" then MACHINE = sid; break end end
M = mkmachine(MACHINE, 99)
KMM_Stock.pick_item = function(t, c) return "plate_sid", 3 end
MADE = 0
KMM_Stock.made = function(t, c, v) MADE = MADE + v; return v end
mkchar({ work = M }); mkchar({}); S = mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
local n0
while true do TICK(1, 2.5); if next(KMM_Town._rt.jobs) then break end; if CLOCK > 5000 then error("no porter") end end
for _, c in ipairs(CHARS) do c.inv.items = {} end   -- the item vanished/was stolen on the way
M.inv.items = {}; KMM_Stock.level = function() return 0 end   -- there are no more new products
TICK(60, 2.5)
assert_eq(KMM_Town._rt.stats.delivered, 0, "delivery of the vanished item")
assert_eq(MADE, 0, "the vanished item was counted to the store")
""",
    "caravan_delivery": SETUP_TOWN + """
mkchar({ work = M }); mkchar({}); K = mkchar({ trader = true, resident = false })
dofile(SCRIPT_PATH)
TICK(120, 2.5)
assert(count_ev("town_caravan_loaded") >= 1, "no town_caravan_loaded")
assert(K.inv:count() >= 1, "the goods are not with the caravan")
""",
    "save_switch_mid_cycle_with_load_hook": SETUP_TOWN + """
W = mkchar({ work = M }); C = mkchar({}); S = mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
assert(Events.h["PlayerInterface::loadFromSerialise"], "no save-load handler")
local k = 0
while not (KMM_Town._rt.stage and KMM_Town._rt.stage >= 1) do TICK(1, 2.5); k = k + 1; if k > 300 then error("the cycle did not begin") end end
local old = CHARS; CHARS = {}
for _, c in ipairs(old) do poison(c.inv); poison(c) end; poison(M.inv); poison(M)
Events.h["PlayerInterface::loadFromSerialise"]({}, {})
assert_eq(KMM_Town._rt.stage, nil, "the cycle stage survived the save load"); assert_eq(#KMM_Town._rt.crate, 0, "the crate survived the load")
P = mkchar({ pc = true }); PCS = { P }; M = mkmachine(MACHINE, 99)
mkchar({ work = M }); mkchar({}); mkchar({ trader = true, resident = true })
TICK(120, 2.5)
assert_eq(STALE, 0, "a method call on an object of the previous world")
assert(next(KMM_Town.disabled()) == nil, "something got disabled after the save load")
assert(count_ev("town_delivered") >= 1, "the chain did not start in the new world")
""",
    "save_switch_mid_cycle_no_hook": SETUP_TOWN + """
W = mkchar({ work = M }); C = mkchar({}); S = mkchar({ trader = true, resident = true })
dofile(SCRIPT_PATH)
for st = 1, 5 do   -- a world change before each cycle stage in turn (a new game without a load event)
  local k = 0
  TICK(40, 2.5)   -- in the new world the crate and the porters have time to appear
  while not (KMM_Town._rt.stage == st and (#KMM_Town._rt.crate > 0 or next(KMM_Town._rt.jobs))) do TICK(1, 2.5); k = k + 1; if k > 400 then error("no stage " .. st) end end
  local old = CHARS; CHARS = {}
  for _, c in ipairs(old) do poison(c.inv); poison(c) end; poison(M.inv); poison(M)
  P = mkchar({ pc = true }); PCS = { P }; M = mkmachine(MACHINE, 99)
  mkchar({ work = M }); mkchar({}); mkchar({ trader = true, resident = true })
  TICK(2, 2.5)
  assert_eq(STALE, 0, "stage " .. st .. ": a method call on an object of the previous world")
end
assert(next(KMM_Town.disabled()) == nil, "something got disabled")
""",
    "ore_miners_are_no_porters": SETUP_TOWN + """
mkchar({ work = M }); S = mkchar({ trader = true, resident = true })
DIGGER = mkchar({ x = 0, z = 0, work = mkmachine("2056-gamedata.base", 99) })   -- labour on a building that is no town machine (a mine)
dofile(SCRIPT_PATH)
local carried = false
for _ = 1, 120 do
  TICK(1, 2.5, 0.01)
  for _, j in pairs(KMM_Town._rt.jobs) do if j.carrier == DIGGER.key then carried = true end end
end
assert(not carried, "a worker at a mine is no porter")
assert(KMM_Town._rt.sc.out.miners[DIGGER.key], "work on a non-machine building marks the digger at once")
assert(KMM_Town._rt.stats.crafted > 0, "the town worked meanwhile")
assert(not read_tmp("stock.log"):find("ore=%d"), "town does not count ore")
assert(next(KMM_Town.disabled()) == nil, "nothing disabled")
""",
    "trade_log_lines": SETUP_TOWN + """
mkchar({ work = M }); mkchar({}); K = mkchar({ trader = true, resident = false })
dofile(SCRIPT_PATH)
TICK(120, 2.5)
local log = read_tmp("stock.log")
assert(log:find("TRADE player entered"), "no town-entry line: " .. log)
assert(log:find("TRADE caravan loaded"), "no caravan line: " .. log)
assert(log:find("cycle: crafted="), "no cycle summary")
local n = 0; for _ in log:gmatch("caravan loaded") do n = n + 1 end
assert(n == KMM_Town._rt.stats.to_caravan, "no more than 1 line per event: " .. n)
""",
    "porter_walks_to_the_shop": SETUP_TOWN + """
W = mkchar({ work = M }); C = mkchar({ x = 40 }); S = mkchar({ trader = true, resident = true, x = 1500 })
dofile(SCRIPT_PATH)
local k = 0
while KMM_Town._rt.stats.hauled == 0 do TICK(1, 2.5); k = k + 1; if k > 300 then error("no porter") end end
assert(ORDERS[1] and ORDERS[1].t == 29 and ORDERS[1].x == 1500 and ORDERS[1].k == C.key, "order MOVE_CUS_ORDERED to the shop for the porter")
assert_eq(S.inv:count(), 0, "the item is at the shop before the porter arrives")
assert(C.inv:count() >= 1, "the item is not with the porter")
TICK(30, 2.5)
assert(C.x > 1000, "the porter did not walk: x=" .. C.x)
assert(S.inv:count() >= 1 and KMM_Town._rt.stats.arrived >= 1, "arrived, but the item is not at the shop")
assert((C.rethink or 0) >= 1, "no reThinkCurrentAIAction after delivery")
assert(read_tmp("stock.log"):find("porter carried", 1, true), "no porter carried line")
""",
    "porter_who_does_not_walk_gives_the_item_back": SETUP_TOWN + """
for sid, m in pairs(DATA.machines) do if m.cat == "armor" then MACHINE = sid; break end end
M = mkmachine(MACHINE, 99)
KMM_Stock.pick_item = function(t, c) return "plate_sid", 3 end
MADE = 0
KMM_Stock.made = function(t, c, v) MADE = MADE + v; return v end
NOWALK = true
W = mkchar({ work = M }); C = mkchar({ x = 40 }); S = mkchar({ trader = true, resident = true, x = 1500 })
dofile(SCRIPT_PATH)
local k = 0
while KMM_Town._rt.stats.hauled == 0 do TICK(1, 2.5); k = k + 1; if k > 300 then error("no porter") end end
local OWN = { gd = C.inv.items[1].gd, getHandle = function() return { toString = function() return "his_own" end } end }
table.insert(C.inv.items, 1, OWN)   -- review 3 N2: an item of the same type that is his, not the job's
TICK(160, 2.5)
local kept = false; for _, x in ipairs(C.inv.items) do if x == OWN then kept = true end end
assert(kept, "N2: give back took his own item of the same type")
assert_eq(KMM_Town._rt.stats.delivered, 0, "delivery without arrival")
assert_eq(S.inv:count(), 0, "the item at the shop without arrival")
assert_eq(MADE, 0, "counted to the store without delivery")
assert(KMM_Town._rt.stats.walk_timeout >= 1, "no walk_timeout")
assert(KMM_Town._rt.stats.reorders >= 1, "the order was not repeated")
assert(C.inv:count() + W.inv:count() >= 1, "the item vanished")   -- review 2 R4: back to the master (crate) or taken again by the next haul
local lg = read_tmp("stock.log")
assert(lg:find("porter did not reach the shop in 240 s (1460 from it, started 1460): the armor item back to the crate", 1, true), "no line porter did not reach ... back to the crate: " .. lg:sub(-400))
assert((KMM_Town._rt.stats.back_crate or 0) >= 1 and (C.rethink or 0) >= 1, "timeout: the item did not return to the crate or no reThinkCurrentAIAction")
""",
}


def main():
    res = []
    for p in (SCRIPT, SCRIPTS_DIR + "/kmm_town_data.lua"):
        compile_only(p)
    res.append(("syntax", True, ""))
    for name, code in TESTS.items():
        tmp = tempfile.mkdtemp(prefix="kmm_town_")
        lua = Lua(tmp.replace("\\", "/"))
        try:
            lua.run(f'SCRIPT_PATH = "{SCRIPT}"\n' + code, name)
            res.append((name, True, ""))
        except AssertionError as e:
            res.append((name, False, str(e)))
        finally:
            lua.close()
    ok = sum(1 for r in res if r[1])
    for n, good, msg in res:
        print(("OK   " if good else "FAIL ") + n + ("" if good else "  — " + msg))
    print(f"{ok}/{len(res)}")
    sys.exit(0 if ok == len(res) else 1)


if __name__ == "__main__":
    main()
