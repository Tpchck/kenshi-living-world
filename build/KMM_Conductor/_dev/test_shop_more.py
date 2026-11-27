"""Offline test KMM_Nemesis shop_talk, the other stock categories: shortage lines for med/armor/drugs/lux/scrap, the surplus line
for a non-food good (cheap here, dear elsewhere), switch shop_more=false.
python -I -X utf8 tools/test/log_sandbox.py build/KMM_Conductor/_dev/test_shop_more.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_outlaws_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Outlaws.lua", encoding="utf-8").read(), "KMM_Outlaws.lua")
run(open(B + r"\KMM_Nemesis.lua", encoding="utf-8").read(), "KMM_Nemesis.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
TP.bounty = { enabled = false }
local pf = C.cfg().player_faction
C.cfg().params.outlaws = { watch_s = 1e9, sdir = "TMPDIR/", spawn_p = 1, cd_h = 0, native_bounty = false }
C.cfg().params.nemesis = { rival_p_spared = 1, rival_p_fled = 0, avenger_p = 1, cooldown_days = 0, follow_p = 1, say_delay_s = 1, linger_s = 30 }
local O, T, NM = KMM_Outlaws, KMM_Traces, KMM_Nemesis
MADE = {}
local old = getGameWorld
getGameWorld = function()
  local w = old()
  w.theFactory.createRandomSquad = function(self, f, pos, ...)
    local leader = { name = "Some Raider", dead = false, said = {}, mem = {} }
    leader.crimes = { unfairAddToBounty = function() end, getTotalBounty = function() return 0 end }
    function leader:setName(n) self.name = n end
    function leader:getName() return self.name end
    function leader:isDead() return self.dead end
    function leader:isDown() return self.down or false end
    function leader:say(s) self.said[#self.said + 1] = s end
    function leader:rememberCharacter(who, tag) self.mem[#self.mem + 1] = tag end
    function leader:getFaction() return FAC(f.id) end
    function leader:getPosition() return { x = pos.x, y = 0, z = pos.z } end
    local pl = { isDead = false }
    function pl:getSquadLeader() return leader end
    function pl:getActivePlatoon() return { setName = function() end } end
    MADE[#MADE + 1] = { pl = pl, leader = leader, x = pos.x, z = pos.z, fid = f.id }
    return pl
  end
  if not w.factionMgr then w.factionMgr = {} end
  if not w.factionMgr.getFactionByStringID then w.factionMgr.getFactionByStringID = function(self, sid) return { id = sid } end end
  return w
end
CharacterPerceptionTags_LongTerm = { LT_DEFEATED_MY_SQUAD_ONCE = 7, LT_KILLED_MY_FRIEND = 9 }
local function tick(day) DAYV = day; CLOCK = CLOCK + 100; FIRE("GameWorld::charsUpdate", {}) end
local function evs(ty) local n, last = 0, nil; for _, e in ipairs(C.state().events) do if e.type == ty then n = n + 1; last = e end end; return n, last end
local D = O._M.data(C)
local rg, town
for nm, r in pairs(D.regions) do if #r.towns > 0 then rg, town = nm, r.towns[1]; break end end
local function mate(nm, opt)
  local c = MKCH(nm, pf or "player", town.x + 500, town.z + 500, opt or { player = true, platoon = "player_squad" })
  c.said = {}; function c:say(s) self.said[#self.said + 1] = s end
  return c
end

C.cfg().params.nemesis.ambient = false; C.cfg().params.nemesis.greet = false
local S = C.state()
local tsid = "town_x"
local TOWNOBJ = { getGameData = function() return { stringID = tsid } end }
local INTOWN = true
local pc = MKCH("Beep", pf or "player", 0, 0, { player = true, platoon = "player_squad" })
PCS = { pc }; CHARS = { pc }
local other; for fid in pairs(S.F) do if fid ~= pf then other = fid; break end end
local tr = MKCH("Shopkeeper", other, 10, 10, {})
tr.said = {}; function tr:say(s) self.said[#self.said + 1] = s end
function tr:getCurrentTownLocation() return INTOWN and TOWNOBJ or nil end
local function hand(ch) return { getCharacter = function() return ch end } end
STK, LV = { siege = false }, { food = 1, metal = 1, weapons = 1 }
KMM_Stock = { stock = function(t) return STK end, level = function(t, c) return LV[c] end }
local PM = 1.0
local pm0 = C.price_mult_town; C.price_mult_town = function() return PM end
local function fire(dt) CLOCK = CLOCK + dt; FIRE("GameWorld::charsUpdate", {}) end
local DAY = 500
tick(DAY)
local function trade(newday) if newday then DAY = DAY + 1; tick(DAY) end; CLOCK = CLOCK + 50; FIRE("ForgottenGUI::showTradeWindow", {}, hand(pc), hand(tr), 0); fire(5) end
local function from(set) local l = tr.said[#tr.said]; for _, f in ipairs(set) do if l == f then return true end end return false end
local SH = NM._N.SHOP
trade(false)
check(#tr.said == 0, "normal market: trader silent")
local ALL = { "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }
local function normal() for _, c in ipairs(ALL) do LV[c] = 1 end end
for _, cat in ipairs({ "med", "armor", "drugs", "lux", "scrap" }) do
  normal(); LV[cat] = 0.05; local k = #tr.said; trade(true)
  check(#tr.said == k + 1 and from(SH[cat]), cat .. " shortage line: " .. tostring(tr.said[#tr.said]))
end
normal(); LV.lux = 2
local k, seen = #tr.said, true
for i = 1, 12 do local b = #tr.said; trade(true); if #tr.said > b then local l = tr.said[#tr.said]; if not (l:find("finery", 1, true) and not l:find("%s", 1, true)) then seen = false end end end
check(#tr.said > k and seen, "surplus of another good: line names it: " .. tostring(tr.said[#tr.said]))
C.cfg().params.nemesis.shop_more = false
local k1 = #tr.said
for i = 1, 8 do trade(true) end
normal(); LV.med = 0.05; trade(true)
check(#tr.said == k1, "shop_more=false: only the old categories")
LV.med = 1; LV.metal = 0.05; trade(true)
check(#tr.said == k1 + 1 and from(SH.metal), "shop_more=false: old lines still work")
C.cfg().params.nemesis.shop_more = nil
C.price_mult_town = pm0
check(next(NM.disabled()) == nil, "nemesis still enabled")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
