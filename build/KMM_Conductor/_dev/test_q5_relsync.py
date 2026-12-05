"""Offline test Q5: relations live in the core. A vanilla delta (a deed) flows into the model, our own change goes to the core as a delta,
a deed from the deed bus is not counted twice, offline without getFactionRelation an absolute write as before, an error turns off only the reconciliation.
python -I -X utf8 build/KMM_Conductor/_dev/test_q5_relsync.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_q5_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local S = C.state()
local P = C.cfg().params
P.materialize.relations_enabled = true
P.guard = P.guard or {}; P.guard.debug_log = "TMPDIR/debug.log"
P.chronicle_path = "TMPDIR/chronicle.log"
P.materialize.relsync = { every_s = 1, mark_every = 1 }
local function logtxt() local f = io.open("TMPDIR/debug.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local ids = {}; for fid, f in pairs(S.F) do if f.alive and not f.player then ids[#ids + 1] = fid end end; table.sort(ids)
local A, Bf, Cf = ids[1], ids[2], ids[3]
local function w() CLOCK = CLOCK + 2; C.write_rel_test() end
local function dirty(a, b) S.dirty_rel[a .. "|" .. b] = true end
local function setm(a, b, v) S.rel[a][b], S.rel[b][a] = v, v end
local function hint(a, b) C.emit({ type = "deed", kind = "killed", tone = "harm", a = a, b = b, text = "test deed" }) end
-- 0. T-010 (13): fresh_state/seed_world leaves dirty_rel empty (data KMM_Behavior is the sole writer of starting relations)
check(next(S.dirty_rel) == nil, "fresh_state: dirty_rel is empty (no start relation overwrite)")
-- A zero write against absent relations is still a zero-to-zero write.
S.rel.q5_zero_a, S.rel.q5_zero_b = nil, nil
KMM_C_INT.set_rel("q5_zero_a", "q5_zero_b", 0)
check(S.dirty_rel["q5_zero_a|q5_zero_b"] == nil, "nil-to-zero relation does not queue a no-op write")
-- Core town ownership refresh removes entries no longer in the faction and scans beyond tmax.
local town_ids = {}; for sid in pairs(C.cfg().town_info) do town_ids[#town_ids + 1] = sid end; table.sort(town_ids)
local fid = ids[1]
local own_towns, stale_sid = {}, town_ids[21]
for i = 1, 20 do local sid = town_ids[i]; own_towns[i] = { data = { stringID = sid } } end
local war = FAC(fid).warMgr
local old_towns, old_sync_cfg = war.myTowns, P.materialize.coresync
P.materialize.coresync = { towns = true, tmax = 16, pop = false }
C.coresync().town_owner[stale_sid] = fid
war.myTowns = own_towns
KMM_C_INT.GL.cs_towns(fid)
check(C.core_town_owner(town_ids[20]) == fid, "town owner scan includes entries beyond tmax=16")
check(C.core_town_owner(stale_sid) == nil, "town owner refresh clears towns removed from myTowns")
war.myTowns, P.materialize.coresync = old_towns, old_sync_cfg
C.coresync().town_owner = {}
-- Return/revolt news is model-confirmed even while the core-owner cache still has the captor.
local orig, returned_sid
for sid, owner in pairs(KMM_C_INT.ORIG_OWNER) do
  if S.F[owner] and S.F[owner].towns[sid] then orig, returned_sid = owner, sid; break end
end
local stale_owner = ids[1] == orig and ids[2] or ids[1]
C.coresync().town_owner[returned_sid] = stale_owner
local ret_ok, ret_why = C.capture_confirmed({ type = "town_rejoined", town_sid = returned_sid, a = orig })
check(ret_ok and ret_why == "model_returned", "town_rejoined confirmation bypasses stale core owner")
S.free[returned_sid] = true
local free_ok = C.capture_confirmed({ type = "revolt", town_sid = returned_sid })
check(free_ok, "free-town secession confirmation does not require an owner")
S.free[returned_sid] = nil
-- 1. T-010 (13): first runtime change writes only delta on top of engine's starting relation (no absolute overwrite)
setm(A, Bf, 0); S.relq = nil
FAC(A).rel[Bf], FAC(Bf).rel[A] = 15, 15   -- engine/data starting relation differs from model
C.add_rel(A, Bf, -30); w()
check(FAC(A).rel[Bf] == -15 and FAC(Bf).rel[A] == -15, "first write delta on engine start (15 - 30 = -15): " .. tostring(FAC(A).rel[Bf]))
check(S.relq and S.relq[A < Bf and (A .. "|" .. Bf) or (Bf .. "|" .. A)] == -30, "pair aligned (relq)")
check(C.relsync_stats().awr == 0, "zero absolute writes when core readable")
check(logtxt():find("RELSYNC first delta write:", 1, true) ~= nil, "first delta write log sign")
-- 1b. dirty_rel without model change (q == nil) does NOT overwrite engine starting relation
local D1, E1 = ids[6], ids[7]
FAC(D1).rel[E1], FAC(E1).rel[D1] = 40, 40
dirty(D1, E1); w()
check(FAC(D1).rel[E1] == 40 and FAC(E1).rel[D1] == 40, "dirty without delta preserves engine start: " .. tostring(FAC(D1).rel[E1]))
-- 2. the core itself lowered a relation (the player/an NPC killed one of its own): the delta flows into the model, the core is not overwritten
FAC(A).rel[Bf], FAC(Bf).rel[A] = -27, -25   -- delta -12 from -15
hint(A, Bf); w()
check(S.rel[A][Bf] == -42 and S.rel[Bf][A] == -42, "vanilla delta merged into model: " .. tostring(S.rel[A][Bf]))
check(FAC(A).rel[Bf] == -27 and FAC(Bf).rel[A] == -25, "core untouched by merge")
-- 3. a deed is not counted twice: more reconciliations without core changes: the model stands
hint(A, Bf); w(); w()
check(S.rel[A][Bf] == -42, "deed not counted twice: " .. tostring(S.rel[A][Bf]))
-- 4. the conductor's own change (+10) goes to the core as a delta, a fresh vanilla delta (-5) is kept
setm(A, Bf, S.rel[A][Bf] + 10)
FAC(A).rel[Bf], FAC(Bf).rel[A] = -32, -30
dirty(A, Bf); w()
check(FAC(A).rel[Bf] == -22 and FAC(Bf).rel[A] == -20, "own change as delta, vanilla kept: " .. tostring(FAC(A).rel[Bf]) .. "/" .. tostring(FAC(Bf).rel[A]))
check(S.rel[A][Bf] == -37, "model = own + vanilla: " .. tostring(S.rel[A][Bf]))
-- 5. a fractional delta accumulates in the core up to a whole
FAC(A).rel[Bf] = -22.4; hint(A, Bf); w()
check(S.rel[A][Bf] == -37, "fraction < 1 not merged yet")
FAC(A).rel[Bf] = -23.2; hint(A, Bf); w()
check(S.rel[A][Bf] == -38, "accumulated fraction merged: " .. tostring(S.rel[A][Bf]))
-- 6. the player's pairs are reconciled in a circle without a hint
local pf = C.cfg().player_faction
if pf and S.F[pf] then
  local pids = {}; for fid in pairs(S.F) do pids[#pids + 1] = fid end; table.sort(pids)
  local o = pids[1] == pf and pids[2] or pids[1]
  for _ = 1, 40 do w() end   -- the circle of the player's pairs: seen is taken
  local m0 = (S.rel[pf] and S.rel[pf][o]) or 0
  FAC(pf).rel[o] = (FAC(pf).rel[o] or 0) - 15
  for _ = 1, 40 do w() end
  check(((S.rel[pf] and S.rel[pf][o]) or 0) == math.max(-100, m0 - 15), "player pair synced without hint: " .. tostring(S.rel[pf] and S.rel[pf][o]))
end
-- 6b. T-007: a town neighbour: once a day the vanilla drift below 0 is brought back to 0 ("cohab floor N pairs")
local D4, E5 = ids[4], ids[5]
C.cfg().cohab = { { D4, E5 } }
setm(D4, E5, 0); dirty(D4, E5); w()
FAC(D4).rel[E5], FAC(E5).rel[D4] = -6, -6
C.cohab_refloor_test(true); w(); w()
check((FAC(D4).rel[E5] or -1) >= 0 and (FAC(E5).rel[D4] or -1) >= 0, "cohab re-floor lifts drift below 0: " .. tostring(FAC(D4).rel[E5]) .. "/" .. tostring(FAC(E5).rel[D4]))
check(logtxt():find("cohab floor 1 pairs", 1, true) ~= nil, "cohab floor line in debug.log")
C.cohab_refloor_test(false)
local _, nl = logtxt():gsub("cohab floor 1 pairs", ""); check(nl == 1, "once per day: one cohab floor line, got " .. tostring(nl))
C.cfg().cohab = nil
-- 7. the divergence/reconciliation marker in debug.log
check(logtxt():find("RELSYNC steps=", 1, true) ~= nil, "RELSYNC marker in debug.log")
check(logtxt():find("RELSYNC first merge", 1, true) ~= nil, "first merge marker")
-- 8. offline without getFactionRelation: the write is absolute, the reconciliation does not fall
local fc = FAC(Cf); local saved = fc.relations.getFactionRelation; fc.relations.getFactionRelation = nil
setm(A, Cf, -20); dirty(A, Cf); w()
setm(A, Cf, -25); dirty(A, Cf); w()
check(FAC(A).rel[Cf] == -25 and fc.rel[A] == -25, "no core read: absolute write as before Q5")
check(logtxt():find("relsync disabled", 1, true) == nil, "no core read is not an error")
fc.relations.getFactionRelation = saved
-- 9. a new world (reset): the old core numbers are not compared: no false delta
C.reset(); S = C.state(); S.dirty_rel = {}
local m9 = S.rel[A][Bf] or 0
hint(A, Bf); w()
check((S.rel[A][Bf] or 0) == m9, "new world: no spurious merge: " .. tostring(S.rel[A][Bf]) .. " vs " .. tostring(m9))
-- 9b. war news waits for its mark in the save
local function war(typ) return C.emit({ type = typ or "raid", a = A, b = Bf, text = "war line" }) end
setm(A, Bf, 0); dirty(A, Bf); w()
KMM_C_INT.add_rel(A, Bf, -8)
local e1 = war()
check(not C.war_backed(e1) and e1.wr ~= nil, "war news held before the engine write")
w()
check(e1.mark == "relation" and e1.wr == nil and C.war_backed(e1), "engine relation moved -> told: " .. tostring(e1.mark))
setm(A, Bf, -100); dirty(A, Bf); w()
KMM_C_INT.add_rel(A, Bf, -8)   -- clamped: nothing moves
local e2 = war()
w()
check(e2.mark == nil and not C.war_backed(e2), "no change in the engine -> stays silent")
check(C.war_mark(e2.id, "squad") and C.war_backed(e2), "a spawned platoon backs it")
local e3 = war("town_captured"); e3.town_sid, e3.mark = "q5_no_town", "relation"
check(not C.war_backed(e3), "a town changing hands is not backed by a relation move")
check(C.war_backed(war("treaty_signed")), "not war news: no gate")
-- 10. an error in the reconciliation turns off only it; the write goes absolute
P.materialize.relsync = { every_s = 1, batch = "x" }
setm(A, Bf, 15); dirty(A, Bf); w()
check(logtxt():find("relsync disabled until restart", 1, true) ~= nil, "relsync error logged and disabled")
check(FAC(A).rel[Bf] == 15 and FAC(Bf).rel[A] == 15, "writer still works (absolute) after relsync off")
FAC(A).rel[Bf] = 5; setm(A, Bf, 20); dirty(A, Bf); w()
check(FAC(A).rel[Bf] == 20 and S.rel[A][Bf] == 20, "off: model written as is (old path)")
DBGL = logtxt():sub(-600)
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''
run(TEST.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
if not r.startswith("OK"):
    L.lua_getfield(st, -10002, b"DBGL"); print(L.lua_tolstring(st, -1, None).decode())
sys.exit(0 if r.startswith("OK") else 1)
