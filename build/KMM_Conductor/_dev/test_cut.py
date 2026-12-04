"""Offline test KMM_Cut (ADR 0013 stage 5): who is cut and why, who never, the prize treated, the harvest order and its organ,
the caps and the once-per-victim memory. Engine stubs only: nothing here says the engine calls work in game.
python -I -X utf8 build/KMM_Conductor/_dev/test_cut.py -> ALL OK / FAIL, exit code 1 on a failure."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = open(os.path.join(HERE, "test_self.py"), encoding="utf-8").read()
NS = {"__file__": os.path.join(HERE, "test_self.py")}
exec(compile(_SRC.split("\ndef scenario")[0], "test_self.py", "exec"), NS)   # make_state, SELF, check, FAILS (log sandbox)
check, FAILS = NS["check"], NS["FAILS"]
CUT = os.path.join(os.path.dirname(HERE), "scripts", "init", "KMM_Cut.lua")

STUBS = r'''
CLOCK = 100; os.clock = function() return CLOCK end
math.randomseed(1)
CONTRACT = {}; HOURS = 240; EP = 1; LIMBLOSS = 1; PROBES = {}; ORDERS = {}; AMP = {}; SAID = {}; ADDED = {}
S = { ext = {} }
PARAMS = { settings_cfg = "TMPDIR/settings.cfg", chance_harvest = 1, chance_maim = 1, chance_feast = 1, arm_share = 0 }
KMM_Conductor = {
  cfg = function() return { params = { cut = PARAMS, self = { enabled = false }, guard = { debug_log = "TMPDIR/debug.log" } }, factions = {}, player_faction = "player", town_info = TOWNINFO } end,
  read_json = function() return {} end, state = function() return S end, emit = function() end }
CHARS = {}
TOWNINFO = {}
KMM_Gov = {
  probe_call = function(x, fn, ...) PROBES[x] = (PROBES[x] or 0) + 1; return pcall(fn, ...) end,
  captive = function(ch)   -- R12: the one reader of KMM_Gov, reduced to the stub fields
    local ok, v = pcall(function() return { dead = ch:isDead(), carried = ch:isBeingCarried(), caged = ch.inSomething == 2 } end)
    if ok then return v end
  end,
  epoch = function() return EP end,
  snapshot = function()
    local list, by = {}, {}
    for _, c in ipairs(CHARS) do
      if not c.o.player then
        local r = { ch = c, x = c.o.x, z = 0, fid = c.o.fid, dead = c.o.dead or false, pkey = c.o.squad,
                    down = (c.o.dead or c.o.ko) and true or false, combat = c.o.combat or false }
        list[#list + 1] = r
        by[r.pkey] = by[r.pkey] or {}; table.insert(by[r.pkey], r)
      end
    end
    return { list = list, by_pkey = by }
  end }
local plats = {}
function PLAT(key, tpl, money)
  local p = plats[key]
  if not p then
    p = { squadTemplate = { stringID = tpl or "-" }, money = money or 0 }
    function p:getPlatoonStringID() return key end
    function p:getBlackboard() return { hasContractJob = function() return CONTRACT[key] or false end, getCurrentPackage = function() return { packageData = { stringID = "-" } } end } end
    function p:getOwnerships() return { getMoney = function() return p.money end } end
    plats[key] = p
  end
  return p
end
-- o: squad, fid, x, ko, combat, dead, unique, trader, with, robot, law, animal, kit, bounty, skill, carried, carrying, blood, player
function MK(nm, o)
  o.x = o.x or 100
  local c = { o = o, name = nm }
  local limbs = { [0] = 0, [1] = 0, [2] = 0, [3] = 0 }
  c.limbs = limbs
  local med = { robotLimbs = { getState = function(_, i) return limbs[i] end }, blood = o.blood or 100, currentBleedRate = 0,
                getMaxBlood = function() return 100 end, isProbablyDying = function() return false end, isInBloodlossTrauma = function() return false end }
  function med:amputate(limb, item, force) limbs[limb] = 1; self.currentBleedRate = 0.2; self.blood = self.blood - 10; AMP[#AMP + 1] = nm .. ":" .. limb end
  c.med = med
  c.hand = { toString = function() return "h_" .. nm end, getCharacter = function() if not o.gone then return c end end }
  function c:getHandle() return self.hand end
  function c:getName() return nm end
  function c:getPosition() return { x = o.x, y = 0, z = 0 } end
  function c:getMovementDirection() return { x = 0, y = 0, z = 1 } end
  function c:getFaction() return { getData = function() return { stringID = o.fid } end } end
  function c:isPlayerCharacter() return o.player or false end
  function c:isWithThePlayer() return o.with or false end
  function c:isUnique() return o.unique or false end
  function c:isAnimal() if o.animal then return {} end return nil end
  function c:isATrader() return o.trader or false end
  function c:isLawEnforcement() return o.law or false end
  function c:getRace() return { robot = o.robot or false, data = { stringID = o.race or "1-human" } } end
  function c:getPlatoon() return { me = PLAT(o.squad), getIsTrader = function() return false end } end
  function c:isDead() return o.dead or false end
  function c:isDown() return o.ko or false end
  function c:isUnconcious() return o.ko or false end
  function c:isBeingCarried() return o.carried or false end
  function c:isInCombatMode() return o.combat or false end
  function c:getMedical() return med end
  function c:getStats() return { getOverallSkillLevel_0_100 = function() return o.skill or 20 end } end
  function c:getInventory() return { hasItemFunction = function(_, f) return f == 1 and (o.kit or false) end,
    addItem = function(_, it) ADDED[#ADDED + 1] = nm .. ":" .. it.sid; return true end,
    getAllItems = function() local t = {}; for _, e in ipairs(o.items or {}) do t[#t + 1] = { quantity = e[2], getGameData = function() return { stringID = e[1] } end } end; return t end } end
  function c:getCarryingObject() return { isValid = function() return o.carrying or false end } end
  function c:addOrder(dest, t, subject) ORDERS[#ORDERS + 1] = nm .. ":" .. t .. ":" .. (subject and subject.name or "-") end
  function c:say(line) SAID[#SAID + 1] = nm .. ":" .. line end
  c.crimes = { getTotalBounty = function() return o.bounty or 0 end }
  CHARS[#CHARS + 1] = c
  return c
end
PC = MK("hero", { squad = "player_squad", fid = "player", x = 0, player = true })
function getPlayerInterface() return { getAllPlayerCharacters = function() return { PC } end } end
function getOptions() if OPT_A == false then error("no getOptions") end return { limbLossFrequency = LIMBLOSS } end
function getGameWorld()
  return { getTimeStamp_inGameHours = function() return { getTotalHours = function() return HOURS end } end,
           gamedata = { getData = function(_, sid) return { stringID = sid } end },
           theFactory = { createItem = function(_, gd) return { sid = gd.stringID } end } }
end
Events = { on = function() end }
function TICK(n) for _ = 1, (n or 1) do CLOCK = CLOCK + 5; KMM_Cut._tick() end end
function ORD(pat) local n = 0; for _, s in ipairs(ORDERS) do if s:find(pat, 1, true) then n = n + 1 end end return n end
-- a victim and a winner squad: both fight, then the victim goes down and the fight ends
function DUEL(v, w, wk, wtpl, wmoney, wopt)
  PLAT(wk, wtpl, wmoney)
  local vo = { squad = "v_" .. v, fid = "Drifters", combat = true }
  local wo = { squad = wk, fid = "Wolves", combat = true, kit = true }
  for k, x in pairs(wopt or {}) do wo[k] = x end
  local V, W = MK(v, vo), MK(w, wo)
  V.lastGuyWhoDefeatedMe = { getCharacter = function() return W end }
  return V, W
end
function FALL(V, W) V.o.ko, V.o.combat, W.o.combat = true, false, false end
'''


def scenario(setup=""):
    tmp = tempfile.mkdtemp(prefix="kmm_cut_").replace("\\", "/")
    run, get = NS["make_state"]()
    run(STUBS.replace("TMPDIR", tmp), "stubs")
    run(open(NS["SELF"], encoding="utf-8").read(), "Self")
    run(open(CUT, encoding="utf-8").read(), "Cut")
    if setup:
        run(setup, "setup")

    def log():
        p = tmp + "/debug.log"
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    log.tmp = tmp
    return run, get, log


# 1. A hunter takes a leg from a far stronger prize, then treats him; once only.
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70')
run("TICK()", "fight")
check(get("#AMP") == "0", "nothing while he stands")
run("FALL(V, W); TICK()", "down")
check(get("#AMP") == "1" and get("AMP[1]") in ("ace:2", "ace:3"), "maim: a leg (%s)" % get("AMP[1]"))
check(get("ORD('hunter:25:ace')") == "1", "first aid order on the prize at once (%s)" % get("ORDERS[1]"))
check(get("#SAID") == "1", "the cutter says why")
check("amputate ok: hunter took the" in log() and "probe cut_amputate: ok" in log(), "success line")
check("treat order 1: hunter -> ace" in log(), "treat order line")
run("TICK(3)", "bleeding on")
check("treat check: ace order 1" in log(), "the effect of the order is checked")
run("V.med.currentBleedRate = 0; TICK(3)", "stopped")
check("treat ok: ace stopped bleeding" in log(), "treat ok line")
run("HOURS = 600; TICK(5)", "later")
check(get("#AMP") == "1", "never a second limb of one victim")
check(get("S.ext.cut.done.h_ace ~= nil") == "true", "done kept in the saved state")

# 2. No kit, no cut; low blood, no cut; dismemberment off, no cut; unequal skill needed; low bounty only treats.
for name, setup, need in [
        ("no kit", "W.o.kit = false", "no medic kit"),
        ("low blood", "V.med.blood = 60", "blood too low"),
        ("option never", "LIMBLOSS = 0", "dismemberment off"),
        ("not stronger", "V.o.skill = 30", "no motive"),
        ("small bounty", "V.o.bounty = 5000", "no motive"),
        ("prosthetic", "V.limbs[0] = 2", "already short of a limb")]:
    run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70; ' + setup)
    run("TICK(); FALL(V, W); TICK()", name)
    check(get("#AMP") == "0" and need in log(), "%s: no amputation (%s)" % (name, need))

# 2b. The dismemberment option: getOptions, else settings.cfg; none readable -> no amputation; the source is logged.
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70')
run("TICK(); FALL(V, W); TICK()", "opt a")
check(get("#AMP") == "1" and "dismemberment option = 1 via getOptions" in log(), "option read through getOptions")
HUNT = 'V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70'
run, get, log = scenario('OPT_A = false; ' + HUNT)
open(log.tmp + "/settings.cfg", "w").write("Foo=1\nDismemberment=1\n")
run("TICK(); FALL(V, W); TICK()", "opt b")
check(get("#AMP") == "1" and "dismemberment option = 1 via settings.cfg" in log(), "option read from settings.cfg when the objects fail")
run, get, log = scenario('OPT_A = false; ' + HUNT)
open(log.tmp + "/settings.cfg", "w").write("Dismemberment=0\n")
run("TICK(); FALL(V, W); TICK()", "opt never")
check(get("#AMP") == "0" and "via settings.cfg (never)" in log(), "settings.cfg never: no amputation")
run, get, log = scenario('OPT_A = false; ' + HUNT)
run("TICK(); FALL(V, W); TICK()", "opt none")
check(get("#AMP") == "0" and "option unreadable: no amputation" in log(), "unreadable option: no amputation")

# 3. Never: the player's side, uniques, traders, robots, animals; the law and the player's side as winners.
for name, setup in [("with the player", "V.o.with = true"), ("unique", "V.o.unique = true"), ("trader", "V.o.trader = true"),
                    ("robot", "V.o.robot = true"), ("animal", "V.o.animal = true"), ("law winner", "W.o.law = true"),
                    ("player's ally wins", "W.o.with = true"), ("player faction wins", "W.o.fid = 'player'"),
                    ("law faction", "W.o.fid = '1083-gamedata.base'"), ("unique winner", "W.o.unique = true"),
                    ("unreadable unique", "V.isUnique = function() error('x') end"), ("robot winner", "W.o.robot = true"),
                    ("victim squad on a contract", "CONTRACT.v_ace = true"), ("unreadable contract", "PLAT('v_ace').getBlackboard = function() error('x') end")]:
    run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70; ' + setup)
    run("TICK(); FALL(V, W); TICK(3)", name)
    check(get("#AMP") == "0" and get("#ORDERS") == "0", "never: %s (%s)" % (name, get("ORDERS[1]")))
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70; FALL(V, W)')
run("TICK(3)", "never stood")
check(get("#AMP") == "0", "never seen standing in the fight: left alone")
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70; V.o.x = 9000; W.o.x = 9000')
run("TICK(); FALL(V, W); TICK(3)", "out of sight")
check(get("#AMP") == "0", "out of sight of the player's people: nothing")

# 4. Cannibals: one limb, no kit needed, no treatment (they sell nobody).
run, get, log = scenario('V, W = DUEL("meat", "eater", "ca", "2605-gamedata.base", 0, { kit = false, race = "2603-gamedata.base" }); W.o.fid = "518-gamedata.base"')
run("TICK(); FALL(V, W); TICK(3)", "feast")
check(get("#AMP") == "1" and get("#ORDERS") == "0", "feast: one limb, no first aid (%s)" % get("#ORDERS"))
for name, tpl, opt in [("skin bandits", "tpl_unknown", {"fid": "63028-Dialogue.mod"}), ("cannibal hunters (template 16856)", "16856-gamedata.base", {}),
                       ("cannibal-class squad without a Cannibal member", "2605-gamedata.base", {"fid": "518-gamedata.base"})]:
    run, get, log = scenario('V, W = DUEL("meat", "skinner", "sk", "%s", 0, %s)' % (tpl, "{ " + ", ".join('%s = "%s"' % kv for kv in opt.items()) + " }"))
    run("TICK(); FALL(V, W); TICK(3)", name)
    check(get("#AMP") == "0" and get("#ORDERS") == "0", "never feast: " + name)
# Fogmen and Fishmen eat too; no bandaging for them
for nm, fid, race in [("fog", "18893-rebirth.mod", "42031-rebirth.mod"), ("fish", "96359-rebirth.mod", "55396-gamedata.base")]:
    run, get, log = scenario('V, W = DUEL("meat", "eater", "x", "tpl_unknown", 0, { fid = "%s", race = "%s" })' % (fid, race))
    run("TICK(); FALL(V, W); TICK(3)", nm)
    check(get("#AMP") == "1" and get("ORD('25')") == "0", "feast by " + nm + ", no first aid")
# only the Cannibal-race member cuts
run, get, log = scenario('V, W = DUEL("meat", "human", "ca", "2605-gamedata.base", 0, { fid = "518-gamedata.base", x = 100 }); E = MK("fang", { squad = "ca", fid = "518-gamedata.base", x = 130, race = "2603-gamedata.base" })')
run("TICK(); FALL(V, W); TICK(3)", "race gate")
check(get("#AMP") == "1" and "fang took" in log(), "the Cannibal member cuts, not the human")

# 5. A poor bandit harvests: the engine's kill order, the organ on death.
run, get, log = scenario('V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100)')
run("TICK(); FALL(V, W); TICK()", "harvest")
check(get("ORD('knife:134:poor')") == "1" and get("#AMP") == "0", "kill order, no amputation")
check(get("#ADDED") == "0", "no organ while he lives")
run("V.o.dead = true; TICK()", "dies")
check(get("#ADDED") == "1", "one organ to the cutter")
check(str(get("ADDED[1]")).startswith("knife:1") and str(get("ADDED[1]")).endswith("-HarvestOrgans.mod") and "harvest ok: poor died" in log(),
      "organ line (%s)" % get("ADDED[1]"))
# 5b. A Flesh Broker town near the fight raises the harvest chance (a buyer for the organ); math.random fixed at 0.9
for name, town, want in [("broker at the victim", "{ x = 0, z = 0, name = 'Mud Town' }", 1), ("broker too far", "{ x = 90000, z = 0, name = 'Mud Town' }", 0),
                         ("no broker list", None, 0)]:
    pre = "PARAMS.chance_harvest = 0.4; PARAMS.broker_r = 12000; PARAMS.broker_mult = 3; math.random = function() return 0.9 end; "
    if town:
        pre += "PARAMS.broker_towns = { 'mud' }; TOWNINFO.mud = %s; " % town
    run, get, log = scenario(pre + 'V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100)')
    run("TICK(); FALL(V, W); TICK()", name)
    check(get("#ORDERS") == str(want), "broker: %s (orders %s)" % (name, get("#ORDERS")))
    check(("cut: broker near Mud Town motive x" in log()) == bool(want), "broker sign: " + name + " " + log()[-300:])
    check(get("KMM_Cut.stats().broker or 0") == str(want), "broker counter: " + name)
for name, setup in [("rich squad", "PLAT('bd').money = 5000"), ("wanted victim", "V.o.bounty = 9000")]:
    run, get, log = scenario('V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100); ' + setup)
    run("TICK(); FALL(V, W); TICK()", name)
    check(get("#ORDERS") == "0", "no harvest: %s" % name)
# Pocket Change: a bandit with 10 Strings of Cats (250) and 800 cats is not poor; 1 cat is
for name, items, harvests in [("cats make it rich", "{ {'54549-Newwworld.mod', 10}, {'54546-Newwworld.mod', 800} }", False),
                              ("a few cats stay poor", "{ {'54546-Newwworld.mod', 1} }", True)]:
    run, get, log = scenario('V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100, { items = ' + items + ' })')
    run("TICK(); FALL(V, W); TICK()", name)
    check((get("#ORDERS") != "0") == harvests, "cats: %s (orders %s)" % (name, get("#ORDERS")))
    check((get("KMM_Cut.stats().rich_cats or 0") == "1") == (not harvests), "cats: counter %s" % name)
run, get, log = scenario('V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100)')
run("TICK(); FALL(V, W); TICK(); V.o.ko = false; TICK()", "wakes")
check(get("ORD('knife:29:-')") == "1" and "harvest cancelled: poor is up" in log(), "woke: the order is replaced by a move order")
run, get, log = scenario('V, W = DUEL("poor", "knife", "bd", "1302-gamedata.base", 100)')
run("TICK(); FALL(V, W); TICK(20)", "no effect")
check("harvest no effect: poor alive" in log() and get("ORD('knife:29:-')") == "1" and get("#ADDED") == "0", "no effect: cancelled, no organ")
run('V2, W2 = DUEL("poor2", "knife2", "bd2", "1302-gamedata.base", 100); TICK(); FALL(V2, W2); TICK(20)', "second")
run('V3, W3 = DUEL("poor3", "knife3", "bd3", "1302-gamedata.base", 100); TICK(); FALL(V3, W3); TICK()', "third")
check("harvest off for this session" in log() and get("ORD(':134:poor3')") == "0", "two orders without effect: harvest off")

# 6. A cutter a few steps away walks first (the proven move order).
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70; W.o.x = 400')
run("TICK(); FALL(V, W); TICK()", "far")
check(get("ORD('hunter:29:-')") == "1" and get("#AMP") == "0", "walk order first")
run("W.o.x = 110; TICK()", "arrived")
check(get("#AMP") == "1", "cut on arrival")

# 7. A carried prize who bleeds is treated by a squadmate whose hands are free.
run, get, log = scenario('V, W = DUEL("prize", "porter", "sl", "1161-gamedata.base"); V.o.bounty = 2000; MK("medic", { squad = "sl", fid = "Wolves", kit = true })')
run("TICK(); FALL(V, W); V.o.carried = true; W.o.carrying = true; V.med.currentBleedRate = 0.1; TICK()", "carried")
check(get("ORD('medic:25:prize')") == "1" and get("ORD('porter:25')") == "0" and get("#AMP") == "0", "free medic, not the porter (%s)" % get("ORDERS[1]"))
run("TICK(30)", "no effect")
check(get("ORD('medic:25:prize')") == "4" and "treat no effect: prize still bleeds" in log(), "bounded orders, then the line")

# 7b. The winner still fights when the man falls: no roll yet, the cut comes when he is free.
run, get, log = scenario('V, W = DUEL("ace", "hunter", "hu", "5337-gamedata.base"); V.o.bounty = 30000; V.o.skill = 70')
run("TICK(); V.o.ko, V.o.combat = true, false; TICK(2)", "winner busy")
check(get("#AMP") == "0" and "no free cutter near yet" in log(), "busy winner: wait")
run("W.o.combat = false; TICK(3)", "winner free")
check(get("#AMP") == "1", "cut once he is free")

# 8. Caps: squad cooldown, day cap; a new load-gate epoch forgets pending memory, not the saved one.
run, get, log = scenario('V, W = DUEL("a", "eater", "ca", "2605-gamedata.base", 0, { race = "2603-gamedata.base" })')
run("TICK(); FALL(V, W); TICK()", "first")
run('V2 = MK("b", { squad = "v_b", fid = "Drifters", combat = true }); V2.lastGuyWhoDefeatedMe = V.lastGuyWhoDefeatedMe; TICK(); V2.o.ko, V2.o.combat = true, false; TICK(2)', "second")
check(get("#AMP") == "1" and "squad cooldown" in log(), "one act per squad per cooldown")
run('PARAMS.day_cap = 1; V3, W3 = DUEL("c", "eater3", "ca3", "2605-gamedata.base", 0, { race = "2603-gamedata.base" }); TICK(); FALL(V3, W3); TICK()', "cap")
check(get("#AMP") == "1" and "day cap" in log(), "day cap")
run('HOURS = HOURS + 48; V4, W4 = DUEL("d", "eater4", "ca4", "2605-gamedata.base", 0, { race = "2603-gamedata.base" }); TICK(); FALL(V4, W4); TICK()', "next day")
check(get("#AMP") == "2", "the next day again")
run("EP = 2; TICK()", "epoch")
check(get("next(KMM_Cut._M.up) == nil and next(KMM_Cut._M.treat) == nil") == "true", "a new epoch forgets what it held")

# 9. The player's verb: the plugin queues a click, the module checks option, kit, limb and blood, walks the orderer, makes the cut.
NATIVE = ('LIMBQ = {}; MENU = nil; KMM_Native = { limb_menu = function(on) MENU = on end, limb_take = function() return table.remove(LIMBQ, 1) end }; '
          'F = MK("friend", { squad = "ps", fid = "player", x = 300, ko = true }); PC.o.kit = true; ')
CLICK = 'LIMBQ[#LIMBQ + 1] = { seq = 1, limb = %d, vx = 300, vz = 0, ox = PC.o.x, oz = 0 }; TICK()'
run, get, log = scenario(NATIVE)
run("TICK()", "option published")
check(get("MENU") == "true", "dismemberment allowed: the plugin may show the entries")
run(CLICK % 2, "far click")
check(get("ORD('hero:29')") == "1" and get("#AMP") == "0", "the orderer walks to the body first (%s)" % get("ORDERS[1]"))
run("PC.o.x = 290; TICK()", "arrived")
check(get("#AMP") == "1" and get("AMP[1]") == "friend:2", "the left leg of an own character is cut (%s)" % get("AMP[1]"))
check("amputate ok: player verb, hero took the left leg of friend" in log() and "probe cut_amputate: ok" in log(), "player success line")
run(CLICK % 2, "same limb again")
check(get("#AMP") == "1" and "is not original" in log(), "an absent limb is refused")
run("PC.o.kit = false; " + CLICK % 3, "no kit")
check(get("#AMP") == "1" and "carries no medical kit" in log(), "no kit, no cut")
run("PC.o.kit = true; F.med.blood = 50; " + CLICK % 0, "low blood")
check(get("#AMP") == "1" and "blood too low" in log(), "blood floor holds for the player too")
run("F.med.blood = 100; LIMBLOSS = 0; KMM_Cut._M.popt = nil; " + CLICK % 1, "option off")
check(get("MENU") == "false" and get("#AMP") == "1" and "dismemberment off" in log(), "option off: no entries, no cut")
run("LIMBQ[#LIMBQ + 1] = { seq = 9, limb = 1, vx = 5000, vz = 0, ox = 0, oz = 0 }; TICK()", "no body")
check("player cut 9: body not found" in log(), "a click with no body in reach is logged")

print("\nFAIL: %d" % len(FAILS) if FAILS else "\nALL OK")
sys.exit(1 if FAILS else 0)
