"""Offline test of the world exits (docs/ideas/exit-audit.md): a requested town variant (KC.WSL.request) reaches ws_set and writes
`acted town_variant` once; a request without a variant is refused; KC.mine_crew asks Traces for a squad near the player only, one per owner and 20 days.
Not covered: the engine side of ws_set and the squad itself. python -I -X utf8 tools/test/test_world_exits.py"""
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_wexits_").replace("\\", "/")
FAILS = []

TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, KC, G = KMM_Conductor, KMM_C_INT, KMM_Gov
G.cfg.state_dir = "TMPDIR/"; G.cfg.debug_log = "TMPDIR/debug.log"
C.reset(); C.state()
local LOGL = {}
KC.log = function(m) LOGL[#LOGL + 1] = m end
local function logs(pat) local k = 0; for _, m in ipairs(LOGL) do if m:find(pat, 1, true) then k = k + 1 end end return k end
local fid
for id, f in pairs(KC.S.F) do if f.alive and not f.player then fid = id; break end end
local SET = {}
rawset(_G, "KMM_Native", { available = true, ws_set = function(s, v) SET[s] = v; return true end, ws_clear = function(s) SET[s] = nil end, ws_clear_all = function() SET = {} end })
local W = KC.WSL
W.reset()
W.inject({ v = 1, T = { SITE1 = { { o = 1, c = { 1, 1 } } } }, F = { fid }, W = { "WS1" }, N = {} })
check(W.has_variant("SITE1", fid) == true, "has_variant for the owner in the table")
check(W.request("SITE1", "nobody") == false and W.request("SITE9", fid) == false, "no variant -> false, caller keeps its fallback")
check(W.request("SITE1", fid, "found") == true, "request accepted")
W.tick(); W.tick()
check(SET.WS1 == true, "ws_set reached the plugin: " .. tostring(SET.WS1))
check(logs("acted town_variant") == 1, "acted town_variant once: " .. logs("acted town_variant"))
W.unrequest("SITE1"); W.tick()
check(SET.WS1 == nil, "unrequest clears the override")
-- D2 fall twins: an own "fallen leader" state is open while the model holds the far kill, closed when the engine knows
W.inject({ v = 1, T = {}, F = {}, W = { "WSF1", "WSF2" }, N = {}, L = { LEAD1 = 1, LEAD2 = 2 } })
KC.S.pending = KC.S.pending or {}; KC.S.resolved = KC.S.resolved or {}; KC.S.events = KC.S.events or {}
KC.S.events[#KC.S.events + 1] = { id = "EVF", type = "leader_killed" }
KC.S.pending.LEAD1 = "EVF"
W.on_event(); W.tick()
check(SET.WSF1 == true and SET.WSF2 == nil, "pending far kill opens its own state only: " .. tostring(SET.WSF1) .. "/" .. tostring(SET.WSF2))
check(logs("acted fall_twin") == 1, "acted fall_twin once: " .. logs("acted fall_twin"))
W.on_event(); W.tick()
check(logs("acted fall_twin") == 1, "no second ws_set while it stays open")
KC.S.pending.LEAD1 = nil; KC.S.resolved.LEAD1 = "leader_killed"
W.on_event(); W.tick()
check(SET.WSF1 == nil, "engine knows the death (materialized): the mods' own spawn takes over, state closed")
KC.S.resolved.LEAD2 = "leader_captured"
W.on_event(); W.tick()
check(SET.WSF2 == true, "a captured leader keeps the state open")
KC.P.ws = KC.P.ws or {}; KC.P.ws.fall_twins = false
SET = {}; W.reset(); W.inject({ v = 1, T = {}, F = {}, W = { "WSF1", "WSF2" }, N = {}, L = { LEAD2 = 2 } })
W.on_event(); W.tick(); W.tick()
check(SET.WSF2 == nil, "switch fall_twins=false: no ws_set")
KC.P.ws.fall_twins = nil
-- mine crew
local I = next(KC.CFG.town_info)
local ti = KC.CFG.town_info[I]; ti.x = ti.x or 0; ti.z = ti.z or 0
local reqs, near = {}, true
rawset(_G, "KMM_Traces", { request = function(j) reqs[#reqs + 1] = j; return true end, near = function() return near end, window = function() return 1 end, tier_pick = function() return "T1" end })
near = false
check(KC.mine_crew(fid, I) == false and #reqs == 0, "far from the player: no squad")
near = true
check(KC.mine_crew(fid, I) == true and #reqs == 1 and reqs[1].tag == "mine_crew" and reqs[1].persist == true, "near: one request")
check(KC.mine_crew(fid, I) == false and #reqs == 1, "one crew per owner per 20 days")
check(logs("acted mine_open") == 1, "acted mine_open once")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''.replace("TMPDIR", TMP)



def main():
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261202)", "seed")
    for path in sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Gov.lua")]:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(TEST, "exits")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print("world exits", r)
    return 0 if (r.startswith("OK") and not FAILS) else 1


if __name__ == "__main__":
    sys.exit(main())
