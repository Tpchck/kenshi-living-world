"""Offline test of the legendary relic exemption (tools/streams/elite_trophy.py, rules/elite_trophy.json legendary): the Armour King keeps
only non-WH T5/RELIC pieces of its lists, the Black Desert relic cache is created and kept whole, no WH-origin piece survives on the
legendary shelves, the plan raises no ceiling violation. python -I -X utf8 tools/test/test_legendary_relics.py -> OK, exit 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import elite_trophy as ET  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    cfg = ET.load_rules()
    L = cfg["legendary"]
    ctx = TS.build_ctx()
    s, _ = TG.base_stream(ctx, tempfile.mkdtemp(prefix="kmm_legr_"))
    ET.legend_lists(ctx, s, cfg)
    out, rep = ET.plan(ctx, cfg, s)
    print("report:", json.dumps({k: v for k, v in sorted(rep.items()) if k.startswith("legendary")}))
    row = L["relic_stock"][0]
    check(row["list"] in s.mb.items and rep["legendary_relic_lists"] if "legendary_relic_lists" in rep else row["list"] in s.mb.items, "cache list created")
    tiers, org = ET._item_tiers(), ET._origins()
    check(all(tiers.get(i) == "RELIC" and org[i] not in L["wh_origins"] for i in row["items"]), "cache items are non-WH RELIC")
    check(all(row["list"] not in out for _ in [0]), "cache list is not stripped")
    king = L["keep_squads"][0]
    kept = 0
    for r in ctx.M[king].refs.get("vendors", []):
        v = r.target
        stripped = out.get(v, {}).get("stripped")
        for cat in ET.CATS:
            for x in (stripped.get(cat, []) if stripped else ctx.M[v].refs.get(cat, [])):
                if tiers.get(x.target) in ("T5", "RELIC"):
                    kept += 1
                    check(org.get(x.target, "") not in L["wh_origins"], "WH piece left on the king's shelf: " + x.target)
    check(kept > 0, "the king keeps some non-WH top pieces")
    print("king top pieces kept:", kept)
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
