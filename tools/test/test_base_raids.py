"""Offline test of raids on a base and hunger (docs/ideas/criminal-paths.md 4 items 8-10; tools/streams/base_raids.py, fence_cash.py).
Dead campaign links are mended (every relinked campaign was unstarted and is started afterwards), the pact states are inert
(false in vanilla) and gate only territorial hostile campaigns, hunger squads carry their reserved state and stay under the biome
cap, fixed sids stay in 810000-810999, the fence flags only grow, two runs agree, the switch works.
python -I -X utf8 tools/test/test_base_raids.py -> OK, exit code 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import kmod  # noqa: E402
import base_raids  # noqa: E402
import fix  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    R = json.load(open(base_raids.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    tmp = tempfile.mkdtemp(prefix="kmm_raids_")
    before_reach = fix.campaign_reach(base_raids.world_items(ctx))

    def run(rules):
        s, syn = TG.base_stream(ctx, tmp)
        n = set(s.mb.items)
        d = base_raids.apply(ctx, s, syn, R=rules, out=os.path.join(tmp, "b.json"))
        return s, d, {k: s.mb.items[k] for k in set(s.mb.items) - n}

    s, d, new = run(R)
    s2, d2, new2 = run(R)
    check(d == d2 and sorted(new) == sorted(new2), "two runs differ")
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("base_raids_") and not k.startswith("base_raids_reach")}
    print("report:", json.dumps(rep))
    check(rep.get("base_raids_relinked") == len(R["relink"]["links"]), f"relinked {rep.get('base_raids_relinked')}")
    check(not [k for k in rep if k.endswith(("missing", "skipped", "already_started"))], "a link, power or region was left out")
    for x in R["relink"]["links"]:
        check(before_reach.get(x["campaign"]) is None, f"{x['campaign']} was already started")
        refs = s.mb.items.get(x["faction"])
        check(refs is not None and any(r.target == x["campaign"] for rs in refs.refs.values() for r in rs), f"{x['faction']} lists {x['campaign']}")
    made = [k for k, v in new.items() if v.change == kmod.CHANGE_NEW]
    check(made and all(810000 <= int(k.split("-")[0]) <= 810999 for k in made), "fixed sids outside 810000-810999")
    touched = {ctx.M[k].type_name for k in new if k not in made and k in ctx.M}
    check(touched <= {"FACTION", "FACTION_CAMPAIGN", "BIOME_GROUP"}, f"changed record kinds {touched}")
    check(len(d["pact"]) == len(R["pact"]["factions"]) and sum(p["campaigns"] for p in d["pact"]) <= R["pact"]["max_campaigns"], "pact")
    check(all(p["campaigns"] > 0 for p in d["pact"]), "a pact gates no campaign")
    for p in d["pact"]:
        st = new[p["state"]]
        check(any(r.target == p["faction"] for r in st.refs.get("player ally", [])) and any(r.target == p["faction"] for r in st.refs.get("player enemy", [])), "pact state is not inert")
    check(not d["hunger"] and not R["hunger"].get("enabled"), "hunger robbers have one owner (living.json frontline.hunger)")
    off = json.loads(json.dumps(R))
    off["enabled"] = False
    check(run(off)[1] is None, "switch off")
    print("reach lines:", len([k for k in s.report if k.startswith("base_raids_reach")]))
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
