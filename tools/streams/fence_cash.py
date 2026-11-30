"""Fence cash by land (docs/ideas/criminal-paths.md 4 item 3). Run by fix.vendor_cash_cap, the one owner of vendor money.

A fence is a trading squad with a vendor list that buys illegal or stolen goods. Its cats and refresh time follow the town it
lives in (residents, bar squads, roaming squads of a placed town; the first by sid):
  free   the town's culture bans no drug (banned_items: Hashish, Garru Dust) (the swamp, the tech hunters, the thieves)       -> `free` tier
  deep   free and its position lies at z >= deep_z (the lawless south; north is negative z)       -> `deep` tier
  strict the culture of the town bans any drug of banned_items (Holy Nation, Empire, Shek, slavers ...)            -> `strict` tier
A fence with a fixed vendor money (vanilla values up to 80 000, or capped by vendor_cash_cap) keeps it: only 0 ("by the
stock") is set. A fence in no placed town keeps the engine rule. Where the culture bans and no fence lives nothing is made:
the town has no buyer. The refresh time of fences is written here only (economy.vendor_turnover skips them)."""
import os
import re
import sys

import synergy as SY
from kmod import F32

TERMS = ("residents", "bar squads", "roaming squads")


def is_fence(q):
    return bool(q.values.get("is trader") and (q.values.get("buys illegal") or q.values.get("buys stolen"))
                and any((r.v0, r.v1, r.v2) != (2147483647,) * 3 for r in q.refs.get("vendors", [])))


def _culture(ctx, town):
    for holder in [town] + [ctx.M[r.target] for r in SY._live(town.refs.get("faction", [])) if r.target in ctx.M]:
        c = SY._live(holder.refs.get("trade culture", []))
        if c and c[0].target in ctx.M:
            return ctx.M[c[0].target]
    return None


def classes(ctx, F):
    """fence sid -> (tier, town sid, region) for every fence in a placed town."""
    d = os.path.join(SY.ROOT, "tools", "conductor")
    if d not in sys.path:
        sys.path.insert(0, d)
    import gen_conductor
    import gear_reach
    import areas
    pos = gen_conductor.town_positions(ctx.lo)
    placed = gear_reach.placed_towns(ctx)
    rm = getattr(ctx, "_pa_rm", None) or areas.RegionMap(ctx.M)
    ctx._pa_rm = rm
    banned = set(F["banned_items"])
    fences = {q.sid for q in ctx.all("SQUAD_TEMPLATE") if is_fence(q)}
    out = {}
    for t in sorted(ctx.all("TOWN"), key=SY._key):
        if t.sid not in placed or t.sid not in pos:
            continue
        cul = _culture(ctx, t)
        bans = bool(cul and banned & {r.target for r in SY._live(cul.refs.get("illegal goods", []))})
        x, z = pos[t.sid]
        reg = rm.at(x, z)
        tier = "strict" if bans else ("deep" if z >= float(F["deep_z"]) else "free")
        for c in TERMS:
            for r in SY._live(t.refs.get(c, [])):
                if r.target in fences and r.target not in out:
                    out[r.target] = (tier, t.sid, reg.name if reg else "?")
    return out


def apply(ctx, s, F):
    if not F.get("enabled"):
        return
    cls = classes(ctx, F)
    for sid in sorted(cls):
        tier, town, region = cls[sid]
        T = F["tiers"][tier]
        q = ctx.M[sid]
        vals = {}
        if not (q.values.get("vendor money") or 0):
            vals["vendor money"] = int(T["money"])
        if float(q.values.get("vendors refresh time", 24.0)) != float(T["refresh"]):
            vals["vendors refresh time"] = F32(float(T["refresh"]))
        if vals and s.change(sid, values=vals) is not None:
            s.report[f"fence_cash_{tier}"] += 1
    stolen(ctx, s, F, cls)
    s.report["fence_cash_placed"] = len(cls)
    s.report["fence_cash_unplaced"] = sum(1 for q in ctx.all("SQUAD_TEMPLATE") if is_fence(q) and q.sid not in cls)


def stolen(ctx, s, F, cls):
    """Where a fence takes stolen goods (docs/ideas/criminal-paths.md 4.9, economy-trade 19). Own switch F["stolen"].enabled.
    The flag `buys stolen` is cleared on an ordinary shop of a strict town (its culture bans a drug: the law is there) and on
    unplaced squads whose name is an ordinary shop (clear_rx: cloak, farm, armour, undertaker shops, caravans). It stays on thieves,
    bars and smugglers (keep_rx, keep_factions) and on every fence of a free or deep town. `buys illegal` is not touched.
    The per-item law of stock.py stays the owner of what counts as contraband; this only decides which buyers exist."""
    S = F.get("stolen") or {}
    if not S.get("enabled"):
        return
    keep_rx, clear_rx = re.compile(S["keep_rx"]), re.compile(S["clear_rx"])
    keep_f = set(S["keep_factions"])
    for q in sorted((x for x in ctx.all("SQUAD_TEMPLATE") if is_fence(x) and x.values.get("buys stolen")), key=SY._key):
        facs = {ctx.M[r.target].name for r in SY._live(q.refs.get("faction", [])) if r.target in ctx.M}
        if keep_rx.search(q.name) or facs & keep_f:
            continue
        tier = cls[q.sid][0] if q.sid in cls else None
        if tier == "strict" or (tier is None and clear_rx.search(q.name)):
            if s.change(q.sid, values={"buys stolen": False}) is not None:
                s.report["fence_stolen_cleared_" + ("strict" if tier else "unplaced")] += 1
