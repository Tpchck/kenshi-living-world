"""Offline test of the living row "frontline" (tools/streams/frontline.py, rules/living.json): nothing missing or skipped,
fixed sids in 797000-797999, copies keep the source's people and faction and carry exactly the listed world states, caps hold
per biome, only homeless spawns are added, two runs give the same bytes, the switches work.
python -I -X utf8 tools/test/test_frontline.py  -> OK, exit code 1 on failure."""
import collections
import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402
import synergy as SY  # noqa: E402
import living  # noqa: E402
import frontline  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def run(ctx, R):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    L = living._Ctx(ctx, s, None)
    frontline.apply(L, R)
    return s, s.mb.build()


def main():
    R = json.load(open(living.RULES, encoding="utf-8"))["frontline"]
    check("frontline" in [r for r, _ in living.ROWS] and R["enabled"], "the row is called and on")
    R = {k: v for k, v in R.items() if k != "liberate"}   # the carrier dialogue has its own test (test_liberate.py)
    ctx = TS.build_ctx()
    s, m = run(ctx, R)
    s2, m2 = run(ctx, R)
    check(kmod.write(m) == kmod.write(m2), "two runs give different output")
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("liv_frontline_")}
    print("report:", json.dumps(rep))
    check(not [k for k in rep if k.endswith(("missing", "skip_cap"))], "a record, biome or entry was left out")

    M = ctx.M
    items = {it.sid: it for it in m.items}
    entries = [(g, e) for g, G in R["groups"].items() for e in G["entries"]]
    made = {f"{R['sid_base'] + e['n']}-KMM_Fix.mod": e for _, e in entries if "n" in e}
    new = {it.sid for it in m.items if it.change == kmod.CHANGE_NEW}
    check(new == set(made), "new records differ from the numbered entries")
    check(all(797000 <= int(x.split("-")[0]) <= 797999 for x in new), "sid out of range")
    sch = fcsdef.load(kmm_build.KENSHI)
    for sid, e in made.items():
        q, src = items.get(sid), M[e["squad"]]
        if q is None:
            continue
        for x in fcsdef.validate(q, sch, resolve=lambda t: items.get(t) or M.get(t))[0]:
            check(False, "schema: " + x)
        for cat in ("faction", "leader", "squad", "squad2", "animals", "AI packages"):
            a, b = ([(r.target, r.v0, r.v1) for r in SY._live(i.refs.get(cat, []))] for i in (q, src))
            check(sorted(a) == sorted(b), f"{sid} {cat} differs from {e['squad']}")
        got = [(r.target, r.v0) for r in SY._live(q.refs.get("world state", []))]
        check(got and got == [tuple(x) for x in e["states"]], f"{sid}: world states {got}")
        check(e["squad"] not in ctx.ghost, f"{sid}: source of a view-only mod")
    where = frontline.biomes(living._Ctx(ctx, kmm_build.Stream("fix", "KMM_Fix", ctx), None))
    total = {sid: t for sid, t in where.values()}
    every = collections.Counter()
    added = collections.defaultdict(collections.Counter)
    group_of = {}
    for g, e in entries:
        group_of[f"{R['sid_base'] + e['n']}-KMM_Fix.mod" if "n" in e else e["squad"]] = g
    for it in m.items:
        if it.sid in new:
            continue
        check(it.type_name == "BIOME_GROUP" and set(it.refs) == {"homeless spawns"} and not it.values, f"{it.sid}: other change")
        for r in it.refs.get("homeless spawns", []):
            check(r.target in group_of and r.v0 >= 1, f"{it.sid}: foreign ref {r.target}")
            every[it.sid] += r.v0
            added[group_of.get(r.target)][it.sid] += r.v0
    for sid, w in every.items():
        check(w <= total[sid] * R["total_cap"], f"total cap {M[sid].name}: {w}/{total[sid]}")
    for g, G in R["groups"].items():
        for sid, w in added[g].items():
            held = sum(r.v0 for r in SY._live(M[sid].refs.get("homeless spawns", [])) if r.target in G["counts"])
            check(w + held <= total[sid] * G["cap"], f"{g} cap {M[sid].name}: {w + held}/{total[sid]}")
    for g in R["groups"]:
        print(g, {M[sid].name: f"{w}/{total[sid]}" for sid, w in sorted(added[g].items())})
    off = copy.deepcopy(R)
    for G in off["groups"].values():
        G["enabled"] = False
    check(not run(ctx, off)[1].items, "switched-off groups still write records")
    print("FAILED" if FAILS else "OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
