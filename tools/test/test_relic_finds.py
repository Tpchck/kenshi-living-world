"""Criminal-paths item 11 (tools/streams/relics.py `_expeditions`, rules/streams/relics.json expeditions.finds): relic party leaders carry
research items; copies of non-clone leaders take fixed sids 815000-815999; the switch finds_enabled turns it off. Real game data."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for sub in ("tools", "tools/build", "tools/streams"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import relics  # noqa: E402

EX = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["expeditions"]


class _Stream:
    def __init__(self, ctx):
        self.ctx, self.report = ctx, collections.Counter()
        self.mb = kmod.ModBuilder("KMM_Relics.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def add_refs(self, sid, cat, refs):
        self.mb.change(sid, set_refs={cat: refs})


def run(ctx, ex):
    s = _Stream(ctx)
    relics._expeditions(ctx, s, json.loads(json.dumps(ex)))
    return s


def test_finds():
    ctx = kmm_build.Ctx()
    s = run(ctx, EX)
    assert s.report["expedition_finds"] == sum(1 for p in EX["parties"] if p.get("finds")) == 3
    base = EX["finds_sid_base"]
    fixed = [i for i in s.mb.items.values() if i.sid.split("-")[0].isdigit() and base <= int(i.sid.split("-")[0]) < base + 1000]
    assert len(fixed) == 2, [i.name for i in fixed]   # the UC and Holy leaders are copied; the Tech Hunter master is already a clone
    got = {}
    for q in s.mb.items.values():
        if q.type_name == "SQUAD_TEMPLATE" and q.name in {p["name"] for p in EX["parties"]}:
            lead = s.mb.items[q.refs["leader"][0].target]
            got[q.name] = {ctx.M[r.target].name for r in lead.refs["inventory"] if r.target in ctx.M}
    assert "Ancient Science Book" in got["Tech Hunter Deep Expedition"] and "Engineering Research" in got["Tech Hunter Deep Expedition"]
    assert "Ancient Science Book" in got["Imperial Relic Detachment"] and "AI Core" in got["Inquisition Purge"]
    off = dict(EX, finds_enabled=False)
    s2 = run(ctx, off)
    assert s2.report["expedition_finds"] == 0


if __name__ == "__main__":
    test_finds()
    print("ok")
