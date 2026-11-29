"""Offline test of KMM_GangFate (docs/decisions/0014) with the real conductor files and engine stubs: the world state scripts
reach the module, the fall makes a record, each fate opens exactly its reserved states, successors run out, a freed chief
takes the gang back, a vanished gang stays vanished, states come back after a load, and the conductor starts no organised
raid for a gang without a chief. Engine stubs only: nothing here says the engine calls work in game.
python -I -X utf8 tools/test/test_gang_fate_runtime.py -> OK, exit code 1 on failure."""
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
WS_DIR = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "worldstate")
TMP = tempfile.mkdtemp(prefix="kmm_gangfate_").replace("\\", "/")
R = json.load(open(os.path.join(ROOT, "rules", "gang_fates.json"), encoding="utf-8"))


def lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "{" + ",".join(lua(x) for x in v) + "}"
    return "{" + ",".join("[%s]=%s" % (json.dumps(k), lua(x)) for k, x in v.items()) + "}"


def gang(n, name, host, heirs=2):
    keys = ("down", "free", "led", "gone", "starving", "slaughtered", "splinter", "joined", "second")
    g = {k: f"{n}{i:02d}-KMM_Fix.mod" for i, k in enumerate(keys)}
    g.update({"name": name, "heirs": [{"down": f"{n}{20 + k}-KMM_Fix.mod", "name": f"{name} heir {k + 1}"} for k in range(heirs)],
              "starving_ok": True, "splinter_ok": True, "slaughter_ok": True, "host": host})
    return g


A, H = "200-gamedata.base", "42257-rebirth.mod"
DATA = {"enabled": True, "params": R["runtime"], "gangs": {A: gang(81, "Dust Bandits", H), H: gang(82, "Berserkers", "")}}

TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
WS = {}; SETS = 0
local NATIVE = { ws_set = function(sid, v) if not tostring(sid):match("%-KMM_Fix%.mod$") then return false end; WS[sid] = v; SETS = SETS + 1; return true end,
                 ws_get = function(sid) return WS[sid] end,
                 getFactionForce = function() return { squads = 5, dead_squads = 5 } end }
KMM_Native = NATIVE
local C, G = KMM_Conductor, KMM_GangFate
C.reset()
G.cfg.log = "TMPDIR/gang.log"; G.cfg.silent_after = 0
G._set_data(DATA)
local g, h = DATA.gangs[A], DATA.gangs[H]
local day = 10
local function open_of(x)
  local out = {}
  for _, k in ipairs({ "led", "gone", "starving", "slaughtered", "splinter", "joined", "second" }) do if WS[x[k]] == true then out[#out + 1] = k end end
  return table.concat(out, ",")
end
local function tell(script, sid) currentWorldEventState = { stringID = sid }; script(); currentWorldEventState = nil end
local function events(t) local n = 0; for _, e in ipairs(C.state().events) do if e.type == t then n = n + 1 end end; return n end

-- silence: nothing happens
G._tick(); G.step(day)
check(G.fate(A) == "ruled" and not G.quiet(A) and SETS == 0, "silent bridge: vanilla")
local f = io.open("TMPDIR/gang.log", "r"); local txt = f and f:read("*a") or ""; if f then f:close() end
check(txt:find("scripts silent", 1, true) ~= nil, "the silence is reported")
-- living chiefs report themselves after a load
tell(WS_on, g.free); G.step(day)
check(G.fate(A) == "ruled" and SETS == 0, "a free chief changes nothing")
-- the fall
tell(WS_on, g.down); G.step(day); G.sync()
check(G.fate(A) == "headless" and G.quiet(A) and not G.gone(A), "headless after the fall")
check(open_of(g) == "" and SETS == 0, "headless opens nothing: " .. open_of(g))
check(G.refuses(A, true) and not G.refuses(A, false) and not G.refuses(H, true), "refusals of a leaderless gang")
check(events("gang_headless") == 1, "one chronicle line")
G.step(day + 1)
check(G.fate(A) == "headless" and G.stats.rolls == 0, "no roll before the first days")

-- conductor: no organised raid without a chief
local S = C.state()
local war = { raid = true, capture = true, capture_free = true, raid_surplus = true, waylay = true, raid_base = true, base_raid = true }
local wars = 0
for i = 1, 300 do local a = C.choose(A); if war[a] then wars = wars + 1 end end
check(wars == 0, "the conductor chose war for a leaderless gang: " .. wars)
local raids, last = S.stats.raids, S.F[A].last_war
C._act(A, "raid", H)
check(S.stats.raids == raids and S.F[A].last_war == last, "act raid is refused")
check(KMM_Siege.begin(A, H, nil, day) == false, "no siege")

-- each fate opens exactly its states
local base = DATA.params.base
local function force(name, from)
  from = from or "headless"
  local x = G.slot(); x.g[A] = { st = from, since = day, next = day }
  local saved = base[from]
  base[from] = { [name] = 1 }
  G.step(day); base[from] = saved
  G.sync()
  return G.fate(A)
end
local want = { starving = "starving", splinter = "splinter", extinct = "gone", slaughtered = "gone,slaughtered", joined = "gone,joined" }
for _, name in ipairs({ "starving", "splinter", "extinct", "slaughtered", "joined" }) do
  S.F[A].alive = true; S.F[A].strength = 80
  check(force(name) == name, "forced " .. name .. ": " .. G.fate(A))
  check(open_of(g) == want[name], name .. " opens " .. open_of(g))
  local vanished = name == "extinct" or name == "slaughtered" or name == "joined"
  check(G.gone(A) == vanished and G.quiet(A), name .. " gone/quiet")
  check(S.F[A].alive == (not vanished) and S.F[A].strength < 80, name .. " in the model")
  check(events("gang_" .. name) >= 1, name .. " is told")
end
-- vanished for good, even with the chief free again
S.F[A].alive = true
force("extinct")
tell(WS_off, g.down); G.step(day + 100)
check(G.fate(A) == "extinct" and G.refuses(A, false), "a vanished gang stays vanished")

-- successors: two, then no more
S.F[A].alive = true; S.F[A].strength = 20
G.slot().used = {}
tell(WS_on, g.down)
check(force("revived") == "revived", "revived")
check(open_of(g) == "led" and not G.quiet(A) and not G.refuses(A, true), "first successor: raids return (" .. open_of(g) .. ")")
check(S.F[A].strength >= 0.6 * S.F[A].strength0 - 1e-6, "a new chief gathers men")
tell(WS_on, g.heirs[2].down); G.step(day); check(G.fate(A) == "revived", "another heir's death changes nothing")
tell(WS_on, g.heirs[1].down); G.step(day); G.sync()
check(G.fate(A) == "headless" and open_of(g) == "" and G.quiet(A), "the successor fell: headless")
G.slot().g[A].next = day
local saved = base.headless; base.headless = { revived = 1 }; G.step(day); base.headless = saved; G.sync()
check(G.fate(A) == "revived" and open_of(g) == "led,second", "second successor: " .. open_of(g))
tell(WS_on, g.heirs[2].down); G.step(day)
local x = G.slot()
local offered = false
for _, e in ipairs(G.weights(A, x.g[A], { s = 0.5, f = 0.5, m = 0.5, e = 0.5 })) do if e[1] == "revived" then offered = true end end
check(G.fate(A) == "headless" and not offered, "no third successor")

-- the old chief walks free: the gang is his again
force("starving")
tell(WS_off, g.down); G.step(day)
check(G.fate(A) == "ruled" and open_of(g) == "" and not G.quiet(A), "restored: " .. G.fate(A) .. " " .. open_of(g))

tell(WS_on, g.down)
-- middle gang, first roll: the odds of docs/decisions/0014
x = G.slot(); x.used = {}
local w, total = {}, 0
for _, e in ipairs(G.weights(A, { st = "headless" }, { s = 0.5, f = 0.5, m = 0.5, e = 0.5 })) do w[e[1]] = e[2]; total = total + e[2] end
local odds = {}
for _, key in ipairs({ "stay", "revived", "starving", "splinter", "joined", "extinct", "slaughtered" }) do odds[#odds + 1] = string.format("%d", math.floor(100 * (w[key] or 0) / total + 0.5)) end
check(table.concat(odds, " ") == "25 24 12 15 9 6 7", "odds " .. table.concat(odds, " "))
local weak, strong = { s = 0.1, f = 0.1, m = 0.1, e = 0.9 }, { s = 0.9, f = 0.9, m = 0.9, e = 0.1 }
local function share(k, name) local t, v = 0, 0; for _, e in ipairs(G.weights(A, { st = "headless" }, k)) do t = t + e[2]; if e[1] == name then v = e[2] end end return v / t end
check(share(strong, "revived") > share(weak, "revived") and share(weak, "starving") > share(strong, "starving")
      and share(weak, "slaughtered") > share(strong, "slaughtered") and share(weak, "extinct") > share(strong, "extinct"), "odds follow the gang")
local k = G.factors(A)
check(k.s >= 0 and k.s <= 1 and k.f >= 0 and k.f <= 1 and k.m >= 0 and k.m <= 1 and k.e >= 0 and k.e <= 1, "factors in 0..1")

-- joiners: no host without a chief; they go down with a host that vanishes
x.g[H] = { st = "headless", since = day, next = day + 1000 }
local can = false
for _, e in ipairs(G.weights(A, { st = "headless" }, k)) do if e[1] == "joined" then can = true end end
check(not can, "nobody joins a leaderless host")
x.g[H] = nil; S.F[A].alive = true
force("joined")
G.slot().g[H] = { st = "extinct", since = day, next = day }
G.step(day); G.sync()
check(G.fate(A) == "extinct" and open_of(g) == "gone", "joiners go down with the host: " .. G.fate(A))
G.slot().g[H] = nil

-- many long runs stay consistent
local good = { headless = "", starving = "starving", splinter = "splinter", extinct = "gone", slaughtered = "gone,slaughtered", joined = "gone,joined" }
local seen = {}
for i = 1, 150 do
  local y = G.slot(); y.g[A] = nil; y.used = {}; S.F[A].alive = true; S.F[A].strength = 60; S.events = {}
  G.reset_world(); tell(WS_on, g.down)
  for d = day, day + 300, 5 do G.step(d) end
  G.sync()
  local fate = G.fate(A)
  seen[fate] = true
  local o = open_of(g)
  if fate == "revived" then check(o == "led" or o == "led,second", "long run revived " .. o) else check(good[fate] == o, "long run " .. fate .. " " .. o) end
end
check(seen.revived and (seen.extinct or seen.slaughtered or seen.joined), "long runs reach both a revival and an end")

-- a load: overrides are gone, the records are not
G.reset_world(); S.F[A].alive = true; force("splinter")
WS = {}; G.reset_world(); G._tick(); G._tick()
check(open_of(g) == "splinter", "states set again after a load: " .. open_of(g))
local ser = C.serialize()
check(type(ser) == "string" and ser:find("gangfate", 1, true) ~= nil, "the record is in the conductor save")
-- no plugin: no error, the record stays
KMM_Native = nil
G._tick(); G.sync()
check(not G.disabled() and G.fate(A) == "splinter", "without the plugin")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''

L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261129)", "seed")
for path in sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))):
    run(open(path, encoding="utf-8").read(), os.path.basename(path))
for name in ("KMM_Siege.lua", "KMM_GangFate.lua"):
    run(open(os.path.join(B, name), encoding="utf-8").read(), name)
for tag in ("on", "off"):
    body = open(os.path.join(WS_DIR, f"kmm_gang_{tag}.lua"), encoding="utf-8").read()
    run("WS_%s = function()\n%s\nend" % (tag, body), tag)
run("DATA = " + lua(DATA) + "\nA, H = %s, %s" % (json.dumps(A), json.dumps(H)), "data")
run(TEST.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
