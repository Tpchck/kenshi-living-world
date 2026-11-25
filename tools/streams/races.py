"""Races of the fix stream (T-012): vanilla race by first loader, bases of mod races, the lists that hold a base.
Called from fix.py; the pure helpers are covered by tools/streams/test_races.py. Rules: rules/streams/fix.json race_link."""
import re

from kmod import Ref
import _shared


# ---------------------------------------------------------------- pure helpers
def norm(v):
    return str(v or "").strip().lower().replace("/", "\\")


def tokens(name):
    return re.findall(r"[a-z0-9]+", (name or "").lower())


def pick_base(name, cands):
    """The vanilla race closest by name among those that share the body: same first word, then most shared words, then fewest extra."""
    tk = tokens(name)
    first = tk[0] if tk else ""

    def score(c):
        ct = tokens(c.name)
        return (bool(ct) and ct[0] == first, len(set(tk) & set(ct)), -len(set(ct) - set(tk)), bool(c.values.get("playable")))
    return max(sorted(cands, key=lambda c: c.sid), key=score)


# ---------------------------------------------------------------- views
def is_van(ctx, sid):
    return _shared.is_vanilla(ctx, sid)


def live_races(ctx):
    """Races that live in the world: a character, a squad override, a start or a faction names them."""
    live = set()
    for it in ctx.M.values():
        if not ctx.in_game(it.sid):
            continue
        for c in {"CHARACTER": ("race",), "SQUAD_TEMPLATE": ("race override",), "UNIQUE_SQUAD_TEMPLATE": ("race override",),
                  "NEW_GAME_STARTOFF": ("force race",), "FACTION": ("races",)}.get(it.type_name, ()):
            live.update(x.target for x in it.refs.get(c, []))
    return live


# ---------------------------------------------------------------- bases and lists
def link_bases(ctx, RL, skip=frozenset()):
    """Mod race sid -> vanilla base sid. Vanilla = first loaded by a vanilla file (not the sid suffix)."""
    races = ctx.all("RACE")
    van = {r.sid: is_van(ctx, r.sid) for r in races}
    van_by_name = {(r.name or "").strip().lower(): r for r in races if van[r.sid]}
    live = live_races(ctx)
    keyf = {"m": lambda r: norm(r.values.get("male mesh")), "e": lambda r: norm(r.values.get("editor limits")),
            "a": lambda r: tuple(sorted(x.target for x in r.refs.get("animation files", [])))}
    idx = {k: {} for k in keyf}
    for r in races:
        if van[r.sid]:
            for k, f in keyf.items():
                v = f(r)
                if v:
                    idx[k].setdefault(v, []).append(r)
    ex = re.compile(RL["exclude_rx"], re.I)
    base = {}
    for r in races:
        if van[r.sid] or r.sid not in live or r.sid in skip or ex.search(r.name or ""):
            continue
        b = None
        for rx, bn in RL.get("base_by_name", []):
            if re.search(rx, r.name or "", re.I) and bn.lower() in van_by_name:
                b = van_by_name[bn.lower()]
                break
        if b is None:
            for k, f in keyf.items():
                v = f(r)
                if v and idx[k].get(v):
                    b = pick_base(r.name, idx[k][v])
                    break
        if b is not None:
            base[r.sid] = b.sid
    return base


def link_lists(ctx, s, RL, base):
    """Every list that holds a base also holds its mod race. ARMOUR and ITEM `races` / `races exclude` of every item in the game (vanilla
    and mod: the clipping gear of a body is the same for both), the other lists only on records a vanilla file made."""
    every = set(RL.get("all_origin_types", []))
    for it in list(ctx.M.values()):
        cats = RL["cats"].get(it.type_name)
        if not cats or not ctx.in_game(it.sid):
            continue
        if it.type_name not in every and not is_van(ctx, it.sid):
            continue
        for c in cats:
            xs = it.refs.get(c)
            if not xs:
                continue
            have = {x.target: x for x in xs}
            add = [Ref(rs, have[bs].v0, have[bs].v1, have[bs].v2) for rs, bs in sorted(base.items()) if bs in have and rs not in have]
            if add:
                s.add_refs(it.sid, c, add)
                s.report["race_link_refs:" + it.type_name + "." + c] += len(add)


def begin(ctx, s, rules, forbidden=frozenset()):
    """First step of the fix stream: bases found (vanilla by first loader). Returns the state the later steps share."""
    RL = rules.get("race_link") or {}
    base = link_bases(ctx, RL, set(forbidden)) if RL.get("enabled") else {}
    s.report["race_link_mod_races"] = len(base)
    return {"base": base, "forbidden": set(forbidden)}
