"""Offline test of criminal-paths 4.9 and 4.10: (a) frontline group `hunger` adds vanilla Starving Bandit squads only to regions that
rules/town_production.json shows short of food, nothing skipped or kept, caps hold, two runs agree; (b) fence_cash.stolen clears
`buys stolen` on ordinary strict-town shops, keeps thieves, bars and free-town fences, two runs agree.
python -I -X utf8 tools/test/test_hunger_robbers.py -> OK, exit code 1 on failure."""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams"), os.path.join(ROOT, "tools", "conductor")]
sys.path.append(HERE)
import kmm_build  # noqa: E402
import synergy as SY  # noqa: E402
import living  # noqa: E402
import frontline  # noqa: E402
import fence_cash  # noqa: E402
import gen_conductor  # noqa: E402
import gear_reach  # noqa: E402
import areas  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def short_food(ctx):
    pos, placed = gen_conductor.town_positions(ctx.lo), gear_reach.placed_towns(ctx)
    rm = areas.RegionMap(ctx.M)
    P = json.load(open(os.path.join(ROOT, "rules", "town_production.json"), encoding="utf-8"))["towns"]
    reg = collections.defaultdict(lambda: [0, 0])
    for t, r in P.items():
        if t in pos and t in placed:
            g = rm.at(*pos[t])
            if g:
                reg[g.name][0] += 1
                reg[g.name][1] += "food" in r["makes"]
    return {n for n, (a, f) in reg.items() if a >= 3 and f * 4 <= a}


def main():
    ctx = TS.build_ctx()
    R = json.load(open(living.RULES, encoding="utf-8"))["frontline"]
    G = R["groups"]["hunger"]
    want = {b for e in G["entries"] for b in e["biomes"]}
    short = short_food(ctx)
    print("short food:", sorted(short))
    check(want <= short, f"hunger biomes outside the short-food list: {sorted(want - short)}")
    R1 = {k: v for k, v in R.items() if k not in ("liberate",)}
    R1["groups"] = {"hunger": G}

    def run():
        s = kmm_build.Stream("fix", "KMM_Fix", ctx)
        frontline.apply(living._Ctx(ctx, s, None), R1)
        return s

    s, s2 = run(), run()
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("liv_frontline_hunger")}
    print("report:", json.dumps(rep))
    check(rep == {k: v for k, v in sorted(s2.report.items()) if k.startswith("liv_frontline_hunger")}, "two runs differ")
    check(not [k for k in rep if k.endswith(("missing", "skip_cap", "kept", "biome_missing"))], "an entry was left out or kept")
    check(rep.get("liv_frontline_hunger_biome_spawns", 0) == sum(len(e["biomes"]) for e in G["entries"]), "spawn count")
    for e in G["entries"]:
        check(ctx.M[e["squad"]].name.lower().startswith(("starving", "giant starver")), f"{e['squad']} is not a Starving Bandit squad")

    F = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["vendor_cash_cap"]["fences"]

    def run2():
        st = kmm_build.Stream("fix", "KMM_Fix", ctx)
        fence_cash.apply(ctx, st, F)
        return st

    a, b = run2(), run2()
    rr = {k: v for k, v in sorted(a.report.items()) if k.startswith("fence_stolen")}
    print("report:", json.dumps(rr))
    check(rr == {k: v for k, v in sorted(b.report.items()) if k.startswith("fence_stolen")}, "two runs differ (stolen)")
    check(rr.get("fence_stolen_cleared_strict", 0) >= 3, "strict-town shops cleared")
    cleared = {sid for sid, it in a.mb.items.items() if it.values.get("buys stolen") is False}
    cls = fence_cash.classes(ctx, F)
    for sid in cleared:
        q = ctx.M[sid]
        check(not fence_cash.re.compile(F["stolen"]["keep_rx"]).search(q.name), f"{q.name} should keep the flag")
    thief = [q for q in ctx.all("SQUAD_TEMPLATE") if fence_cash.is_fence(q) and q.values.get("buys stolen") and "thie" in q.name.lower()]
    check(thief and not any(q.sid in cleared for q in thief), "thieves keep buys stolen")
    check(not any(cls[x][0] != "strict" for x in cleared if x in cls), "only strict towns lose the flag among placed fences")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
