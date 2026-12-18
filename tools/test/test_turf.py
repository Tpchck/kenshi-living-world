"""Offline test of turf and market wars (docs/decisions/0013 stage 8).
Data (tools/streams/turf.py): nothing missing, fixed sids in 804000-804999, copies keep their faction and carry one reserved
state plus their gates, the crew dialogues name only a rival, the biome cap holds, two runs give the same bytes, the switch
works.
python -I -X utf8 tools/test/test_turf.py -> OK, exit code 1 on failure."""
import copy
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


def main():
    tmp = tempfile.mkdtemp(prefix="kmm_turf_")
    data_part(tmp)
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
