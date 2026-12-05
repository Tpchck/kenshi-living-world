"""Offline test KMM_Self rout watch (ADR 0009 v1, observation only): a squad seen standing in a fight and then with nobody
standing is routed; the winner comes from lastGuyWhoDefeatedMe with the ko_judge freshness (alive, near, not the same squad),
its class from the squad template, else from its current package; the player's own squads are not watched, a player winner
is class "player"; 120 s later the members' fate. Stubs and the Lua state come from test_self.py.
python -I -X utf8 build/KMM_Conductor/_dev/test_rout.py -> ALL OK / FAIL, exit code 1 on a failure."""
import os
import sys
import tempfile

_SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_self.py"), encoding="utf-8").read()
NS = {"__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_self.py")}
exec(compile(_SRC.split("\ndef scenario")[0], "test_self.py", "exec"), NS)   # make_state, STUBS, SELF, check, FAILS
check, FAILS = NS["check"], NS["FAILS"]

ROUT = r'''
PROBES = {}; EP = 1; DEAD = {}; CAGED = {}; CARRIED = {}; WIN = {}
KMM_Gov = { probe_call = function(x, fn, ...) PROBES[x] = (PROBES[x] or 0) + 1; return pcall(fn, ...) end, epoch = function() return EP end,
  captive = function(ch)   -- the one reader (R12) of held and carried people, here over the character stub, under the fate probe
    local ok, r = KMM_Gov.probe_call("fate_state", function()
      return { dead = ch.isDead(), carried = ch.isBeingCarried(), kidnapped = ch.isKidnapped(), caged = ch.inSomething ~= 0 }
    end)
    if ok then return r end
  end }
PARAMS.ko_hold = false; PARAMS.shelter = false; PARAMS.surrender_factions_ftype = {}
local function wfac(name) return { getData = function() return { stringID = name } end } end
-- winner: name, squad key, faction, template, package, x, opt { dead, player }
function WINNER(nm, key, fid, tpl, pkg, x, opt)
  opt = opt or {}
  local p = PLAT(key)
  p.squadTemplate = { stringID = tpl }
  p.bb.getCurrentPackage = function() return { packageData = { stringID = pkg } } end
  local w = {}
  function w:isDead() return opt.dead or false end
  function w:getPosition() return { x = x, y = 0, z = 100 } end
  function w:isPlayerCharacter() return opt.player or false end
  function w:getName() return nm end
  function w:getFaction() return wfac(fid) end
  function w:getPlatoon() return { me = p } end
  return w
end
-- a squad of three beaten by w; DOWN[nm] = true lays a member down
DOWN = {}
function SQUAD(key, fac, w)
  local out = {}
  for i = 1, 3 do
    local nm = key .. i
    local c = MK(nm, key, { fac = fac, leader = i == 1 })
    c.isDown = function() return DOWN[nm] or false end
    c.isDead = function() return DEAD[nm] or false end
    c.isBeingCarried = function() return CARRIED[nm] or false end
    c.isKidnapped = function() return false end
    setmetatable(c, { __index = function(t, k) if k == "inSomething" then return CAGED[nm] and 2 or 0 end end })
    c.lastGuyWhoDefeatedMe = w and { getCharacter = function() return w end } or nil
    out[#out + 1] = c
  end
  return out
end
function ALLDOWN(key) for i = 1, 3 do DOWN[key .. i] = true end end
function NEV(tp, key) local n = 0; for _, e in ipairs(EVS) do if e.type == tp and e.squad == key then n = n + 1; LASTEV = e end end; return n end
'''


def scenario(setup):
    tmp = tempfile.mkdtemp(prefix="kmm_rout_").replace("\\", "/")
    run, get = NS["make_state"]()
    run(NS["STUBS"].replace("TMPDIR", tmp), "stubs")
    run(open(NS["SELF"], encoding="utf-8").read(), "Self")
    run(ROUT, "rout stubs")
    run(setup, "setup")
    return run, get, lambda: open(tmp + "/debug.log", encoding="utf-8").read()


# 1. Classes and freshness: slaver by template, bandit by package only, hunter, cannibal by package; a dead winner and a far
#    winner name nobody; the player's own squad is not watched; a player winner is class "player".
run, get, log = scenario('''
local sl = WINNER("Slaver Boss", "w_sl", "Slave Traders", "1161-gamedata.base", "3389-gamedata.base", 200)
local bd = WINNER("Dust King", "w_bd", "Dust Bandits", "tpl_mod_band", "5201-gamedata.base", 200)
local hu = WINNER("Hunter", "w_hu", "Bounty Hunters", "5337-gamedata.base", "14499-gamedata.base", 200)
local ca = WINNER("Cannibal", "w_ca", "Cannibals", "tpl_mod_can", "2663-gamedata.base", 200)
local dd = WINNER("Ghost", "w_dd", "Dust Bandits", "1302-gamedata.base", "5201-gamedata.base", 200, { dead = true })
local fr = WINNER("Far", "w_fr", "Dust Bandits", "1302-gamedata.base", "5201-gamedata.base", 9000)
local pl = WINNER("Hero", "player_squad", "player", "-", "-", 200, { player = true })
CHARS = {}
for _, s in ipairs({ { "r_sl", "Holy", sl }, { "r_bd", "Holy", bd }, { "r_hu", "Holy", hu }, { "r_ca", "Holy", ca }, { "r_dd", "Holy", dd },
                     { "r_fr", "Holy", fr }, { "r_pl", "Holy", pl }, { "r_me", "player", sl } }) do
  for _, c in ipairs(SQUAD(s[1], s[2], s[3])) do CHARS[#CHARS + 1] = c end
end
PARAMS.rout_new_max = 10
''')
run("TICK()", "standing")
check(get("NEV('rout', 'r_sl')") == "0", "no rout while people stand")
run("for _, k in ipairs({ 'r_sl', 'r_bd', 'r_hu', 'r_ca', 'r_dd', 'r_fr', 'r_pl', 'r_me' }) do ALLDOWN(k) end; TICK()", "routed")
L1 = log()
check("rout: Holy squad r_sl (3 down) by Slaver Boss squad w_sl (Slave Traders) class=slaver template=1161-gamedata.base" in L1, "slaver by template")
check("squad r_bd (3 down) by Dust King squad w_bd (Dust Bandits) class=bandit template=tpl_mod_band package=5201-gamedata.base" in L1,
      "bandit by package when the template is unknown")
check("squad r_hu (3 down) by Hunter squad w_hu (Bounty Hunters) class=hunter" in L1, "hunter by template")
check("squad r_ca (3 down) by Cannibal squad w_ca (Cannibals) class=cannibal" in L1, "cannibal by package")
check("squad r_dd (3 down) by nobody squad - (-) class=none template=- package=- (dead)" in L1, "freshness: a dead winner is nobody")
check("squad r_fr (3 down) by nobody squad - (-) class=none template=- package=- (far)" in L1, "freshness: a far winner is nobody")
check("squad r_pl (3 down) by Hero squad player (player) class=player" in L1, "a player winner is class player")
check("r_me" not in L1 and get("NEV('rout', 'r_me')") == "0", "the player's own squad is not watched")
check(get("NEV('rout', 'r_sl')") == "1" and get("LASTEV.class") == "slaver" and get("LASTEV.winner") == "w_sl" and get("LASTEV.a") == "Slave Traders",
      "model event rout with winner and class")
check(get("PLAT('w_sl').bb.targetTown") == "nil" and get("RUNAWAY.w_sl") == "nil" and get("PKG.w_sl") == "nil", "v1 gives no order and no package")
check(all(int(get("PROBES.%s" % k) or 0) >= 1 for k in ("rout_defeater", "rout_template", "rout_pkg")), "reads under their probes")
run("TICK(); TICK()", "again")
check(get("NEV('rout', 'r_sl')") == "1", "one rout per squad")

# 2. Fate 120 s later: dead, caged, carried, free, gone (a member out of the snapshot).
run("DEAD.r_sl1 = true; CAGED.r_sl2 = true; CARRIED.r_bd1 = true; table.remove(CHARS, 6)", "fates")   # CHARS[6] = r_bd3
run("for i = 1, 20 do TICK() end", "before due")
check("fate: Holy squad r_sl" not in log(), "no fate before rout_fate_s")
run("for i = 1, 6 do TICK() end", "due")
L2 = log()
check("fate: Holy squad r_sl class=slaver winner w_sl -> caged (caged 1, kidnapped 0, carried 0, dead 1, free 1, gone 0) after" in L2, "fate: caged")
check("fate: Holy squad r_bd class=bandit winner w_bd -> carried (caged 0, kidnapped 0, carried 1, dead 0, free 1, gone 1) after" in L2, "fate: carried, gone")
check("fate: Holy squad r_hu class=hunter winner w_hu -> free (caged 0, kidnapped 0, carried 0, dead 0, free 3, gone 0)" in L2
      or "fate: Holy squad r_hu" not in L2, "fate: free (or later in the per-scan cap)")
run("for i = 1, 4 do TICK() end", "rest")
L3 = log()
check(L3.count("fate: ") == 7, "one fate per routed squad: %d" % L3.count("fate: "))
check(get("NEV('rout_fate', 'r_sl')") == "1" and get("LASTEV.fate") == "caged", "model event rout_fate")
check(int(get("PROBES.fate_state") or 0) >= 1, "fate reads under their probe")
check(get("KMM_Self.rout().n") == "0", "pending rows gone")
check(get("DIS()") in ("", None), "nothing disabled (%s)" % get("DIS()"))

# 3. Not seen standing in this fight (down from the first scan) -> no rout; a new load-gate epoch forgets pending fates.
run, get, log = scenario('''
local sl = WINNER("Slaver Boss", "w_sl", "Slave Traders", "1161-gamedata.base", "-", 200)
CHARS = {}
for _, c in ipairs(SQUAD("r_old", "Holy", sl)) do CHARS[#CHARS + 1] = c end
for _, c in ipairs(SQUAD("r_ep", "Holy", sl)) do CHARS[#CHARS + 1] = c end
ALLDOWN("r_old")
''')
run("TICK(); ALLDOWN('r_ep'); TICK(); TICK()", "down")
L4 = log()
check("r_old" not in L4, "freshness: a squad never seen standing is no rout")
check("rout: Holy squad r_ep" in L4, "the other squad is routed")
run("EP = 2; for i = 1, 30 do TICK() end", "epoch")
check("fate: Holy squad r_ep" not in log() and get("KMM_Self.rout().n") == "0", "T-017: a new epoch forgets the pending fate")

# 4. A switched-off fate probe says "unknown", never "free".
run, get, log = scenario('''
local sl = WINNER("Slaver Boss", "w_sl", "Slave Traders", "1161-gamedata.base", "-", 200)
CHARS = {}
for _, c in ipairs(SQUAD("r_off", "Holy", sl)) do CHARS[#CHARS + 1] = c end
''')
run("TICK(); ALLDOWN('r_off'); TICK(); TICK()", "down")
run("local o = KMM_Gov.probe_call; KMM_Gov.probe_call = function(k, ...) if k == 'fate_state' then return false, 'off' end return o(k, ...) end", "probe off")
run("for i = 1, 30 do TICK() end", "due")
check("fate: Holy squad r_off class=slaver winner w_sl -> unknown (caged 0, kidnapped 0, carried 0, dead 0, free 0, gone 0, unknown 3)" in log(),
      "a switched-off fate probe says unknown")

print("\nFAIL: %d" % len(FAILS) if FAILS else "\nALL OK")
sys.exit(1 if FAILS else 0)
