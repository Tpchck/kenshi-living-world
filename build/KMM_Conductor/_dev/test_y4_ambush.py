"""Offline test Y4: an ambush job through the core (KMM_Predators.ambush_hold): Blackboard:addSquadJob (the whole squad, TEE_REMOVE_WHOLE_SQUADS) +
AI:setCenterOfMovement/setManuveringFreedomLevel on the leader; after hold_h+hold_pp*power game hours the release: clearAllTheJobs + replaceAIPackage
(squad package) + ROAM_FAR; squad vanished -> no calls; core refusal -> addOrder and self-disable; crash guard; world change/clock rollback;
link with visible() through KMM_Traces.request. python -I -X utf8 build/KMM_Conductor/_dev/test_y4_ambush.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_y4_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
# core squad stub: a board with jobs, a leader with AI, a list of faction platoons; the factory can give such a squad
run(r'''
JOBS, ORDERS, AICALLS, BCALLS, LOCKS = {}, {}, {}, {}, {}
JOB_MODE = "ok"   -- ok | noreg (the job is not registered) | err (the call fails)
FPL = {}          -- [fid] = { platoons } for getActivePlatoons
function MKPL(key, fid, opt)
  opt = opt or {}
  local ai = {}   -- opt.prev: the previous leader movement is read (AI.centerOfMovement / AI.ordersMovement)
  if opt.prev then ai.centerOfMovement = { x = 11, y = 5, z = 22 }; ai.ordersMovement = 0 end
  function ai:setCenterOfMovement(v) AICALLS[#AICALLS + 1] = { k = key, m = "center", x = v.x, y = v.y, z = v.z } end
  function ai:setManuveringFreedomLevel(a) AICALLS[#AICALLS + 1] = { k = key, m = "free", a = a } end
  local leader = { h = "H_" .. key }
  function leader:getHandle() return self.h end
  function leader:getAI() return ai end
  function leader:getPosition() if opt.far then return { x = 90000, y = 77, z = 0 } end return { x = 0, y = 77, z = 0 } end
  function leader:addOrder(d, tt, sub, sh, cl, loc) ORDERS[#ORDERS + 1] = { k = key, tt = tt, x = loc.x, z = loc.z } end
  local board = { squadJobs = {}, squadJobs2 = {}, leaderJobs = {} }
  function board:addSquadJob(ty, tk, subj, pri, w, tg, tee, t0, t1)
    local f = io.open("TMPDIR/probe_squadJob.lock", "r"); if f then LOCKS.sq = true; f:close() end
    if JOB_MODE == "err" then error("bad argument #3 to 'addSquadJob' (KenshiLua.hand expected)") end
    JOBS[#JOBS + 1] = { k = key, ty = ty, tk = tk, subj = subj, pri = pri, w = w, tg = tg, tee = tee, t0 = t0, t1 = t1 }
    if JOB_MODE == "ok" then local l = (ty == 2) and self.leaderJobs or self.squadJobs; l[#l + 1] = true end
  end
  function board:getCurrentPackage() if opt.nopkg then return nil end return { packageData = { stringID = opt.pkg or "pkgA" } } end
  function board:clearAllTheJobs() BCALLS[#BCALLS + 1] = { k = key, m = "clear" } end
  function board:replaceAIPackage(gd) BCALLS[#BCALLS + 1] = { k = key, m = "pkg", sid = gd.stringID, t = gd.t } end
  local p = { key = key }
  if not opt.nots then p.squadTemplate = { stringID = opt.ts or "tplA" } end   -- review 2 R1: the row keeps the template sid
  function p:getPlatoonStringID() return key end
  function p:getSquadLeader() if opt.noleader then return nil end return leader end
  function p:getBlackboard() if opt.noboard then error("no board") end return board end
  FPL[fid] = FPL[fid] or {}
  table.insert(FPL[fid], p)
  return p
end
FACTORY_PL = nil   -- if set: createRandomSquad gives a core squad
local gw0 = getGameWorld
getGameWorld = function()
  local g = gw0()
  local mk = g.theFactory.createRandomSquad
  g.theFactory.createRandomSquad = function(self, f, ...) local r = mk(self, f, ...); if FACTORY_PL then return FACTORY_PL(f.id) end return r end
  local fm = g.factionMgr.getFactionByStringID
  g.factionMgr.getFactionByStringID = function(self, id) local fo = fm(self, id); fo.getActivePlatoons = function() return FPL[id] or {} end; return fo end
  return g
end
'''.replace("TMPDIR", TMP), "squad stub")
run("math.randomseed(20261117)", "seed")
for f in [p.split("\\")[-1] for p in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua"))] + ["KMM_Traces.lua", "KMM_Predators.lua"]:
    run(open(B + "\\" + f, encoding="utf-8").read(), f)
run('KMM_Predators.P.sdir = "%s/"' % TMP, "sdir")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, Pr, T = KMM_Conductor, KMM_Predators, KMM_Traces
C.reset()
C.advance(10); C.advance(16); DAYV = 16.25   -- 06:00
local P = Pr.P
P.tick_gap = 0; P.daily_chance = 0; P.smell = false
P.squadjob = true   -- cases 1-9: the squad job path (review 2 R7: off by default, only after "squadjob ok"); case 10: the package path
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false; TP.bounty = { enabled = false }
TaskType = TaskType or { HOLD_POSITION = 30, PATROL_TOWN = 36 }
local pf = C.cfg().player_faction
PCS = {}; CHARS = {}
local ch = MKCH("PC1", pf or "player", 9e6, 9e6, { player = true, platoon = "player_squad" })
PCS[1] = ch; CHARS[1] = ch
local SQ = Pr.sq
Pr0 = Pr
local function pump(n) for i = 1, n do CLOCK = CLOCK + 10; FIRE("GameWorld::charsUpdate", {}) end end
local function rd(p) local f = io.open(p, "r"); if not f then return "" end local s = f:read("*a"); f:close(); return s end
local function cnt(t, k, m) local n = 0; for _, c in ipairs(t) do if (not k or c.k == k) and (not m or c.m == m) then n = n + 1 end end; return n end
pump(1)
-- 1. a job for two squads: the whole squad, the leader handle, end of job, centre of movement at the nest; the registry is in the save (C.state().ext.pred_sq)
local p1, p2 = MKPL("K1", "fB", { prev = true }), MKPL("K2", "fB")
Pr.ambush_hold({ p1, p2 }, 1000, 2000, 8, "fB")
check(#JOBS == 4 and #ORDERS == 0, "4 jobs, no addOrder: " .. #JOBS .. "/" .. #ORDERS)
local j1, j2 = JOBS[1] or {}, JOBS[2] or {}
check(j1.ty == 2 and j2.ty == 0 and j1.tk == 30 and j2.tk == 30, "SQUAD_LEADER + SQUAD_1, HOLD_POSITION")
check(j1.subj == "H_K1" and j1.pri == 3 and j1.tg == 1 and j2.tg == 2 and j1.tee == 2, "leader handle, TP_URGENT, TARGET_SELF/LEADER, TEE_REMOVE_WHOLE_SQUADS")
check(j1.t0 == 6 and j1.t1 == 14, "day hours of the job 6-14: " .. tostring(j1.t0) .. "-" .. tostring(j1.t1))
local c1 = AICALLS[1] or {}
check(c1.m == "center" and c1.x == 1000 and c1.z == 2000 and c1.y == 77 and AICALLS[2].m == "free" and AICALLS[2].a == 1, "centre of movement at the point + STAY_CLOSE")
check(LOCKS.sq and io.open("TMPDIR/probe_squadJob.lock", "r") == nil, "crash guard: lock during the call, removed after")
check(#SQ.live == 2 and type(SQ.live[1].k) == "string" and SQ.live[1].pl == nil, "records - platoon keys, no pointers")
check(C.state().ext.pred_sq == SQ.live and SQ.live[1].cx == 11 and SQ.live[1].mv == 0 and SQ.live[2].cx == nil, "registry in C.state().ext.pred_sq, the previous leader movement is recorded")
local lg = rd("TMPDIR/predators.log")
check(lg:find("squadjob registered key=K1 fid=fB hold=8.0h hours 6-14 jobs=0->2 center=ok prev=11,22/0 pkg=pkgA", 1, true), "marker squadjob registered")
check(not lg:find("squadjob ok", 1, true), "a registration is not passed off as work")
-- 2. through sq_verify_h the leader at the point -> «squadjob ok»; not released before the term; after the term - the package, the previous centre and the freedom level
DAYV = DAYV + 7 / 24; pump(1)
check(#BCALLS == 0 and #SQ.live == 2, "held before the term")
check(rd("TMPDIR/predators.log"):find("squadjob ok key=K1 fid=fB: leader 2236 from the point", 1, true) and SQ.st.work == 2, "work probe: the leader at the point -> squadjob ok")
DAYV = DAYV + 1.5 / 24; pump(1)
check(cnt(BCALLS, "K1", "clear") == 1 and cnt(BCALLS, "K1", "pkg") == 1 and cnt(BCALLS, "K2", "pkg") == 1, "release: clearAllTheJobs + replaceAIPackage")
local bp = BCALLS[2] or {}
check(bp.sid == "pkgA" and bp.t == 72, "squad package AI_PACKAGE=72: " .. tostring(bp.sid))
local function last_ai(k, m) for i = #AICALLS, 1, -1 do local c = AICALLS[i]; if c.k == k and c.m == m then return c end end return {} end
check(last_ai("K1", "center").x == 11 and last_ai("K1", "center").z == 22 and last_ai("K1", "free").a == 0, "K1: the previous centre of movement and freedom level are restored")
check(last_ai("K2", "center").x == 0 and last_ai("K2", "center").y == 77 and last_ai("K2", "free").a == 2, "K2 (the previous was not read): centre at the leader + ROAM_FAR")
check(#SQ.live == 0 and #C.state().ext.pred_sq == 0, "records removed (also in the save)")
check(rd("TMPDIR/predators.log"):find("squadjob release key=K1 (time): jobs cleared; pkg pkgA ok; center saved move 0 ok", 1, true), "marker squadjob release")
-- 3. squad not loaded -> the record waits; appeared -> released; did not appear within sq_grace_d days after the term -> forgotten
local p3 = MKPL("K3", "fC")
Pr.ambush_hold({ p3 }, 0, 0, 6, "fC")
FPL.fC = {}
local b0 = #BCALLS
DAYV = DAYV + 0.3; pump(1)
check(#BCALLS == b0 and #SQ.live == 1 and rd("TMPDIR/predators.log"):find("K3 (time): squad not loaded - retry", 1, true), "unloaded squad: the record waits, no calls")
FPL.fC = { p3 }; pump(1)
check(#SQ.live == 1, "a repeat no more often than sq_retry_s")
pump(3)
check(#SQ.live == 0 and cnt(BCALLS, "K3", "clear") == 1, "the squad is loaded again -> the job is released")
Pr.ambush_hold({ MKPL("K3b", "fC2") }, 0, 0, 6, "fC2")
FPL.fC2 = {}
DAYV = DAYV + 0.3; pump(4)
check(#SQ.live == 1, "the record is alive until the end of the grace period")
DAYV = DAYV + 3.1; pump(4)
check(#SQ.live == 0 and rd("TMPDIR/predators.log"):find("K3b (time): squad gone (unloaded/dead) 3 days past the end", 1, true), "forgotten after the grace period")
b0 = #BCALLS
-- 4. clock rollback -> release now; save load / world change -> records from the save are released at the first find
Pr.ambush_hold({ MKPL("K4", "fD") }, 0, 0, 6, "fD")
SQ.live[1].t0 = C.day() + 1; pump(1)   -- C.day() monotonic; a rollback = a record from the «future»
check(#SQ.live == 0 and cnt(BCALLS, "K4", "clear") == 1 and rd("TMPDIR/predators.log"):find("squadjob release key=K4 (clock)", 1, true), "clock rollback: the job is released")
Pr.ambush_hold({ MKPL("K5", "fD") }, 0, 0, 6, "fD")
local saved = {}
for _, r in ipairs(C.state().ext.pred_sq) do local c = {}; for k, v in pairs(r) do c[k] = v end; saved[#saved + 1] = c end
C.state().ext.pred_sq = saved; SQ.S = {}   -- as after a load: new record tables, a new world
pump(1)
check(#SQ.live == 0 and cnt(BCALLS, "K5", "clear") == 1 and cnt(BCALLS, "K5", "pkg") == 1, "record from the save: the squad is found -> the job is released")
lg = rd("TMPDIR/predators.log")
check(lg:find("world loaded with 1 holds from the save", 1, true) and lg:find("squadjob release key=K5 (load)", 1, true), "load and release markers (load)")
-- 4b. release without a package on spawn: tasks are always cleaned, the package is the current one
local pn = MKPL("KN", "fD")
Pr.ambush_hold({ pn }, 0, 0, 6, "fD")
SQ.live[#SQ.live].p = nil; DAYV = DAYV + 0.3; pump(1)
check(cnt(BCALLS, "KN", "clear") == 1 and cnt(BCALLS, "KN", "pkg") == 1 and rd("TMPDIR/predators.log"):find("key=KN (time): jobs cleared; pkg current ok", 1, true), "without a package: clearAllTheJobs + the current package")
-- 4c. ceiling sq_max: the oldest is released, not forgotten
P.sq_max = 2
Pr.ambush_hold({ MKPL("KC1", "fG"), MKPL("KC2", "fG"), MKPL("KC3", "fG") }, 0, 0, 6, "fG")
check(#SQ.live == 2 and cnt(BCALLS, "KC1", "clear") == 1 and rd("TMPDIR/predators.log"):find("squadjob release key=KC1 (cap)", 1, true), "ceiling: the oldest job is released (cap)")
P.sq_max = 9; DAYV = DAYV + 0.3; pump(1)
check(#SQ.live == 0, "the others are released by term")
-- 4d. the leader left the point -> «squadjob drift» + addOrder to this squad
local od = #ORDERS
Pr.ambush_hold({ MKPL("KD", "fG", { far = true }) }, 0, 0, 6, "fG")
DAYV = DAYV + 1.2 / 24; pump(1)
check(#ORDERS == od + 1 and ORDERS[#ORDERS].k == "KD" and rd("TMPDIR/predators.log"):find("squadjob drift key=KD", 1, true), "work probe: left -> drift + addOrder")
DAYV = DAYV + 0.3; pump(1)
check(#SQ.live == 0, "drift job released by term")
-- 5. squad not ready (no board) -> addOrder, the job is alive
local o0 = #ORDERS
Pr.ambush_hold({ MKPL("K6", "fE", { noboard = true }) }, 5, 6, 6, "fE")
check(#ORDERS == o0 + 1 and ORDERS[#ORDERS].tt == 30 and not SQ.off and SQ.st.skip >= 1, "skip -> addOrder, the job is not switched off")
-- 6. job not registered -> FAIL, self-disable, addOrder; afterwards addOrder at once
JOB_MODE = "noreg"
local jn = #JOBS
Pr.ambush_hold({ MKPL("K7", "fE") }, 5, 6, 6, "fE")
check(SQ.off and #ORDERS == o0 + 2 and #SQ.live == 0, "noreg -> FAIL + addOrder")
check(rd("TMPDIR/predators.log"):find("squadjob FAIL key=K7 fid=fE: jobs on board 0 -> 0 (not registered)", 1, true), "marker squadjob FAIL")
check(rd("TMPDIR/predators.log"):find("squadjob fallback addOrder 1/1", 1, true), "marker fallback")
jn = #JOBS
Pr.ambush_hold({ MKPL("K8", "fE") }, 5, 6, 6, "fE")
check(#JOBS == jn and #ORDERS == o0 + 3, "after FAIL the job is not tried")
check(not Pr.disabled(), "the Predators module is alive")
-- 7. the call fails -> FAIL
SQ.off = false; JOB_MODE = "err"
Pr.ambush_hold({ MKPL("K9", "fE") }, 5, 6, 6, "fE")
check(SQ.off and #ORDERS == o0 + 4 and rd("TMPDIR/predators.log"):find("squadjob FAIL key=K9", 1, true), "call error -> FAIL + addOrder")
-- 7b. jobs are registered but do not hold (2 departures, 0 confirmations) -> the job is switched off
SQ.off = false; JOB_MODE = "ok"; SQ.st.work = 0; SQ.st.drift = 0
Pr.ambush_hold({ MKPL("KF1", "fH", { far = true }), MKPL("KF2", "fH", { far = true }) }, 0, 0, 6, "fH")
DAYV = DAYV + 1.2 / 24; pump(1)
check(SQ.off and rd("TMPDIR/predators.log"):find("jobs register but do not hold", 1, true), "2 drift without ok -> the job is switched off")
SQ.off = false; DAYV = DAYV + 0.3; pump(1)
check(#SQ.live == 0, "and released by term")
-- 8. link: nest at the player -> visible() -> Traces.request -> on_spawn -> a job for hold_h + hold_pp*power hours
SQ.off = false; JOB_MODE = "ok"; SQ.st.reg = 0
local e = Pr.slot()
e.nests["ya|yb"] = { a = "ya", b = "yb", x = 50000, z = 50000, fid = "fN", owner = "fO", power = 2, born = math.floor(DAYV), loot = 0, raids = 0, pw = 99 }
ch.getPosition = function() return { x = 50300, y = 0, z = 50000 } end
local np = 0
FACTORY_PL = function(fid) np = np + 1; return MKPL("V" .. np, fid) end
local T0 = T.request
local RQ = 0
local AJ
T.request = function(job) RQ = RQ + 1; if job.tag == "predator_ambush" then AJ = job; job.on_spawn({ FACTORY_PL(job.fid), FACTORY_PL(job.fid) }) end; return true end
local PREY0 = T.prey; T.prey = function() return nil end
pump(1)
T.request = T0
check(AJ and AJ.persist == true and AJ.target_handle == nil and AJ.pkg == nil and AJ.target == nil, "T-003: ambush is persistent, no weak squad -> holds the road (no target)")
check(RQ >= 1 and SQ.st.reg == 2 and #SQ.live == 2, "ambush from visible(): a job for both squads: " .. SQ.st.reg)
check((SQ.live[1] or {}).f == "fN" and math.abs(((SQ.live[1] or {}).till or 0) - (SQ.live[1] or {}).t0 - 8 / 24) < 1e-6, "term = 6 + 1*2 hours")
-- T-003 P2: a weak NPC squad on the section -> the ambush goes after it (vanilla Assault target squad), no hold
local PH = { tag = "prey handle" }
T.prey = function(x, z, r, maxn, skip) if skip and skip.fN then return PH, { fid = "fP", pkey = "fP_1", n = 3, standing = 1, d = 800 } end end
e.nests["ya|yb"].pw = 99; RT_ = Pr.rt; for k2 in pairs(RT_) do RT_[k2] = nil end
local reg0, AJ2 = SQ.st.reg, nil
T.request = function(job) if job.tag == "predator_ambush" then AJ2 = job; job.on_spawn({ FACTORY_PL(job.fid) }) end; return true end
CLOCK = CLOCK + 5000; pump(1)
T.request = T0; T.prey = PREY0
check(AJ2 and AJ2.persist == true and AJ2.target_handle == PH and AJ2.pkg == "assault" and AJ2.target == nil, "T-003: ambush after the weak NPC squad: target handle, assault, persistent")
check(SQ.st.reg == reg0, "T-003: an ambush with a prey does not hold the road")
e.nests["ya|yb"] = nil; FACTORY_PL = nil
-- 9. crash guard: lock at start -> addSquadJob is not called, .off, addOrder
local fh = io.open("TMPDIR/probe_squadJob.lock", "w"); fh:write("x"); fh:close()
assert(loadfile("PREDPATH"))()
Pr = KMM_Predators; Pr.P.sdir = "TMPDIR/"; Pr.P.squadjob = true
jn = #JOBS; o0 = #ORDERS
Pr.ambush_hold({ MKPL("KA", "fE") }, 5, 6, 6, "fE")
check(#JOBS == jn and #ORDERS == o0 + 1 and Pr.sq.off, "after a crashed session the job is not called, addOrder")
check(io.open("TMPDIR/probe_squadJob.off", "r") ~= nil and io.open("TMPDIR/probe_squadJob.lock", "r") == nil, ".off created, lock removed")
-- 10. review 2 R7: by default (squadjob false) the road is held by the own package (replaceAIPackage), no squad jobs
for _, old in ipairs({ Pr0, Pr }) do old.sq.tick_off = true end   -- earlier instances in this Lua state would tick the same saved rows
assert(loadfile("PREDPATH"))()
Pr = KMM_Predators; Pr.P.sdir = "TMPDIR/"; Pr.P.tick_gap = 0; Pr.P.daily_chance = 0; Pr.P.smell = false
SQ = Pr.sq
check(Pr.P.squadjob == false and Pr.P.hold_package == "2-KMM_Behavior.mod", "default: squad job off, hold package 2-KMM_Behavior.mod")
o0, jn = #ORDERS, #JOBS
local b1 = #BCALLS
Pr.ambush_hold({ MKPL("KB", "fE", { pkg = "pkgB" }) }, 5, 6, 6, "fE")
local hb = BCALLS[b1 + 1] or {}
check(#ORDERS == o0 and #JOBS == jn and hb.m == "pkg" and hb.sid == "2-KMM_Behavior.mod" and hb.t == 72 and not SQ.off, "hold = replaceAIPackage(hold package), no addOrder, no squad jobs")
local rb = SQ.live[#SQ.live] or {}
check(rb.k == "KB" and rb.m == "pkg" and rb.ts == "tplA" and rb.p == "pkgB", "row: mode pkg, template, package of the spawn")
check(rd("TMPDIR/predators.log"):find("hold (package 2-KMM_Behavior.mod) registered key=KB fid=fE hold=6.0h", 1, true), "marker hold registered")
DAYV = DAYV + 1.2 / 24; pump(1)
check(rd("TMPDIR/predators.log"):find("hold ok key=KB fid=fE", 1, true), "verify: hold ok (package holds)")
DAYV = DAYV + 0.3; pump(1)
check(cnt(BCALLS, "KB", "clear") == 0 and cnt(BCALLS, "KB", "pkg") == 2 and (BCALLS[#BCALLS] or {}).sid == "pkgB" and #SQ.live == 0,
      "release: no clearAllTheJobs, the package of the spawn back")
-- 11. review 2 R1: a reused platoon key with another template is not ours; a row without the template (older save) finds nothing
local pr = MKPL("KR", "fR")
Pr.ambush_hold({ pr }, 0, 0, 6, "fR")
FPL.fR = { MKPL("KR", "fR2", { ts = "tplOther" }) }
b1 = #BCALLS
DAYV = DAYV + 0.3; pump(1)
check(#BCALLS == b1 and #SQ.live == 1, "same key, other template: nothing released")
DAYV = DAYV + 3.1; pump(4)
check(#BCALLS == b1 and #SQ.live == 0 and rd("TMPDIR/predators.log"):find("KR (time): squad gone", 1, true), "row forgotten after the grace, foreign squad untouched")
FPL.fR3 = { MKPL("KO", "fR3") }
C.state().ext.pred_sq[#C.state().ext.pred_sq + 1] = { k = "KO", f = "fR3", t0 = C.day() - 1, till = C.day() - 0.5 }   -- an older row: no ts
SQ.S = {}; b1 = #BCALLS; pump(1)
check(#BCALLS == b1 and #SQ.live == 1, "row without template: the platoon with that key is not touched")
local pt = MKPL("KT", "fT", { nots = true })
o0 = #ORDERS
Pr.ambush_hold({ pt }, 0, 0, 6, "fT")
check(#ORDERS == o0 + 1 and rd("TMPDIR/predators.log"):find("squadjob fallback addOrder 1/1 squads (no squad template)", 1, true), "no template -> addOrder fallback")
-- 12. review 3 S3: package mode needs the spawn package (nothing to give back -> no hold); a package row waits for its squad
-- while Traces keeps it persistent, and is never released to "current" (that is the hold package itself)
o0 = #ORDERS; b1 = #BCALLS
Pr.ambush_hold({ MKPL("KP0", "fP", { nopkg = true }) }, 0, 0, 6, "fP")
check(#ORDERS == o0 + 1 and #BCALLS == b1 and rd("TMPDIR/predators.log"):find("(no current package)", 1, true), "no current package -> addOrder, no hold package")
KMM_Traces.persistent = function(k) return k == "KP1" end
Pr.ambush_hold({ MKPL("KP1", "fP1") }, 0, 0, 6, "fP1")
FPL.fP1 = {}
DAYV = DAYV + 4; pump(4)
check(#SQ.live == 1 and rd("TMPDIR/predators.log"):find("hold release key=KP1 (time): squad not loaded - kept until found", 1, true), "persistent squad not loaded: row kept past the grace")
KMM_Traces.persistent = function() return false end
CLOCK = CLOCK + 100; pump(1)
check(#SQ.live == 0, "Traces says dead or lost: row dropped")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP).replace("PREDPATH", (B + "/KMM_Predators.lua").replace("\\", "/")), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
