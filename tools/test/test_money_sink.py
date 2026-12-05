"""Late money sink (docs/ideas/money-sink.md): the tech stream, run on the real merged data in memory, adds the repeatable researches
of rules/streams/tech.json money_sink; they sit in the fixed sid range 827000-827099, repeat, cost money and goods inside the scale,
improve the same buildings as their donor, and the existing researches stay untouched (additions only).
python -I -X utf8 tools/test/test_money_sink.py -> OK, exit code 1 on failure."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import tech  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    rules = json.load(open(os.path.join(ROOT, "rules", "streams", "tech.json"), encoding="utf-8"))
    ms = rules["money_sink"]
    nodes = ms["nodes"]
    check(ms.get("enabled") and len(nodes) >= 4, "money_sink enabled with a few nodes")
    check(ms["sid_base"] == 827000 and len(nodes) <= 100, "fixed sid range 827000-827099")
    ctx = kmm_build.Ctx()
    before = {i.sid for i in ctx.M.values() if i.type_name == "RESEARCH"}
    st = kmm_build.Stream("tech", "KMM_Tech", ctx)
    tech.build(ctx, st, rules)
    check(st.report["money_sink_new"] == len(nodes), f"counter money_sink_new {st.report['money_sink_new']}")
    # the scale: relic tree 10000..250000 cats; a sink step is 20000..100000 and carries goods
    for n, node in enumerate(nodes):
        sid = f"{827000 + n}-KMM_Tech.mod"
        it = st.mb.items.get(sid)
        check(it is not None and it.type_name == "RESEARCH", f"{node['name']}: research {sid} exists")
        if it is None:
            continue
        v = it.values
        check(sid not in before, f"{sid} is a new sid, not an edit")
        check(v["repeats"] >= 4 and v["repeats"] == node["repeats"], f"{node['name']}: repeats {v['repeats']}")
        check(20000 <= v["money"] <= 100000 and v["money"] == node["money"], f"{node['name']}: money {v['money']} in the late scale")
        check(len(it.refs.get("cost", [])) >= 2 and all(r.v0 > 0 for r in it.refs["cost"]), f"{node['name']}: goods cost")
        donor = ctx.M[node["donor"]]
        check([r.target for r in it.refs["improve buildings"]] and
              {r.target for r in it.refs["improve buildings"]} <= {r.target for r in donor.refs["improve buildings"]},
              f"{node['name']}: improves buildings of its donor")
        check(any((v["power increase"], v["power capacity increase"])) or v["production mult"] > 1.0, f"{node['name']}: has an effect")
        check(node["donor"] in [r.target for r in it.refs["requirements"]], f"{node['name']}: requires its donor")
    names = [x["name"] for x in nodes]
    check(len(set(names)) == len(names) and not set(names) & {i.name for i in ctx.M.values() if i.type_name == "RESEARCH"},
          "names are new")
    m = st.mb.build()
    check(sum(1 for i in m.items if i.sid in {f"{827000 + n}-KMM_Tech.mod" for n in range(len(nodes))}) == len(nodes), "written mod holds the records")
    if FAILS:
        print(len(FAILS), "FAILED")
        sys.exit(1)
    print("OK money_sink:", dict(st.report))


main()
