"""Offline test of two small world rules, engine stubs only (nothing here says the engine calls work in game):
1. one record "who takes money here": the outlaw racket reads the turf holder (KC.TF.taker) and the town price mark of the
   holder, a rival gang's racketeer is kept out, a headless holder or a war frees the ground (docs/modules/runtime/outlaws.md);
2. help costs with sworn enemies (kmm_bridge help): a deed that raises a power cools its sworn enemies toward the doer by a small
   capped share, anyone's deed, direction measured and corrected (docs/modules/runtime/bridge.md).
python -I -X utf8 tools/test/test_racket_help.py -> OK, exit code 1 on failure."""
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_racket_").replace("\\", "/")

RACKET = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, KC, M = KMM_Conductor, KMM_C_INT, KMM_Outlaws._M
C.reset(); C.state()
local S = KC.S
local A, Bg, Z = "gA", "gB", "gZ"
HEAD = {}
KMM_GangFate = { quiet = function(f) return HEAD[f] == true end, gone = function(f) return false end }
KC.TF.D = { enabled = true, params = { holder_income = 8 }, markets = { { key = "lagoon", name = "Lagoon", town = "T1", gangs = { { faction = A }, { faction = Bg } }, holder = A } } }
S.F[A] = S.F[A] or { alive = true, strength = 50, wealth = 10, towns = {} }
S.F[Bg] = S.F[Bg] or { alive = true, strength = 50, wealth = 10, towns = {} }
S.turf = { v = 1, m = { lagoon = { town = "T1", holder = A } } }
S.stock = { last_day = 100, towns = { T1 = {}, T2 = {} } }
local cfg = M.cfg()
local t1, t2 = { sid = "T1", name = "Lagoon", fid = "town" }, { sid = "T2", name = "Elsewhere", fid = "town" }
local oA, oB = { i = 1, n = "Ana", g = A }, { i = 2, n = "Bo", g = Bg }

check(KC.TF.taker("T1") == A, "the holder takes the money in its market")
local f, why = KC.TF.taker("T2"); check(f == nil and why == "not turf", "no market, no taker")
local tk, bl = M.racket_taker(cfg, oA, t1); check(tk == A and bl == nil, "own racketeer works for the holder")
tk, bl = M.racket_taker(cfg, oB, t1); check(tk == nil and bl ~= nil, "a rival racketeer is kept out")
tk, bl = M.racket_taker(cfg, oB, t2); check(tk == nil and bl == nil, "free ground: the racket is his own")
KC.S.rel[Bg] = KC.S.rel[Bg] or {}; KC.S.rel[Bg][A] = 60
tk, bl = M.racket_taker(cfg, oB, t1); check(tk == A and bl == nil, "an ally of the holder works for it")
KC.S.rel[Bg][A] = 0
-- the holder's daily mark
M.turf_marks(cfg, 100)
local s = S.stock.towns.T1
check(type(s.racket) == "number" and s.racket >= 115 and s.racket_g == A and s.racket_turf == true, "turf holder marks its town")
check(S.stock.towns.T2.racket == nil, "other towns untouched")
-- an outlaw's mark on the same town keeps the turf flag when he goes
M.racket_mark(cfg, oA, "T1", 100, A); M.racket_unmark(oA)
check(S.stock.towns.T1.racket ~= nil and S.stock.towns.T1.racket_by == nil, "the turf mark outlives the outlaw")
-- a plain outlaw mark and its removal
M.racket_mark(cfg, oB, "T2", 100, Bg)
check(S.stock.towns.T2.racket_g == Bg and S.stock.towns.T2.racket_by == 2 and not S.stock.towns.T2.racket_turf, "outlaw mark names who takes")
M.racket_unmark(oB)
check(S.stock.towns.T2.racket == nil and S.stock.towns.T2.racket_g == nil, "outlaw gone: the mark is gone")
-- a headless holder collects nothing, the ground is free
HEAD[A] = true
f, why = KC.TF.taker("T1"); check(f == nil and why == "headless", "a headless holder takes nothing")
tk, bl = M.racket_taker(cfg, oB, t1); check(tk == nil and bl == nil, "the vacuum is free ground")
tk, bl = M.racket_taker(cfg, oA, t2); check(tk == nil and bl ~= nil, "a racketeer of a headless gang takes nothing")
S.stock.towns.T1 = {}; M.turf_marks(cfg, 100)
check(S.stock.towns.T1.racket == nil, "no mark for a headless holder")
HEAD[A] = false
S.turf.m.lagoon.war = { a = Bg, b = A, since = 1 }
f, why = KC.TF.taker("T1"); check(f == nil and why == "war", "a war: nobody collects")
S.turf.m.lagoon.war = nil
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''

BRIDGE_PRE = r'''
HANDLERS = {}
Events = { on = function(name, fn) HANDLERS[name] = fn end }
KenshiLua = { log = function(m) end }
'''

BRIDGE = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local LOG = {}
KenshiLua = { log = function(m) LOG[#LOG + 1] = m end }
local REL = {}      -- REL[a][b] = relation of a toward b
MODE = "lower"      -- what affectRelations does: lower | warm | none | big
local calls = 0
local function fac(id)
  local f = { id = id, data = { stringID = id } }
  f.getData = function(self) return self.data end
  f.relations = { me = f }
  function f.relations:getFactionRelation(o) return (REL[id] or {})[o.id] or 0 end
  function f.relations:setRelation(o, v) REL[id] = REL[id] or {}; REL[id][o.id] = v end
  function f.relations:affectRelations(o, et, m)
    calls = calls + 1
    REL[id] = REL[id] or {}
    local d = ({ lower = -2, warm = 3, none = 0, big = -30 })[MODE]
    REL[id][o.id] = (REL[id][o.id] or 0) + d
  end
  return f
end
F = {}
for _, id in ipairs({ "HN", "UC", "SH", "AS", "PL", "ZZ", "QQ" }) do F[id] = fac(id) end
getGameWorld = function() return { factionMgr = { getFactionByStringID = function(self, id) return F[id] end } } end
local function set(a, b, v) REL[a] = REL[a] or {}; REL[a][b] = v end
set("HN", "UC", -80); set("UC", "HN", -80); set("HN", "SH", -70); set("SH", "HN", -70); set("HN", "AS", -60)
set("UC", "SH", 0); set("UC", "AS", 70); set("AS", "HN", -60); set("UC", "HN", -80)
DATA = { probe = "p", player_faction = "PL", weak = {}, weak_params = { enabled = false },
  ripple = { enabled = true, factions = { HN = "Holy Nation", UC = "United Cities", SH = "Shek", AS = "Anti-Slavers" }, ally_min = 50, mult = 0.5, cooldown_s = 300,
    harm_events = { 0, 1, 2, 3, 4, 5, 6, 12 },
    help = { enabled = true, help_events = { 7, 8, 9, 10, 11 }, enemy_max = -50, share = 0.25, min_rise = 1, min_drop = 1, nominal = 3, cap_deed = 4, cap_pair = 12,
             floor = -75, cooldown_s = 300, hit_s = 120, late_s = 600, event = 0, mult = 0.3 } } }
KMM_Native = { available = true, is_own_ws = function() return true end, ws_set = function() return true end, ws_get = function() return true end,
               getFactionForce = function() return { squads = 3, dead_squads = 0 } end }
KMM_Deeds = { fought = function(a, b, since) return FOUGHT == true end }
GOV = { tried = {}, did = {}, why = {} }
local B = KMM_Bridge
B._set_data(DATA)
local NOW = 1000
local real_time = os.time
os.time = function() return NOW end
B._tick()   -- self check
check(B.ok() == true, "bridge self check")

local function deed(power, actor, et)
  local before = #HANDLERS
  HANDLERS["FactionRelations::affectRelations"](F[power].relations, F[actor], et, 1)
end
local function tick() B._tick() end

-- 1. help event with a blow record, relation of the power did not move: nominal rise, the enemies (HN: UC, SH, AS) go colder
FOUGHT = true; MODE = "lower"
deed("HN", "PL", 8); tick()
-- HN's sworn enemies: UC, SH, AS (<= -50 toward them); nominal rise 3 -> drop 1: the call lowers by 2, corrected to 1
check(REL.UC.PL == -1 and REL.SH.PL == -1 and REL.AS.PL == -1, "sworn enemies lowered, capped: " .. tostring(REL.UC.PL) .. "," .. tostring(REL.SH.PL) .. "," .. tostring(REL.AS.PL))
check((REL.HN or {}).PL == nil or REL.HN.PL == 0, "the helped power is left alone")
check(B.stats().help == 3 and B.stats().help_fix == 3, "three enemies told, three corrected")
-- cooldown per pair
deed("HN", "PL", 8); tick()
check(B.stats().help == 3, "cooldown: the same pair is not told twice at once")
-- 2. anyone's deed: a non-player doer (ZZ) hands in points to UC, measured rise
NOW = NOW + 400
FOUGHT = false
set("UC", "ZZ", 10)
deed("UC", "ZZ", 250.5)    -- amount overload: points; relation rises after the callback fires? here the engine applies it first
set("UC", "ZZ", 18)        -- the rise happens between the callback and the tick (callback before the change)
tick()
check(B.stats().help == 3 + 1, "points deed lowers the sworn enemy of UC (HN) toward ZZ only")
check(REL.HN.ZZ == -2 and B.stats().help_fix == 3, "HN colder to a non-player doer: " .. tostring(REL.HN.ZZ))
-- 3. no rise and no blow record: nothing
NOW = NOW + 400
deed("UC", "PL", 250.5); tick()
check(B.stats().help == 4 and (REL.HN.PL or 0) == 0, "no rise seen: no ripple")
-- 4. wrong direction (the call warms): corrected by setRelation to the capped drop
NOW = NOW + 400
FOUGHT = true; MODE = "warm"
deed("AS", "ZZ", 7); tick()   -- AS sworn enemies: HN (-60). nominal 3 * 0.25 = 0.75 -> min_drop 1
check(REL.HN.ZZ == -3, "the warm-up was corrected to a drop of 1: " .. tostring(REL.HN.ZZ))
check(B.stats().help_fix >= 1, "a correction was counted")
-- 5. too big a drop (engine event is stronger than the cap): clamped
NOW = NOW + 400
MODE = "big"
deed("UC", "QQ", 9); tick()   -- doer QQ, power UC, enemy HN; FOUGHT true; nominal drop 1
check(REL.HN.QQ == -1, "big drop capped: " .. tostring(REL.HN.QQ))
-- 6. floor: never below -75
NOW = NOW + 400
MODE = "lower"; set("UC", "AS", -80); set("HN", "ZZ", -74.5)
deed("AS", "ZZ", 9); tick()
check((REL.HN.ZZ or 0) >= -75, "never below the floor: " .. tostring(REL.HN.ZZ))
-- 7. pair budget
NOW = NOW + 400
set("HN", "ZZ", 0); B.stats().help = B.stats().help
for i = 1, 8 do NOW = NOW + 400; deed("AS", "ZZ", 9); tick() end
check((REL.HN.ZZ or 0) >= -9 and (REL.HN.ZZ or 0) <= -5, "pair budget keeps the total drop small: " .. tostring(REL.HN.ZZ))
-- harm events are not help
local h0 = B.stats().help
NOW = NOW + 400; deed("UC", "ZZ", 4); tick()
check(B.stats().help == h0, "a harm event id is not a help deed")
os.time = real_time
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''


def run_state(code_files, test, label, pre=""):
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261129)", "seed")
    if pre:
        run(pre, "pre")
    for path in code_files:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(test, label)
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print(label, r)
    return r.startswith("OK")


def main():
    cond = sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Outlaws.lua")]
    ok1 = run_state(cond, RACKET, "racket")
    bridge = [os.path.join(ROOT, "build", "KMM_Native", "scripts", "init", "kmm_bridge.lua")]
    ok2 = run_state(bridge, BRIDGE, "bridge", BRIDGE_PRE)
    return 0 if ok1 and ok2 else 1


if __name__ == "__main__":
    sys.exit(main())
