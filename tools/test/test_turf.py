"""Offline test of turf and market wars (docs/decisions/0013 stage 8).
Data (tools/streams/turf.py): nothing missing, fixed sids in 804000-804999, copies keep their faction and carry one reserved
state plus their gates, the crew dialogues name only a rival, the biome cap holds, two runs give the same bytes, the switch
works. Runtime (KC.TF with the real conductor and stock model, engine stubs): wars start rarely and one at a time, the
conductor's raid decides them, town neighbours never turn into open enemies, the reserved states follow the records, the
town's drug supply and price mark move, a vanished seller is replaced. Nothing here says the engine calls work in game.
python -I -X utf8 tools/test/test_turf.py -> OK, exit code 1 on failure."""
import copy
import glob
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import kmod  # noqa: E402
import synergy as SY  # noqa: E402
import living  # noqa: E402
import frontline  # noqa: E402
import gang_fates  # noqa: E402
import turf  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402
import lua_harness as _lh  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def data_part(tmp):
    R = json.load(open(turf.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()

    def run(rules):
        s, syn = TG.base_stream(ctx, tmp)
        gang_fates.apply(ctx, s, syn, write=False)
        before = set(s.mb.items)
        d = turf.apply(ctx, s, syn, R=rules, out=os.path.join(tmp, "turf.json"))
        return s, d, {k: s.mb.items[k] for k in set(s.mb.items) - before}

    s, d, new = run(R)
    _, d2, new2 = run(R)
    check(d == d2 and sorted(new) == sorted(new2), "two runs differ")
    check(all(new[k].refs == new2[k].refs and new[k].values == new2[k].values for k in new if k in new2), "records differ between runs")
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("turf_")}
    print("report:", json.dumps(rep))
    check(not [k for k in rep if k.endswith(("missing", "skipped"))], "a gang or market was left out")
    check(len(d["markets"]) == len(R["markets"]), "every market is built")
    fixed = [k for k in new if 804000 <= int(k.split("-")[0]) <= 804999 or 808000 <= int(k.split("-")[0]) <= 808999]
    changed_old = [k for k in new if k not in fixed and k not in ctx.M]
    check(len(fixed) >= 40 and not changed_old, f"new records have fixed sids ({len(fixed)}; others {changed_old[:3]})")
    squads = [new[k] for k in fixed if new[k].type_name == "SQUAD_TEMPLATE"]
    states = {k for k in fixed if new[k].type_name == "WORLD_EVENT_STATE"}
    for q in squads:
        ws = [(r.target, r.v0) for r in SY._live(q.refs.get("world state", []))]
        check(sum(1 for t, v in ws if t in states and v == 1) == 1, f"{q.name}: exactly one turf state")
        check(any(t not in states for t, v in ws), f"{q.name}: gated by its boss or fate")
        check(len(SY._live(q.refs.get("faction", []))) == 1, f"{q.name}: one faction")
        check(not [r for c in ("squad", "leader") for r in SY._live(q.refs.get(c, []))
                   if r.target in ctx.M and ctx.M[r.target].values.get("unique")], f"{q.name}: no named character")
    for k in fixed:
        it = new[k]
        if it.type_name == "DIALOGUE" and it.values.get("tag") == "KMM_Turf":
            mine, other = it.refs["my faction"][0].target, it.refs["target faction"][0].target
            check(mine != other and len(it.refs["world state"]) == 2, f"{it.name}: rival only, both at war")
    toll_part(R, ctx, new, fixed, s)
    where = frontline.biomes(living._Ctx(ctx, s, None))
    check(all(b in where for m in R["markets"] for b in m["crew_weight"]), "biomes exist")
    off, d_off, new_off = run(dict(R, enabled=False))
    check(d_off is None and not new_off, "switched off: no record")
    check(json.load(open(os.path.join(tmp, "turf.json"), encoding="utf-8"))["enabled"] is False, "switched off: runtime data off")
    bad = copy.deepcopy(R)
    bad["markets"][0]["crew_weight"]["Flats Lagoon"] = 50
    try:
        run(bad)
        check(False, "the cap does not hold")
    except RuntimeError as e:
        check("cap" in str(e), "cap error: " + str(e))
    run(R)
    return json.load(open(os.path.join(tmp, "turf.json"), encoding="utf-8"))


def toll_part(R, ctx, new, fixed, s):
    """Ground toll and road runners (rules/turf.json toll, road_weight): fixed sids 808000-808999, gated crews, dialogue conditions."""
    T = R["toll"]
    sq = [new[k] for k in fixed if new[k].type_name == "SQUAD_TEMPLATE" and k.startswith("808")]
    check(len(sq) == sum(len(m["gangs"]) for m in R["markets"]), "one toll crew per gang and market")
    states = {k for k in new if new[k].type_name == "WORLD_EVENT_STATE"}
    for q in sq:
        ws = {r.target: r.v0 for r in SY._live(q.refs.get("world state", []))}
        check(sum(1 for t_, v in ws.items() if t_ in states and v == 1) == 1, f"{q.name}: gated by one holds state")
        check(not q.values.get("is trader"), f"{q.name}: a crew, not a shop")
    ds = [new[k] for k in fixed if new[k].type_name == "DIALOGUE" and new[k].values.get("tag") == "KMM_Toll"]
    check(len(ds) >= 3 * len(T["items"]) * len(sq), "toll dialogues made, a set per drug")
    for item in T["items"]:
        check(sum(1 for d in ds if any(r.target == item for r in d.refs["target has item"])) >= 3 * len(sq), f"{item}: a toll set per gang")
    acts = {a.sid: a for a in new.values() if a.type_name == "DIALOG_ACTION"}
    for d in ds:
        names = {(acts[r.target].values.get("condition name"), acts[r.target].values.get("who"), r.v0, acts[r.target].values.get("compare by"))
                 for r in d.refs["conditions"]}
        check((31, 0, 0, 0) in names, f"{d.name}: never in a town")
        check(len(d.refs["target has item"]) == 1 and d.refs["target has item"][0].target in T["items"], f"{d.name}: needs one toll item")
        check(len(d.refs["my faction"]) == 1, f"{d.name}: one faction")
        if " stop the " in d.name:
            check((36, 1, 1, 0) in names and (24, 1, 0, 0) in names, f"{d.name}: player target, allies pass")
    lines = {k: new[k] for k in fixed if new[k].type_name == "DIALOGUE_LINE"}
    pays = [l for l in lines.values() if l.refs.get("effects") and any(r.target == "%d-KMM_Fix.mod" % (T["sid_base"] + 919) for r in l.refs["effects"])]
    check(sorted(r.v0 for l in pays for r in l.refs["effects"] if r.target == "%d-KMM_Fix.mod" % (T["sid_base"] + 919)) == sorted(T["tiers"] * len(sq)), "one pay reply per tier and toll crew")
    check(all(any(new[r.target].values.get("action name") == 1200 for r in l.refs["effects"] if r.target in new) for l in pays) and not any(l.refs.get("run lua script") for l in pays), "every toll payment credits its gang")
    check(all(l.refs.get("give item") for l in pays), "the toll reaches the crew as money items")
    check(all("  " not in x for l in lines.values() for k2, x in l.values.items() if k2.startswith("text")), "texts clean")
    # item 20: one inert pause state per toll-taking gang at its fixed sid; the toll to the player waits on it, NPC and rival talk does not
    pz = {g["faction"]: turf.pause_sid(g["faction"], R) for g in R["gangs"].values()}
    check(T.get("pause_gate") and all(p in new and new[p].type_name == "WORLD_EVENT_STATE" and new[p].name.startswith("KMM pause: ")
                                      and any(r.target == f for r in new[p].refs.get("player ally", []))
                                      and any(r.target == f for r in new[p].refs.get("player enemy", [])) for f, p in pz.items()),
          "pause states: one inert state per gang")
    for d in ds:
        ws = [(r.target, r.v0) for r in d.refs.get("world state", [])]
        if " stop the " in d.name:
            check(ws == [(pz[d.refs["my faction"][0].target], 0)], f"{d.name}: the toll waits on its gang's pause")
        else:
            check(not ws, f"{d.name}: NPC and rival talk ignore the pause")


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


TEST = r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
WS = {}
KMM_Native = { ws_set = function(sid, v) if not tostring(sid):match("%-KMM_Fix%.mod$") then return false end; WS[sid] = v; return true end,
               ws_get = function(sid) return WS[sid] end }
local C = KMM_Conductor
local KC = DBG_KC
C.reset()
C.state()
KC.TF.D = DATA
local S = KC.S
local P = DATA.params
local function open_states(m)
  local h, f = 0, 0
  for _, g in ipairs(m.gangs) do if WS[g.holds] then h = h + 1 end; if WS[g.fights] then f = f + 1 end end
  return h, f
end
local function restore() for _, F in pairs(S.F) do F.alive = true; F.strength = F.strength0 or F.strength end end

-- before the first day: holders from the data, no war
KC.DAY = 1; KC.TF.step()
check(S.turf.m.lagoon.holder == DATA.markets[1].holder and S.turf.m.shark.holder == DATA.markets[2].holder, "first holders")
local h, f = open_states(DATA.markets[1])
check(h == 1 and f == 0 and WS[DATA.markets[1].gangs[1].holds] == true, "the holder's runners only")

-- two years of world steps
local wars, ended, clashes, together, last_start, min_gap, hostile = 0, 0, 0, 0, nil, 1e9, {}
local before = {}
for _, m in ipairs(DATA.markets) do for _, a in ipairs(m.gangs) do for _, b in ipairs(m.gangs) do
  if a ~= b then before[a.faction .. "|" .. b.faction] = KC.rel(a.faction, b.faction) end end end end
local seen_event = (S.next_id or 1)
for day = 10, 730, 5 do
  KC.DAY = day
  local was = {}
  for k, r in pairs(S.turf.m) do was[k] = r.war and r.war.since or false end
  KC.TF.income(); KC.TF.step()
  local running = 0
  for _, m in ipairs(DATA.markets) do
    local r = S.turf.m[m.key]
    local oh, of = open_states(m)
    if r.war then
      running = running + 1
      check(oh == 0 and of == 2, "war: two crews, no runners (" .. oh .. "," .. of .. ")")
      if was[m.key] ~= r.war.since then
        wars = wars + 1
        if last_start and day - last_start < min_gap then min_gap = day - last_start end
        last_start = day
        check(KC.TF.seller(m.town) == "war", "no deals during a war")
      end
    else
      check(of == 0 and oh <= 1, "peace: no crews")
      if was[m.key] then ended = ended + 1 end
    end
  end
  if running > 1 then together = together + 1 end
  for k, v in pairs(before) do
    local a, b = k:match("^(.-)|(.*)$")
    if v > P.rel_floor and KC.rel(a, b) < P.rel_floor then hostile[k] = true; DBG = (DBG or "") .. day .. " " .. k .. " " .. v .. "->" .. KC.rel(a, b) .. "; " end
    if KC.rel(a, b) < P.rel_floor then KC.set_rel(a, b, P.rel_floor) end   -- other loops are not under test
  end
  if day % 100 == 10 then restore() end
end
clashes = S.stats.turf_clashes or 0
check(together == 0, "one war in the world at a time: " .. together)
check(wars >= 3 and wars <= 24, "sensible number of wars in two years: " .. wars)
check(min_gap >= P.world_gap_days, "gap between wars: " .. min_gap)
check(ended >= wars - 1 and clashes >= ended, "wars end through clashes: " .. ended .. "/" .. wars .. ", clashes " .. clashes)
local news = 0
for _, e in ipairs(S.events) do if e.type == "turf_war" or e.type == "turf_won" then news = news + 1; check(e.town_sid ~= nil and e.text ~= nil, "news has a town and a text") end end
check(news <= 2 * wars + 6, "at most two lines a war: " .. news)
check(next(hostile) == nil, "the clash drove town neighbours into open war " .. tostring(DBG))

-- a seller that is gone is replaced
restore()
local r = S.turf.m.lagoon
r.war = nil; r.holder = DATA.markets[1].gangs[1].faction
S.F[r.holder].alive = false
KC.DAY = 800; S.turf.next_war = 1e9; KC.TF.step()
check(r.holder ~= DATA.markets[1].gangs[1].faction and r.holder ~= nil, "the market passes on")
check(KC.TF.seller(DATA.markets[1].town) == r.holder, "the black market sells for the holder")
-- a load clears the overrides, the records put them back
WS = {}; KC.TF.last = nil; KC.TF.tick()
local oh = open_states(DATA.markets[1])
check(oh == 1, "states come back after a load")
KMM_Native = nil; KC.TF.step()

-- the stock model: a war takes part of the town's hashish and marks the price, a holder restocks the town
local M = STOCK
local town = DATA.markets[1].town
check(M.turf_at({ turf = S.turf }, town) == r and M.turf_at({ turf = S.turf }, "nowhere") == nil, "turf record of a town")
local function run_days(rec, days, war_news)
  local saved = S.turf.m.lagoon
  S.turf.m.lagoon = rec
  S.events, S.next_id = {}, 1
  local st = M.init({}, S, KC.CFG)
  st.towns[town].q.drugs = M.T(st, st.towns[town], "drugs")
  if war_news then KC.DAY = 900; KC.emit({ type = "turf_war", a = r.holder, b = r.holder, town_sid = town, days = 12, text = "x" }) end
  for d = 900, 899 + days do M.day(st, S, d, function() end) end
  S.turf.m.lagoon = saved
  return st
end
local quiet = run_days({ town = town }, 5)
local held = run_days({ town = town, holder = r.holder }, 5)
local war = run_days({ town = town, holder = r.holder, war = { a = "x", b = "y" } }, 5, true)
local q, k, w = quiet.towns[town].q.drugs, held.towns[town].q.drugs, war.towns[town].q.drugs
check(k > q and w < q, string.format("supply: war %.1f < no seller %.1f < held %.1f", w, q, k))
check(type(war.towns[town].short) == "table" and war.towns[town].short.drugs >= 912, "the war marks the price")
check(held.towns[town].short == nil, "no mark in peace")
KC.emit({ type = "turf_won", a = "x", b = "y", town_sid = town, text = "x" }); M.day(war, S, 906, function() end)
check(war.towns[town].short == nil, "the road opens again: the mark is gone")

RESULT = #FAILS == 0 and ("OK " .. N .. " wars " .. wars .. " clashes " .. clashes .. " news " .. news) or ("FAIL: " .. table.concat(FAILS, "; ", 1, math.min(#FAILS, 12)))
'''


def runtime_part(tmp, data):
    B = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "init")
    L, st = _lh.open_lua()
    run = _lh.runner(L, st)
    run(_lh.stubs(tmp.replace("\\", "/")), "stubs")
    run("math.randomseed(20261129)", "seed")
    for path in sorted(glob.glob(os.path.join(B, "KMM_Conductor*.lua"))):
        run(open(path, encoding="utf-8").read(), os.path.basename(path))
    run("DBG_KC = KMM_C_INT", "namespace")
    model = open(os.path.join(ROOT, "build", "KMM_Stock", "scripts", "kmm_stock_model.lua"), encoding="utf-8").read()
    run("STOCK = (function()\n%s\nend)()" % model, "stock model")
    run("DATA = " + lua(data), "data")
    run(TEST, "test")
    L.lua_getfield(st, -10002, b"RESULT")
    r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
    print(r)
    check(r.startswith("OK"), "runtime")


def main():
    tmp = tempfile.mkdtemp(prefix="kmm_turf_")
    data = data_part(tmp)
    runtime_part(tmp, data)
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
