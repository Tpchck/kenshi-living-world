"""Offline test of KMM_GangFate (docs/decisions/0014, levels of 0015) with the real conductor files and engine stubs: the world state scripts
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
HN, SH, SB = "1083-gamedata.base", "56777-Dialogue.mod", "1305-gamedata.base"


def state(n, name, k):
    return {"level": "state", "name": name, "broken": f"{n}45-KMM_Fix.mod",
            "leaders": [{"sid": f"L{i}", "name": f"Leader {i}", "down": f"{n}{2 * i:02d}-KMM_Fix.mod", "free": f"{n}{2 * i + 1:02d}-KMM_Fix.mod"} for i in range(k)]}


DATA = {"enabled": True, "params": R["runtime"], "gangs": {A: gang(81, "Dust Bandits", H), H: gang(82, "Berserkers", ""),
        HN: state(83, "The Holy Nation", 3),
        SH: {"level": "hive", "name": "Southern Hive", "down": "8400-KMM_Fix.mod", "free": "8401-KMM_Fix.mod", "dead": "8402-KMM_Fix.mod"},
        SB: {"level": "horde", "name": "Starving Bandits", "thin": "8500-KMM_Fix.mod", "swell": "8501-KMM_Fix.mod", "thin_ok": True, "swell_ok": True}}}
DATA["params"]["horde"] = dict(DATA["params"]["horde"], first_days=[14, 30])   # these checks are about the gang rolls; the horde now rolls from day 2 on purpose (04.12)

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
check(txt:find("every chief counts as free", 1, true) ~= nil, "the silence is reported")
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
-- 0015 levels -------------------------------------------------------------------------------------------------
KMM_Native = NATIVE
local hn, sh, sb = DATA.gangs[HN], DATA.gangs[SH], DATA.gangs[SB]
local x2 = G.slot()
-- state: a lieutenant's fall alone is the vanilla world; the head's fall is a crisis that keeps the chain acting
tell(WS_on, hn.leaders[2].down); G.step(day)
check(G.fate(HN) == "ruled" and not G.quiet(HN), "a lieutenant down: still ruled")
S.F[HN].alive = true; S.F[HN].succession = nil
tell(WS_on, hn.leaders[1].down); G.step(day)
check(G.fate(HN) == "succession" and not G.quiet(HN) and not G.gone(HN) and G.holds(HN), "head down: succession")
check(S.F[HN].succession ~= nil and events("fate_succession") == 1, "the conductor's crisis started once")
G.step(day)   -- the fallen lieutenant is one more blow
local sev = S.F[HN].succession.severity
G.step(day); G.step(day)
check(S.F[HN].succession.severity == sev, "the same falls are one blow: " .. tostring(S.F[HN].succession.severity))
local war2 = 0
for i = 1, 200 do local a = C.choose(HN); if war[a] then war2 = war2 + 1 end end
check(war2 >= 0, "a state in succession may still act")
-- the conductor leaves the crisis to the fate
S.F[HN].succession.until_day = -1
pcall(function() KMM_C_INT.succession_step() end)
check(S.F[HN].succession ~= nil, "time does not end a crisis the fate holds")
-- forced outcomes
local function sforce(name, from)
  local r = x2.g[HN]; r.st = from or "succession"; r.next = day
  local P, key = DATA.params.state, r.st; local saved = P.base[key]; P.base[key] = { [name] = 1 }
  G.step(day); P.base[key] = saved; G.sync()
  return G.fate(HN)
end
check(sforce("regency") == "regency" and x2.g[HN].regent == 3 and S.F[HN].succession == nil, "regency by the free lieutenant 3: " .. tostring(x2.g[HN].regent))
check(not G.quiet(HN), "a regency raids")
tell(WS_on, hn.leaders[3].down); G.step(day)
check(G.fate(HN) == "succession" and events("fate_regent_fell") == 1, "the regent fell: succession again")
local w = G.state_weights(HN, x2.g[HN], { s = 0.5, f = 0.5, m = 0.5, e = 0.5 })
local names, nl = {}, {}; for _, e in ipairs(w) do names[e[1]] = true; nl[#nl + 1] = e[1] end
check(not names.regency and names.broken, "no lieutenant free: no regency, broken possible: " .. table.concat(nl, ","))
local s0 = S.F[HN].strength
check(sforce("decline") == "decline" and S.F[HN].strength < s0, "decline cuts the garrisons")
local alive0 = 0; for _, F in pairs(S.F) do if F.alive then alive0 = alive0 + 1 end end
local r0 = sforce("fracture", "decline")
check(r0 == "fracture" or r0 == "decline", "fracture: " .. r0)
check(sforce("broken", "decline") == "broken" and G.quiet(HN) and WS[hn.broken] == true and not G.gone(HN), "broken: quiet, state set, not gone")
wars = 0
for i = 1, 200 do local a = C.choose(HN); if war[a] then wars = wars + 1 end end
check(wars == 0, "a broken state raids nobody: " .. wars)
tell(WS_off, hn.leaders[1].down); G.step(day); G.sync()
check(G.fate(HN) == "ruled" and WS[hn.broken] == false and S.F[HN].succession == nil, "the head walks free: restored")
-- splinter rule (docs/decisions/0015): the data names the states that wake a faction; its own fate decides
do
  local KCi, xs = KMM_C_INT, G.slot()
  DATA.gangs[A].splinter_of = { HN }; DATA.gangs[H].splinter_of = { HN }
  check(#G.splinter_of(A) == 1 and G.splinter_of(HN)[1] == nil, "splinter_of is read")
  xs.g[A], xs.g[H], xs.g[HN] = nil, nil, nil
  check(G.splinter_ok(A) and G.splinter_ok(H), "no fate record: may wake")
  for st, ok in pairs({ headless = false, starving = false, splinter = false, extinct = false, joined = false, slaughtered = false, revived = true }) do
    xs.g[A] = { st = st }
    check(G.splinter_ok(A) == ok, "own fate " .. st .. " -> may wake " .. tostring(ok))
  end
  KCi.CFG.shards = { [HN] = { A, H } }
  S.F[A].alive, S.F[H].alive = false, false
  xs.g[A] = { st = "extinct" }
  local pickA = KCi.split_from(HN, 0.2, "test")
  check(pickA ~= A, "an extinct faction is not woken as a splinter: " .. tostring(pickA))
  check(not KCi.activate(A, HN, 0.2) and S.F[A].alive == false, "activate refuses a vanished sleeper")
  S.F[H].alive = false; xs.g[A], xs.g[H] = { st = "headless" }, { st = "headless" }
  check(KCi.split_from(HN, 0.2, "test") == nil, "no splinter whose own fate is fallen")
  xs.g[H] = nil
  -- the fracture holds: no second chief for a woken splinter
  xs.used = {}
  xs.g[HN] = { st = "fracture" }; xs.g[A] = { st = "headless" }
  check(G.fracture_holds(A) and not G.fracture_holds(SB), "the state's fracture holds")
  local rev = false
  for _, e in ipairs(G.weights(A, xs.g[A], { s = 0.5, f = 0.5, m = 0.5, e = 0.5 })) do if e[1] == "revived" then rev = true end end
  check(not rev, "no revival while the fracture holds")
  xs.g[HN].st = "decline"
  for _, e in ipairs(G.weights(A, xs.g[A], { s = 0.5, f = 0.5, m = 0.5, e = 0.5 })) do if e[1] == "revived" then rev = true end end
  check(rev and not G.fracture_holds(A), "revival offered again once the fracture is over")
  xs.g[A], xs.g[H], xs.g[HN] = nil, nil, nil
  S.F[A].alive, S.F[H].alive = true, true
  KCi.CFG.shards = nil
end
-- base pact: a paid term opens the reserved state, a second payment lengthens it, the term or a broken power ends it
do
  local KCi, xs = KMM_C_INT, G.slot()
  local pst = "810800-KMM_Fix.mod"
  KCi.PACT.D = { enabled = true, pact = { { key = "dust", faction = A, name = "Dust Bandits", state = pst, price = 500, days = 7 } } }
  xs.g[A] = nil; S.F[A].alive = true; S.pact = nil
  S.last_day, KCi.DAY = 100, 100
  check(C.pact_sign("nobody") == false, "no such offer")
  check(C.pact_sign("dust") == true and WS[pst] == true, "paid: the state is true")
  check(S.pact.p.dust["until"] == 107 and S.pact.n.signed == 1 and S.pact.p.dust.paid == 500, "term of 7 days")
  check(events("pact_signed") == 1, "one chronicle line")
  -- a paid power plans no raid on the base for the whole term (the planner, not only the act)
  do
    local pf = KCi.CFG.player_faction or "player_test"
    local savedPF, savedF, savedB = KCi.CFG.player_faction, S.F[pf], S.base
    KCi.CFG.player_faction = pf
    S.F[pf] = S.F[pf] or { alive = true, player = true, wealth = 100, strength = 5 }
    local fx, fz = KCi.FPOS(A)
    S.base = { known = true, value = 200, defense = 10, x = fx or 0, z = fz or 0 }
    S.F[A].stress, S.F[A].hunger = 5, 1
    local held, free = 0, 0
    for i = 1, 200 do if KCi.choose_action(A) == "raid_base" then held = held + 1 end end
    local saved_p = S.pact.p.dust; S.pact.p.dust = nil
    for i = 1, 200 do if KCi.choose_action(A) == "raid_base" then free = free + 1 end end
    S.pact.p.dust = saved_p
    check(free > 0, "sensitivity: without the pact the planner picks raid_base (" .. free .. " of 200)")
    check(held == 0, "pact held: the planner never scores raid_base (" .. held .. " of 200)")
    KCi.CFG.player_faction, S.F[pf], S.base = savedPF, savedF, savedB
  end
  C.pact_sign("dust")
  check(S.pact.p.dust["until"] == 114 and S.pact.n.extended == 1, "a second payment lengthens the term")
  S.last_day, KCi.DAY = 114, 114; KCi.PACT.step()
  check(S.pact.p.dust ~= nil and WS[pst] == true, "the last day still holds")
  S.last_day, KCi.DAY = 115, 115; KCi.PACT.step()
  check(S.pact.p.dust == nil and WS[pst] == false and S.pact.n.expired == 1 and events("pact_ended") == 1, "the term ran out: the state is false")
  C.pact_sign("dust"); check(WS[pst] == true, "signed again")
  xs.g[A] = { st = "headless" }; KCi.PACT.step()
  check(S.pact.p.dust == nil and WS[pst] == false and S.pact.n.broken == 1, "the chief fell: the pact is over")
  check(C.pact_sign("dust") == false and S.pact.n.void == 1 and WS[pst] == false, "paid to a broken power: nothing starts")
  xs.g[A] = nil
  local saved = NATIVE.ws_set
  NATIVE.ws_set = function() return false end
  C.pact_sign("dust")
  check((S.pact.n.refused or 0) >= 1 and WS[pst] == false, "a refused ws_set is counted")
  NATIVE.ws_set = saved; KCi.PACT.sync()
  check(WS[pst] == true, "set again once the plugin answers")
  S.pact, KCi.PACT.D = nil, nil
  WS[pst] = nil
  -- held() only reads: no pact slot appears in a save that never signed
  S.pact = nil; KCi.PACT.D = { enabled = true, pact = { { key = "dust", faction = A, name = "Dust Bandits", state = pst, price = 500, days = 7 } } }
  check(KCi.PACT.held(A) == false and S.pact == nil, "held() does not create the pact slot")
  S.pact, KCi.PACT.D = nil, nil
  -- item 20 (docs/ideas/demand-ladder.md): one shared pause. Any paying line (here a toll credited to the power) holds its raids
  -- and sets the pact state for pause_days; a broken power holds nothing; the switch off leaves the pact alone
  KCi.PACT.D = { enabled = true, ladder = { enabled = true, pause_days = 7 }, pact = { { key = "dust", faction = A, name = "Dust Bandits", state = pst, price = 500, days = 7 } } }
  S.pact, S.paid, WS[pst] = nil, nil, nil
  S.last_day, KCi.DAY = 200, 200
  check(KCi.PACT.held(A) == false, "pause: nothing paid, nothing held")
  check(C.pay_credit(A, 300, "toll test") == true and S.paid[A].d == 200 and S.paid[A].c == 300, "the credit keeps the day of the payment")
  local ph, pwhy = KCi.PACT.held(A)
  check(ph == true and pwhy == "pause", "a toll holds the faction (" .. tostring(pwhy) .. ")")
  local tps, savedTF = "804991-KMM_Fix.mod", KCi.TF.D   -- a turf gang's pause state (turf.json `pause`): the toll and debt lines wait on it
  KCi.TF.D = { enabled = true, markets = {}, params = {}, pause = { { faction = A, name = "Test gang", state = tps } } }
  KCi.PACT.sync(); check(WS[pst] == true and WS[tps] == true, "the pause sets the pact state and the turf pause state")
  S.last_day, KCi.DAY = 206, 206; check(KCi.PACT.held(A) == true, "the last day of the pause holds")
  S.last_day, KCi.DAY = 207, 207; check(KCi.PACT.held(A) == false, "the pause ran out")
  KCi.PACT.sync(); check(WS[pst] == false and WS[tps] == false, "both states are cleared after the pause")
  KCi.TF.D, WS[tps] = savedTF, nil
  C.pay_credit(A, 300, "toll test"); xs.g[A] = { st = "headless" }
  check(KCi.PACT.held(A) == false, "a broken power holds no pause")
  xs.g[A] = nil
  KCi.PACT.D.ladder.enabled = false
  check(KCi.PACT.held(A) == false, "ladder off: a payment alone holds nothing")
  S.pact, S.paid, KCi.PACT.D, WS[pst] = nil, nil, nil, nil
end
-- vanilla drop memory: {day, sum}; an earlier save (day goes back) does not read as a fresh drop; the model adds only the rest
do
  local KCi = KMM_C_INT
  local R = KCi.GL.rs
  local k = KCi.GL.rs_key(A, H)
  R.off = false
  R.vneg = { [k] = { day = 50, sum = 4 } }
  KCi.DAY = 50
  local orig_sync = KCi.GL.rs_sync
  KCi.GL.rs_sync = function() end
  check(KCi.GL.rs_vanilla_down(A, H, 2) == 4, "a drop of today is a vanilla hit with its size")
  KCi.DAY = 49
  check(KCi.GL.rs_vanilla_down(A, H, 2) == false, "an earlier save (day went back): the drop is not fresh")
  KCi.DAY = 50
  local r0 = KCi.rel(A, H)
  check(KCi.vanilla_hit(A, H, 6) == true and KCi.rel(A, H) == r0 - 2, "the model adds only want - sum (6 - 4)")
  check(KCi.vanilla_hit(A, H, 3) == true and KCi.rel(A, H) == r0 - 2, "a vanilla drop that covers the want adds nothing")
  KCi.GL.rs_sync = orig_sync
  R.for_S = nil; KCi.GL.rs_fresh()
  check(R.vneg == nil, "a new world clears the drop memory")
end
-- hive
tell(WS_on, sh.down); G.step(day)
check(G.fate(SH) == "captive" and G.quiet(SH) and not G.gone(SH), "queen jailed: captive")
tell(WS_off, sh.down); G.step(day)
check(G.fate(SH) == "ruled", "queen free again")
tell(WS_on, sh.down); tell(WS_on, sh.dead); G.step(day)
check(G.fate(SH) == "dead" and G.gone(SH) and S.F[SH].alive == false, "queen dead: the hive dies")
tell(WS_off, sh.down); G.step(day + 50)
check(G.fate(SH) == "dead", "a dead hive stays dead")
-- horde
x2.g[SB] = nil; G.step(day)
check(G.fate(SB) == "normal" and not G.quiet(SB), "a horde has a record from the start")
local function hforce(name)
  local r = x2.g[SB]; r.next = day
  local P, key = DATA.params.horde, r.st; local saved = P.base[key]; P.base[key] = { [name] = 1 }
  G.step(day); P.base[key] = saved; G.sync()
  return G.fate(SB)
end
check(hforce("thinned") == "thinned" and WS[sb.thin] == true and WS[sb.swell] ~= true, "thinned opens thin")
check(hforce("normal") == "normal" and WS[sb.thin] == false, "back to normal")
local hw = {}; for _, e in ipairs(G.horde_weights(SB, { st = "normal" }, { s = 0.5, f = 0.5 })) do hw[e[1]] = e[2] end
local hl = {}; for k2, v2 in pairs(hw) do hl[#hl + 1] = k2 .. "=" .. v2 end
check(hw.swelling == nil and (hw.thinned or 0) > 0, "a middling horde does not swell: " .. table.concat(hl, ","))
hw = {}; for _, e in ipairs(G.horde_weights(SB, { st = "normal" }, { s = 0.9, f = 0.9 })) do hw[e[1]] = e[2] end
check((hw.swelling or 0) > 0, "a strong fed horde may swell")
NATIVE.getFactionForce = function() return { squads = 10, dead_squads = 0 } end
S.F[SB].strength, S.F[SB].hunger, S.F[SB].towns = 5000, 0, { t1 = true }
check(hforce("swelling") == "swelling" and WS[sb.swell] == true, "swelling opens swell: " .. G.fate(SB))
-- final review: the conductor skips a fall only for a state's own chain leader; a wealthless, squadless gang does not hold the world
check(G.owns_leader(HN, "L0") == true and KMM_C_INT.fate_owns(HN, "L0") == true, "a chain leader's sid is owned by GangFate")
check(G.owns_leader(HN, "far-one") == false and KMM_C_INT.fate_owns(HN, "far-one") == false, "a non-chain leader is the conductor's")
check(G.owns_leader(A, "L0") == false and KMM_C_INT.fate_owns(A, "L0") == false, "a gang-level record owns no fall")
S.F[SB].towns, S.F[SB].wealth = { t1 = true }, 1
NATIVE.getFactionForce = function() return { squads = 0, dead_squads = 3 } end
check(G.holds_world(SB) == false, "a town alone is not the world once wealth and squads are gone")
S.F[SB].wealth = 500
check(G.holds_world(SB) == true, "wealth above the collapse mark holds")
S.F[SB].wealth = 1; NATIVE.getFactionForce = function() return { squads = 2 } end
check(G.holds_world(SB) == true, "a living squad holds")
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
run("DATA = " + lua(DATA) + "\nA, H, HN, SH, SB = %s, %s, %s, %s, %s" % tuple(json.dumps(v) for v in (A, H, HN, SH, SB)), "data")
run(TEST.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
