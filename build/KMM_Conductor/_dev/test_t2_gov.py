r"""T2 (2026-11-15): KMM_Gov: an NPC snapshot with a real-time TTL + a has() check in a new frame, the snapshot cost apart from the modules,
a load summary in debug.log. Two parts:
  1) bench: the test_s5_perf world (200 NPC, 10 frames/s, frame stamp, set:has), Traces+Self (current) + an "other" snapshot consumer
     (like the conductor/Town/Tempo scan: its own frame, once per 0.7 s) under Gov BEFORE (_dev/KMM_Gov_pre_t2.lua.txt) and AFTER (scripts/init/KMM_Gov.lua).
     Gov time is modelled by an API count: os.clock = CLOCK + (API calls since the frame start) * US.
       US = 0.5 us: nobody is throttled: a fair comparison of work (frame peak, calls per window, builds, behaviour;
       at 1 us the grown Traces is already throttled under the old Gov);
       US = 4 us: BEFORE reproduces the in-game throttling from logs\debug.log ("avg > 0.60 ms" on the first module of the frame): a comparison of the Gov accounting.
  2) unit checks of the snapshot on mini stubs: a deleted character is neither handed out nor touched, ap/pl/town are redone in a late frame, without has:
     the one-frame rule, without a stamp the ttl rule, the consumer's caches on the snapshot live a frame, gov:snapshot accounting, summary markers.
python -I -X utf8 build/KMM_Conductor/_dev/test_t2_gov.py -> OK / FAIL, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import importlib.util
import os
import sys
import tempfile

DEV = (KMM_ROOT + r"\build\KMM_Conductor\_dev")
spec = importlib.util.spec_from_file_location("s5bench", DEV + r"\test_s5_perf.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
GOV_NEW = B.GOV
GOV_OLD = DEV + r"\KMM_Gov_pre_t2.lua.txt"
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


if not os.path.exists(B.DLL):
    print("SKIP: lua51.dll of KenshiLua not found")
    sys.exit(1)

# ------------------------------------------------------------------------------------------------ 1) bench
PRE = r'''
US = %(us)s
os.clock = function() return CLOCK + (CAPI - FRAME_C0) * US end   -- model: Gov time = API calls in the frame
'''
# the other consumer: its own frame (once per 7 frames), reads x/z/fid of all, pl of the near ones (like the conductor / Town / Tempo scan)
POST = r'''
local OT = { n = 0, pl = 0 }
OTHER = OT
local function other()
  OT.n = OT.n + 1
  if OT.n % 7 ~= 3 then return end
  local snap = KMM_Gov.snapshot(4)
  if not snap then return end
  for _, r in ipairs(snap.list) do
    if r.fid and not r.dead and (r.x - 1000) ^ 2 + r.z ^ 2 < 1500 ^ 2 and r.pl then OT.pl = OT.pl + 1 end
  end
end
local hs = Events.h['GameWorld::charsUpdate']
hs[#hs + 1] = METER_WRAP("other", function(...) return KMM_Gov.run("other", other, ...) end)
if KMM_Gov.cfg then KMM_Gov.cfg.report_s = 30 end
pcall(function() KMM_Conductor.cfg().params.runtime_off = {} end); KMM_Gov._off = nil   -- modules under test run even when the build switches them off
'''
MODS = ("traces", "self", "other")
EXTRA = ["FPEAK", "CAPI", "OTHER.pl", "M.other.peak"]
for m in MODS:
    for f in ("avg_ms", "peak_ms", "skipped", "runs", "n"):
        EXTRA.append(f'(KMM_Gov.stats()["{m}"] or {{}}).{f}')
for f in ("builds", "vals", "dropped", "hits"):
    EXTRA.append(f"(KMM_Gov.snapshot_stats().{f} or 0)")
GS_AVG = '(KMM_Gov.stats()["gov:snapshot"] or {}).avg_ms'
GS_PK = '(KMM_Gov.stats()["gov:snapshot"] or {}).peak_ms'
EXTRA += [GS_AVG, GS_PK]
BUILDS, VALS = "(KMM_Gov.snapshot_stats().builds or 0)", "(KMM_Gov.snapshot_stats().vals or 0)"


def bench(name, gov, us):
    return B.ts_variant(name, B.INIT + r"\KMM_Traces.lua", B.INIT + r"\KMM_Self.lua", gov=gov, pre=PRE % {"us": us}, extra=EXTRA, post=POST)


def num(v, k, d=0.0):
    x = v["x"].get(k)
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def mstat(v, m, f):
    return num(v, f'(KMM_Gov.stats()["{m}"] or {{}}).{f}')


PER = B.WIN / 10.0
RES = {}
for us in ("0.5e-6", "4e-6"):
    Bv, Av = bench("BEFORE", GOV_OLD, us), bench("AFTER", GOV_NEW, us)
    RES[us] = (Bv, Av)
    print(f"\nN={B.N_NPC} NPC, {B.FPS} frames/s, window {B.WIN} s, time model {float(us) * 1e6:.0f} us per API call")
    print(f"{'':<8}{'frame peak API':>14}{'API/10s':>9}{'builds':>8}{'checks':>9}{'gov:snapshot avg/peak ms':>25}")
    for nm, v in (("BEFORE", Bv), ("AFTER", Av)):
        print(f"{nm:<8}{num(v, 'FPEAK'):>14.0f}{num(v, 'CAPI') / PER:>9.0f}{num(v, BUILDS):>8.0f}{num(v, VALS):>9.0f}{num(v, GS_AVG):>15.3f}/{num(v, GS_PK):.3f}")
    print(f"{'module':<8}{'variant':<8}{'Gov avg ms':>11}{'Gov peak ms':>11}{'skip %':>10}{'1/N':>5}{'peak API(bench)':>14}")
    for m in MODS:
        for nm, v in (("BEFORE", Bv), ("AFTER", Av)):
            runs, sk = mstat(v, m, "runs"), mstat(v, m, "skipped")
            pk = v[m]["peak"] if m in v else num(v, "M.other.peak")
            print(f"{m:<8}{nm:<8}{mstat(v, m, 'avg_ms'):>11.3f}{mstat(v, m, 'peak_ms'):>11.3f}{(sk * 100 / max(1, runs + sk)):>10.1f}{mstat(v, m, 'n'):>5.0f}{pk:>14.0f}")

# work (nobody throttled)
Bv, Av = RES["0.5e-6"]
check(sum(mstat(Bv, m, "skipped") for m in MODS) == 0, "0.5 us: BEFORE without throttling: the work comparison is fair")
check(num(Av, "FPEAK") <= num(Bv, "FPEAK") * 1.02, f"frame peak (API calls) not higher, 2% tolerance ({num(Av, 'FPEAK'):.0f} versus {num(Bv, 'FPEAK'):.0f})")
check(num(Av, "CAPI") < num(Bv, "CAPI"), f"API calls per window fewer ({num(Av, 'CAPI'):.0f} versus {num(Bv, 'CAPI'):.0f})")
check(num(Av, BUILDS) < num(Bv, BUILDS), f"snapshot builds fewer ({num(Av, BUILDS):.0f} versus {num(Bv, BUILDS):.0f})")
check(num(Av, VALS) > 0, "in a new frame the snapshot is checked by has(), not rebuilt")
for k in ("runaway", "lost", "selfev", "evsig"):
    check(Av["sig"][k] == Bv["sig"][k], f"Traces+Self: {k} as before ({Av['sig'][k]} versus {Bv['sig'][k]})")
check(int(Bv["sig"]["selfev"]) >= 1 and int(Bv["sig"]["lost"]) >= 1, f"the scenario produces events (self={Bv['sig']['selfev']}, lost={Bv['sig']['lost']})")
check(Av["dis"] == "" and Bv["dis"] == "", f"Traces/Self: nothing got disabled ({Av['dis']}|{Bv['dis']})")
check(num(Av, "OTHER.pl") > 0 and abs(num(Av, "OTHER.pl") - num(Bv, "OTHER.pl")) <= 0.1 * num(Bv, "OTHER.pl") + 5,
      f"the other consumer sees platoons as before ({num(Av, 'OTHER.pl'):.0f} versus {num(Bv, 'OTHER.pl'):.0f})")
# Gov accounting (BEFORE throttles the first module of the frame)
Bv, Av = RES["4e-6"]
check(sum(mstat(Bv, m, "skipped") for m in MODS) > 0, "4 us: BEFORE reproduces the throttling caused by another's rebuild")
for m in MODS:
    bp, ap_ = mstat(Bv, m, "peak_ms"), mstat(Av, m, "peak_ms")
    check(ap_ < bp, f"{m}: the Gov peak is lower: the snapshot cost is not on the module ({ap_:.3f} versus {bp:.3f} ms)")
    bs, as_ = mstat(Bv, m, "skipped"), mstat(Av, m, "skipped")
    check(as_ <= bs, f"{m}: throttling skips no more ({as_:.0f} versus {bs:.0f})")
check(sum(mstat(Av, m, "skipped") for m in MODS) == 0, "AFTER: no module is throttled because of another's snapshot")
check(num(Av, GS_AVG) > 0 and num(Av, GS_PK) > 0, "the snapshot cost is accounted separately (stats()['gov:snapshot'])")
for k in ("runaway", "lost", "selfev", "evsig"):
    check(Av["sig"][k] == RES["0.5e-6"][1]["sig"][k], f"AFTER at 4 us: {k} as at 0.5 us (behaviour does not depend on the call price)")
log = ""
try:
    with open(os.path.join(Av["tmp"], "debug.log"), encoding="utf-8", errors="replace") as f:
        log = f.read()
except OSError:
    pass
sl = [ln for ln in log.splitlines() if "[KMM_Gov] summary:" in ln]
ml = [ln for ln in log.splitlines() if "[KMM_Gov] modules:" in ln]
check(len(sl) >= 2 and len(ml) == len(sl), f"summary markers in debug.log (summary {len(sl)}, modules {len(ml)})")
if sl:
    print("  " + sl[-1].split("] ", 1)[-1])
    print("  " + ml[-1].split("] ", 1)[-1][:260])
check(bool(sl) and "snap builds" in sl[-1] and "validated" in sl[-1], "summary: rebuilds/checks per second and their cost")
check(bool(ml) and all(m in ml[-1] for m in ("traces avg", "self avg", "other avg", "thr ")), "modules: average/peak/throttling share per module")

# ------------------------------------------------------------------------------------------------ 2) snapshot unit checks
UNIT = r'''
local R = {}
local function check(c, m) if not c then R[#R + 1] = m end end
CLOCK, FRAME = 0, 1
os.clock = function() return CLOCK end
DEL_CALLS, CALLS, HAS = 0, 0, true
CHARS = {}
local function PL(id) return { getPlatoonStringID = function() return id end, squadTemplate = { stringID = "t_" .. id } } end
local function AP(pl) return { me = pl, getIsTrader = function() return false end } end
function MK(nm, x)
  local c = { nm = nm, x = x, del = false }
  c.ap = AP(PL("sq_" .. nm))
  local function m(f) return function(...) CALLS = CALLS + 1; if c.del then DEL_CALLS = DEL_CALLS + 1; error("dangling " .. nm) end; return f(...) end end
  c.isPlayerCharacter = m(function() return false end)
  c.getPosition = m(function() return { x = c.x, z = 0 } end)
  c.isDead = m(function() return false end)
  c.getFaction = m(function() return { getData = function() return { stringID = "f1" } end } end)
  c.getPlatoon = m(function() return c.ap end)
  c.isDown = m(function() return false end); c.isUnconcious = m(function() return false end)
  c.getCurrentTownLocation = m(function() return { town = nm } end)
  CHARS[#CHARS + 1] = c
  return c
end
local SMT = { __index = { has = function(self, c) CALLS = CALLS + 1; return rawget(self, c) == true end } }
function getGameWorld()
  return {
    getCharacterUpdateList = function() local s = {}; for _, c in ipairs(CHARS) do if not c.del then s[c] = true end end; if HAS then setmetatable(s, SMT) end; return s end,
    getTimeStamp = function() return FRAME end,
  }
end
dofile(GOVF)
local G = KMM_Gov
G.cfg.report_s = 10
for i = 1, 10 do MK("c" .. i, i * 10) end
-- frame 1: build
local s1 = G.snapshot(4)
check(s1 and s1.n == 10, "build n=" .. tostring(s1 and s1.n))
local r5
for _, r in ipairs(s1.list) do if r.ch == CHARS[5] then r5 = r end end   -- the set traversal order is not defined
check(r5.pl and r5.pl:getPlatoonStringID() == "sq_c5", "pl from the build")
s1.traces_info = "cache"
check(G.snapshot(4) == s1, "the same frame: the same view")
-- frame 2: character 3 deleted by the engine (loot), 5 has another platoon (the address is taken by a new character)
FRAME = 2; CLOCK = 0.1
CHARS[3].del = true
local old5 = CHARS[5].ap
CHARS[5].ap = AP(PL("sq_new"))
local d0 = DEL_CALLS
local s2 = G.snapshot(4)
check(s2 and s2 ~= s1, "a new frame: a new view")
check(s2.traces_info == nil, "the consumer cache on the view lives a frame")
check(s2.n == 9 and #s2.list == 9, "the deleted one dropped out of list: n=" .. tostring(s2.n))
local found = false
for _, r in ipairs(s2.list) do if r.ch == CHARS[3] then found = true end end
check(not found and s2.by_pkey["sq_c3"] == nil, "the deleted one dropped out of list/by_pkey")
check(G.snapshot_stats().builds == 1 and G.snapshot_stats().vals == 1, "frame 2: a check without a rebuild")
check(r5.pl and r5.pl:getPlatoonStringID() == "sq_new", "pl in a late frame is redone from the live character")
check(r5.ap ~= old5, "ap in a late frame is redone")
check(r5.town and r5.town.town == "c5", "town (pointer) in a late frame is redone")
for _, r in ipairs(s2.list) do local _ = r.pl; local _ = r.town; local _ = r.down end
check(DEL_CALLS == d0, "methods of the deleted character were not called: " .. (DEL_CALLS - d0))
-- frame 3..: past ttl_rt, a rebuild
FRAME = 3; CLOCK = 0.2; G.snapshot(4)
check(G.snapshot_stats().builds == 1 and G.snapshot_stats().vals == 2, "frame 3 within ttl_rt: a check")
FRAME = 4; CLOCK = 0.2 + G.cfg.snap.ttl_rt + 0.01; G.snapshot(4)
check(G.snapshot_stats().builds == 2, "older than ttl_rt: a rebuild")
-- the consumer ttl is smaller than ttl_rt
FRAME = 5; CLOCK = CLOCK + 0.3; G.snapshot(0.2)
check(G.snapshot_stats().builds == 3, "consumer ttl < age: a rebuild")
-- pause: the same stamp longer than same_frame: a check, not a blind repeat
local v0 = G.snapshot_stats().vals
CLOCK = CLOCK + G.cfg.snap.same_frame + 0.05; G.snapshot(4)
check(G.snapshot_stats().vals == v0 + 1, "pause longer than same_frame: a has() check")
-- accounting: the snapshot cost is not on the module
G.snapshot_reset()
FRAME = 10; CLOCK = 100
local oldb = getGameWorld
local function heavy() CLOCK = CLOCK + 0.004 end   -- an "expensive" walk: +4 ms on every getCharacterUpdateList
getGameWorld = function() local g = oldb(); local f = g.getCharacterUpdateList; g.getCharacterUpdateList = function() heavy(); return f() end; return g end
for i = 1, 12 do
  FRAME = FRAME + 1; CLOCK = CLOCK + 1
  G.run("modx", function() G.snapshot(4); CLOCK = CLOCK + 0.0001 end)
end
local st = G.stats()
check(st.modx and st.modx.peak_ms < 0.2 and st.modx.n == 1, "module: peak without the snapshot " .. tostring(st.modx and st.modx.peak_ms) .. " ms, 1/" .. tostring(st.modx and st.modx.n))
check(st["gov:snapshot"] and st["gov:snapshot"].peak_ms >= 4, "gov:snapshot: the snapshot peak is accounted " .. tostring(st["gov:snapshot"] and st["gov:snapshot"].peak_ms))
getGameWorld = oldb
-- summary
local f = io.open(G.cfg.debug_log, "r"); local log = f and f:read("*a") or ""; if f then f:close() end
check(log:find("%[KMM_Gov%] summary: ") and log:find("%[KMM_Gov%] modules: .*modx avg"), "summary/modules markers in debug.log")
-- without has: the one-frame rule
HAS = false; G.snapshot_reset()
local b0 = G.snapshot_stats().builds
for i = 1, 3 do FRAME = FRAME + 1; CLOCK = CLOCK + 0.1; G.snapshot(4) end
check(G.snapshot_stats().builds == b0 + 3, "without has: a rebuild in every new frame")
R_OUT = #R == 0 and "OK" or table.concat(R, "; ")
'''
UNIT_NOSTAMP = r'''
local R = {}
local function check(c, m) if not c then R[#R + 1] = m end end
CLOCK = 0; os.clock = function() return CLOCK end
CHARS = {}
for i = 1, 5 do
  local c = {}
  c.isPlayerCharacter = function() return false end; c.getPosition = function() return { x = i, z = 0 } end; c.isDead = function() return false end
  c.getFaction = function() return nil end; c.getPlatoon = function() return nil end
  CHARS[i] = c
end
function getGameWorld() return { getCharacterUpdateList = function() local s = {}; for _, c in ipairs(CHARS) do s[c] = true end; return s end } end
dofile(GOVF)
local a = KMM_Gov.snapshot(2); CLOCK = 1.5; local b = KMM_Gov.snapshot(2); CLOCK = 3; local c = KMM_Gov.snapshot(2)
check(a and a == b and c ~= a and KMM_Gov.snapshot_stats().builds == 2, "without a stamp: the previous ttl rule")
check(a.list[1].pkey == "" and a.list[1].pl == nil, "without a platoon: pkey '' and pl nil")
R_OUT = #R == 0 and "OK" or table.concat(R, "; ")
'''

UNIT_SLICE = r'''
local R = {}
local function check(c, m) if not c then R[#R + 1] = m end end
CLOCK, FRAME = 0, 1
os.clock = function() return CLOCK end
DEL_CALLS = 0
CHARS = {}
local function PL(id) return { getPlatoonStringID = function() return id end, squadTemplate = { stringID = "t_" .. id } } end
local function AP(pl) return { me = pl, getIsTrader = function() return false end } end
local function MK(nm, x)
  local c = { nm = nm, x = x, del = false }
  c.ap = AP(PL("sq_" .. nm))
  local function m(f) return function(...) if c.del then DEL_CALLS = DEL_CALLS + 1; error("dangling " .. nm) end; return f(...) end end
  c.isPlayerCharacter = m(function() return false end)
  c.getPosition = m(function() return { x = c.x, z = 0 } end)
  c.isDead = m(function() return false end)
  c.getFaction = m(function() return { getData = function() return { stringID = "f1" } end } end)
  c.getPlatoon = m(function() return c.ap end)
  c.getCurrentTownLocation = m(function() return { town = nm } end)
  CHARS[#CHARS + 1] = c
  return c
end
local SMT = { __index = { has = function(self, c) return rawget(self, c) == true end } }
function getGameWorld()
  return {
    getCharacterUpdateList = function() local s = {}; for _, c in ipairs(CHARS) do if not c.del then s[c] = true end end; return setmetatable(s, SMT) end,
    getTimeStamp = function() return FRAME end,
  }
end
dofile(GOVF)
local G = KMM_Gov
G.cfg.snap.slice = 4
for i = 1, 10 do MK("c" .. i, i * 10) end
local s1 = G.snapshot(4)
check(s1 and s1.n == 10 and G.snapshot_stats().builds == 1, "the first build in full")
-- frame 2: older than ttl_rt -> a rebuild in slices, the previous snapshot is handed out
FRAME = 2; CLOCK = G.cfg.snap.ttl_rt + 0.01
local s2 = G.snapshot(4)
check(s2 and s2.n == 10 and G.snapshot_stats().builds == 1 and G.snapshot_stats().slices == 1, "frame 2: slice 1, the previous snapshot handed out")
check(G.snapshot(4) == s2 and G.snapshot_stats().slices == 1, "the same frame: the slice is not repeated")
-- frame 3: the engine deleted c7 (it does not matter in which slice it was)
FRAME = 3; CLOCK = CLOCK + 0.1
CHARS[7].del = true
local d0 = DEL_CALLS
local s3 = G.snapshot(4)
check(s3 and s3.n == 9 and G.snapshot_stats().builds == 1 and G.snapshot_stats().slices == 2, "frame 3: slice 2, the previous snapshot without the deleted one (n=" .. tostring(s3 and s3.n) .. ")")
-- frame 4: c1 has a new platoon; the last slice -> a new snapshot
FRAME = 4; CLOCK = CLOCK + 0.1
CHARS[1].ap = AP(PL("sq_moved"))
local s4 = G.snapshot(4)
local st = G.snapshot_stats()
check(s4 and s4 ~= s3 and st.builds == 2 and st.slices == 3, "frame 4: the last slice, the snapshot is ready (builds=" .. tostring(st.builds) .. ")")
check(s4.n == 9, "the new snapshot has no deleted one: n=" .. tostring(s4 and s4.n))
local found, r1 = false, nil
for _, r in ipairs(s4.list) do if r.ch == CHARS[7] then found = true end; if r.ch == CHARS[1] then r1 = r end end
check(not found and s4.by_pkey["sq_c7"] == nil, "the deleted one is not in list/by_pkey")
check(r1 and r1.pl and r1.pl:getPlatoonStringID() == "sq_moved", "pl of the previous frame's record is redone from the live character")
for _, r in ipairs(s4.list) do local _ = r.pl; local _ = r.town end
check(DEL_CALLS == d0, "methods of the deleted character were not called: " .. (DEL_CALLS - d0))
check(math.abs(s4.t - (G.cfg.snap.ttl_rt + 0.01)) < 1e-9, "the age of the new snapshot counts from the start of the rebuild")
-- the previous snapshot is older than the consumer ttl: the rest is built at once
FRAME = 5; CLOCK = s4.t + G.cfg.snap.ttl_rt + 0.01
G.snapshot(4)
check(G.snapshot_stats().builds == 2, "frame 5: a new rebuild has begun")
FRAME = 6; CLOCK = s4.t + 1.9
G.snapshot(1.0)
check(G.snapshot_stats().builds == 3, "consumer ttl expired: the rest at once, the snapshot is ready")
-- a load resets an unfinished rebuild
FRAME = 7; CLOCK = CLOCK + G.cfg.snap.ttl_rt + 0.01
G.snapshot(4)
G.quiet("test")
check(G._snap.pend == nil, "load: the pointers of the unfinished rebuild are reset")
R_OUT = #R == 0 and "OK" or table.concat(R, "; ")
'''


def unit(code, tag):
    tmp = tempfile.mkdtemp(prefix="kmm_t2_").replace("\\", "/")
    run, get = B.make_state()
    gov_src = open(GOV_NEW, encoding="utf-8").read().replace("C:/KenshiModMap/logs/", tmp + "/")
    gf = tmp + "/gov.lua"
    with open(gf, "w", encoding="utf-8") as f:
        f.write(gov_src)
    run(f'GOVF = "{gf}"', "govf")
    try:
        run(code, tag)
        out = get("R_OUT")
    except RuntimeError as e:
        out = str(e)
    check(out == "OK", f"unit {tag}: {out}")


unit(UNIT, "snapshot")
unit(UNIT_NOSTAMP, "no stamp")
unit(UNIT_SLICE, "slices")
print("test_t2_gov:", "OK" if not FAILS else "FAIL " + "; ".join(FAILS))
sys.exit(0 if not FAILS else 1)
