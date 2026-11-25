"""Races of the fix stream (T-012): vanilla race by first loader, bases of mod races, the lists that hold a base, duplicates, traits taken
from the base, animation files. Called from fix.py; the pure helpers are covered by tools/streams/test_races.py.
Rules: rules/streams/fix.json race_link, race_dupes, race_traits, race_anim_auto."""
import re

from kmod import Ref
import _shared

FLAGS = ("no hats", "no shirts", "no shoes")   # RACE flags that shut the hat, shirt and boots slots for the whole race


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
    """(base, how): mod race sid -> vanilla base sid, and how it was found ("name" rule, "m" same male mesh, "e" same editor limits, "a" same
    animation set; the last two are loose matches). Vanilla = first loaded by a vanilla file (not the sid suffix)."""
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
    base, how = {}, {}
    for r in races:
        if van[r.sid] or r.sid not in live or r.sid in skip or ex.search(r.name or ""):
            continue
        b, key = None, None
        for rx, bn in RL.get("base_by_name", []):
            if re.search(rx, r.name or "", re.I) and bn.lower() in van_by_name:
                b = van_by_name[bn.lower()]
                key = "name"
                break
        if b is None:
            for k, f in keyf.items():
                v = f(r)
                if v and idx[k].get(v):
                    b, key = pick_base(r.name, idx[k][v]), k
                    break
        if b is not None:
            base[r.sid], how[r.sid] = b.sid, key
    return base, how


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


# ---------------------------------------------------------------- duplicates and traits (step 3)
def dedupe(ctx, s, RD):
    """A race that is a copy of another: every list that names it names the original; the copy is not playable."""
    for spec in RD.get("items", []):
        dup, orig = ctx.find(*spec["from"]), ctx.find(*spec["to"])
        n = 0
        for it in sorted(ctx.M.values(), key=lambda i: i.sid):
            if not ctx.in_game(it.sid) or it.sid == dup.sid:
                continue
            for cat in RD["race_cats"].get(it.type_name, []):
                xs = it.refs.get(cat, [])
                hit = [x for x in xs if x.target == dup.sid]
                if not hit:
                    continue
                have = {x.target for x in xs}
                if orig.sid not in have:
                    s.add_refs(it.sid, cat, [Ref(orig.sid, hit[0].v0, hit[0].v1, hit[0].v2)])
                s.change(it.sid, del_refs={cat: [dup.sid]})
                s.overrides.add((it.sid, "r:%s>%s" % (cat, dup.sid)))
                n += 1
        if dup.values.get("playable"):
            s.change(dup.sid, values={"playable": False})
        s.report["race_dupes_retargeted"] += n
        s.report["race_dupes"] += 1


def traits(ctx, s, RT, base, how, forbidden):
    """gigantic like the body's vanilla race (any base), the three slot flags like the base and extra heads of the base on a 1-head race of the
    same mesh (only where the base was found by name or mesh, and for heads only when the race name holds the base's name: Cannibal Bonespitter,
    Cyborg - Hive Prince; a Clown keeps its one face)."""
    if not RT.get("enabled", True):
        return
    M = ctx.M
    gig_mesh = {norm(r.values.get("male mesh")) for r in ctx.all("RACE") if is_van(ctx, r.sid) and r.values.get("gigantic")}
    head_max = int(RT.get("head_max", 1))
    for sid in sorted(live_races(ctx)):
        r = M.get(sid)
        if r is None or r.type_name != "RACE" or not ctx.in_game(sid) or is_van(ctx, sid) or sid in forbidden:
            continue
        b = M.get(base.get(sid))
        vals = {}
        mesh = norm(r.values.get("male mesh"))
        if not r.values.get("gigantic") and ((b is not None and b.values.get("gigantic")) or (mesh and mesh in gig_mesh)):
            vals["gigantic"] = True
            s.report["race_traits_gigantic"] += 1
        strong = b is not None and how.get(sid) in ("name", "m")
        if strong and RT.get("flags_from_base", True):
            for f in FLAGS:
                if bool(r.values.get(f)) != bool(b.values.get(f)):
                    vals[f] = bool(b.values.get(f))
                    s.report["race_traits_flag:" + f] += 1
        if vals:
            s.change(sid, values=vals)
        if strong and mesh and mesh == norm(b.values.get("male mesh")) and set(tokens(b.name)) <= set(tokens(r.name)):
            for cat in ("heads male", "heads female"):
                have = [x.target for x in r.refs.get(cat, [])]
                bh = b.refs.get(cat, [])
                if len(have) <= head_max and len(bh) > len(have):
                    s.add_refs(sid, cat, [Ref(x.target, x.v0, x.v1, x.v2) for x in bh if x.target not in have])
                    s.report["race_traits_heads:" + cat] += 1


# ---------------------------------------------------------------- animation files (step 3)
def anim_auto(ctx, s, RA):
    """Used races without animation files: a human mesh takes the donor's list (as before); any other non-animal mesh takes the list of the
    vanilla race on the same mesh, or of the donor named in rules (race_anim_auto.donors), or stays as it is."""
    if not RA.get("enabled"):
        return
    donor = ctx.find(*RA["donor"])
    dafs = donor.refs.get("animation files", [])
    used = {r.target for c in ctx.all("CHARACTER") for r in c.refs.get("race", [])}
    van_mesh = {}
    for r in sorted(ctx.all("RACE"), key=lambda x: x.sid):
        if is_van(ctx, r.sid) and r.refs.get("animation files"):
            van_mesh.setdefault(norm(r.values.get("male mesh")), r)
    donors = [(re.compile(rx, re.I), ctx.find(*d)) for rx, d in RA.get("donors", [])]
    for rc in sorted(ctx.all("RACE"), key=lambda x: x.sid):
        if rc.sid not in used or rc.sid == donor.sid or rc.refs.get("animation files"):
            continue
        mesh = norm(rc.values.get("male mesh"))
        if RA["mesh_rx"] in mesh:
            src, how = donor, "human"
        elif "\\animal\\" in mesh:
            continue   # animals carry their moves in the mesh skeleton
        elif mesh in van_mesh:
            src, how = van_mesh[mesh], "mesh"
        else:
            src, how = next(((d, "named") for rx, d in donors if rx.search(rc.name or "")), (None, None))
        if src is None:
            s.report["race_anim_none"] += 1
            continue
        s.add_refs(rc.sid, "animation files", [Ref(r.target, r.v0, r.v1, r.v2) for r in src.refs.get("animation files", [])])
        s.report["race_anim_auto"] += 1
        s.report["race_anim_auto:" + how] += 1


def begin(ctx, s, rules, forbidden=frozenset()):
    """First step of the fix stream: duplicates folded, bases found (vanilla by first loader). Returns the state the later steps share."""
    RL = rules.get("race_link") or {}
    RD = rules.get("race_dupes") or {}
    dupes = {ctx.find(*x["from"]).sid for x in RD.get("items", [])} if RD.get("enabled") else set()
    base, how = link_bases(ctx, RL, set(forbidden) | dupes) if RL.get("enabled") else ({}, {})
    s.report["race_link_mod_races"] = len(base)
    if RD.get("enabled"):
        dedupe(ctx, s, RD)
    return {"base": base, "how": how, "forbidden": set(forbidden), "dupes": dupes}
