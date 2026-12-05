"""K5 (tools/streams/relics.py `_wild_ecology`, rules/streams/relics.json wild_ecology): older beasts and a milder second season in remote
biomes only; real merged data; fixed sids 829400-829499. Writes nothing to disk."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for sub in ("tools", "tools/build", "tools/streams"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import pa_zone  # noqa: E402
import relics  # noqa: E402

WE = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["wild_ecology"]


class _Stream:
    def __init__(self, ctx):
        self.ctx, self.report = ctx, collections.Counter()
        self.mb = kmod.ModBuilder("KMM_Relics.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def change(self, *a, **k):
        return self.mb.change(*a, **k)

    def add_refs(self, sid, cat, refs):   # same delta rule as kmm_build.Stream.add_refs for an existing record
        have = {r.target for r in self.ctx.M[sid].refs.get(cat, [])}
        new = [r for r in refs if r.target not in have]
        if new:
            self.change(sid, set_refs={cat: new})


def test_wild():
    ctx = kmm_build.Ctx()
    s = _Stream(ctx)
    relics._wild_ecology(ctx, s, json.loads(json.dumps(WE)))
    r = s.report
    print(dict(r))
    assert r["wild_age_squads"] > 0 and r["wild_age_members"] >= r["wild_age_squads"]
    assert r["wild_season_biomes"] > 0 and r["wild_season_copies"] > 0
    rem = set(pa_zone.World(ctx, s, pa_zone.load_rules()).zones()[2])
    # every changed biome is remote and now lists two seasons; the copy is milder and has a fixed sid
    for sid, it in s.mb.items.items():
        if it.type_name == "BIOME_GROUP":
            assert sid in rem and ("seasons" not in it.refs or len(it.refs["seasons"]) == 2)
        if it.type_name == "SEASON":
            n = int(sid.split("-")[0])
            assert WE["mild_season"]["sid_base"] <= n < WE["mild_season"]["sid_base"] + WE["mild_season"]["sid_count"]
            assert float(it.values["weather strength limit max"]) < 1.0 and it.refs.get("weathers")
        if it.type_name == "SQUAD_TEMPLATE":   # ages went only up, never over the cap, babies untouched
            old = {(x.target, x.v0, x.v1): x.v2 for x in ctx.M[sid].refs["animals"]}
            for x in it.refs["animals"]:
                o = old[(x.target, x.v0, x.v1)]
                A = WE["ages"]
                if A["min_age"] <= o <= A["max_age"]:
                    assert x.v2 == min(A["cap"], o + A["bonus"])
                else:
                    assert x.v2 == o
    # unused creatures: each placed squad sits in a remote biome at a low weight
    assert r["wild_unused_placed"] > 0 and r["wild_unused_entries"] >= r["wild_unused_placed"], dict(r)
    assert not r["wild_unused_missing"] and not r["wild_unused_now_used"], dict(r)
    ids = {e["squad"] for e in WE["unused_creatures"]["squads"]}
    n = 0
    for sid, it in s.mb.items.items():
        if it.type_name == "BIOME_GROUP":
            assert sid in rem
            old = {x.target for x in ctx.M[sid].refs.get("homeless spawns", [])}
            for x in it.refs.get("homeless spawns", []):
                if x.target in ids and x.target not in old:
                    n += 1
                    assert 1 <= x.v0 <= 25
    assert n == r["wild_unused_entries"], (n, dict(r))
    off = dict(WE, enabled=False)
    s2 = _Stream(ctx)
    relics._wild_ecology(ctx, s2, off)
    assert not s2.report and not s2.mb.items


if __name__ == "__main__":
    test_wild()
    print("ok")
