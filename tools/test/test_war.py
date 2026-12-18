"""Offline test of the war campaigns (rules/war.json, tools/streams/war.py): one hostile assault-town campaign per landed faction without a usable
assault, never started by the engine itself, no announcement, a second phase, squads of the faction, ids in war.json, two runs agree, the switch works.
python -I -X utf8 tools/test/test_war.py -> OK, exit code 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import war  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    R = json.load(open(war.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    tmp = tempfile.mkdtemp(prefix="kmm_war_")

    def run(rules):
        s, syn = TG.base_stream(ctx, tmp)
        n = set(s.mb.items)
        rows = war.apply(ctx, s, R=rules, out=os.path.join(tmp, "w.json"))
        return s, rows, {k: s.mb.items[k] for k in set(s.mb.items) - n}

    s, rows, new = run(R)
    s2, rows2, new2 = run(R)
    check(rows == rows2 and sorted(new) == sorted(new2), "two runs differ")
    print("war campaigns:", len(rows), "report:", json.dumps({k: v for k, v in s.report.items() if k.startswith("war_")}))
    print("factions:", sorted(r["name"] + " " + str(r["forces"]) + "f/" + str(r["squads"]) + "t" for r in rows.values()))
    check(len(rows) >= 3, f"too few war campaigns {len(rows)}")
    lo = R["sid_base"]
    check(all(lo <= int(r["sid"].split("-")[0]) < lo + R["max_records"] for r in rows.values()), "fixed sids outside the range")
    check(set(new) == {r["sid"] for r in rows.values()}, "records differ from the rows")
    have = war.usable_assaults(ctx)
    tm = ctx.M[R["template"]]
    for fid, r in rows.items():
        c = new[r["sid"]]
        v = c.values
        check(c.type_name == "FACTION_CAMPAIGN", "type")
        check(v["is hostile"] and not v["target characters"] and not v["territorial triggers"] and v["chance per day"] == 0 and v["key"] == 0, f"{fid}: start fields")
        check(R["min_forces"] <= v["num forces"] <= R["max_forces"] and v["num forces"] == r["forces"], f"{fid}: forces")
        check(not c.refs.get("dialog announcement") and not c.refs.get("world state") and not c.refs.get("faction override") and not c.refs.get("inherits from"), f"{fid}: no announcement, state, override or ancestor")
        check(c.refs.get("pt2 AI leader") and c.refs.get("pt1 AI leader"), f"{fid}: phases")
        for cat in ("pt1 AI leader", "pt2 AI leader", "retreat AI leader"):
            check([x.target for x in c.refs.get(cat, [])] == [x.target for x in tm.refs.get(cat, [])], f"{fid}: {cat} copied")
        sq = c.refs.get("squads to use", [])
        check(len(sq) == r["squads"] and sq, f"{fid}: squads")
        check(all(ctx.M[x.target].type_name == "SQUAD_TEMPLATE" and war.men(ctx.M[x.target]) >= R["min_men"] for x in sq), f"{fid}: templates of {R['min_men']} men")
        check(not have.get(fid), f"{fid}: had a usable assault")
        check(not any(x.target == r["sid"] for f in ctx.M.values() if f.type_name == "FACTION" for x in f.refs.get("campaigns", [])), f"{fid}: listed by a faction")
    off = json.loads(json.dumps(R))
    off["enabled"] = False
    check(run(off)[1] == {} and not run(off)[2], "switch off")
    if FAILS:
        print("FAILED", len(FAILS))
        return 1
    print("OK", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
