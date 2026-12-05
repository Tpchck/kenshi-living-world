"""Chances of the weapon variants that stream wardrobe adds. Confirmed from saves: for every CHARACTER and every slot (val1)
the engine makes one roll 0-100, walks the list in merge order, adds up val2 and takes the ref whose span holds the roll.
A sum under 100 leaves the rest unarmed; a ref past the first 100 never comes out. Variants appended behind a full slot are
dead, so the slot is dealt anew: the armed chance stays what the list with the variants gives now, the added variants get at
least `added_share` percent of it, the old live refs shrink to the rest (never above their old chance), old dead refs get 0 so
that none of them comes alive. Refs keep their place in the list."""
import collections


def spans(chances):
    """Effective percent of each ref of one slot, in list order."""
    out, cum = [], 0
    for c in chances:
        c = max(0, c)
        out.append(max(0, min(100, cum + c) - min(100, cum)))
        cum += c
    return out


def split(total, weights):
    """`total` as integers in proportion to `weights` (largest remainder, ties to the earlier one). Every part is at least 1
    while the total allows it."""
    base = sum(weights)
    if total <= 0 or base <= 0:
        return [0] * len(weights)
    out = [total * w // base for w in weights]
    order = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % base), i))
    for i in order[:total - sum(out)]:
        out[i] += 1
    for i in range(len(out)):
        if out[i] == 0 and weights[i]:
            top = max(range(len(out)), key=lambda j: (out[j], -j))
            if out[top] > 1:
                out[top] -= 1
                out[i] = 1
    return out


def deal(prior, added, share):
    """One slot: `prior` and `added` are lists of val2. -> (new prior, new added). A slot with nothing armed before the
    variants is left as it is."""
    live = spans(prior)
    old = sum(live)
    if not old:
        return list(prior), list(added)
    armed = sum(spans(list(prior) + list(added)))   # nobody goes unarmed more often than with the variants appended
    kept = min(old, armed - (armed * share + 50) // 100)
    return split(kept, live), split(armed - kept, added)


def refill(before, after):
    """A later step cuts weapons of a dealt character (place caps): the refs set to 0 cannot come alive by themselves, so the
    armed chance of each slot is restored. before / after: live refs of the list. -> {target: new ref} for refs of `after`."""
    def by_slot(refs):
        out = collections.defaultdict(list)
        for r in refs:
            out[r.v1].append(r)
        return out
    out, old = {}, by_slot(before)
    for slot, left in by_slot(after).items():
        armed = sum(spans([r.v2 for r in old.get(slot, [])]))
        got = spans([r.v2 for r in left])
        if sum(got) >= armed:
            continue
        live = [i for i, e in enumerate(got) if e]
        want = dict(zip(live, split(armed, [got[i] for i in live]))) if live else {0: armed}   # none left: the first one back
        for i, v in sorted(want.items()):
            r = left[i]
            if v != r.v2:
                out[r.target] = type(r)(r.target, r.v0, r.v1, v)
    return out


def apply(pending, records, alive, protected, cfg, report):
    """pending: records of the stream (sid, refs, dels). records: sid -> CHARACTER as the game has it before the stream.
    alive(target): the game has the weapon. protected(target): a signature model (T5 or relic). A protected slot is not dealt
    anew: nothing in it changes. Changed old refs go to rec["wrew"]. -> sids of the dealt characters (for refill)."""
    dealt = set()
    if not cfg.get("enabled"):
        return dealt
    share = max(0, min(100, int(cfg.get("added_share", 35))))
    for rec in pending:
        new = rec["refs"].get("weapons")
        ch = records.get(rec["sid"]) if new else None
        if ch is None:
            continue
        gone = set(rec["dels"].get("weapons", []))
        old = [r for r in ch.refs.get("weapons", []) if r.target not in gone and r.v0 > 0 and alive(r.target)]
        have = {r.target for r in old}
        slots = collections.defaultdict(list)
        for r in new:
            if r.target not in have:
                slots[r.v1].append(r)
        for slot in sorted(slots):
            added = slots[slot]
            prior = [r for r in old if r.v1 == slot]
            live = spans([r.v2 for r in prior])
            held = [r for r, e in zip(prior, live) if e]
            if not held:
                report["weapon_share:slot_new"] += 1
                continue
            signature = any(protected(r.target) for r in held)
            if signature or (ch.values.get("unique") and len(held) == 1 and sum(live) == 100):
                report["weapon_share:kept_" + ("signature" if signature else "unique")] += 1
                continue
            was, ours = deal([r.v2 for r in prior], [r.v2 for r in added], share)
            for r, v in zip(prior, was):
                if v != r.v2:
                    rec.setdefault("wrew", []).append(type(r)(r.target, r.v0, r.v1, v))
            for r, v in zip(added, ours):
                r.v2 = v
            report["weapon_share:slots"] += 1
            dealt.add(rec["sid"])
    return dealt
