"""Offline test of faction wants (docs/ideas/faction-goals.md), engine stubs only:
1. rules/conductor_world.json: no technical record (Character Spawner), every faction has an ambition, survival on a short list only;
2. KMM_Conductor: `goal <faction>: <want> -> <target>` once per faction and want; `goal <faction>: acted <lever> -> <target>` once per
   faction and lever, only for acts that reach a Traces lever (raid column, ambush, caravan, expedition).
Not covered: the Traces side (the lever itself) and that the log lines show in game.
python -I -X utf8 tools/test/test_faction_goals.py -> OK, exit code 1 on failure."""
import glob
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(HERE)
import lua_harness as _lh  # noqa: E402

B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
TMP = tempfile.mkdtemp(prefix="kmm_goals_").replace("\\", "/")
FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def world_part():
    F = json.load(open(os.path.join(ROOT, "rules", "conductor_world.json"), encoding="utf-8"))["factions"]
    names = [f["name"] for f in F.values()]
    check("Character Spawner" not in names, "technical record Character Spawner is out of the model")
    check(all(f.get("ambition") in ("expansion", "enrichment", "survival", "revenge", "faith") for f in F.values()), "every faction has an ambition")
    surv = sorted(f["name"] for f in F.values() if f["ambition"] == "survival")
    check(len(surv) <= 25, "survival stays short: %d" % len(surv))
    pr = json.load(open(os.path.join(ROOT, "rules", "conductor_params.json"), encoding="utf-8"))["params"]["self"]
    check("flee_loss_share" not in pr, "flee_loss_share removed from params")


TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, KC, G = KMM_Conductor, KMM_C_INT, KMM_Gov
G.cfg.state_dir = "TMPDIR/"; G.cfg.debug_log = "TMPDIR/debug.log"
C.reset(); C.state()
local LOGL = {}
KC.log = function(m) LOGL[#LOGL + 1] = m end
local function logs(pat) local k = 0; for _, m in ipairs(LOGL) do if m:find(pat, 1, true) then k = k + 1 end end return k end
local fid, other
for id, f in pairs(KC.S.F) do if f.alive and not f.player then if not fid then fid = id elseif not other then other = id end end end
local f = KC.S.F[fid]
local nm = KC.name(fid)
check(KC.GL.on(), "goals on")
KC.GL.set_goal(fid, f, "crusade"); KC.GL.set_goal(fid, f, "crusade")
check(logs("goal " .. nm .. ": crusade -> ") == 1, "want line once per faction and want: " .. logs("goal " .. nm .. ": crusade"))
KC.GL.set_goal(fid, f, "grow")
check(logs("goal " .. nm .. ": grow -> ") == 1, "second want gets its own line")
f.goal = { k = "loot_roads", n = 0, need = 9, t0 = 0 }
KC.GL.note(fid, "waylay", other); KC.GL.note(fid, "waylay", other)
check(logs("goal " .. nm .. ": acted ambush -> ") == 1, "acted line once per lever")
KC.GL.note(fid, "hide", other)
check(logs(": acted hide") == 0 and logs("acted") == 1, "an act without a lever writes no acted line")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''.replace("TMPDIR", TMP)


def main():
    world_part()
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(TMP), "stubs")
    run("math.randomseed(20261202)", "seed")
    for path in sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))) + [os.path.join(B, "KMM_Gov.lua")]:
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run(TEST, "goals")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print("faction goals", r)
    return 0 if (r.startswith("OK") and not FAILS) else 1


if __name__ == "__main__":
    sys.exit(main())
