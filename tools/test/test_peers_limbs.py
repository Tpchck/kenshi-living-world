"""Peer bands in rags (rules/streams/fix.json rivals.peers) and metal limbs or a missing arm on fighters who come back
(rules/streams/cyber.json returned). Made-up records, no game data."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import cyber  # noqa: E402
import fix  # noqa: E402
from kmod import Ref  # noqa: E402


def rec(sid, tname, name, values=None, refs=None):
    return types.SimpleNamespace(sid=sid, type_name=tname, name=name, values=values or {}, refs=refs or {})


class Stream:
    def __init__(self, ctx):
        self.ctx, self.report, self.made, self.added = ctx, collections.Counter(), {}, []
        self.mb = types.SimpleNamespace(filename="KMM_Fix.mod")

    def new(self, tname, name, template=None, sid=None, values=None):
        src = self.ctx.M[template]
        self.made[sid] = rec(sid, tname, name, {**src.values, **(values or {})}, {k: list(v) for k, v in src.refs.items()})
        return self.made[sid]

    def add_refs(self, sid, cat, refs):
        self.added += [(sid, r.target, r.v0) for r in refs]


def peer_world(P):
    M = {}
    for B in P["bands"]:
        M[B["squad"]] = rec(B["squad"], "SQUAD_TEMPLATE", "src", {"is trader": True},
                            {"faction": [Ref("fac", 0, 0, 0)], "AI packages": [Ref("walk", 0, 0, 0)],
                             "animals": [Ref("dog", 1, 1, 0)], "vendors": [Ref("shop", 1, 0, 0)]})
        M[B["member"]] = rec(B["member"], "CHARACTER", "nobody", {"combat stats": 20},
                             {"backpack": [Ref("pack", 1, 100, 0)], "clothing": [Ref("coat", 1, 100, 0)]})
    for B in P["bands"]:
        for biome, _ in B["biomes"]:
            bg = M.setdefault(biome, rec(biome, "BIOME_GROUP", biome, refs={"homeless spawns": []}))
            bg.refs["homeless spawns"].append(Ref(B["squad"], 5, 0, 0))
    find = lambda tname, name, sid=None: M.get(sid or name) or rec(sid, tname, "item")  # noqa: E731
    return types.SimpleNamespace(M=M, find=find)


def test_peer_bands_are_weak_copies_with_fixed_sids_and_weights():
    P = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["rivals"]["peers"]
    ctx = peer_world(P)
    ctx.M[P["bands"][0]["biomes"][0][0]].refs["homeless spawns"] = []   # the source does not spawn there: no entry
    s = Stream(ctx)
    fix.peers(ctx, s, P)
    assert sorted(s.made) == sorted(f"{802000 + 10 * B['n'] + k}-KMM_Fix.mod" for B in P["bands"] for k in (0, 1))
    squad, man = s.made["802000-KMM_Fix.mod"], s.made["802001-KMM_Fix.mod"]
    assert [r.target for r in squad.refs["faction"] + squad.refs["AI packages"]] == ["fac", "walk"]
    assert "animals" not in squad.refs and "vendors" not in squad.refs and not squad.values["is trader"]
    assert [r.target for r in squad.refs["leader"] + squad.refs["squad"]] == [man.sid, man.sid]
    assert "backpack" not in man.refs and "coat" not in [r.target for r in man.refs["clothing"]]
    assert man.values["combat stats"] <= 10 and man.values["money max"] <= 60
    listed = sum(len(B["biomes"]) for B in P["bands"])
    assert len(s.added) == listed - 1 and s.report["peers_biome_refs"] == listed - 1
    off = Stream(ctx)
    fix.peers(ctx, off, dict(P, enabled=False))
    assert not off.made and not off.added


def give(faction, rank, key="k", only_slot=None):
    """-> (result, [(limb, quality, chance)], [damaged body parts]) for a veteran who starts without a left arm."""
    M = {f"dummy{sl}": rec(f"dummy{sl}", "LIMB_REPLACEMENT", f"Dummy {sl}", {"slot": sl}) for sl in cyber.SLOTS}
    rows = []
    for sl in cyber.SLOTS:
        for tier in ("T0", "T2", "T4"):
            sid = f"limb{sl}{tier}"
            M[sid] = rec(sid, "LIMB_REPLACEMENT", sid, {"slot": sl})
            rows.append({"sid": sid, "tier": tier, "slot": sl, "origin": "generic"})
    ctx = types.SimpleNamespace(M=M, all=lambda t: [r for r in M.values() if r.type_name == t])
    s = types.SimpleNamespace(report=collections.Counter())
    ch = rec("c", "CHARACTER", "vet", refs={"starting health": [Ref("28-gamedata.quack", -150, 100, 0)]})
    out = cyber.returned_limbs(ctx, s, ch, faction, rank, key, rows=rows, only_slot=only_slot)
    return out, [(r.target, r.v0, r.v1) for r in ch.refs.get("robot limbs", [])], [r.target for r in ch.refs["starting health"]]


def test_town_veteran_gets_metal_in_place_of_the_stump():
    out, limbs, health = give("Dust Bandits", "town_veterans", only_slot=cyber.SLOTS[0])
    assert out == "metal" and health == [] and len(limbs) == 1
    assert limbs[0][0] in ("limb50T0", "limb50T2") and limbs[0][2] == 100   # T4 is above the ceiling
    assert give("Dust Bandits", "town_veterans", only_slot=cyber.SLOTS[0]) == (out, limbs, health)


def test_rank_ceiling_stump_cultures_and_untouched():
    out, limbs, _ = give("Dust Bandits", "seasoned")
    assert out == "metal" and limbs[0][0].endswith("T0") and limbs[0][2] == 40 and limbs[1][1:] == (-1, 60)
    outs = [give("The Holy Nation", "veterans", key=str(i)) for i in range(40)]
    assert {o[0] for o in outs} == {"stump", None} and all(not o[1] for o in outs)
    assert all(set(o[2]) <= {"28-gamedata.quack", "29-gamedata.quack"} for o in outs)
    assert give("Dust Bandits", "recruits") == (None, [], ["28-gamedata.quack"])
    assert give("Wildlife", "veterans") == (None, [], ["28-gamedata.quack"])


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import pytest
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
