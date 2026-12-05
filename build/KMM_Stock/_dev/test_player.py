"""Offline player tests: selling to a shop, lost caravans, the relic forge (lua51.dll KenshiLua, API stubs).
python -I -X utf8 build/KMM_Stock/_dev/test_player.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_stock as T  # noqa: E402

T.CASES.clear()
T.RESULTS.clear()
TRACES = T._ROOT + "/build/KMM_Conductor/scripts/init/KMM_Traces.lua"
case = T.case

PRE = """
  package.loaded["stock_config"] = { materialize = false, traders = false, poll_seconds = 0 }
  local ITEMS = dofile(SCRIPTS_DIR .. "/kmm_stock_items.lua")
  FOOD = ITEMS.goods.food[1][1]
  install_conductor()
  PCS = { mkchar("P", 0, 0, { player = true }) }
  function shop_at(x, z)
    local inv = mkinv(60, { mkitem(FOOD, 3) })
    local b = mkbuilding("S1", "A", "f1", true, inv)
    function b:getPosition() return { x = x, y = 0, z = z } end
    BUILDINGS = { b }
    return inv
  end
  function addfood(inv, n) inv.items[#inv.items + 1] = mkitem(FOOD, n) end
  function sold() local k = 0; for _, e in ipairs(EMITTED) do if e.type == "player_sold" then k = k + 1 end end; return k end
"""


def boot(lua):
    lua.run(f'SCRIPTS_DIR = "{T.SCRIPTS}"')
    lua.load_runtime()
    lua.run(PRE)


@case("player sale: an increase near the player is counted once, the stock grows, event player_sold")
def t_sale(lua):
    boot(lua)
    lua.run("""
      local inv = shop_at(5, 5)
      TICK(40, 1, 0.001)
      assert(KMM_Stock._rt.ready)
      local q0 = CS.stock.towns.A.q.food
      addfood(inv, 6)
      TICK(12, 1, 0.0001)
      assert(sold() == 1, "sold events: " .. sold())
      local e; for _, x in ipairs(EMITTED) do if x.type == "player_sold" then e = x end end
      assert(e.cat == "food" and e.n == 6 and e.town_sid == "A" and e.a == "f1" and e.town_name == "Alpha")
      assert(CS.stock.towns.A.q.food > q0, "stock grew")
      TICK(30, 1, 0.0001)
      assert(sold() == 1, "no double count: " .. sold())
    """)


@case("restock without the player in trade radius and a jump > the limit - not counted")
def t_restock(lua):
    boot(lua)
    lua.run("""
      local inv = shop_at(800, 0)   -- the player is far from the shop (outside trade radius)
      TICK(40, 1, 0.001)
      local q0 = CS.stock.towns.A.q.food
      addfood(inv, 20)
      TICK(30, 1, 0.0001)
      assert(sold() == 0 and CS.stock.towns.A.q.food == q0, "far restock ignored")
      local inv2 = shop_at(3, 3)
      TICK(40, 1, 0.0001)
      addfood(inv2, 500)   -- vanilla jump
      TICK(30, 1, 0.0001)
      assert(sold() == 0, "huge jump ignored")
    """)


@case("our shop restock (put_item) is not counted as a player sale")
def t_own_add(lua):
    boot(lua)
    lua.run("""
      local inv = shop_at(2, 2)
      TICK(40, 1, 0.001)
      KMM_Stock.put_item(inv, "A", "food")
      TICK(30, 1, 0.0001)
      assert(sold() == 0, "own put_item not a sale: " .. sold())
    """)


@case("relic forge: once per world, a flag in the state; «no characters» - nothing")
def t_relic(lua):
    boot(lua)
    lua.run("""
      PCS = {}
      TICK(60, 1, 0.001)
      assert(#EMITTED == 0)
      local p = mkchar("P", 0, 0, { player = true })
      p.inv = mkinv(20, { mkitem("junk", 1) })
      PCS = { p }
      TICK(60, 1, 0.001)
      local function nrel() local k = 0; for _, e in ipairs(EMITTED) do if e.type == "player_relic_forge" then k = k + 1 end end; return k end
      assert(nrel() == 0)
      local core = mkitem("999-KMM_Tech.mod", 1); core.gd.name = "Relic AI Core"
      p.inv.items[#p.inv.items + 1] = core
      TICK(120, 1, 0.001)
      assert(nrel() == 1, "relic once: " .. nrel())
      assert(CS.stock.flags.player_relic_forge, "flag saved in state")
      TICK(120, 1, 0.001)
      assert(nrel() == 1)
    """)


@case("an API error in sales switches off only player_sales")
def t_err(lua):
    boot(lua)
    lua.run("""
      shop_at(2, 2)
      TICK(40, 1, 0.001)
      BREAK = true
      TICK(30, 1, 0.001)
      BREAK = false
      assert(KMM_Stock.disabled().player_sales, "player_sales disabled")
      assert(not KMM_Stock.disabled().model and not KMM_Stock.disabled().tick, "others alive")
      local log = read_tmp("debug.log"); assert(log and log:find("player_sales disabled", 1, true))
    """)


TR_BOOT = """
  KenshiLua = { log = function() end }
  EMITTED, NOW = {}, 100
  os.clock = function() return NOW end
  Events = { on = function(n, f) EV_H = f end }
  CHARS = {}
  local gw = { getCharacterUpdateList = function() local s = {}; for _, c in ipairs(CHARS) do s[c] = true end; return s end }
  function getGameWorld() return gw end
  local CS = { F = {}, events = {}, last_day = 10, next_id = 1 }
  KMM_Conductor = { state = function() return CS end,
    cfg = function() return { player_faction = "PF", params = { traces = { enabled = true, lost_scan_seconds = 0, price_enabled = false },
                              guard = { debug_log = TMP .. "/debug.log" } }, town_info = {} } end,
    read_json = function() return { factions = {}, caravans = {}, dead_caravan_sids = { "DEADTPL" } } end,
    emit = function(ev) EMITTED[#EMITTED + 1] = ev end, name = function(f) return f end, fpos = function() return nil end,
    tier_shift = function() return 0 end, set_base = function() end,
    towns = function() return { { sid = "T1", owner = "f1", x = 500, z = 0 }, { sid = "T2", owner = "f1", x = 9000, z = 0 } } end }
  function mkcar(name, x, z, fid, tpl)
    local c = { name = name, x = x, z = z, dead = false }
    function c:isPlayerCharacter() return false end
    function c:isDead() return self.dead end
    function c:getPosition() return { x = self.x, y = 0, z = self.z } end
    function c:getFaction() return { getData = function() return { stringID = fid } end } end
    function c:getPlatoon() return { me = { getPlatoonStringID = function() return "plat_" .. name:sub(1, 1) end, squadTemplate = { stringID = tpl or "VANILLA" } },
                                     getIsTrader = function() return true end } end
    return c
  end
  local pc = { isPlayerCharacter = function() return true end, getPosition = function() return { x = 0, y = 0, z = 0 } end,
               getPlatoon = function() error("no") end }
  PCS = { pc }
  local pi = { getAllPlayerCharacters = function() return PCS end }
  function getPlayerInterface() return pi end
  dofile("%s")
  function TT() NOW = NOW + 10; KMM_Traces._tick() end
"""


@case("caravan lost: all dead - caravan_lost once, by the proximity of the player, the nearest town of the owner, own corpses do not count")
def t_caravan(lua):
    lua.run(TR_BOOT % TRACES, "traces boot")
    lua.run("""
      local a, b = mkcar("a1", 2500, 0, "f1"), mkcar("a2", 2520, 0, "f1")
      CHARS = { a, b }
      TT(); TT()
      assert(#EMITTED == 0, "alive caravan: nothing")
      a.dead = true; TT()
      assert(#EMITTED == 0, "one member alive: nothing")
      b.dead = true; TT(); TT(); TT()
      local n = 0; for _, e in ipairs(EMITTED) do if e.type == "caravan_lost" then n = n + 1 end end
      assert(n == 1, "once: " .. n)
      local e = EMITTED[1]
      assert(e.a == "f1" and e.town_sid == "T1" and e.to_sid == nil, "fields")
      assert(e.by == "other", "2500 away from player: " .. tostring(e.by))
      local c = mkcar("c1", 300, 0, "f1"); CHARS = { c }; TT(); c.dead = true; TT(); TT()
      assert(EMITTED[2] and EMITTED[2].by == "player", "player nearby")
      local d = mkcar("d1", 100, 0, "f1", "DEADTPL"); CHARS = { d }; TT(); d.dead = true; TT(); TT()
      assert(#EMITTED == 2, "our dead caravans ignored: " .. #EMITTED)
      assert(not KMM_Traces.disabled().caravan_lost)
    """)


@case("caravans: no player characters - quiet; an API error switches off only caravan_lost")
def t_caravan_err(lua):
    lua.run(TR_BOOT % TRACES, "traces boot")
    lua.run("""
      local saved = PCS; PCS = {}
      TT(); TT(); assert(#EMITTED == 0)
      PCS = saved
      getGameWorld = function() error("api changed") end
      TT(); TT()
      assert(KMM_Traces.disabled().caravan_lost, "disabled")
      assert(not KMM_Traces.disabled().events, "others alive")
    """)


@case("CONTRA: the player sells an item the owner's law bans: contraband_caught {a, town_sid, town_name, cat, item}; a legal one of the same category does not")
def t_contra_caught(lua):
    boot(lua)
    lua.run("""
      local I = dofile(SCRIPTS_DIR .. "/kmm_stock_items.lua")
      local OTHER = I.goods.food[1][2]
      I.law = { culture = { c = { name = "t", illegal = { [FOOD] = true }, forbidden = {} } }, faction = { f1 = "c" } }
      package.loaded.kmm_stock_items = I
      CFG.params = { contra = { caught = 1.0, caught_yield = 1.0, inflow = 0.3, demand = 0.5, confiscate = 0.012 } }
      local function caught() local n, e = 0, nil; for _, x in ipairs(EMITTED) do if x.type == "contraband_caught" then n = n + 1; e = x end end; return n, e end
      local inv = shop_at(5, 5)
      TICK(40, 1, 0.001)
      addfood(inv, 6)
      TICK(12, 1, 0.0001)
      local n, e = caught()
      assert(n == 1 and e.a == "f1" and e.town_sid == "A" and e.town_name == "Alpha" and e.cat == "food" and e.item == FOOD and e.n == 6, "caught event")
      assert(sold() == 1, "sale still counted")
      DAY = DAY + 2; TICK(30, 1, 0.0001)
      inv.items[#inv.items + 1] = mkitem(OTHER, 6); TICK(12, 1, 0.0001)
      assert(caught() == 1, "legal sale is not caught")
      TICK(30, 1, 0.0001)
      table.remove(inv.items); addfood(inv, 6); DAY = DAY + 2; TICK(12, 1, 0.0001)
      assert(caught() == 2, "banned item caught although the category count did not change")
      local share = KMM_Stock.banned_share("f1", "food")
      assert(KMM_Stock.banned_share("f1", FOOD) == 1 and KMM_Stock.banned_share("f1", OTHER) == 0 and share > 0 and share < 1, "API: the one law")
      local x = {}
      for _, it in ipairs(KMM_Stock.cat_items("A", "food")) do x[it[1]] = it[3] end
      assert(x[FOOD] == 1.5 and x[OTHER] == 1, "contraband price per item")
      local box = mkinv(40)
      for _ = 1, 12 do KMM_Stock.put_item(box, "A", "food") end
      assert(#box.items > 0, "restock works")
      for _, it in ipairs(box.items) do assert(it.gd.stringID ~= FOOD, "never restock a banned item") end
    """)


def main():
    if not os.path.exists(T.DLL):
        print("SKIP: lua51.dll not found")
        return 1
    for c in T.CASES:
        c()
    bad = [r for r in T.RESULTS if not r[1]]
    for name, ok, msg in T.RESULTS:
        print(("OK   " if ok else "FAIL ") + name + ("" if ok else "\n     " + msg))
    print(f"{len(T.RESULTS) - len(bad)}/{len(T.RESULTS)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
