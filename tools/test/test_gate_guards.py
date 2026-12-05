"""T-013 step 2: elite gate squads (tools/streams/elite.py gate_guards) on the real build view: one squad per big town of a
listed faction, vanilla gate guard package, gear at arms tier <= T4 with at most one rusted RELIC body piece, stats from the
guard clones; gate_violations fails on a planted RELIC weapon, a non-gate package, a doubled town and a small town."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT  # noqa: E402
import paths as _kp  # noqa: E402
import json
import os
import sys
import pytest
for _p in ("build", "streams", ""):
    sys.path.insert(0, os.path.join(ROOT, "tools", _p))
import elite  # noqa: E402
import kmm_build as kb  # noqa: E402
from kmod import Ref  # noqa: E402


@pytest.fixture(scope="module")
def built():
    rules = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "elite.json"), encoding="utf-8")))
    ctx = kb.Ctx()
    s = kb.Stream("elite", "KMM_Elite", ctx)
    info, G, cat = elite.gate_guards(ctx, s, rules)
    return ctx, s, info, G, cat


def test_one_squad_per_big_town(built):
    ctx, s, info, G, cat = built
    assert len(info) == 5, sorted(info)
    towns = [t for r in info.values() for t in r["towns"]]
    assert len(towns) == len(set(towns)) >= 15
    for t in towns:
        assert ctx.M[t].values.get("type") in G["town_types"]
        ch = s.mb.items[t]
        mine = [r for r in ch.refs["residents"] if r.target in {x["squad"] for x in info.values()}]
        assert len(mine) == 1 and mine[0].v0 == 1 and mine[0].v1 >= 1
        # T-018 step 4: listed above the town's vanilla gate entry so it is not left without a gate building
        vq = [x for x in ctx.M[t].refs.get("residents", []) if x.target in ctx.M and "gate guard" in " ".join(
            ctx.M[a.target].name or "" for a in ctx.M[x.target].refs.get("AI packages", []) if a.target in ctx.M).lower()]
        assert all(mine[0].v1 > x.v1 for x in vq)
    assert elite.gate_violations(ctx, s, G, info, cat) == []


def test_squad_shape_and_gear(built):
    ctx, s, info, G, cat = built
    for fid, r in info.items():
        q = s.mb.items[r["squad"]]
        assert [ctx.M[x.target].name for x in q.refs["AI packages"]] == [ctx.M[G["package"]].name]
        assert q.refs["faction"][0].target == fid and len(q.refs["leader"]) == 1
        assert q.refs["squad"][0].v0 == 2 and q.refs["squad"][0].v1 == 3
        for c in r["chars"]:
            ch = s.mb.items[c]
            arms = [cat[x.target]["arms"] for k in ("clothing", "weapons") for x in ch.refs[k]]
            assert set(arms) <= {"T0", "T1", "T2", "T3", "T4", "RELIC"} and arms.count("RELIC") <= 1
            assert any(cat[x.target]["arms"] == "T4" for x in ch.refs["clothing"])
            assert (ch.values.get("wages") or 0) >= G["wages"]


def test_planted_violations(built):
    ctx, s, info, G, cat = built
    fid = sorted(info)[0]
    r = info[fid]
    ch = s.mb.items[r["chars"][0]]
    q = s.mb.items[r["squad"]]
    relic = next(x["sid"] for x in cat.values() if x["arms"] == "RELIC" and x["type"] == "WEAPON")
    t5 = next(x["sid"] for x in cat.values() if x["arms"] == "T5" and x["type"] == "ARMOUR")
    ai = q.refs["AI packages"]
    try:
        ch.refs["weapons"].append(Ref(relic, 1, 1, 100))
        assert any("RELIC" in b for b in elite.gate_violations(ctx, s, G, info, cat))
        ch.refs["weapons"].pop()
        ch.refs["clothing"].append(Ref(t5, 1, 100, 0))
        assert any("above the gate ceiling" in b for b in elite.gate_violations(ctx, s, G, info, cat))
        ch.refs["clothing"].pop()
        q.refs["AI packages"] = [Ref(next(p.sid for p in ctx.all("AI_PACKAGE") if (p.name or "").lower().startswith("guard town")), 0, 0, 0)]
        assert any("not gate guard" in b for b in elite.gate_violations(ctx, s, G, info, cat))
        q.refs["AI packages"] = ai
        other = sorted(info)[1]
        dup = {**info, other: {**info[other], "towns": info[other]["towns"] + [info[fid]["towns"][0]]}}
        assert any("more than one gate squad" in b for b in elite.gate_violations(ctx, s, G, dup, cat))
        small = next(t.sid for t in ctx.all("TOWN") if t.values.get("type") == 1)
        sm = {**info, other: {**info[other], "towns": [small]}}
        assert any("not a big town" in b for b in elite.gate_violations(ctx, s, G, sm, cat))
    finally:
        q.refs["AI packages"] = ai
    assert elite.gate_violations(ctx, s, G, info, cat) == []


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
