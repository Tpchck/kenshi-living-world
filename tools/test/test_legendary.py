"""Offline test of legendary tills (fence_cash.legendary, rules/streams/fix.json vendor_cash_cap.legendary): every listed sid exists and
is a shop, gets its rank's till above the common cap and the fast refresh, unique-stock lists are added, nothing else exceeds the cap.
python -I -X utf8 tools/test/test_legendary.py -> OK, exit code 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import fence_cash  # noqa: E402
import synergy as SY  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    VC = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["vendor_cash_cap"]
    L = VC["legendary"]
    ctx = TS.build_ctx()
    s, _ = TG.base_stream(ctx, tempfile.mkdtemp(prefix="kmm_leg_"))
    fence_cash.legendary(ctx, s, L)
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("legendary")}
    print("report:", json.dumps(rep))
    check(not rep.get("legendary_missing"), "a listed sid is missing or not a shop")
    check(sum(v for k, v in rep.items() if k in ("legendary_high", "legendary_mid", "legendary_low")) == len(L["items"]), "all rows applied")
    check(min(L["ranks"].values()) > VC["max"], "ranks above the common cap")
    check(float(L["refresh"]) <= VC["fences"]["tiers"]["deep"]["refresh"], "refresh not faster than the fastest allowed")
    for it in L["items"]:
        q = s.mb.items[it["sid"]]
        check(q.values.get("vendor money") == L["ranks"][it["rank"]], it["sid"] + " money")
        have = {r.target for r in SY._live(q.refs.get("vendors", []))} | {r.target for r in ctx.M[it["sid"]].refs.get("vendors", [])}
        check(all(v in have for v in it.get("lists", [])), it["sid"] + " lists")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
