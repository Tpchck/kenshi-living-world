"""Wanted people and the things only they carry (rules/wanted.json), two steps of the fix stream.

apply   right after living (before the steps that copy characters and squads, so every copy carries the change):
  targets   A07: the Bounties Galore targets that lack a native reward or a poster get them.
  captains  A08: a bounty on the slaver caravan boss (Shek) and an Anti-Slaver captain with an Empire bounty leading the patrols.
  heads     A17: items a dialogue asks for become death items of their owner.
follow  after the last step that copies or strips characters:
  twins     A17: world states, lines and campaigns of a unique character follow the only body the world spawns (our copy).
  carriers  A11: audit of research cost items and blueprints over the final world; listed dead links get a ruin carrier.
Records have fixed sids sid_base + n in KMM_Fix.mod; the synergy registry is read, never extended. Counters: wnt_*."""
import collections
import json
import os
import re

import kmod
from kmod import F32, Ref

from paths import ROOT

RULES = os.path.join(ROOT, "rules", "wanted.json")
CHARS = ("CHARACTER", "ANIMAL_CHARACTER")
FACTION_LISTS = ("residents", "bar squads", "default resident", "roaming squads")


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def load():
    return json.load(open(RULES, encoding="utf-8"))


def _sid(R, s, n):
    if not 0 <= n < int(R["sid_span"]):
        raise ValueError(f"wanted: sid number {n} outside the range")
    sid = f"{int(R['sid_base']) + n}-{s.mb.filename}"
    if sid in s.mb.items:
        raise RuntimeError(f"wanted: sid {sid} is taken")
    return sid


def _tier(R, row):
    lo, hi = R["tiers"][row["tier"]]
    if not lo <= row["amount"] <= hi:
        raise ValueError(f"wanted: {row['name']} reward {row['amount']} is outside the {row['tier']} tier")


def _named_by_state(ctx, s, sid):
    """A world state asks about this character: his fate changes the world."""
    states = {w.sid: w for w in ctx.all("WORLD_EVENT_STATE")}
    states.update({k: v for k, v in s.mb.items.items() if v.type_name == "WORLD_EVENT_STATE"})
    return any(r.target == sid for w in states.values() for rs in w.refs.values() for r in _live(rs))


def _bounty(ctx, s, R, row, factions, part):
    """Native reward fields on a character that has none."""
    _tier(R, row)
    c = s.mb.resolve(row["sid"])
    if c is None or c.type_name != "CHARACTER" or not ctx.in_game(c.sid):
        s.report[f"wnt_{part}_missing"] += 1
        return
    if c.values.get("unique") is True or _named_by_state(ctx, s, c.sid):
        s.report[f"wnt_{part}_skip_unique_or_state"] += 1
        return
    if int(c.values.get("bounty amount") or 0) > 0:
        s.report[f"wnt_{part}_skip_has_bounty"] += 1
        return
    have = {r.target for r in _live(c.refs.get("bounty factions", []))}
    add = [Ref(f, 0, 0, 0) for f in factions if f in ctx.M and f not in have]
    if not add and not have:
        s.report[f"wnt_{part}_no_payer"] += 1
        return
    s.change(row["sid"], values={"bounty amount": int(row["amount"]), "bounty amount fuzz": int(row["fuzz"]),
                                 "bounty chance": int(row["chance"])})
    if add:
        s.add_refs(row["sid"], "bounty factions", add)
    s.report[f"wnt_{part}_bounties"] += 1


def _targets(ctx, s, R, T):
    for row in T["bounties"]:
        like = s.mb.resolve(row["like"])
        pay = [r.target for r in _live(like.refs.get("bounty factions", []))] if like is not None else []
        _bounty(ctx, s, R, row, pay, "targets")
    tmpl = next((i for i in ctx.all("ITEM") if i.name == T["poster_template"]), None)
    if tmpl is None:
        s.report["wnt_targets_template_missing"] += 1
        return
    names = {(i.name or "").strip().lower() for i in ctx.all("ITEM")}
    names |= {(i.name or "").strip().lower() for i in s.mb.items.values() if i.type_name == "ITEM"}
    lists = {}
    for v in ctx.all("VENDOR_LIST"):
        lists.setdefault(v.name, v.sid)
    boards = [b.sid for b in ctx.all("BUILDING")
              if sum(1 for r in _live(b.refs.get("limit inventory", []))
                     if r.target in ctx.M and (ctx.M[r.target].name or "").upper().startswith("WANTED")) >= int(T["board_min_posters"])]
    made, by_list = [], collections.defaultdict(list)
    for p in T["posters"]:
        c = s.mb.resolve(p["char"])
        if c is None or not ctx.in_game(c.sid) or int(c.values.get("bounty amount") or 0) <= 0:
            s.report["wnt_targets_poster_without_reward"] += 1
            continue
        if p["name"].lower() in names:
            s.report["wnt_targets_poster_duplicate"] += 1
            continue
        item = s.new("ITEM", p["name"], template=tmpl.sid, values={"description": p["text"], "value": 0}, sid=_sid(R, s, p["n"]))
        made.append(item.sid)
        for ln in p["lists"]:
            if ln in lists:
                by_list[ln].append(item.sid)
        s.report["wnt_targets_posters"] += 1
    for ln, sids in sorted(by_list.items()):
        s.add_refs(lists[ln], "items", [Ref(x, int(T["poster_weight"]), 0, 0) for x in sids])
    for b in boards if made else []:
        s.add_refs(b, "limit inventory", [Ref(x, 0, 0, 0) for x in made])


def _captains(ctx, s, R, C):
    for row in C["slavers"]:
        _bounty(ctx, s, R, row, row["factions"], "captains")
    L = C["liberators"]
    _tier(R, L)
    if s.mb.resolve(L["template"]) is None:
        s.report["wnt_captains_missing"] += 1
        return
    rx = re.compile(L["squad_rx"], re.I)
    squads = {q.sid for q in ctx.all("SQUAD_TEMPLATE")} | {k for k, v in s.mb.items.items() if v.type_name == "SQUAD_TEMPLATE"}
    todo = []
    for q in sorted(squads):
        sq = s.mb.resolve(q)
        if sq is None or not ctx.in_game(q) or not rx.search(sq.name or "") or _live(sq.refs.get("leader", [])):
            continue
        if any(r.target == L["faction"] for r in _live(sq.refs.get("faction", []))):
            todo.append(q)
    if not todo:
        s.report["wnt_captains_no_patrol"] += 1
        return
    cap = s.new("CHARACTER", L["name"], template=L["template"], sid=_sid(R, s, L["n"]), values={
        "bounty amount": int(L["amount"]), "bounty amount fuzz": int(L["fuzz"]), "bounty chance": int(L["chance"]), "unique": False})
    cap.refs["bounty factions"] = [Ref(f, 0, 0, 0) for f in L["factions"] if f in ctx.M]
    for q in todo:
        s.add_refs(q, "leader", [Ref(cap.sid, 1, 0, 0)])
        s.report["wnt_captains_patrols_led"] += 1


def _heads(ctx, s, H):
    for x in H:
        c = s.mb.resolve(x["owner"])
        if c is None or x["item"] not in ctx.M or not ctx.in_game(c.sid):
            s.report["wnt_heads_missing"] += 1
            continue
        if any(r.target == x["item"] for r in _live(c.refs.get("death items", []))):
            s.report["wnt_heads_kept"] += 1
            continue
        s.add_refs(x["owner"], "death items", [Ref(x["item"], 1, 0, 0)])
        s.report["wnt_heads_death_items"] += 1


def apply(ctx, s):
    R = load()
    if not R.get("enabled"):
        return
    if R["targets"].get("enabled"):
        _targets(ctx, s, R, R["targets"])
    if R["captains"].get("enabled"):
        _captains(ctx, s, R, R["captains"])
    if R["twins"].get("enabled"):
        _heads(ctx, s, R["twins"]["heads"])


# ---------------------------------------------------------------------------------------------------------------------------
class World:
    """The final world as KMM_Fix sees it: pa_zone.World records, and what of it the game spawns."""

    def __init__(self, ctx, s, level_squads=()):
        import pa_zone
        self.ctx, self.s = ctx, s
        self.W = pa_zone.World(ctx, s, pa_zone.load_rules())
        self.by_type = collections.defaultdict(list)
        for sid in sorted(set(self.W.F) | set(s.mb.items)):
            it = self.W.base(sid) or s.mb.items[sid]
            if ctx.in_game(sid):
                self.by_type[it.type_name].append(sid)
        self.level = tuple(level_squads)
        self.spawn()

    def get(self, sid):
        return self.W.get(sid) if self.ctx.in_game(sid) else None

    def all(self, tname):
        return [it for it in (self.get(x) for x in self.by_type.get(tname, ())) if it is not None]

    def refs(self, it, cat):
        return [r.target for r in _live(it.refs.get(cat, []))]

    def spawn(self):
        """squads, characters and vendor lists the world spawns: the chains of tools/gear_reach.py, plus the faction default
        lists of a faction that owns a placed town (fcs.def: used beside or instead of the town lists) and level-file squads."""
        import gear_reach
        towns = gear_reach.placed_towns(self.ctx)
        typ = lambda x: getattr(self.get(x), "type_name", None)   # noqa: E731
        squads, owners = set(self.level), set()
        for tname, cats in gear_reach.SQUAD_FROM.items():
            for it in self.all(tname):
                if tname == "TOWN":
                    if it.sid not in towns:
                        continue
                    owners.update(self.refs(it, "faction"))
                for cat in cats:
                    for r in _live(it.refs.get(cat, [])):
                        if "homeless" not in cat or 0 < r.v0 < gear_reach.MAXI:
                            squads.add(r.target)
        for f in sorted(owners):
            it = self.get(f)
            if it is not None:
                for cat in FACTION_LISTS:
                    squads.update(self.refs(it, cat))
        todo = [q for q in squads if typ(q) == "SQUAD_TEMPLATE"]
        squads = set(todo)
        while todo:
            sq = self.get(todo.pop())
            for cat in gear_reach.SQUAD_NEXT:
                for t in self.refs(sq, cat):
                    if t not in squads and typ(t) == "SQUAD_TEMPLATE":
                        squads.add(t)
                        todo.append(t)
        chars = set()
        for q in squads:
            for rs in self.get(q).refs.values():
                chars.update(r.target for r in _live(rs) if typ(r.target) in CHARS)
        for it in self.all("UNIQUE_SQUAD_TEMPLATE"):
            chars.update(t for cat in ("leader", "squad") for t in self.refs(it, cat) if typ(t) in CHARS)

        def successors(seed):
            todo = list(seed)
            while todo:
                for t in self.refs(self.get(todo.pop()), "unique replacement spawn"):
                    if t not in seed and typ(t) in CHARS:
                        seed.add(t)
                        todo.append(t)
            return seed

        self.members = successors(set(chars))   # who stands in the world on his own
        for it in self.all("FACTION_CAMPAIGN"):
            chars.update(t for t in self.refs(it, "special leader") if typ(t) in CHARS)
        self.chars, self.squads, self.towns = successors(chars), squads, towns
        lists = set()
        for q in squads:
            lists.update(self.refs(self.get(q), "vendors"))
        for c in self.chars:
            lists.update(self.refs(self.get(c), "vendors") + self.refs(self.get(c), "inventory"))
        for t in towns:
            if self.get(t) is not None:
                lists.update(self.refs(self.get(t), "loot spawn"))
        for f in self.all("FACTION"):
            for cat in f.refs:
                if cat.startswith("item spawns"):
                    lists.update(self.refs(f, cat))
        self.lists = {x for x in lists if typ(x) == "VENDOR_LIST"}


def audit(V):
    """-> (dead cost items {item: [research]}, dead blueprints [research]): holders exist, the world spawns none of them."""
    research = [r for r in V.all("RESEARCH") if r.values.get("REMOVED") is not True]
    cost = collections.defaultdict(list)
    for r in research:
        for t in V.refs(r, "cost"):
            cost[t].append(r.sid)
    blue = {r.sid for r in research if r.values.get("blueprint only")}
    held, live = set(), set()

    def see(target, ok):
        held.add(target)
        if ok:
            live.add(target)

    for tname in CHARS:
        for c in V.all(tname):
            for cat in ("inventory", "death items"):
                for t in V.refs(c, cat):
                    see(t, c.sid in V.chars)
            for t in V.refs(c, "blueprints"):
                see(t, c.sid in V.chars)
    for v in V.all("VENDOR_LIST"):
        for cat in ("items", "blueprints"):
            for t in V.refs(v, cat):
                see(t, v.sid in V.lists)
    for q in V.all("SQUAD_TEMPLATE"):
        for t in V.refs(q, "special items"):
            see(t, q.sid in V.squads)
    for tname, cats in (("BUILDING_FUNCTIONALITY", ("produces", "item crafts")), ("ITEM_PLACEMENT_GROUP", ("items",)),
                        ("ARTIFACTS", ("items",)), ("DIALOGUE_LINE", ("give item", "blueprints")), ("RESEARCH", ("enable item",)),
                        ("NEW_GAME_STARTOFF", ("research",))):
        for it in V.all(tname):
            for cat in cats:
                for t in V.refs(it, cat):
                    see(t, True)
    items = {t: sorted(cost[t]) for t in sorted(cost) if V.get(t) is not None and t in held and t not in live}
    return items, sorted(t for t in blue if t in held and t not in live)


def _carriers(ctx, s, R, C):
    V = World(ctx, s, R["level_squads"])
    items, blue = audit(V)
    s.report["wnt_carriers_cost_dead"] = len(items)
    left = set(items)
    for x in C["restore"]:
        if x["item"] not in items:
            s.report["wnt_carriers_restore_not_needed"] += 1
            continue
        town = V.get(x["town"])
        if town is None or x["town"] not in V.towns or V.refs(town, "bar squads"):
            s.report["wnt_carriers_ruin_missing"] += 1
            continue
        vl = s.new("VENDOR_LIST", "KMM lost research " + x["where"], sid=_sid(R, s, x["n"]),
                   values={"items count": 1, "money item prob": F32(0.0), "money item min": 0, "money item max": 0},
                   refs={"items": [Ref(x["item"], 100, 0, 0)]})
        s.add_refs(x["town"], "loot spawn", [Ref(vl.sid, 1, 1, 0)])
        left.discard(x["item"])
        s.report["wnt_carriers_restored"] += 1
    dead = sorted(left | (set(blue) - set(C.get("accepted") or {})))
    s.report["wnt_carriers_accepted"] = len(set(blue) & set(C.get("accepted") or {}))
    s.report["wnt_carriers_dead"] = len(dead)
    for t in dead:
        s.report["wnt_carriers_dead:" + t] = 1
    return dead


def twin_map(V, reg, prefixes):
    """-> ({original unique character: its one spawned copy}, [unique originals with neither squad nor copy])."""
    copies = collections.defaultdict(set)
    for key, sid in reg.sids.items():
        head, _, orig = key.partition(":")
        c = V.get(sid)
        if head in prefixes and sid in V.members and c is not None and c.type_name == "CHARACTER":
            copies[orig].add(sid)
    out = {}
    for orig, got in sorted(copies.items()):
        c = V.get(orig)
        if c is not None and c.type_name == "CHARACTER" and c.values.get("unique") is True and orig not in V.members and len(got) == 1:
            out[orig] = next(iter(got))
    lost = sorted(k for k in reg.victims if k not in V.members and k not in out)
    return out, lost


def _twins(ctx, s, R, reg):
    import pa_zone
    T, V = R["twins"], World(ctx, s, R["level_squads"])
    twins, lost = twin_map(V, reg, set(T["prefixes"]))
    moves = collections.defaultdict(dict)   # (holder, category) -> {original: ref to the copy}
    for tname in T["holders"]:
        for it in V.all(tname):
            for cat, rs in it.refs.items():
                for r in _live(rs):
                    if r.target in twins:
                        moves[(it.sid, cat)][r.target] = Ref(twins[r.target], r.v0, r.v1, r.v2)
    for (holder, cat), m in sorted(moves.items()):
        for orig, ref in m.items():
            for t in (orig, ref.target):
                s.overrides.add((holder, "r:%s>%s" % (cat, t)))
        pa_zone._edit(ctx, s, V.W, holder, cat, put=[m[k] for k in sorted(m)], drop=sorted(m))
        s.report["wnt_twins_refs_followed"] += len(m)
    s.report["wnt_twins_followed"] = len({o for m in moves.values() for o in m})
    s.report["wnt_twins_unplaced_boss"] = len(lost)
    return twins


def follow(ctx, s, syn=None):
    R = load()
    if not R.get("enabled"):
        return
    if R["twins"].get("enabled"):
        import synergy
        _twins(ctx, s, R, syn["reg"] if syn else synergy._Reg(s.mb.filename))
    if R["carriers"].get("enabled"):
        _carriers(ctx, s, R, R["carriers"])
