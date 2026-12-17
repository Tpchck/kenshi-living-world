"""Offline test of R1: the conductor's world state after a reload when the engine event loadFromSerialise does not reach Lua.
KMM_Gov calls the shared world-loaded list once per epoch; the conductor takes state/<currentGame>.kmmstate (then last.kmmstate)
with the adopt_last checks. Cases: same party takes the save's file; another party, another file prefix or a future day keep a new
state; no double load when the event also fires; one call per epoch. Engine stubs only; files in a temp folder.
python -I -X utf8 tools/test/test_world_loaded.py -> OK, exit code 1 on failure."""
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_wl_").replace("\\", "/")

TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, KC, G = KMM_Conductor, KMM_C_INT, KMM_Gov
G.cfg.debug_log = "TMPDIR/debug.log"
C.reset(); C.state()
KC.PST.DIR = "TMPDIR/"
local CG, FP, DAY = "quick1", { "Beep", "Cat", "Dog" }, 10
KC.PST.sm_names = function() return "x", CG end
KC.PST.fp = function() return FP end
KC.game_day = function() return DAY end
KC.guard_log = function() end
local function put(id, mark, fp, last_day)
  local v = KC.fresh_state(); v.mark = mark; v.fp = fp; v.last_day = last_day; v.tok = "t-" .. id
  local f = io.open("TMPDIR/" .. id .. ".kmmstate", "w"); f:write(KC.serialize(v)); f:close()
end
local function reload(event)
  if event then KC.PST.on_load(nil, { sdata = {} }) end   -- the engine event: closes the gate, marks the epoch
  G.quiet("test reload")
  if event then G.world_loaded_by_event("conductor") end
  G._lg.closed = false; G._lg.until_t = -1
  G._world_loaded_fire()
end
local function tick() KC.on_tick = nil; if KC.PST.want_last then KC.PST.adopt_last(DAY) end end
local WL = rawget(_G, "KMM_WorldLoaded")
check(WL and #WL.subs >= 0, "shared list exists")
-- the conductor registers in KMM_Conductor.lua (needs the config); the test registers the same function by hand
local fired = 0
WL.subs[#WL.subs + 1] = { name = "conductor", fn = function(ep) fired = fired + 1; KC.PST.on_epoch(ep) end }

-- 1. same party: the file of currentGame is taken
put("quick1", "A", { "Beep", "Cat", "Dog" }, 9.8); put("last", "L", FP, 9.9)
KC.S.mark = "abandoned"
reload(false)
check(fired == 1 and KC.S.mark == nil, "epoch call made, model reset to new")
tick()
check(KC.S.mark == "A", "same party takes state/<currentGame>.kmmstate: " .. tostring(KC.S.mark))
-- 2. other party: new state kept
put("quick1", "B", { "Xan", "Yu" }, 9.8); put("last", "L2", { "Xan", "Yu" }, 9.8)
reload(false); tick()
check(KC.S.mark == nil and not KC.PST.want_last, "other party keeps a new state")
-- 3. future day: new state kept
put("quick1", "C", FP, 12.0); put("last", "L3", FP, 13.0)
reload(false); tick()
check(KC.S.mark == nil, "future day keeps a new state")
-- 4. save file missing: last.kmmstate is the last step
os.remove("TMPDIR/quick1.kmmstate"); put("last", "L4", FP, 9.9)
reload(false); tick()
check(KC.S.mark == "L4", "last-file as the last step: " .. tostring(KC.S.mark))
-- 5. waits for the party: no characters yet, then they appear
put("quick1", "D", FP, 9.9)
reload(false)
local keep = FP; FP = {}
tick(); check(KC.S.mark == nil and KC.PST.want_last, "no characters: waiting")
FP = keep; tick(); check(KC.S.mark == "D", "taken on the first tick with characters")
-- 6. both paths fire: the event path loads, the epoch path is skipped
fired = 0
put("quick1", "E", FP, 9.9)
KC.S.mark = "kept"
local ok = pcall(function() reload(true) end)
check(fired == 0, "event fired: epoch subscriber skipped (fired=" .. fired .. ")")
-- 8. boot, no epoch (epoch 0): the party matches the currentGame file -> loaded
G._lg.epoch = 0; WL.fired = nil; fired = 0
put("quick1", "F", FP, 9.9)
KC.S = KC.fresh_state(); KC.S.mark = nil
G._world_loaded_fire(); tick()
check(fired == 1 and KC.S.mark == "F", "boot epoch 0: loaded from the currentGame file: " .. tostring(KC.S.mark))
-- 9. boot, new game (other party): fresh state kept
G._lg.epoch = 0; WL.fired = nil
put("quick1", "G", { "Xan", "Yu" }, 9.9); put("last", "L9", { "Xan", "Yu" }, 9.9)
KC.S = KC.fresh_state(); G._world_loaded_fire(); tick()
check(KC.S.mark == nil, "boot, other party keeps a fresh state")
-- 10. (review S2) the state on_load read in this load is kept by the epoch of the same load, not replaced by a file
G._lg.epoch = 3; WL.fired = nil
put("quick1", "H", FP, 9.9); put("last", "LH", FP, 9.9)
KC.S = KC.fresh_state(); KC.S.mark = "from-save"; KC.PST.ev = { S = KC.S, t = os.time() }
G._world_loaded_fire(); tick()
check(KC.S.mark == "from-save" and not KC.PST.want_last, "state read by on_load kept: " .. tostring(KC.S.mark))
KC.S = KC.fresh_state(); KC.S.mark = "old"; KC.PST.ev = { S = KC.S, t = os.time() - 500 }
G._lg.epoch = 4; WL.fired = nil; G._world_loaded_fire(); tick()
check(KC.S.mark == "H", "an old on_load state is not kept: " .. tostring(KC.S.mark))
-- 11. (review S1) a test save never writes last.kmmstate and a last-file marked as a test world is not adopted
os.remove("TMPDIR/last.kmmstate"); os.remove("TMPDIR/quick1.kmmstate")
KC.PST.sm_names = function() return "kmm_test_new", CG end
KC.S = KC.fresh_state(); KC.S.mark = "T"; pcall(KC.PST.on_serialise, nil, { sdata = {} })
local lf = io.open("TMPDIR/last.kmmstate", "r"); check(lf == nil, "test save wrote no last.kmmstate"); if lf then lf:close() end
KC.PST.sm_names = function() return "x", CG end
KC.S = KC.fresh_state(); KC.S.mark = "own"; pcall(KC.PST.on_serialise, nil, { sdata = {} })
lf = io.open("TMPDIR/last.kmmstate", "r"); check(lf ~= nil, "own save still writes last.kmmstate"); if lf then lf:close() end
local tv = KC.fresh_state(); tv.mark = "TW"; tv.fp = FP; tv.last_day = 9.9; tv.test_run = true
local f = io.open("TMPDIR/last.kmmstate", "w"); f:write(KC.serialize(tv)); f:close()
G._lg.epoch = 5; WL.fired = nil; G._world_loaded_fire(); tick()
check(KC.S.mark == nil, "last-file of a test world not adopted: " .. tostring(KC.S.mark))
-- 7. one call per epoch
reload(false); local f1 = fired; G._world_loaded_fire(); G._world_loaded_fire()
check(fired == f1, "once per epoch")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''.replace("TMPDIR", TMP)


def main():
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261205)", "seed")
    files = sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Gov.lua")]
    for path in files:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(TEST, "world_loaded")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print("world loaded", r)
    return 0 if r.startswith("OK") else 1


if __name__ == "__main__":
    sys.exit(main())
