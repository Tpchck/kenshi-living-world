"""Offline test of the `roads` row of rules/living.json (tools/streams/roads.py) and of the town production of
tools/streams/stock.py. In memory: the streams' context with the built KMM mods before KMM_Fix; writes nothing.
  masters  only travelling trader squads that had no world state, each with the state of the rules table
  holds    camps and forts without roaming squads, a squad of their own faction, one per region, within the cap
  herds    weights only grow, only where vanilla lists the herd, never above the vanilla share
  taxes    fixed sids, the money item, no tax dialogue package, no money-taking line aimed by a tax dialogue
  stock    a metal building makes a mine, a farm town without ore is none, any other town keeps its flag
python -I -X utf8 tools/test/test_roads.py  -> OK, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import sys

sys.path[:0] = [os.path.join(KMM_ROOT, "tools"), os.path.join(KMM_ROOT, "tools", "build"), os.path.join(KMM_ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import synergy  # noqa: E402
import living  # noqa: E402
import roads  # noqa: E402
import stock  # noqa: E402

BUILT = os.path.join(KMM_ROOT, "build")
FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF] if it is not None else []


def run(ctx, R):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    L = living._Ctx.__new__(living._Ctx)
    L.ctx, L.s, L.M = ctx, s, synergy._named(ctx, s)
    roads.apply(L, R)
    return L, s


def main():
    ctx = kmm_build.Ctx()
    for _, mod in kmm_build.DATA_STREAMS:
        q = os.path.join(BUILT, mod, mod + ".mod")
        if mod != "KMM_Fix" and os.path.exists(q):
            kmod.apply(ctx.M, kmod.read(q))
    ctx._reindex()
    R = json.load(open(living.RULES, encoding="utf-8"))["roads"]
    L, s = run(ctx, R)
    M, res = ctx.M, s.mb.resolve
    P = L.roads_plan

    states = {e["state"] for e in R["masters"]["bosses"]}
    check(P["masters"], "masters: no squad")
    for q, w in P["masters"]:
        check(res(q).values.get("is trader") and not live(M.get(q), "world state") and w in states, f"masters: {q}")

    H = R["holds"]
    check(0 < len(P["holds"]) <= H["max_places"], "holds: count")
    regions = [r for _, _, r in P["holds"]]
    check(len(regions) == len(set(regions)), "holds: two places in one region")
    for t, q, _ in P["holds"]:
        check(M[t].values.get("type") in H["types"] and not live(M[t], "roaming squads") and M[t].name not in H["skip_places"],
              f"holds: place {M[t].name}")
        check(live(res(t), "faction")[0].target == live(res(q), "faction")[0].target, f"holds: foreign squad at {M[t].name}")

    van = {}
    for _, m, _ in ctx.van:
        kmod.apply(van, m)
    check(P["herds"], "herds: no weight")
    for b, q, old, new, total in P["herds"]:
        v = {r.target: r.v0 for r in live(van[b], "homeless spawns")}
        check(q in v and new > old and new / total <= v[q] / sum(v.values()), f"herds: {M[b].name} {q} {old}->{new}")
        check((b, "r:homeless spawns>" + q) in s.overrides, f"herds: override missing {b}")

    check(s.report["liv_roads_herds_beast_factions"] and not s.report["liv_roads_herds_prey_hostile"], "herds: relation audit")

    T = R["taxes"]
    squad = s.mb.items.get(f"{T['sid_base']}-{s.mb.filename}")
    boss = s.mb.items.get(f"{T['sid_base'] + 1}-{s.mb.filename}")
    check(squad is not None and boss is not None, "taxes: records")
    if squad is not None and boss is not None:
        check(boss.values["money item prob"] == 100 and boss.values["money item min"] > 0, "taxes: money item")
        packs = {r.target for it in (squad, boss) for c in ("dialog leader", "dialog squad", "dialogue package") for r in live(it, c)}
        for c in ("leader", "squad"):
            for m in live(squad, c):
                packs |= {r.target for r in live(res(m.target), "dialogue package")}
        check(not packs & set(T["drop_packages"]), "taxes: tax package kept")
        names = [M[d.target].name for p in packs if p in M for d in live(M[p], "dialogs") if d.target in M]
        check(not [n for n in names if "tax" in (n or "").lower()], "taxes: a tax dialogue is left")

    s2 = run(ctx, R)[1]
    check(repr(s.mb.build().items) == repr(s2.mb.build().items), "two runs differ")

    check(stock.mine_flag({"makes": {"metal": 1}}, False) is True, "stock: metal")
    check(stock.mine_flag({"makes": {"food": 3}}, True) is False, "stock: farm town")
    check(stock.mine_flag({"makes": {"food": 3, "stone": 1}}, True) is True and stock.mine_flag(None, True) is True, "stock: floor")
    rows = stock.town_production()
    world = json.load(open(os.path.join(KMM_ROOT, "rules", "conductor_world.json"), encoding="utf-8"))["town_info"]
    check(rows and all(world[t]["mine"] == stock.mine_flag(rows[t], world[t]["mine"]) for t in rows if t in world),
          "stock: conductor_world.json mine flags differ from the snapshot")
    check(len(stock.lua_production(rows)) == len(rows) + 2, "stock: lua table")
    print({k: v for k, v in sorted(s.report.items()) if k.startswith("liv_roads_")})
    print("FAILED %d" % len(FAILS) if FAILS else "OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
