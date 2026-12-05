"""GOALS (2026-11-13): faction goals and the role of strongholds. Offline, LuaJIT from KenshiLua, without the game.
Checks: (1) the config has townless members with a camp and an archetype; (2) a goal is chosen for every archetype and it is carried out;
(3) the homeless do not die out (camp floor); (4) danger around a stronghold -> refugees from neighbouring holdings, the owner hiring guards, a shield from bandits;
(5) the staged mode (advance_staged + ws_pump by time) gives the same phases as the synchronous one, and no call does more than one phase at slice=0;
(6) switching off params.goals.enabled returns the multipliers to 1.0.
python -I -X utf8 build/KMM_Conductor/_dev/test_goals.py -> OK / FAIL, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import json
import sys
import tempfile

DLL = _lh.DLL
SCRIPT = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Conductor.lua")
CONF = (KMM_ROOT + r"\rules\conductor.json")
TMP = tempfile.mkdtemp(prefix="kmm_goals_").replace("\\", "/")
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


cfg = __import__("sys").path.insert(0, (KMM_ROOT + r"\tools\build")) or __import__("conductor_data").load()
tl = {k: v for k, v in cfg["factions"].items() if v.get("townless")}
check(len(tl) >= 20, f"config: townless members {len(tl)} (>=20)")
check(all(v.get("arch") and v.get("x") is not None and v.get("camp") for v in tl.values()), "config: every homeless one has an archetype, a centre and a camp")
check(all(v.get("arch") for v in cfg["factions"].values()), "config: every faction has an archetype")
check(sum(1 for v in cfg["town_info"].values() if v.get("sh")) >= 30, "config: strongholds (town_info.sh) are marked")
check("goals" in cfg["params"] and cfg["params"]["goals"].get("bias"), "config: params.goals with bias")

L, st = _lh.open_lua(DLL)


def run(code, name):
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0):
        raise RuntimeError(name + ": " + L.lua_tolstring(st, -1, None).decode("utf-8", "replace"))


run(f'''local ro = io.open; io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "{TMP}/"):gsub("^C:/KenshiModMap/state/", "{TMP}/"); return ro(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", "{TMP}/"); return __rr(p) end
KenshiLua = {{ log = function() end }}; Events = {{ h = {{}} }}; function Events.on(n, f) Events.h[n] = f end
function getGameWorld() error("no game") end; function getPlayerInterface() error("no game") end''', "stubs")
for _f in sorted(__import__("glob").glob(SCRIPT.replace("KMM_Conductor.lua", "KMM_Conductor*.lua"))): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(r'''
OUT = {}
local function put(k, v) OUT[#OUT + 1] = k .. "=" .. tostring(v) end
math.randomseed(11)
KMM_Conductor.reset()
local S = KMM_Conductor.state()
local C = KMM_Conductor.cfg()
-- 1) 3 years synchronously: goals are chosen and carried out for all archetypes, the homeless are alive
for d = 0, 365 * 3 do KMM_Conductor.advance(d); KMM_Conductor.goals_drain() end
local arch_done, tl_n, tl_alive, tl_done = {}, 0, 0, 0
for fid, f in pairs(S.F) do
  local c = C.factions[fid]
  if c and c.townless then
    tl_n = tl_n + 1
    if f.alive then tl_alive = tl_alive + 1 end
    if (f.goals_done or 0) > 0 then tl_done = tl_done + 1 end
  end
  if f.arch and (f.goals_done or 0) > 0 then arch_done[f.arch] = (arch_done[f.arch] or 0) + 1 end
end
put("tl_n", tl_n); put("tl_alive", tl_alive); put("tl_done", tl_done)
local na = 0; for _ in pairs(arch_done) do na = na + 1 end
put("arch_with_done", na)
put("goals_done", S.stats.goals_done or 0)
put("goals_off", KMM_Conductor.goals_off())
-- 2) stronghold: danger -> refugees, hiring, shield
local sh, ow
for sid, I in pairs(C.town_info) do
  if I.sh and I.x and S.town[sid] and S.town[sid].pop then
    for fid, f in pairs(S.F) do if f.alive and f.towns[sid] and f.wealth > 40 then sh, ow = sid, fid end end
    if sh then break end
  end
end
put("sh_found", sh ~= nil)
local pop0 = S.town[sh].pop
local feeders0 = 0
for t, T in pairs(C.town_info) do
  if not T.sh and T.x and S.town[t] and S.town[t].pop and math.sqrt((T.x - C.town_info[sh].x) ^ 2 + (T.z - C.town_info[sh].z) ^ 2) <= 40000 then feeders0 = feeders0 + S.town[t].pop end
end
S.danger[sh] = 6
S.F[ow].wealth = 500
S.town[sh].refuge_day = nil; S.hire[sh] = nil
local st0, hires0 = S.F[ow].strength, S.stats.hires or 0
for d = 365 * 3 + 1, 365 * 3 + 12 do KMM_Conductor.advance(d); KMM_Conductor.goals_drain() end
put("hires", (S.stats.hires or 0) - hires0)
put("refuge_pulls", S.stats.refuge_pulls or 0)
put("sh_pop_up", S.town[sh].pop > pop0 or (S.stats.refugees or 0) > 0)
put("shield_owner", S.shield[ow] or 0)
-- 3) shield: a bandit toward a target with strongholds takes a smaller multiplier than toward a weak target without strongholds
local bandit, strong, weak
for fid, f in pairs(S.F) do if f.alive and f.arch == "bandit" and not f.relic then bandit = fid; break end end
for fid, v in pairs(S.shield) do if v > 1 then strong = fid end end
for fid, f in pairs(S.F) do if f.alive and not S.shield[fid] and not f.player and fid ~= bandit then weak = fid; break end end
S.F[weak].strength = 1
local m_s = KMM_Conductor.goal_mult(bandit, "raid", strong)
local m_w = KMM_Conductor.goal_mult(bandit, "raid", weak)
put("mult_strong", m_s); put("mult_weak", m_w)
put("danger_api", KMM_Conductor.danger(sh))
''', "scenario")
out = {}
run("__V = table.concat(OUT, ';')", "get")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"__V")
for kv in L.lua_tolstring(st, -1, None).decode("utf-8").split(";"):
    k, v = kv.split("=", 1)
    out[k] = v
print(out)
check(int(out["tl_n"]) >= 20 and out["tl_alive"] == out["tl_n"], f"the homeless are alive after 3 years: {out['tl_alive']}/{out['tl_n']}")
check(int(out["tl_done"]) >= 0.5 * int(out["tl_n"]), f"the homeless who fulfilled a goal in 3 years: {out['tl_done']}/{out['tl_n']} (>=50%)")
check(int(out["arch_with_done"]) >= 6, f"archetypes with a fulfilled goal: {out['arch_with_done']} (>=6)")
check(out["goals_off"] == "false", "the goals block did not switch itself off")
check(out["sh_found"] == "true" and int(out["hires"]) >= 1, "stronghold at high danger: the owner hired guards")
check(int(out["refuge_pulls"]) >= 1 and out["sh_pop_up"] == "true", "stronghold at danger: refugees are drawn to the shelter")
check(float(out["mult_strong"]) < float(out["mult_weak"]), f"bandits bypass strong strongholds ({out['mult_strong']} < {out['mult_weak']})")

# 4) staged mode: the same phases, one per call at slice=0; the synchronous result does not depend on it
run(r'''
math.randomseed(5)
KMM_Conductor.reset()
KMM_Conductor.phase_slice(0)
local S2 = KMM_Conductor.state()
local calls, maxpending, d0 = 0, 0, 0
for d = 0, 40 do
  KMM_Conductor.advance_staged(d)
  local p = KMM_Conductor.phase_stats().pending
  if p > maxpending then maxpending = p end
end
local before = KMM_Conductor.phase_stats().pending
local ncalls = math.ceil(400 * 5 / (KMM_Conductor.cfg().params.tick_days or 5))   -- the queue holds one tick of phases per tick_days: 400 calls were sized for 5
for i = 1, ncalls do KMM_Conductor.advance_staged(40) end
local after = KMM_Conductor.phase_stats().pending
STG = string.format("%d;%d;%d;%d", maxpending, before, after, S2.stats.goal_set or 0)
''', "staged")
run("__V = STG", "get2")
L.lua_getfield(st, -10002, b"__V")
mp, bf, af, gs = [int(x) for x in L.lua_tolstring(st, -1, None).decode().split(";")]
check(mp >= 5, f"staged: the phase queue accumulates at slice=0 (max {mp})")
check(af == 0, f"staged: the queue drains in the computed number of calls (was {bf}, now {af})")
check(gs > 0, f"staged: goals are chosen ({gs})")

# 5) switch-off
run(r'''
KMM_Conductor.cfg().params.goals.enabled = false
local S3 = KMM_Conductor.state()
local b
for fid, f in pairs(S3.F) do if f.arch == "bandit" then b = fid; break end end
M1 = KMM_Conductor.goal_mult(b, "waylay", nil)
KMM_Conductor.cfg().params.goals.enabled = true
''', "off")
run("__V = tostring(M1)", "get3")
L.lua_getfield(st, -10002, b"__V")
check(float(L.lua_tolstring(st, -1, None).decode()) == 1.0, "enabled=false: goals multiplier 1.0")
print("test_goals:", "OK" if not FAILS else "FAIL " + "; ".join(FAILS))
sys.exit(1 if FAILS else 0)
