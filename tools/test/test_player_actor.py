"""Offline test of the player's warband actor (docs/ideas/player-warband-actor.md), engine stubs only (nothing here says the
engine calls work in game):
1. KMM_Conductor ACTOR: strength and band from the KMM_Nemesis.worth read, the daily log line, notoriety from deeds, a leader
   fall, a knockout only counted, the daily decay, the rival pick (event actor_rival, first decision line, cooldown);
2. KMM_Gov trace drain: at most 20 events a pass, the age filter, knockouts as hook events trace_ko, the load-gate pass drops,
   the drain wired into G.run, the first trace_id call under a probe lock (written to the temp folder and removed).
Not covered here: the KMM_Traces order and the Nemesis growth pace (their modules are not loaded).
python -I -X utf8 tools/test/test_player_actor.py -> OK, exit code 1 on failure."""
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_actor_").replace("\\", "/")

PRE = r'''
WORTH = { n = 6, skill = 50, gear = 6 * 20000, money = 5000 }
KMM_Nemesis = { worth = function() return WORTH end }
'''

TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, KC, G = KMM_Conductor, KMM_C_INT, KMM_Gov
G.cfg.state_dir = "TMPDIR/"; G.cfg.debug_log = "TMPDIR/debug.log"
C.reset(); C.state()
local S, pf = KC.S, KC.CFG.player_faction
local LOGL = {}
local real_log = KC.log
KC.log = function(m) LOGL[#LOGL + 1] = m end
local function logs(pat) local k = 0; for _, m in ipairs(LOGL) do if m:find(pat, 1, true) then k = k + 1 end end return k end
-- one hostile faction near the player, every other faction out of reach
local FX = "fX-test"
S.F[FX] = { alive = true, strength = 100, wealth = 50, towns = {}, ambition = "expansion", mode = "peace" }
S.rel[FX] = S.rel[FX] or {}; S.rel[FX][pf] = -50
KC.FPOS = function(fid) if fid == FX then return 1000, 1000 end return nil end
KC.player_xz = function() return 0, 0 end

KC.P.actor = { rival = { min_band = 3, min_note = 20, chance = 0, cooldown_days = 7, fid_days = 20, avoid_ratio = 0.4, revenge_days = 90 } }   -- no pick before part 4
-- 1. measure: 6 members, skill 50 -> x1.5, 20000 cats a man -> gear tier 3 -> x1.75: 15.75 = band 3
KC.ACT.step(10.2)
local A = S.actor
check(A and A.band == 3 and math.abs(A.s - 15.75) < 1e-6 and A.gt == 3, "measure: band 3 strength 15.75 gear tier 3: " .. tostring(A and A.s) .. " " .. tostring(A and A.band))
check(math.abs(S.F[pf].strength - 15.75) < 1e-6, "strength mirrored into the player faction")
check(logs("actor player: strength 15.8 band 3 notoriety 0.0") == 1, "daily line written")
KC.ACT.step(10.9)
check(logs("actor player: strength") == 1, "one line a game day")
check(C.actor_band() == 3 and C.actor().band == 3, "read API gives the band")

-- 2. notoriety
C.emit({ type = "deed", hook = true, kind = "killed", by_player = true, n = 2, a = FX, b = pf })
C.emit({ type = "deed", hook = true, kind = "attacked", by_player = true, witnessed = false, a = FX, b = pf })
C.emit({ type = "deed", hook = true, kind = "killed", by_player = false, n = 3, a = FX, b = pf })
check(math.abs(A.note - 6.125) < 1e-6, "deeds: killed x2 = 6, unseen attack 0.125, NPC deed nothing: " .. tostring(A.note))
C.emit({ type = "leader_killed", hook = true, by_player = true, a = pf, b = FX })
C.emit({ type = "leader_killed", hook = true, by_player = false, a = pf, b = FX })
check(math.abs(A.note - 14.125) < 1e-6, "a leader killed by the player adds 8: " .. tostring(A.note))

-- 3. Gov trace drain: 1 player knockout, 1 by a stranger, 1 too old, 1 other kind, 24 fillers (the cap is 20 a pass)
local Q = {}
local function push(e) Q[#Q + 1] = e end
push({ kind = 1, a = 501, b = 111, v = 1, age_ms = 200 })
push({ kind = 1, a = 502, b = 999, v = 2, age_ms = 200 })
push({ kind = 1, a = 503, b = 111, v = 1, age_ms = 70000 })
push({ kind = 3, a = 7, b = 0, v = 0, age_ms = 10 })
for i = 1, 24 do push({ kind = 5, a = i, b = 0, v = 0, age_ms = 10 }) end
local IDCALLS = 0
KMM_Native = { trace_take = function() return table.remove(Q, 1) end,
               trace_id = function(pc) IDCALLS = IDCALLS + 1; return pc.id end }
KC.player_chars = function() return { { id = 111 }, { id = 112 } } end
G.busy = function() return false end
local KO = {}
C.subscribe("trace_ko", function(ev) KO[#KO + 1] = ev end)
local n1 = G.trace_drain(false)
check(n1 == 20 and #Q == 8, "at most 20 events a pass: " .. tostring(n1) .. " left " .. #Q)
check(#KO == 2 and KO[1].hook == true and KO[1].attacker == 111 and KO[2].ranged == true, "two fresh knockouts as hook events: " .. #KO)
check(G.trace.old == 1 and G.trace.other == 17 and G.trace.ko == 2, "old and other kinds counted: " .. G.trace.old .. "/" .. G.trace.other)
check(math.abs(A.note - 14.125) < 1e-6 and A.ko_tot == 1, "only the player's knockout counted, no notoriety (the defeated deed owns it): " .. tostring(A.note) .. " " .. tostring(A.ko_tot))
check(IDCALLS == 2, "player ids read once and cached: " .. IDCALLS)
local lk = io.open("TMPDIR/probe_trace_id_pc.lock", "r"); if lk then lk:close() end
check(lk == nil, "probe lock removed after the first call")
local n2 = G.trace_drain(true)
check(n2 == 8 and G.trace.dropped == 8 and #KO == 2, "load-gate pass drops without events")
-- wired into G.run
push({ kind = 1, a = 504, b = 112, v = 1, age_ms = 100 })
G.trace.last = -1e9
G.run("x", function() end)
check(#KO == 3 and #Q == 0, "G.run drains the trace ring")
check(math.abs(A.note - 14.125) < 1e-6 and A.ko_tot == 2, "second player knockout counted")
-- knockouts only counted, never capped into notoriety
for i = 1, 10 do KC.ACT.on_ko({ attacker = 111 }) end
check(A.ko_tot == 12 and math.abs(A.note - 14.125) < 1e-6, "knockouts counted without notoriety: " .. tostring(A.ko_tot))
local note0 = A.note

-- 4. decay over 10 days, then the rival pick with a sure chance
KC.P.actor = { rival = { min_band = 3, min_note = 20, chance = 1, cooldown_days = 7, fid_days = 20, avoid_ratio = 0.4, revenge_days = 90 } }
local RV = {}
C.subscribe("actor_rival", function(ev) RV[#RV + 1] = ev end)
KC.ACT.step(20.1)
check(math.abs(A.note - note0 * 0.97 ^ 10) < 1e-6, "decay 0.97 a day over 10 days: " .. tostring(A.note))
check(#RV == 1 and RV[1].a == FX and RV[1].b == pf, "a hostile strong neighbour marks the warband: " .. #RV)
check(logs("actor player: first decision rival by " .. FX) == 1, "first decision line")
KC.ACT.step(21.1)
check(#RV == 1, "cooldown holds the next pick")
-- a weak neighbour that was never wronged stays away
S.F[FX].strength = 2
A.rv_last = nil; A.rv[FX] = nil
KC.ACT.step(40.1)
check(#RV == 1, "the weak stay shy: " .. #RV)
check(logs("actor player: first decision") == 1, "the first decision line only once")
-- no squad: not measured, the line says so, the band is kept
WORTH = { n = 0 }
KC.ACT.step(41.1)
check(A.band == 3 and logs("not measured: no living squad") == 1, "no squad: band kept, reason in the line")
KC.log = real_log
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''.replace("TMPDIR", TMP)


def main():
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261202)", "seed")
    run(PRE, "pre")
    files = sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Gov.lua")]
    for path in files:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(TEST, "actor")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print("player actor", r)
    return 0 if r.startswith("OK") else 1


if __name__ == "__main__":
    sys.exit(main())
