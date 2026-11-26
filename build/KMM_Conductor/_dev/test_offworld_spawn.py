"""Offline test T-013 step 1 (KMM_Traces spawn by place): the spawn returns the effective target town, off-world templates keep out of
civilised towns, a template with a capped variant takes it in the walls or on the way to a civilised town, the other modules spawn through
KMM_Traces.spawn_place (KMM_Elite).
  (A) walls as in the data: spawn_place by place; a march to a civilised town; an off-world refugee job spawns without a town target.
  (B) every civilised town has huge walls: an off-world job is skipped (no squad, not counted as done, queued again with another point).
python -I -X utf8 build/KMM_Conductor/_dev/test_offworld_spawn.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import ctypes, glob, json, sys, tempfile

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")

COMMON = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local S = C.state()
local TP = C.cfg().params.traces
TP.max_per_day = 1000; TP.max_queue = 30; TP.arrive_enabled = false; TP.bounty = { enabled = false }; TP.hostile_gap_seconds = nil
TP.first_hour_traces = 0
TTOWN = {}
local gw0 = getGameWorld
getGameWorld = function()
  local w = gw0()
  local base = w.theFactory.createRandomSquad
  w.theFactory.createRandomSquad = function(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, ...)
    TTOWN[#TTOWN + 1] = ttown or false
    return base(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, ...)
  end
  return w
end
local civ
for _, t in ipairs(C.towns()) do
  local info = C.cfg().town_info[t.sid]
  if info and t.x and (info.type == 2 or info.type == 5 or info.type == 6) and not (info.name or ""):lower():find("ruin", 1, true) and not (t.owner and C.cfg().factions[t.owner] and C.cfg().factions[t.owner].relic) then civ = t; break end
end
check(civ ~= nil, "a civilised town exists in the data")
if HUGE then for _, i in pairs(C.cfg().town_info) do if i.type == 2 or i.type == 5 or i.type == 6 then i.r = 1e7 end end end
local pf = C.cfg().player_faction or "player"
local pc = MKCH("Nameless", pf, civ.x, civ.z, { player = true, platoon = "player_squad" })
PCS = { pc }; CHARS = { pc }
S.last_day = 1; DAYV = 1
local T = KMM_Traces
local function pump(n, dt) for i = 1, n do CLOCK = CLOCK + (dt or 5); FIRE("GameWorld::charsUpdate", {}) end end
local F = "faction-x"
local function last() return SPAWNS[#SPAWNS] end
'''

SCENARIO_A = r'''
pump(1)
local wx, wz = 9e6, 9e6   -- far from every town
local n0 = #SPAWNS
local pl, tt, skip = T.spawn_place(F, "tplA", civ.x, 0, civ.z, 3, nil, "tplA_cap")
check(pl and last().sid == "tplA_cap" and not skip, "born in the walls of a civilised town: the capped variant")
pl, tt, skip = T.spawn_place(F, "tplA", wx, 0, wz, 3, nil, "tplA_cap")
check(pl and last().sid == "tplA", "born in the wild: the template as it is")
local town = { getName = function() return civ.name end, getPosition = function() return { x = civ.x, y = 0, z = civ.z } end }
pl, tt, skip = T.spawn_place(F, "tplA", wx, 0, wz, 3, town, "tplA_cap")
check(pl and last().sid == "tplA_cap" and tt == town and TTOWN[#TTOWN] == town, "marches to a civilised town: the capped variant, the target kept")
pl, tt, skip = T.spawn_place(F, "tplOff", wx, 0, wz, 3, town)
check(pl and last().sid == "tplOff" and tt == nil and TTOWN[#TTOWN] == false, "off-world template: spawned, the civilised target town dropped (returned and not passed to the engine)")
n0 = #SPAWNS
pl, tt, skip = T.spawn_place(F, "tplOff", civ.x, 0, civ.z, 3, nil)
check(pl == nil and skip == "spawn" and #SPAWNS == n0 and (T.stats().offworld_skip or 0) == 1, "off-world template born in the walls: no squad, counted, reason spawn")
check(T.offworld("tplOff") == true and T.offworld("tplA") == false, "offworld(sid) answers from place_cap.offworld")
-- T-015 L2: spawn_place runs the engine call under pcall: an error is a nil squad with the reason "error", not a thrown error
local gw1 = getGameWorld
getGameWorld = function() local w = gw1(); w.theFactory.createRandomSquad = function() error("binding changed") end; return w end
local okerr, epl, _, ewhy = pcall(T.spawn_place, F, "tplA", wx, 0, wz, 3, nil, "tplA_cap")
check(okerr and epl == nil and ewhy == "error" and (T.stats().spawn_err or 0) == 1, "spawn_place: an engine error is caught, counted, nil + error")
getGameWorld = gw1
-- T-015 L2: the town gear cap removes carried over-cap items only, never an equipped one, under a probe lock
local function mkitem(eq) local it = { quantity = 1, isEquipped = eq }; function it:getGameData() return { stringID = "item-over" } end; return it end
local carried, worn = mkitem(false), mkitem(true)
local inv = { items = { carried, worn }, removed = 0 }
function inv:getAllItems() local l = {}; for _, i in ipairs(self.items) do l[#l + 1] = i end; return l end
function inv:removeItemAutoDestroy(it) self.removed = self.removed + 1; for k, i in ipairs(self.items) do if i == it then table.remove(self.items, k); break end end; return true end
local rch = { getInventory = function() return inv end }
local nrem, rwhy = T.gear_cap_character(rch, civ.x, civ.z)
check(nrem == 1 and inv.removed == 1 and inv.items[1] == worn and #inv.items == 1, "gear cap: the carried item went, the equipped one stayed (" .. tostring(nrem) .. " " .. tostring(rwhy) .. ")")
local nrem2 = T.gear_cap_character(rch, wx, wz)
check(nrem2 == 0 and inv.removed == 1, "gear cap: nothing outside the walls")
-- T-015 L2: NAT.held reads run under a first-call crash lock; a stale lock at start disables the reading (no hold, no call), and writes .off
local held_plat = { imprisoned = true }
local lk = io.open(TMPD .. "/probe_held.lock", "w"); if lk then lk:write("1"); lk:close() end
check(T.held(held_plat) == nil, "held: a stale crash lock disables the reading")
local off = io.open(TMPD .. "/probe_held.off", "r")
check(off ~= nil, "held: .off written after a stale lock"); if off then off:close() end
-- a job: off-world refugees march toward a town (the engine's nearest town; the stub names it "Town", unknown = treated as civilised)
local nsp = #SPAWNS
T._enqueue({ kind = "refugees", fid = F, why = "offworld test", ev = 0 })
pump(30, 5)
check(#SPAWNS == nsp + 1 and last().sid == "tplRefOff" and TTOWN[#TTOWN] == false, "off-world refugees: no town target reaches the engine")
check((T.stats().by_kind.refugees or 0) == 1, "the job counts as done once the squad exists")
'''

SCENARIO_B = r'''
pump(1)
T._enqueue({ kind = "daemons", fid = F, why = "offworld skip" })
local nsp, sp0 = #SPAWNS, T.stats().spawned or 0
pump(40, 5)
check(#SPAWNS == nsp, "off-world spawn point in the walls: no squad")
check((T.stats().offworld_skip or 0) >= 1, "skips counted: " .. tostring(T.stats().offworld_skip))
check((T.stats().spawned or 0) == sp0 and (T.stats().by_kind.daemons or 0) == 0, "a skipped job is not counted as done")
local queued = false; for _, j in ipairs(T.queue()) do if j.why == "offworld skip" then queued = (j.tries or 0) > 0 end end
check(queued, "the job waits for another point (nopoint retry)")
local pl, tt, skip = T.spawn_place(F, "tplA", civ.x, 0, civ.z, 3, nil, "tplA_cap")
check(pl and last().sid == "tplA_cap", "a normal template still spawns, capped")
'''


def run_scenario(huge, scenario):
    TMP = tempfile.mkdtemp(prefix="kmm_ow_").replace("\\", "/")
    json.dump({"factions": {"faction-x": {"name": "X", "tiers": {}, "refugees": "tplRefOff", "base_tier": "T0"}}, "caravans": {},
               "dead_caravan_sids": [], "live_caravans": {}, "daemons": {"faction": "faction-x", "squads": ["tplOff"]},
               "place_cap": {"over": ["item-over"], "town_radius": 6000, "templates": {"tplA": "tplA_cap", "tplOff": "tplOff", "tplRefOff": "tplRefOff"},
                             "offworld": ["tplOff", "tplRefOff"]}},
              open(TMP + "/traces.json", "w", encoding="utf-8"))
    L, st = _lh.open_lua(_lh.DLL)
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261126)", "seed")
    for f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
        run(open(f, encoding="utf-8").read(), f.split("\\")[-1])
    run('KMM_C_INT.ROOT = "' + TMP + '"', "root")
    run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
    run('TMPD = "' + TMP + '"', "tmpd")
    run(("HUGE = true\n" if huge else "HUGE = false\n") + COMMON + scenario +
        "\nRESULT = #FAILS == 0 and ('OK ' .. N) or ('FAIL: ' .. table.concat(FAILS, '; '))\n", "test")
    L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
    L.lua_getfield(st, -10002, b"RESULT")
    return L.lua_tolstring(st, -1, None).decode()


ra = run_scenario(False, SCENARIO_A)
rb = run_scenario(True, SCENARIO_B)
print("A:", ra)
print("B:", rb)
sys.exit(0 if ra.startswith("OK") and rb.startswith("OK") else 1)
