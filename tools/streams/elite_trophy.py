r"""Top-tier gear leaves the shops: the best armour and weapon models stay on strong squads, in lairs, ruins and the craft tree.

Rules: rules/elite_trophy.json (enabled=false by default). Runs last in the fix stream (tools/streams/fix.py).

Vanilla reuses one VENDOR_LIST for a shop and for lair or ruin containers ("armour king" fills the Armour King's shelves
and the Fort Armory). So the source list is never edited. For every list a trader squad (SQUAD_TEMPLATE "is trader") sells
from and that holds top-tier items, a copy "<name> (shop)" is made without them, and the trader squads are pointed at the
copy. Lair, ruin and loot containers keep the full list.
An item is top-tier when its tier after the ARMS normalisation (tools/arms_audit.py plan) is in "tiers".
An item leaves the shops only if it can be obtained elsewhere: worn or carried by a character, in a list used by a
non-trader squad or by TOWN "loot spawn", in ARTIFACTS, or unlocked by research. "min_left" keeps the weakest top-tier
items when a shop category would go empty. Blueprint categories are copied unchanged.
Save: a trader already in the save keeps the stock it rolled; the new list applies from its next restock (not checked in game).

python -I -X utf8 tools\streams\elite_trophy.py      dry run on the current build (reads build/KMM_*.mod, writes nothing)
"""
import collections
import json
import os
import sys

ROOT = r"C:\KenshiModMap"
RULES = os.path.join(ROOT, "rules", "elite_trophy.json")
CATS = ("clothing", "weapons")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402


def load_rules():
    return json.load(open(RULES, encoding="utf-8"))


def cur_refs(ctx, s, sid, cat):
    """Refs of a record as they will be after this stream: context plus the stream's pending delta."""
    lst = {r.target: r for r in ctx.M[sid].refs.get(cat, [])}
    d = s.mb.items.get(sid) if s is not None else None
    if d is not None:
        for r in d.refs.get(cat, []):
            if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                lst.pop(r.target, None)
            else:
                lst[r.target] = r
    return list(lst.values())


def plan(ctx, cfg=None, s=None, skip_squads=()):
    """-> ({list sid: {"refs": {cat: [Ref]}, "drop": {cat: [sid]}, "squads": [(squad sid, Ref)]}}, report). Read only."""
    import arms_audit
    cfg = cfg or load_rules()
    tiers = set(cfg.get("tiers", ("T5", "RELIC")))
    top = {sid: p["x1"] for sid, p in arms_audit.plan(ctx)["plan"].items() if p["t1"] in tiers}
    M = ctx.M
    rep = collections.Counter()
    use, loot = collections.defaultdict(list), set()
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        refs = cur_refs(ctx, s, sq.sid, "vendors")
        if sq.values.get("is trader"):
            if sq.sid in skip_squads:
                rep["squads_skipped_other_stream"] += 1
                continue
            for r in refs:
                use[r.target].append((sq.sid, r))
        else:
            loot.update(r.target for r in refs)
    for t in ctx.all("TOWN"):
        loot.update(r.target for r in t.refs.get("loot spawn", []))
    src = set()   # other ways to get an item
    for c in ctx.all("CHARACTER"):
        for k in ("clothing", "weapons", "inventory", "backpack", "crossbows"):
            src.update(r.target for r in c.refs.get(k, []))
    for v in loot:
        if v in M:
            for k in ("items",) + CATS:
                src.update(r.target for r in M[v].refs.get(k, []))
    for a in ctx.all("ARTIFACTS"):
        for refs in a.refs.values():
            src.update(r.target for r in refs)
    for r_ in ctx.all("RESEARCH"):
        for k in ("enable armour", "enable weapon model", "enable item", "blueprint item"):
            src.update(r.target for r in r_.refs.get(k, []))
    min_left = int(cfg.get("min_left", 1))
    rep["shop_lists"] = len(use)
    out = {}
    for v in sorted(use):
        vl = M.get(v)
        if vl is None or vl.type_name != "VENDOR_LIST" or "-KMM_" in v or not ctx.in_game(v):
            continue
        drop = {}
        for cat in CATS:
            refs = cur_refs(ctx, s, v, cat)
            hit = [r.target for r in refs if r.target in top]
            d = [t for t in hit if t in src]
            rep["kept_no_other_source"] += len(hit) - len(d)
            left = len(refs) - len(d)
            if left < min_left and d:   # keep the weakest top-tier items so the shelf is not empty
                d.sort(key=lambda t: (top[t], t))
                keep = min(len(d), min_left - left)
                d = d[keep:]
                rep["kept_min_left"] += keep
            if d:
                drop[cat] = sorted(d)
                rep["refs_removed:" + cat] += len(d)
        if not drop:
            continue
        cats = set(vl.refs) | set(drop)
        d0 = s.mb.items.get(v) if s is not None else None
        if d0 is not None:
            cats |= set(d0.refs)
        refs = {}
        for cat in sorted(cats):
            gone = set(drop.get(cat, ()))
            refs[cat] = [Ref(r.target, r.v0, r.v1, r.v2) for r in cur_refs(ctx, s, v, cat) if r.target not in gone]
        out[v] = {"refs": refs, "drop": drop, "squads": use[v]}
        rep["lists_shared_with_loot" if v in loot else "lists_shop_only"] += 1
    rep["lists_copied"] = len(out)
    rep["squads_repointed"] = len({q for d in out.values() for q, _ in d["squads"]})
    rep["items_removed"] = len({t for d in out.values() for ts in d["drop"].values() for t in ts})
    return out, rep


def apply(ctx, s):
    """Last step of the fix stream. Does nothing unless rules/elite_trophy.json has enabled=true."""
    cfg = load_rules()
    if not cfg.get("enabled"):
        return
    out, rep = plan(ctx, cfg, s)
    for v, d in sorted(out.items()):
        clone = s.new("VENDOR_LIST", (ctx.M[v].name or "list") + " (shop)", refs=d["refs"], template=v)
        for q, r in d["squads"]:
            s.change(q, del_refs={"vendors": [v]}, set_refs={"vendors": [Ref(clone.sid, r.v0, r.v1, r.v2)]})
    for k, n in rep.items():
        s.report["elite_trophy:" + k] = n


def main():
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmm_build
    ctx = kmm_build.Ctx()
    touched = set()   # trader squads whose "vendors" another stream already changes: one field, one stream
    for name, mod in kmm_build.DATA_STREAMS:
        p = os.path.join(ROOT, "build", mod, mod + ".mod")
        if os.path.exists(p):
            m = kmod.read(p)
            if name != "fix":
                touched |= {it.sid for it in m.items if it.type_name == "SQUAD_TEMPLATE" and it.change != kmod.CHANGE_NEW and "vendors" in it.refs}
            kmod.apply(ctx.M, m)
    ctx._reindex()
    cfg = load_rules()
    out, rep = plan(ctx, cfg, skip_squads=touched)
    print("elite_trophy dry run: enabled =", bool(cfg.get("enabled")), "| tiers", cfg.get("tiers"))
    for k, v in sorted(rep.items()):
        print(f"  {k}: {v}")
    rows = sorted(((sum(len(x) for x in d["drop"].values()), ctx.M[v].name) for v, d in out.items()), reverse=True)
    print("  most affected lists:", rows[:10])


if __name__ == "__main__":
    main()
