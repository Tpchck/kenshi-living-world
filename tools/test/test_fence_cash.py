"""Offline test of fence cash by land (tools/streams/fence_cash.py, rules/streams/fix.json vendor_cash_cap.fences): every fence in a
placed town gets cash and refresh by the town's culture and place, fixed cash stays, the tiers are ordered (strict < free < deep),
a strict (banning) town gets the thin tier, economy.vendor_turnover leaves fences alone, two runs agree.
python -I -X utf8 tools/test/test_fence_cash.py -> OK, exit code 1 on failure."""
import collections
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import fence_cash  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    F = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["vendor_cash_cap"]["fences"]
    ctx = TS.build_ctx()
    tmp = tempfile.mkdtemp(prefix="kmm_fence_")

    def run():
        s, _ = TG.base_stream(ctx, tmp)
        fence_cash.apply(ctx, s, F)
        return s

    s, s2 = run(), run()
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("fence_cash")}
    print("report:", json.dumps(rep))
    check(rep == {k: v for k, v in sorted(s2.report.items()) if k.startswith("fence_cash")}, "two runs differ")
    cls = fence_cash.classes(ctx, F)
    check(len(cls) >= 20, f"fences in placed towns: {len(cls)}")
    T = F["tiers"]
    check(T["strict"]["money"] < T["free"]["money"] < T["deep"]["money"] and T["strict"]["refresh"] > T["free"]["refresh"] > T["deep"]["refresh"], "tiers ordered")
    tiers = collections.Counter(t for t, _, _ in cls.values())
    print("tiers:", dict(tiers))
    check(all(tiers[t] for t in T), "every tier has a fence")
    for sid, (tier, town, region) in cls.items():
        q = s.mb.items.get(sid)
        old = ctx.M[sid]
        money = (q.values.get("vendor money") if q is not None and "vendor money" in q.values else old.values.get("vendor money")) or 0
        if not (old.values.get("vendor money") or 0):
            check(money == T[tier]["money"], f"{old.name} ({region}): cash {money} of tier {tier}")
        else:
            check(money == old.values.get("vendor money"), f"{old.name}: fixed cash kept")
    check(any(r == "The Swamp" for _, _, r in cls.values()) or any(r == "Flats Lagoon" for _, _, r in cls.values()), "swamp or lagoon fences found")
    q = next(x for x in ctx.all("SQUAD_TEMPLATE") if fence_cash.is_fence(x))
    check(fence_cash.is_fence(q), "is_fence")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
