"""Offline test of the weapon pass of KMM_Traces (NAT.WPN): an NPC takes the best weapon it carries into the primary slot.
Instance comparison (grade, damage, class skill, strength), slots, restrictions, who is left alone, failed moves lose nothing,
per-pass budget and cooldown, crash probes. python -I -X utf8 build/KMM_Conductor/_dev/test_weapons.py -> OK, code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import glob
import tempfile

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_wpn_").replace("\\", "/")
L, st = _lh.open_lua(_lh.DLL)
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
for _f in ("KMM_Gov.lua", "KMM_Traces.lua"):
    run(open(B + "\\" + _f, encoding="utf-8").read(), _f)
run("TMPD = '" + TMP + "/'", "tmpd")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local S = C.state()
local PF = C.cfg().player_faction or "player"
KMM_Gov.cfg.state_dir = TMPD
local ids = {}
for k in pairs(S.F) do ids[#ids + 1] = k end
table.sort(ids)
local FA = ids[1]

local TABLE = {
  rusty = { 1.2, "weapon:sabre", 0 }, good = { 1.3, "weapon:sabre", 0 }, kat = { 1.3, "weapon:katana", 0 },
  heavy = { 3.0, "weapon:heavy", 0 }, long = { 1.5, "weapon:sabre", 0 }, wh = { 5, "weapon:sabre", 1 },
  whist = { 5, "weapon:sabre", 2 }, xb1 = { 1.0, "crossbow", 0 }, xb2 = { 2.0, "crossbow", 0 }, whcoat = { 3, "armour:body", 1 },
}
local read0 = C.read_json
C.read_json = function(name, path, ...) if name == "gear_scores.json" then return { s = TABLE } end; return read0(name, path, ...) end

-- item: sid, opt { slot = "back"|"hip"|nil(main), lvl, cut, blunt, cat, kg, w, h, xbow, noinst }
UID = 0
local function ITEM(sid, o)
  o = o or {}
  local rec = TABLE[sid]
  UID = UID + 1
  local it = { uid = UID, sid = sid, quantity = 1, isEquipped = o.slot ~= nil, inventorySection = o.slot or "main",
               itemWidth = o.w or 5, itemHeight = o.h or 1 }
  local ty = o.xbow and 107 or (sid:find("coat") and 3 or 2)
  it.getGameData = function() return { stringID = sid, type = ty, name = sid } end
  local cat = o.cat or ({ ["weapon:katana"] = 0, ["weapon:sabre"] = 1, ["weapon:blunt"] = 2, ["weapon:heavy"] = 3 })[rec and rec[2] or ""] or 1
  if ty ~= 3 then
    local w = { level_0_100 = o.lvl or 5, category = cat, combatWeight = o.kg or 8, modAttack = 0 }
    w.isSword = function() if not o.noinst and not o.xbow then return { cutDamage = o.cut or 0.5, bluntDamage = o.blunt or 0.1, modDefence = 0 } end end
    it.isWeapon = function() return w end
  else it.isWeapon = function() return nil end end
  it.isCrossbow = function() if o.xbow then return it end end
  return it
end
VIOL = {}   -- misuse of the inventory: recorded, not raised (the module wraps engine calls in pcall)
local function MKINV(items, opt)
  opt = opt or {}
  local inv = { items = items, calls = 0, ground = {} }
  local function at(slot) for _, x in ipairs(inv.items) do if x.isEquipped and x.inventorySection == slot then return x end end end
  inv.at = at
  local function fits(x, slot) if slot == "hip" then return x.itemWidth <= 7 and x.itemHeight <= 1 end; return x.itemWidth <= 10 and x.itemHeight <= 2 end
  local function put(x, slot) x.isEquipped = slot ~= "main"; x.inventorySection = slot; inv.items[#inv.items + 1] = x end
  local function held(x) for i, y in ipairs(inv.items) do if y == x then return i end end end
  local function bad(what) VIOL[#VIOL + 1] = what end
  function inv:getAllItems() local o = {}; for i, x in ipairs(self.items) do o[i] = x end; return o end
  function inv:hasItem(x) if opt.nohas then error("no hasItem") end; if opt.eqblind and x.isEquipped then return false end; return held(x) ~= nil end
  -- sections: the item's own section answers hasItem (opt.nosec: the call is unreadable)
  function inv:getAllSections()
    if opt.nosec then error("no sections") end
    local o = {}
    for _, nm in ipairs({ "main", "back", "hip" }) do
      o[#o + 1] = { hasItem = function(_, x) local i = held(x); return i ~= nil and ((x.isEquipped and x.inventorySection or "main") == nm) end }
    end
    return o
  end
  -- opt.wia: the item knows the inventory it is in (Item:getInventoryWeAreIn), the owner answers with the same handle
  inv.owner = { getHandle = function() return { toString = function() return "owner" end } end }
  if opt.wia then
    for _, x in ipairs(items) do
      x.getInventoryWeAreIn = function()
        local h = held(x) ~= nil or opt.wia_stale   -- wia_stale: the engine never clears the item's inventory handle
        return { isValid = function() return h end, toString = function() return h and "owner" or "none" end }
      end
    end
  end
  -- item handles (Item:getHandle():toString(), one per item; opt.nohandle: unreadable) and the two weapon slots
  for _, x in ipairs(items) do
    if opt.nohandle then x.getHandle = function() error("no handle") end
    else x.getHandle = function() return { toString = function() return "item:" .. x.uid end } end end
  end
  function inv:getPrimaryWeapon() return at("back") end
  function inv:getSecondaryWeapon() return at("hip") end
  function inv:removeItemDontDestroy_returnsItem(x, n, copy) local i = held(x); if not i then return nil end; table.remove(self.items, i); x.isEquipped = false; x.inventorySection = ""; self.calls = self.calls + 1; return x end
  function inv:getSection(name)
    return { addItem = function(_, x, n)
               if held(x) then bad("section add of a held item " .. x.sid) end
               if opt.refuse == x.sid and (not opt.refuse_slot or opt.refuse_slot == name) then return false end
               if name == "main" or at(name) or not fits(x, name) then return false end
               put(x, name)
               if opt.silent == x.sid then return nil end   -- placed, nothing returned
               return true
             end,
             hasRoomForItem = function() return not opt.full end }
  end
  function inv:equipItem(x) bad("equipItem used by the weapon move: " .. x.sid); return false end
  function inv:addItem(x, n, drop, destroy)
    if destroy ~= false then bad("destroyOnFail") end
    if held(x) then bad("add of a held item " .. x.sid) end
    if opt.nogrid then
      if drop then self.ground[#self.ground + 1] = x end
      return false
    end
    put(x, "main"); return true
  end
  return inv
end
local function MKN(nm, items, opt)
  opt = opt or {}
  local c = MKCH(nm, opt.fid or FA, opt.x or 100, 0, { platoon = opt.platoon or ("p_" .. nm), player = opt.player, combat = opt.combat, down = opt.down })
  c.inv = MKINV(items, opt)
  c.getInventory = function() return c.inv end
  c.getRace = function() return { name = opt.race or "Greenlander" } end
  c.isSlave = function() return opt.slave or 0 end
  c.isWithThePlayer = function() if opt.nowith then return nil end; return opt.with or false end
  c.isDown = function() return opt.down or opt.live_down or false end
  c.isUnconcious = function() return opt.ko or false end
  c.dead = opt.dead
  c.isDead = function() return c.dead and true or false end
  c.weaponInHands = opt.hands
  c.isChainedMode = function() return false end
  c.isAnimal = function() if opt.animal then return {} end end
  c.isInCombatMode = function(_, melee, ranged) assert(melee ~= nil and ranged ~= nil, "isInCombatMode(melee, ranged)"); return opt.combat or false end
  local s = opt.sk or {}
  c.getStats = function() return { katanas = s.kat or 5, sabres = s.sab or 5, blunt = s.blu or 5, heavyWeapons = s.hea or 5, hackers = 5, polearms = 5,
                                   _strength = s.str or 20, _dexterity = s.dex or 10, unarmed = s.una or 1 } end
  c.getAI = function() return { canUseWeapon = function(_, x) return not (opt.cannot and x.sid == opt.cannot) end } end
  return c
end
CHARS, PCS = {}, { MKCH("Nameless", PF, 0, 0, { player = true, platoon = "player_squad" }) }
local WP = KMM_Traces.weapons()
check(KMM_Traces._weapon_pass(0, 0) == nil, "first call initialises")
local gs = TABLE
local function look(c)
  local rec = { x = 100, z = 0, fid = FA, pkey = "k" }
  return WP.look(c, rec, gs)
end
local function where(c, it) return it.isEquipped and it.inventorySection or "main" end
local function count(c) return #c.inv.items end

-- a) the playtest case: a rusty sabre in the hands, a better made copy of the same record picked up
local old, new = ITEM("rusty", { slot = "back", lvl = 5, cut = 0.4 }), ITEM("rusty", { lvl = 60, cut = 1.2, blunt = 0.2 })
local c = MKN("a", { old, new })
check(look(c) == "swapped" and where(c, new) == "back", "better copy taken into the primary slot")
check(where(c, old) == "hip" and count(c) == 2, "the short old one goes to the free hip slot, nothing lost")
check(look(c) == nil and where(c, new) == "back", "no swap back")
old, new = ITEM("rusty", { slot = "back", lvl = 60, cut = 1.2 }), ITEM("good", { lvl = 5, cut = 0.4 })
c = MKN("b", { old, new })
check(look(c) == nil and where(c, old) == "back" and c.inv.calls == 0, "a worse weapon stays in the bag")
-- long old one: no hip, goes to the grid
old, new = ITEM("long", { slot = "back", w = 9, h = 2, lvl = 5, cut = 0.4 }), ITEM("good", { lvl = 60, cut = 1.2 })
c = MKN("b2", { old, new })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "main", "long old weapon goes to the main grid")
-- no room for it -> nothing moves
old, new = ITEM("long", { slot = "back", w = 9, h = 2, cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("b3", { old, new }, { full = true })
check(look(c) == "noroom" and where(c, old) == "back" and c.inv.calls == 0, "no room for the old one: no move")
-- the hip weapon is the better one: hip <-> back
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { slot = "hip", cut = 1.2, lvl = 60 })
c = MKN("h", { old, new })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip", "hip and back swapped")
-- empty back, weak hip blade, better one carried
old, new = ITEM("rusty", { slot = "hip", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("h2", { old, new })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip", "free back slot filled with the better one")
-- empty hands: a weapon in the bag is taken up, a martial artist keeps his fists
do
  local n1 = ITEM("good", { cut = 1.2 })
  local ch = MKN("u1", { n1 })
  check(look(ch) == "swapped" and where(ch, n1) == "back", "empty hands: the carried weapon is taken")
  local n2 = ITEM("good", { cut = 1.2 })
  ch = MKN("u2", { n2 }, { sk = { una = 50 } })
  check(look(ch) == nil and where(ch, n2) == "main", "martial artist keeps bare hands")
  local o3, n3 = ITEM("rusty", { slot = "back", lvl = 5, cut = 0.5 }), ITEM("rusty", { lvl = 60, cut = 0.5 })
  ch = MKN("u3", { o3, n3 })
  check(look(ch) == "swapped" and where(ch, n3) == "back", "damage read blind to grade: the grade decides")
end
-- c) another class: skill and strength
local function cross(sk)
  local o, n = ITEM("kat", { slot = "back", cut = 0.5, kg = 6 }), ITEM("heavy", { cut = 1.0, blunt = 0.8, kg = 40, w = 9, h = 2 })
  local ch = MKN("x", { o, n }, { sk = sk })
  look(ch)
  return where(ch, n) == "back", ch, o, n
end
check(cross({ kat = 50, hea = 1, str = 45 }) == false, "a katana fighter keeps the katana: heavy skill far behind")
check(cross({ kat = 10, hea = 10, str = 10 }) == false, "too heavy for the strength")
check(cross({ kat = 10, hea = 40, str = 45 }) == true, "a strong heavy weapon user takes the heavy one")
check(cross({ kat = 1, hea = 1, str = 45 }) == true, "a strong nobody takes the clearly better weapon")
do
  local o, n = ITEM("kat", { slot = "back", cut = 1.0 }), ITEM("good", { cut = 1.15 })
  local ch = MKN("x2", { o, n }, { sk = { kat = 5, sab = 5 } })
  check(look(ch) == nil, "a small gain is not enough for another class")
end
-- d) fallback bases
old, new = ITEM("rusty", { slot = "back", lvl = 5, noinst = true }), ITEM("rusty", { lvl = 60, noinst = true })
c = MKN("g", { old, new })
check(look(c) == "swapped" and where(c, new) == "back", "grade basis when instance damage is unreadable")
local pl = WP.plan({ { sid = "rusty", rec = TABLE.rusty, eq = true, slot = "back", cat = 1, xbow = false }, { sid = "good", rec = TABLE.good, eq = false, cat = 1, xbow = false } }, nil, function() return "" end, nil)
check(pl == nil, "record basis: near equal records do not swap")
pl = WP.plan({ { sid = "rusty", rec = TABLE.rusty, eq = true, slot = "back", cat = 1, xbow = false }, { sid = "heavy", rec = TABLE.heavy, eq = false, cat = 1, xbow = false } }, nil, function() return "" end, nil)
check(pl and pl.basis == "record" and pl.new.sid == "heavy", "record basis: a clearly better record swaps")
-- e) crossbow in the primary slot stays; the melee sidearm and the crossbow are each upgraded with their own kind
do
  local xb, side, blade = ITEM("xb1", { slot = "back", xbow = true, w = 9, h = 2 }), ITEM("rusty", { slot = "hip", cut = 0.4 }), ITEM("good", { cut = 1.2 })
  local ch = MKN("e", { xb, side, blade })
  check(look(ch) == "swapped" and where(ch, blade) == "hip" and where(ch, xb) == "back" and where(ch, side) == "main", "sidearm upgraded, crossbow kept")
  local xb1, xb2 = ITEM("xb1", { slot = "back", xbow = true, w = 9, h = 2 }), ITEM("xb2", { xbow = true, w = 9, h = 2 })
  ch = MKN("e2", { xb1, xb2 })
  check(look(ch) == "swapped" and where(ch, xb2) == "back" and where(ch, xb1) == "main", "better crossbow replaces crossbow")
  local kn, xb3 = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("xb2", { xbow = true, w = 9, h = 2 })
  ch = MKN("e3", { kn, xb3 })
  check(look(ch) == nil and where(ch, kn) == "back", "a crossbow never replaces a blade")
end
-- f) restrictions
local function refuses(item, opt, extra)
  local o = ITEM("rusty", { slot = "back", cut = 0.4 })
  local items = { o, item }
  if extra then items[#items + 1] = extra end
  local ch = MKN("f", items, opt)
  look(ch)
  return where(ch, o) == "back" and ch.inv.calls == 0
end
check(refuses(ITEM("wh", { cut = 2 })), "off-world weapon not taken")
check(refuses(ITEM("good", { cut = 2 }), nil, ITEM("whcoat", { slot = "armour" })), "off-world character left alone")
check(refuses(ITEM("whist", { cut = 2 })), "race lock")
check(not refuses(ITEM("whist", { cut = 2 }), { race = "Whistler" }), "race lock: the race itself may")
check(refuses(ITEM("unknown", { cut = 2 })), "a record without flags is not taken")
check(refuses(ITEM("good", { cut = 2 }), { cannot = "good" }), "engine veto (canUseWeapon)")
-- g) who is left alone
for _, o in ipairs({ { player = true }, { with = true }, { nowith = true }, { combat = true }, { slave = 1 }, { animal = true },
                    { dead = true }, { live_down = true }, { ko = true }, { hands = {} } }) do
  check(refuses(ITEM("good", { cut = 2 }), o), "left alone: " .. tostring(next(o)))
end
check(not refuses(ITEM("good", { cut = 2 }), { slave = 3 }), "a freed slave arms itself")
-- h) failed move: both weapons stay in the inventory, the old one back in its slot
old, new = ITEM("long", { slot = "back", w = 9, h = 2, cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("i", { old, new }, { refuse = "good" })
check(look(c) == "failed" and where(c, old) == "back" and where(c, new) == "main" and count(c) == 2, "failed equip restores both")
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { slot = "hip", cut = 1.2 })
c = MKN("i2", { old, new }, { refuse = "good" })
check(look(c) == "failed" and where(c, old) == "back" and count(c) == 2, "failed hip swap loses nothing")
-- the section places the item but returns nothing: it is in, and it is not added again
old, new = ITEM("long", { slot = "back", w = 9, h = 2, cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q1", { old, new }, { silent = "good" })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "main" and count(c) == 2, "silent section add counts as placed")
-- a restore whose section add is silent
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q2", { old, new }, { silent = "rusty", refuse = "good" })
check(look(c) == "failed" and where(c, old) == "back" and where(c, new) == "main" and count(c) == 2, "silent restore: held once")
-- hip refuses the old one: the main grid takes it
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q3", { old, new }, { refuse = "rusty", refuse_slot = "hip" })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "main" and count(c) == 2, "hip refused: old to the grid")
-- the hip path needs grid room too
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { slot = "hip", cut = 1.2 })
c = MKN("q4", { old, new }, { full = true })
check(look(c) == "noroom" and c.inv.calls == 0, "no grid room: not even to the hip")
-- the grid refuses at the end: the old one drops, once, never destroyed
old, new = ITEM("long", { slot = "back", w = 9, h = 2, cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q5", { old, new }, { nogrid = true })
check(look(c) == "swapped" and where(c, new) == "back" and count(c) == 1 and #c.inv.ground == 1 and c.inv.ground[1] == old, "last resort: dropped")
-- hasItem unreadable: nothing is taken out
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q6", { old, new }, { nohas = true, nosec = true, nohandle = true })
check(look(c) == "failed" and c.inv.calls == 0, "no hasItem: no removal")
-- hasItem fails, the item handles answer among the inventory reads (11.12): the move goes through
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q6b", { old, new }, { nohas = true, nosec = true })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip" and count(c) == 2 and #VIOL == 0, "no hasItem: item handles read held")
-- hasItem fails, the item handle answers: the move goes through, nothing is held twice or lost
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q7", { old, new }, { nohas = true, nosec = true, wia = true, nohandle = true })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip" and count(c) == 2 and #VIOL == 0, "no hasItem: item handle reads held")
-- hasItem says false for items in weapon sections: the sections answer, the move goes through
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q7b", { old, new }, { eqblind = true, nohandle = true })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip" and count(c) == 2 and #VIOL == 0, "hasItem false in a weapon section: sections read held")
-- hasItem false and sections unreadable: nothing is taken out
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q7c", { old, new }, { eqblind = true, nosec = true, nohandle = true })
check(look(c) == "failed" and c.inv.calls == 0, "hasItem false, no sections, no handles: nothing taken")
-- hasItem false for equipped items and no sections (the game of 06.12): the item handles answer, the move goes through
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q7d", { old, new }, { eqblind = true, nosec = true })
check(look(c) == "swapped" and where(c, new) == "back" and where(c, old) == "hip" and count(c) == 2 and #VIOL == 0, "hasItem false, no sections: handles read held")
-- the handle is not cleared by a removal: the move stops, the channel is marked stale, nothing is held twice, no later move
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q8", { old, new }, { nohas = true, nosec = true, wia = true, wia_stale = true, nohandle = true })
check(look(c) == "failed" and #VIOL == 0 and WP.stale == true, "stale item handle: move stops, channel off")
old, new = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
c = MKN("q9", { old, new }, { nohas = true, nosec = true, wia = true, nohandle = true })
check(look(c) == "failed" and c.inv.calls == 0, "stale channel: no later removal")
WP.stale = nil
-- empty hands: the engine must accept the weapon
do
  local n7 = ITEM("good", { cut = 1.2 })
  local ch = MKN("q7", { n7 }, { cannot = "good" })
  check(look(ch) == "vetoed" and ch.inv.calls == 0, "empty hands: canUseWeapon false")
end
check(#VIOL == 0, "no double adds, no equipItem: " .. table.concat(VIOL, "; "))
WP.streak = 0
for i = 1, 3 do look(MKN("s" .. i, { ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 }) }, { refuse = "good" })) end
check(WP.pause > os.clock(), "three failures in a row pause the pass")
WP.pause = -1e9; WP.streak = 0

-- i) the pass: one change per pass, cooldown, player faction and downed skipped
local function armed(nm, opt)
  local o, n = ITEM("rusty", { slot = "back", cut = 0.4 }), ITEM("good", { cut = 1.2 })
  local ch = MKN(nm, { o, n }, opt)
  ch.o, ch.n = o, n
  return ch
end
local p1, p2, mine, down = armed("p1"), armed("p2"), armed("mine", { fid = PF }), armed("down", { down = true })
CHARS = { PCS[1], mine, down, p1, p2 }
local sw0 = WP.n.swapped
CLOCK = CLOCK + 100
KMM_Traces._weapon_pass(0, 0)
check(WP.n.swapped - sw0 == 1, "one change per pass (" .. (WP.n.swapped - sw0) .. ")")
CLOCK = CLOCK + 10
KMM_Traces._weapon_pass(0, 0)
check(WP.n.swapped - sw0 == 2 and where(p1, p1.n) == "back" and where(p2, p2.n) == "back", "the next pass takes the next one")
check(where(mine, mine.o) == "back" and mine.inv.calls == 0 and down.inv.calls == 0, "player faction and downed untouched")
local looked = WP.n.looked
CLOCK = CLOCK + 10
KMM_Traces._weapon_pass(0, 0)
check(WP.n.looked == looked, "cooldown: nobody is looked at again at once")
check(not KMM_Traces.disabled().weapon_pass, "no error in the pass")
-- no squad key, porter on a job
do
  local ns, po = armed("ns", { platoon = "" }), armed("po")
  local key_po = po:getHandle():toString()
  rawset(_G, "KMM_Town", { carrying = function(k) return k == key_po end })
  CHARS = { PCS[1], ns, po }
  CLOCK = CLOCK + 200
  KMM_Traces._weapon_pass(0, 0)
  check(ns.inv.calls == 0 and po.inv.calls == 0 and (WP.skip["no squad"] or 0) >= 1 and (WP.skip.porter or 0) >= 1, "no squad key and porter skipped")
  rawset(_G, "KMM_Town", nil)
  -- no room: the long cooldown, and the pass goes on to the next one
  local nr = MKN("nr", { ITEM("long", { slot = "back", w = 9, h = 2, cut = 0.4 }), ITEM("good", { cut = 1.2 }) }, { full = true })
  local after = armed("after")
  CHARS = { PCS[1], nr, after }
  CLOCK = CLOCK + 200
  local nr0 = WP.n.noroom
  KMM_Traces._weapon_pass(0, 0)
  CLOCK = CLOCK + 10
  KMM_Traces._weapon_pass(0, 0)
  check(where(after, after.n) == "back", "a refused one does not use up the pass")
  CLOCK = CLOCK + 200
  KMM_Traces._weapon_pass(0, 0)
  check(WP.n.noroom - nr0 == 1, "no room: long cooldown (" .. (WP.n.noroom - nr0) .. ")")
  local line = WP.summary()
  check(line:find("skipped: ", 1, true) and line:find("porter=", 1, true) and line:find("weapon in hands=", 1, true), "summary lists the skip reasons: " .. line)
  check(#VIOL == 0, "no misuse in the pass: " .. table.concat(VIOL, "; "))
end
local f = io.open(TMPD .. "debug.log", "r"); local logtxt = f and f:read("*a") or ""; if f then f:close() end
check(logtxt == "" or logtxt:find("wpn ok:", 1, true), "success line")
check((LOGS or ""):find("wpn ok:", 1, true) and (LOGS or ""):find("wpn FAIL:", 1, true) and (LOGS or ""):find("wpn read (first):", 1, true), "success, failure and first-read lines")
-- j) a crash lock of an earlier session switches the call off
local lf = io.open(TMPD .. "probe_wpn_move.lock", "w"); lf:write("1"); lf:close()
KMM_Gov._pb.wpn_move, KMM_Gov._pb["wpn_move#done"] = nil, nil
local p3 = armed("p3"); CHARS = { PCS[1], p3 }
CLOCK = CLOCK + 200
KMM_Traces._weapon_pass(0, 0)
check(p3.inv.calls == 0, "crash lock found: no move")
-- the loot equip no longer touches weapons
local o4, n4 = ITEM("rusty", { slot = "back" }), ITEM("heavy", {})
local ch4 = MKN("l", { o4, n4 })
check(KMM_Traces._equip(ch4, ch4.inv, 10, "hl") == false and where(ch4, o4) == "back", "loot equip leaves weapons to the weapon pass")
print(N .. " checks, fails: " .. #FAILS)
for _, v in ipairs(FAILS) do print("FAIL " .. v) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
