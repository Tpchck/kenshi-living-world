"""Hazard lands (docs/ideas/hazard-lands.md, tools/streams/_hazard.py): on the real merged data every native squad member of an acid, gas or
burning land is protected (>= 0.6 or an immune race) after the wardrobe stream, except the rows left on purpose (armour in the slot, no source
piece). A template shared with a squad outside the land's natives is copied (sid key haz:<land>:<sid>): the copy is used only by native squads
of its land, the original is unchanged; no armour item loses its slot; the counters add up. The sid registry is a scratch copy.
python -I -X utf8 tools/test/test_hazard_lands.py  (needs the merged game data, like the build)"""
import collections
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys as _kp_sys  # noqa: E402
_kp_sys.path.insert(0, os.path.join(ROOT, "tools"))
import paths as _kp  # noqa: E402
for p in ("tools", "tools/build", "tools/streams"):
    sys.path.insert(0, os.path.join(ROOT, p))
import kmm_build  # noqa: E402
import wardrobe  # noqa: E402
import synergy  # noqa: E402
import pa_zone  # noqa: E402
import _hazard as H  # noqa: E402

tmp = tempfile.mkdtemp(prefix="hazard_test_")
shutil.copy(synergy.REG, os.path.join(tmp, "synergy_sids.json"))
synergy.REG = os.path.join(tmp, "synergy_sids.json")   # the build appends the copies' sids here, never to rules/

rules = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
ctx = kmm_build.Ctx()
M = ctx.M
snap = {"before": {}, "after": {}, "lost": [], "swap_ok": []}
orig_apply = H.Plan.apply


def spy(self, s_, changes, rep, reg):
    """Clothing of every source template right before the step writes, and again right after (the originals of copies must not move)."""
    for ch in changes.values():
        snap["before"][ch["src"]] = dict(H.clothing(M, ch["src"], s_.mb.items))
    orig_apply(self, s_, changes, rep, reg)
    for key, ch in changes.items():
        if ch["copy"]:
            c = s_.mb.items[reg.sid(key)]
            final = {r.target for r in c.refs.get("clothing", [])}
            snap["after"][ch["src"]] = dict(H.clothing(M, ch["src"], s_.mb.items))
        else:
            final = set(H.clothing(M, ch["src"], s_.mb.items))
        for t in snap["before"][ch["src"]]:
            if t in self.cat and not self.cloth(t) and t not in final:
                snap["lost"].append((M[ch["src"]].name, M[t].name))


H.Plan.apply = spy
s = kmm_build.Stream("wardrobe", "KMM_Wardrobe", ctx)
wardrobe.build(ctx, s, rules)
rep = dict(s.report)
assert rep.get("hazard_lands", 0) >= 20, rep.get("hazard_lands")
wr = json.load(open(os.path.join(ROOT, "data", "world_ref.json"), encoding="utf-8"))
cat = json.load(open(rules["catalog"], encoding="utf-8"))["items"]
plan = H.Plan(ctx, wr, cat, None, None, s.mb.items, rules["hazard_lands"])
copies = s.hazard_copies
n_inplace, n_copied = rep.get("hazard_templates_adapted", 0), rep.get("hazard_copied", 0)
assert n_copied == len(copies) and n_copied + n_inplace > 0, (n_copied, n_inplace)

# 1. no armour item lost its slot, the originals of copies did not move
assert not snap["lost"], ("armour displaced by the hazard step", snap["lost"][:5])
for src, before in snap["before"].items():
    if src in snap["after"]:
        assert snap["after"][src] == before, ("original template changed", M[src].name)

# 2. a copy is used only by native squads of its land (or by that land's squad copies)
land_sq = {n: {sid for sid in d["squads"] if not plan.passer(M[sid])} for n, d in plan.N.items()}
W = pa_zone.World(ctx, s, pa_zone.load_rules())
copy_sid = {k: synergy._Reg(s.mb.filename).sid(k) for k in copies}
sq_copies = collections.defaultdict(set)
for k, sid in synergy._Reg(s.mb.filename).sids.items():
    if k.startswith("haz:") and sid in s.mb.items and s.mb.items[sid].type_name == "SQUAD_TEMPLATE":
        sq_copies[k.split(":")[1]].add(sid)
for sid in sorted(set(W.F) | set(s.mb.items)):
    it = W.get(sid)
    if it is None or it.type_name != "SQUAD_TEMPLATE":
        continue
    for c in ("leader", "squad", "squad2", "squad3", "slaves"):
        for r in H.live(W.F, it.refs.get(c, [])):
            for k, cs in copy_sid.items():
                if r.target == cs:
                    n = copies[k]["land"]
                    assert sid in land_sq[n] or sid in sq_copies[n], ("a copy sits in a squad outside its land's natives", k, it.name)
# 3. every native member is protected, or it is a row left on purpose
left = {k: rep.get("hazard_" + k, 0) for k in ("shared_left", "armour_left", "no_source")}
n_left, squads = 0, 0
for n, d in plan.N.items():
    for sid in land_sq[n]:
        squads += 1
        for m in H.native_members(M, M[sid], d["squads"][sid]):
            if "haz:%s:%s" % (n, m.sid) in copies:
                continue
            for h in d["squads"][sid]["need"]:
                if not H.fit(M, m, M[sid], h, s.mb.items):
                    n_left += 1
                    break
assert n_left <= sum(left.values()), ("unprotected native members beyond the rows left on purpose", n_left, left)

# 4. the counters add up: a run of the step on the base view has one row per leftover and one tier counter per piece
base = H.Plan(ctx, wr, cat, None, None, None, rules["hazard_lands"])
ch, rows, brep = base.adapt()
by = collections.Counter(r[4] for r in rows)
assert brep.get("shared_left", 0) == by["shared"] and brep.get("armour_left", 0) == by["armour"] and brep.get("no_source", 0) == by["no_source"], (dict(brep), by)
assert brep["copied"] == sum(1 for c in ch.values() if c["copy"]) and brep["templates_adapted"] == sum(1 for c in ch.values() if not c["copy"])
assert sum(v for k, v in brep.items() if k.startswith("tier:")) == len(rows) - by["shared"] - by["armour"] - by["no_source"]
shutil.rmtree(tmp, ignore_errors=True)
print("ok: hazard lands", rep["hazard_lands"], "native squads", squads, "| edited in place", n_inplace, "copied", n_copied, "squads copied", rep.get("hazard_squads_copied", 0),
      "squads swapped in place", rep.get("hazard_squads_swapped", 0), "list swaps", rep.get("hazard_list_swaps", 0), "| left: shared", left["shared_left"], "armour",
      left["armour_left"], "no source", left["no_source"])
for k in sorted(rep):
    if k.startswith("hazard_tier:"):
        print("  ", k, rep[k])
for k, c in sorted(copies.items()):
    print("  copy", M[c["src"]].name, "|", c["land"], "|", sorted(M[q].name for q in c["squads"])[:4], "|", [M[t].name for t in c["add"]], "| out", [M[t].name for t in c["del"]])
print("left:", sorted({(r[0], r[2], r[4]) for r in rows if r[4] in ("shared", "armour", "no_source")}))
