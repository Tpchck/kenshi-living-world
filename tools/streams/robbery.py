"""Robbery (docs/decisions/0013 stage 3, playtest word 28.11): a robber takes almost all cats, and more bandit squads loot.

Our own DIALOGUE on the looting event, in rules/streams/behavior.json `robbery`; the third-party "Money theft" records are not
edited. Vanilla levers only:
- amount ladder: one reply per tier, each passing for one money band (money >= tier and < next tier), so the reply does not depend
  on how the engine chooses among replies. Tiers grow by at most `ratio`, so less than a quarter of the wallet stays even if
  TAKE_MONEY cannot take more than the wallet holds. No squad-size or town-level branches.
- the same sum goes to the robber as money items ("give item" on the reply of the downed character).
- in the listed DIALOGUE_PACKAGEs our dialogue takes the place of the third-party line (its package ref is removed there).
- listed bandit road squads without any loot task get the looting variant of their patrol package.
New records have fixed sids (`sid_base` + offset), so the sequential KMM sids do not move."""
from kmod import DELETED_REF, F32, Ref

T_ME, T_TARGET = 0, 1                  # TalkerEnum
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2
DC_PLAYERMONEY, DC_TARGET_IN_TALKING_RANGE, DC_IS_PLAYER, DC_IS_KO = 2, 16, 36, 41   # DialogConditionEnum
DA_TAKE_MONEY = 8
LOOT_EVENTS = (32, 33)                 # EV_LOOTING_WEAPON_ONLY, EV_LOOTING_EVERYTHING
OFF_ACTION, OFF_OPEN, OFF_TAKE, OFF_GIVE, SID_SPAN = 1, 50, 100, 400, 1000
MAX_TIERS = 200


def _floor2(x):
    """x rounded down to two significant digits (keeps the number of money items small)."""
    unit = 1
    while x // unit >= 100:
        unit *= 10
    return x // unit * unit


def ladder(first, ratio, top):
    """Fine amounts from `first` up to the first one >= `top`; each step is at most `ratio` of the one before."""
    out = [int(first)]
    while out[-1] < top:
        nxt = _floor2(int(out[-1] * ratio + 1e-9))
        if nxt <= out[-1]:
            raise RuntimeError(f"robbery: the ladder does not grow at {out[-1]} (ratio {ratio})")
        out.append(nxt)
        if len(out) > MAX_TIERS:
            raise RuntimeError("robbery: too many tiers")
    return out


def coins(amount, items):
    """[(item sid, count)] that sums to `amount`; items = [[sid, value]]."""
    out, left = [], int(amount)
    for sid, value in sorted(items, key=lambda x: -x[1]):
        n, left = divmod(left, int(value))
        if n:
            out.append((sid, n))
    if left:
        raise RuntimeError(f"robbery: {amount} cannot be paid with the money items")
    return out


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != DELETED_REF]


def _dialogue(ctx, s, R):
    M = ctx.M
    for sid, value in R["money_items"]:
        it = M.get(sid)
        if it is None or it.type_name != "ITEM" or it.values.get("item function") != 14 or int(it.values.get("value", 0)) != value:
            raise RuntimeError(f"robbery: {sid} is not a money item worth {value}")
    base = int(R["sid_base"])

    def new(offset, tname, name, **kw):
        if not 0 <= offset < SID_SPAN:
            raise RuntimeError(f"robbery: sid offset {offset} out of range")
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"robbery: sid {sid} is taken")
        return s.new(tname, name, sid=sid, **kw)

    actions = {}

    def action(key, values):
        if key not in actions:
            actions[key] = new(OFF_ACTION + len(actions), "DIALOG_ACTION", "DIALOG_ACTION", values=values)
        return actions[key].sid

    def cond(cname, cmp, who, value):
        return Ref(action(("c", cname, cmp, who), {"compare by": cmp, "condition name": cname, "tag": 0, "who": who}), value, 0, 0)

    def line(offset, speaker, texts, score=0, **refs):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": score,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": t for i, t in enumerate(texts)})
        return new(offset, "DIALOGUE_LINE", "DIALOGUE_LINE", values=v, refs={k.replace("_", " "): x for k, x in refs.items() if x})

    still_down = [cond(DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1), cond(DC_IS_KO, CE_EQUALS, T_TARGET, 1)]
    tiers = ladder(R["first"], R["ratio"], R["top"])
    take = []
    for i, amount in enumerate(tiers):
        band = [cond(DC_PLAYERMONEY, CE_MORE_THAN, T_ME, amount - 1)]
        if i + 1 < len(tiers):
            band.append(cond(DC_PLAYERMONEY, CE_LESS_THAN, T_ME, tiers[i + 1]))
        give = line(OFF_GIVE + i, T_TARGET, ["..."], give_item=[Ref(sid, n, 0, 0) for sid, n in coins(amount, R["money_items"])])
        reply = line(OFF_TAKE + i, T_ME, R["text_take"], score=i, conditions=band + still_down,
                     effects=[Ref(action("take", {"action name": DA_TAKE_MONEY}), amount, 0, 0)], lines=[Ref(give.sid, 0, 0, 0)])
        take.append(Ref(reply.sid, 0, 0, 0))
    opening = line(OFF_OPEN, T_ME, R["text_open"], lines=take)
    root = [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1), cond(DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1),
            cond(DC_PLAYERMONEY, CE_MORE_THAN, T_ME, R["min_money"]), cond(DC_IS_KO, CE_EQUALS, T_TARGET, 1)]
    D = R["dialogue"]
    dlg = new(0, "DIALOGUE", "KMM robbery: cats", values={
        "for enemies": True, "locked": False, "monologue": True, "one at a time": True,
        "chance permanent": F32(D["chance_permanent"]), "chance temporary": F32(D["chance_temporary"]),
        "repetition limit": D["repetition_limit"], "score bonus": D["score_bonus"], "target is type": 0, "tag": "KMM_Rob"},
        refs={"conditions": root, "lines": [Ref(opening.sid, 0, 0, 0)]})
    s.report["robbery_tiers"] = len(tiers)
    s.report["robbery_top_amount"] = tiers[-1]
    return dlg


def _packages(ctx, s, R, dlg):
    old = R["replaces"]
    for sid, (name, event) in R["packages"].items():
        it = ctx.M.get(sid)
        if it is None or it.type_name != "DIALOGUE_PACKAGE" or it.name != name or event not in LOOT_EVENTS:
            raise RuntimeError(f"robbery: package {sid} {name!r} not found or bad event {event}")
        if any(r.target == old for r in _live(it, "dialogs")):
            s.change(sid, del_refs={"dialogs": [old]})
            s.report["robbery_mod_line_removed"] += 1
        s.add_refs(sid, "dialogs", [Ref(dlg.sid, event, 0, 0)])
        s.report["robbery_packages"] += 1


def _has_task(M, it, tasks, seen):
    """True if the record or an AI package reachable from it names a loot task."""
    if it.sid in seen:
        return False
    seen.add(it.sid)
    for cat in it.refs:
        for r in _live(it, cat):
            if r.target in tasks:
                return True
            sub = M.get(r.target)
            if sub is not None and sub.type_name == "AI_PACKAGE" and _has_task(M, sub, tasks, seen):
                return True
    return False


def _looters(ctx, s, L):
    M = ctx.M
    plain, loot = L["from"][0], L["to"][0]
    for sid, name in (L["from"], L["to"]):
        it = M.get(sid)
        if it is None or it.type_name != "AI_PACKAGE" or it.name != name:
            raise RuntimeError(f"robbery: AI package {sid} {name!r} not found")
    tasks = set(L["loot_tasks"])
    factions = set(L["factions"])
    seen_factions = set()
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda x: x.sid):
        f = [M[r.target].name for r in _live(sq, "faction") if r.target in M]
        if not f or f[0] not in factions:
            continue
        old = [r for r in _live(sq, "AI packages") if r.target == plain]
        if not old or any(w.lower() in sq.name.lower() for w in L["skip_name"]) or _has_task(M, sq, tasks, set()):
            continue
        if _live(sq, "squad2"):   # the looting patrol has no "follow leader" for squad2 members
            s.report["robbery_looters_skipped_squad2"] += 1
            continue
        s.change(sq.sid, del_refs={"AI packages": [plain]})
        s.add_refs(sq.sid, "AI packages", [Ref(loot, old[0].v0, old[0].v1, old[0].v2)])
        s.report["robbery_looting_squads"] += 1
        seen_factions.add(f[0])
    s.report["robbery_looting_factions"] = len(seen_factions)


def apply(ctx, s, R):
    if not R.get("enabled"):
        return
    _packages(ctx, s, R, _dialogue(ctx, s, R))
    L = R.get("looters") or {}
    if L.get("enabled"):
        _looters(ctx, s, L)
