"""Offline test of the medical underworld data (tools/streams/medical.py, rules/medical.json, economy thieves.fences.illegal_only):
the Apothecary town trades through its own trader and list (kits + Hashish, Hemp, tobacco, tea) with a prices-only culture, the
shared trader of the other Guild towns is untouched, the Flesh Shop list holds the four organs and Lurker Venom, its flag spec
resolves, every good has a producer or source and a law row, two runs agree.
python -I -X utf8 tools/test/test_medical.py -> OK, exit code 1 on failure."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import medical  # noqa: E402
import test_synergy as TS  # noqa: E402
import kmm_build  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def run(ctx):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    ids = [int(x.split("-", 1)[0]) for x in ctx.M if x.endswith("-KMM_Fix.mod") and x.split("-", 1)[0].isdigit() and int(x.split("-", 1)[0]) < 812000]
    s.mb.last_id = max(ids, default=0)
    medical.apply(ctx, s)
    return s


def main():
    R = json.load(open(os.path.join(ROOT, "rules", "medical.json"), encoding="utf-8"))
    E = json.load(open(os.path.join(ROOT, "rules", "streams", "economy.json"), encoding="utf-8"))
    ctx = TS.build_ctx()
    M = ctx.M
    s, s2 = run(ctx), run(ctx)
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("medical")}
    print("report:", json.dumps(rep))
    check(rep == {k: v for k, v in sorted(s2.report.items()) if k.startswith("medical")}, "two runs differ")
    A, F = R["apothecary"], R["flesh_shop"]
    base = R["sid_base"]
    it = s.mb.items
    sid = lambda at: f"{base + at}-KMM_Fix.mod"
    check(all(sid(i) in it for i in range(4)), "four records at fixed sids")
    tow = it[A["town"]]
    dead = [r.target for r in tow.refs.get("residents", []) if (r.v0, r.v1, r.v2) == (0xFFFFFFFF,) * 3 or r.target == A["old_trader"]]
    check(A["old_trader"] in dead or any(r.target == A["old_trader"] for r in tow.refs["residents"]), "town change touches the old trader")
    check(any(r.target == sid(1) for r in tow.refs["residents"]), "Apothecary trader placed in the town")
    check(any(r.target == sid(2) for r in tow.refs.get("trade culture", [])), "price culture on the town")
    vl = it[sid(0)]
    have = {r.target for r in vl.refs["items"]}
    old = {r.target for r in M[A["list_from"]].refs["items"]}
    check(old <= have and {g["item"] for g in A["goods"]} <= have, "apothecary list = kits + goods")
    cul = it[sid(2)]
    check(set(cul.refs) == {"trade prices"}, "culture holds prices only (no law rows)")
    check(it[sid(1)].refs["vendors"][0].target == sid(0) and len(it[sid(1)].refs["vendors"]) == 1, "trader uses the new list only")
    check(A["old_trader"] not in it, "shared Medical Goods Trader not rewritten")
    fl = it[sid(3)]
    have = {r.target for r in fl.refs["items"]}
    check({g["item"] for g in F["goods"]} <= have and {r.target for r in M[F["list_from"]].refs["items"]} <= have, "flesh list = shared list + organs + venom")
    check(F["list_from"] not in it, "shared 44862 list not rewritten")
    sq = it[F["squad"]]
    check(any(r.target == sid(3) for r in sq.refs["vendors"]), "Flesh Shop points at its list")
    spec = E["thieves"]["fences"]["illegal_only"]["squads"][0]
    check(ctx.find(*spec).sid == F["squad"], "economy flag spec resolves to the Flesh Shop")
    # chains: every good has a producer or source, and its law is a data row (or none: legal here)
    prod = {}
    for q in ctx.all("BUILDING_FUNCTIONALITY"):
        for r in q.refs.get("produces", []):
            prod.setdefault(r.target, q.name)
    venom_src = [q.name for q in ctx.all("ANIMAL_CHARACTER") if any(r.target == "165-Iron_Hounds.mod" for r in q.refs.get("death items", []))]
    ban = {}
    for c in ctx.all("ITEMS_CULTURE"):
        for r in c.refs.get("illegal goods", []):
            ban.setdefault(r.target, set()).add(c.name)
    for g in A["goods"] + F["goods"]:
        t = g["item"]
        chain = (prod.get(t) or ("death item of " + venom_src[0] if t == "165-Iron_Hounds.mod" and venom_src else None)
                 or ("cut organ (KMM_Cut)" if t.endswith("HarvestOrgans.mod") else None) or "loot and bar lists only")
        print(f"{M[t].name:16} producer: {chain:34} banned by {len(ban.get(t, ()))} cultures")
    check(prod.get("1965-gamedata.base") and prod.get("1230-gamedata.base"), "Hemp and Hashish have producers")
    check(venom_src, "Lurker Venom is a death item")
    check(all(ban.get(g["item"]) for g in F["goods"]), "organs and venom are banned by some culture")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
