"""A correction of stream wardrobe, change records only (rules/streams/wardrobe.json):
guard_heavy: the ordinary guards of caravans and shops wear heavy elite armour (T5 or relic with a high cut bonus) rarely.
The weight of such a ref drops so that all of them together stay within max_share per character, under a weighted pick as
under one cumulative roll; weight taken from a full slot goes to its heaviest other item. The items stay in the game."""
import collections
import re

from kmod import Ref


def rare_heavy(slots, heavy, share):
    """slots: [[(target, weight)]] of one character's clothing. -> {target: new weight} so that the heavy refs of all slots
    together are worn by at most share percent of the characters."""
    n = sum(t in heavy and w > 0 for sl in slots for t, w in sl)
    out = {}
    if not n:
        return out
    each = max(1, share // n)
    for sl in slots:
        old = dict(sl)
        total = sum(max(0, w) for w in old.values())
        new = {t: min(w, each) for t, w in sl if t in heavy and w > 0}
        freed = sum(old[t] - w for t, w in new.items())
        if not freed:
            continue
        other = [(w, t) for t, w in sl if t not in heavy and w > 0]
        short = min(100, total) - (total - freed)
        if other:   # a slot with another item stays full: the share of a heavy ref is then its weight over at least 100
            top = max(other)
            add = max(short, 100 - (total - freed))
            if add > 0:
                new[top[1]] = top[0] + add
        out.update({t: w for t, w in new.items() if w != old[t]})
    return out


def apply(ctx, s, rules, tier):
    """tier(sid): arms tier of an item."""
    G = rules.get("guard_heavy") or {}
    if G.get("enabled"):
        rx = re.compile(G["name_rx"], re.I)
        leaders = {r.target for t in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") for q in ctx.all(t)
                   for r in q.refs.get("leader", [])}

        def heavy(t):
            it = ctx.M[t]
            return (it.type_name == "ARMOUR" and tier(t) in G["tiers"]
                    and it.values.get("cut def bonus", 0) >= G["min_cut"])
        for sid in sorted(c.sid for c in ctx.all("CHARACTER") if rx.search((c.name or "").strip())):
            if not ctx.in_game(sid):
                continue
            ch = s.mb.resolve(sid)   # with this stream's pending change
            if sid in leaders or ch.values.get("unique"):
                s.report["guard_heavy:kept_elite"] += 1
                continue
            refs = {r.target: r for r in ch.refs.get("clothing", []) if r.target in ctx.M and r.v0 > 0 and r.v1 > 0}
            slots = collections.defaultdict(list)
            for t, r in refs.items():
                slots[ctx.M[t].values.get("slot")].append((t, r.v1))
            new = rare_heavy(list(slots.values()), {t for t in refs if heavy(t)}, int(G["max_share"]))
            if not new:
                continue
            it = s.mb.items.get(sid) or s.change(sid)
            kept = [r for r in it.refs.get("clothing", []) if r.target not in new]
            it.refs["clothing"] = kept + [Ref(t, refs[t].v0, w, refs[t].v2) for t, w in sorted(new.items())]
            s.report["guard_heavy:chars"] += 1
