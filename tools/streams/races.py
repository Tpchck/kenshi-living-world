"""Races of the fix stream (T-012): vanilla race by first loader, bases of mod races, the lists that hold a base, duplicates, traits taken
from the base, animation files. Called from fix.py; the pure helpers are covered by tools/streams/test_races.py.
Slots (step 4): every fitting slot open to mod races, monsters bare except their own gear, a per-race slot report.
Rules: rules/streams/fix.json race_link, race_dupes, race_traits, race_anim_auto, race_slots."""
import collections
import json
import os
import re

import kmod
from kmod import Ref
import _shared

SLOT = {"hat": 3, "eyes": 4, "body": 5, "legs": 6, "shirt": 8, "boots": 9, "gloves": 10, "neck": 11, "belt": 14}   # AttachSlot of the clothing slots
SLOT_NAME = {v: k for k, v in SLOT.items()}
FLAG_OF_SLOT = {3: "no hats", 8: "no shirts", 9: "no shoes"}   # RACE flags that shut a slot for the whole race
FLAGS = tuple(FLAG_OF_SLOT.values())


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


def fit_bases(ctx, FA, base, forbidden=frozenset()):
    """race sid -> body sid for the equipment-only link (race_slots.fit_as): races matching a rule's name pattern, and the mod races whose base
    is one of them (a copy stays equal to its base)."""
    if not (FA or {}).get("enabled"):
        return {}
    fit = {}
    for rx, spec in FA["items"]:
        body = ctx.find(*spec).sid
        hit = [r.sid for r in ctx.all("RACE") if r.sid != body and r.sid not in forbidden and re.search(rx, r.name or "", re.I)]
        if not hit:
            raise RuntimeError("race_slots fit_as: no race matches %r" % rx)
        fit.update({sid: body for sid in hit})
    fit.update({m: fit[b] for m, b in base.items() if b in fit and m not in fit})
    return fit


def fit_lists(ctx, s, fit):
    """Equipment only: an ARMOUR or ITEM whose allow list lets the body wear it gets the race on that list too. Only additions to `races`:
    an open item is never given a list, exclusions stay as their authors wrote them, dialogue, damage bonus and race groups are untouched."""
    for it in list(_view_records(ctx, s)):
        if it.type_name not in ("ARMOUR", "ITEM"):
            continue
        allow = _view_refs(s, it, "races")
        if not allow:
            continue
        excl = set(_view_refs(s, it, "races exclude"))
        add = [Ref(r, 0, 0, 0) for r, body in sorted(fit.items()) if body in allow and body not in excl and r not in allow and r not in excl]
        if add:
            s.add_refs(it.sid, "races", add)
            s.report["race_fit_refs:" + it.type_name] += len(add)


def astartes_bonus(ctx, s, AB):
    """Weapons with a damage bonus against the source race (Greenlander) get the same percent against every race matching to_rx (Astartes).
    Own row beside race_link (which keeps race damage out). Additions only; returns the number of weapons changed."""
    if not (AB or {}).get("enabled"):
        return 0
    src = ctx.find(*AB["from"]).sid
    to = sorted(r.sid for r in ctx.all("RACE") if re.search(AB["to_rx"], r.name or "", re.I))
    if not to:
        raise RuntimeError("astartes_bonus: no race matches %r" % AB["to_rx"])
    cat, n = AB["cat"], 0
    for it in list(_view_records(ctx, s)):
        if it.type_name not in AB["types"]:
            continue
        mine = {x.target: x for x in it.refs.get(cat, [])}
        if src not in mine:
            continue
        have = set(_view_refs(s, it, cat))
        add = [Ref(r, mine[src].v0, mine[src].v1, mine[src].v2) for r in to if r not in have]
        if add:
            s.add_refs(it.sid, cat, add)
            s.report["astartes_bonus_refs:" + it.type_name] += len(add)
            n += 1
    s.report["astartes_bonus_weapons"] = n
    return n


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
    ex_mods = set()
    ex_path = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules", "excluded_mods.json"))
    if os.path.exists(ex_path):
        ex_mods = set(json.load(open(ex_path, encoding="utf-8")).get("mods", []))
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
        refs = [Ref(r.target, r.v0, r.v1, r.v2) for r in src.refs.get("animation files", [])
                if r.target.split("-", 1)[-1] not in ex_mods]
        if not refs:
            continue
        s.add_refs(rc.sid, "animation files", refs)
        s.report["race_anim_auto"] += 1
        s.report["race_anim_auto:" + how] += 1


def strip_dropped_anims(ctx, s):
    """Remove live `animation files` refs targeting mods in rules/excluded_mods.json from used or playable RACE records."""
    ex_path = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules", "excluded_mods.json"))
    if not os.path.exists(ex_path):
        return
    ex_mods = set(json.load(open(ex_path, encoding="utf-8")).get("mods", []))
    if not ex_mods:
        return
    used = {r.target for c in ctx.all("CHARACTER") for r in c.refs.get("race", [])}
    for rc in sorted(ctx.all("RACE"), key=lambda x: x.sid):
        if rc.sid not in used and not rc.values.get("playable"):
            continue
        cur = s.mb.resolve(rc.sid) if hasattr(s, "mb") else rc
        bad = list(dict.fromkeys(
            r.target for r in (cur.refs.get("animation files", []) if cur is not None else [])
            if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target.split("-", 1)[-1] in ex_mods
        ))
        if bad:
            if rc.sid in s.mb.items and not (s.mb.items[rc.sid].save_data & kmod.CHANGE_CHANGED):
                drop_s = set(bad)
                it_r = s.mb.items[rc.sid]
                it_r.refs["animation files"] = [r for r in it_r.refs.get("animation files", []) if r.target not in drop_s]
            else:
                s.change(rc.sid, del_refs={"animation files": bad})
            s.report["race_dropped_anims_stripped"] += len(bad)
            s.report["race_dropped_anims_races"] += 1


# ---------------------------------------------------------------- slots (step 4)
def allowed(allow, excl, race, slot, flags):
    """May `race` wear an item of this slot with these `races` / `races exclude` sets, given the race's flags."""
    f = FLAG_OF_SLOT.get(slot)
    if f and flags.get(f):
        return False
    return (not allow or race in allow) and race not in excl


def slot_gaps(items, race, base, flags_race, flags_base):
    """items: [(sid, slot, allow, excl)]. Returns (missing, extra): the base may wear it and the race may not / the other way round."""
    missing, extra = [], []
    for sid, slot, allow, excl in items:
        a = allowed(allow, excl, base, slot, flags_base)
        b = allowed(allow, excl, race, slot, flags_race)
        if a and not b:
            missing.append(sid)
        elif b and not a:
            extra.append(sid)
    return missing, extra


def slot_counts(items, race, flags):
    c = collections.Counter()
    for sid, slot, allow, excl in items:
        if allowed(allow, excl, race, slot, flags):
            c[SLOT_NAME.get(slot, str(slot))] += 1
    return dict(c)


def exclusive_items(race, monsters, items):
    """Items made for the monster race: an allow list that names monster races only."""
    return {sid for sid, slot, allow, excl in items if race in allow and allow <= monsters}


def own_items(race, monsters, items, worn):
    """Own gear of a monster race: made for it, or worn by its own characters in the mods' data (worn: set of item sids)."""
    return exclusive_items(race, monsters, items) | set(worn)


def eff(ctx, s, sid, cat):
    """Targets of a ref list with this stream's own changes laid over the view."""
    it = ctx.M.get(sid)
    out = {r.target for r in it.refs.get(cat, [])} if it is not None else set()
    mine = s.mb.items.get(sid)
    if mine is not None and mine is not it:
        if mine.change == kmod.CHANGE_NEW:
            return {r.target for r in mine.refs.get(cat, [])}
        for r in mine.refs.get(cat, []):
            if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                out.discard(r.target)
            else:
                out.add(r.target)
    return out


def eff_value(ctx, s, sid, key, default=None):
    mine = s.mb.items.get(sid)
    if mine is not None and key in mine.values:
        return mine.values[key]
    it = ctx.M.get(sid)
    return it.values.get(key, default) if it is not None else default


def armour_view(ctx, s):
    """[(sid, slot, allow, excl)] of every ARMOUR in the game, with this stream's changes."""
    out = []
    for a in sorted(ctx.all("ARMOUR"), key=lambda x: x.sid):
        try:
            slot = int(eff_value(ctx, s, a.sid, "slot", 5))
        except (TypeError, ValueError):
            slot = 5
        out.append((a.sid, slot, eff(ctx, s, a.sid, "races"), eff(ctx, s, a.sid, "races exclude")))
    return out


# ---------------------------------------------------------------- monsters (step 4)
def original_worn(ctx):
    """Character sid -> clothing the mods' own files give it (the layers before any KMM stream)."""
    out = collections.defaultdict(set)
    for name, m, _ in ctx.layers:
        if m is None or name.startswith("KMM_"):
            continue
        for it in m.items:
            if it.type_name != "CHARACTER":
                continue
            for r in it.refs.get("clothing", []):
                if (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                    out[it.sid].add(r.target)
    return out


def monster_family(ctx, RS):
    """Every race of the monster families (forbidden ones too: an item made for Fishmen lists their hatchlings as well)."""
    rx = re.compile(RS["monster_rx"], re.I)
    return {r.sid for r in ctx.all("RACE") if rx.search(r.name or "")}


def monster_set(ctx, RS, forbidden):
    return monster_family(ctx, RS) - set(forbidden)


def monsters(ctx, s, RS, forbidden):
    """Monster races keep what is made for them or worn by their own characters (mods' data) and nothing else: flags shut the slots with no
    own item, `races exclude` closes the open slots to generic gear, characters lose clothing that is not their own."""
    M = ctx.M
    fam = monster_family(ctx, RS)
    mon = fam - set(forbidden)
    if not mon:
        return {}
    live = live_races(ctx)
    items = armour_view(ctx, s)
    slot_of = {sid: slot for sid, slot, _, _ in items}
    worn_by_char = original_worn(ctx)
    chars = {}
    for c in ctx.all("CHARACTER"):
        rs = {r.target for r in c.refs.get("race", [])}
        if rs and rs <= mon:
            chars[c.sid] = rs
    worn_race = collections.defaultdict(set)
    for csid, rs in chars.items():
        for r in rs:
            worn_race[r] |= worn_by_char.get(csid, set())
    keep_slots = set(SLOT.values())
    rep = {}
    excl_add = collections.defaultdict(list)
    allow_del = collections.defaultdict(list)
    for m in sorted(mon):
        own = own_items(m, fam, items, worn_race[m])
        own_slots = {slot_of[x] for x in own if x in slot_of}
        flags = {f: bool(eff_value(ctx, s, m, f, False)) for f in FLAGS}
        set_flags = {}
        for slot, f in FLAG_OF_SLOT.items():
            if slot not in own_slots and not flags[f]:
                set_flags[f] = True
                flags[f] = True
        if set_flags:
            s.change(m, values=set_flags)
            s.report["race_slots_monster_flags"] += len(set_flags)
        row = {"name": M[m].name, "own": collections.Counter(), "excluded": collections.Counter(), "flags_set": sorted(set_flags),
               "live": m in live}
        for sid, slot, allow, excl in items:
            if slot not in keep_slots:
                continue
            if sid in own:
                row["own"][SLOT_NAME[slot]] += 1
                continue
            if m in live and not (FLAG_OF_SLOT.get(slot) and flags[FLAG_OF_SLOT[slot]]) and m not in excl and not (allow and m not in allow):
                excl_add[sid].append(m)
                if m in allow:
                    allow_del[sid].append(m)
                row["excluded"][SLOT_NAME[slot]] += 1
        rep[m] = {k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in row.items()}
    for sid, ms in sorted(excl_add.items()):
        s.add_refs(sid, "races exclude", [Ref(m, 0, 0, 0) for m in ms])
        s.report["race_slots_monster_excludes"] += len(ms)
    for sid, ms in sorted(allow_del.items()):
        s.change(sid, del_refs={"races": ms})
        s.overrides.update((sid, "r:races>%s" % m) for m in ms)
        s.report["race_slots_monster_allow_removed"] += len(ms)
    # characters of monster races: clothing that is not their own goes (weapons stay). A character the mods' files define keeps what they give it;
    # one a KMM stream made (a clone) keeps what the mods give any character of its race. New records of this stream are cut in place.
    excl_own = {m: exclusive_items(m, fam, items) for m in mon}

    def keep_of(csid, rs):
        keep = set(worn_by_char[csid]) if csid in worn_by_char else set().union(*[worn_race[r] for r in rs])
        for r in rs:
            keep |= excl_own[r]
        return keep

    for csid in sorted(chars):
        keep = keep_of(csid, chars[csid])
        drop = sorted({r.target for r in M[csid].refs.get("clothing", []) if r.target not in keep and (r.v0, r.v1, r.v2) != kmod.DELETED_REF})
        if drop:
            s.change(csid, del_refs={"clothing": drop})
            s.overrides.update((csid, "r:clothing>%s" % t_) for t_ in drop)
            s.report["race_slots_monster_clothing_dropped"] += len(drop)
    for it in list(s.mb.items.values()):   # characters this stream made itself
        if it.type_name == "CHARACTER" and it.change == kmod.CHANGE_NEW:
            rs = {r.target for r in it.refs.get("race", [])}
            if rs and rs <= mon:
                keep = keep_of(it.sid, rs)
                n = len(it.refs.get("clothing", []))
                it.refs["clothing"] = [r for r in it.refs.get("clothing", []) if r.target in keep]
                s.report["race_slots_monster_clothing_dropped"] += n - len(it.refs["clothing"])
    return rep


# ---------------------------------------------------------------- report and check (step 4)
def report(ctx, s, st, monster_rep, write=True):
    """data/race_slots.json: items each race may wear per slot against its base; the build fails when a base item is closed to its mod race
    for a reason that is not the race's own exclusion."""
    base, before, how = st["base"], st["before"], st["how"]
    items = armour_view(ctx, s)
    rows = []
    bad = []
    pairs = {**st.get("fit", {}), **base}   # equipment-only links are checked like bases; a linked mod race keeps its own base
    how = {**{x: "fit" for x in st.get("fit", {}) if x not in base}, **how}
    for rsid in sorted(pairs):
        r, b = ctx.M[rsid], ctx.M[pairs[rsid]]
        fr = {f: bool(eff_value(ctx, s, rsid, f, False)) for f in FLAGS}
        fb = {f: bool(eff_value(ctx, s, b.sid, f, False)) for f in FLAGS}
        miss, extra = slot_gaps(items, rsid, b.sid, fr, fb)
        miss_own = [x for x in miss if rsid in eff(ctx, s, x, "races exclude")]
        miss = [x for x in miss if x not in miss_own]
        rows.append({"sid": rsid, "name": r.name, "base": b.name, "base_sid": b.sid, "after": slot_counts(items, rsid, fr),
                     "base_after": slot_counts(items, b.sid, fb), "before": before.get(rsid), "base_by": how.get(rsid), "missing": len(miss), "extra": len(extra),
                     "own_exclusions": len(miss_own)})
        if miss and how.get(rsid) in ("name", "m", "fit"):   # loose bases (same editor limits or animation set only) are listed, not enforced
            bad.append("%s (%s) lacks %d items of its base %s: %s" % (r.name, rsid, len(miss), b.name, ", ".join(miss[:3])))
    s.report["race_slots_races"] = len(rows)
    s.report["race_slots_missing"] = sum(x["missing"] for x in rows if x["base_by"] in ("name", "m", "fit"))
    s.report["race_slots_extra"] = sum(x["extra"] for x in rows)
    live = live_races(ctx)   # one pass over the whole view: never per race
    out = {"_doc": "T-012 step 4: ARMOUR items each mod race may wear per slot (after) against its base; `before` is the view before the fix stream; "
                   "`missing` = the base may wear it and the race may not (a build error); `extra` = only the race may (own lists).",
           "races": rows, "monsters": monster_rep,
           "vanilla": {r.name: slot_counts(items, r.sid, {f: bool(eff_value(ctx, s, r.sid, f, False)) for f in FLAGS})
                       for r in sorted(ctx.all("RACE"), key=lambda x: x.sid) if r.sid in live and is_van(ctx, r.sid)}}
    if write:
        from paths import DATA
        json.dump(out, open(os.path.join(DATA, "race_slots.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if bad:
        raise RuntimeError("race_slots: %d mod races miss items of their base: %s" % (len(bad), "; ".join(bad[:5])))
    return out


class _NoChanges:
    class mb:
        items = {}


def before_counts(ctx, base):
    """Per-slot counts of the view as it is before this stream (for the report)."""
    items = armour_view(ctx, _NoChanges)
    return {rsid: slot_counts(items, rsid, {f: bool(ctx.M[rsid].values.get(f)) for f in FLAGS}) for rsid in base}


def begin(ctx, s, rules, forbidden=frozenset()):
    """First step of the fix stream: duplicates folded, bases found (vanilla by first loader), the view counted before any change.
    Returns the state the later steps share."""
    RL = rules.get("race_link") or {}
    RD = rules.get("race_dupes") or {}
    RS = rules.get("race_slots") or {}
    dupes = {ctx.find(*x["from"]).sid for x in RD.get("items", [])} if RD.get("enabled") else set()
    mon = monster_set(ctx, RS, forbidden) if RS.get("enabled") else set()
    base, how = link_bases(ctx, RL, set(forbidden) | dupes | mon) if RL.get("enabled") else ({}, {})
    s.report["race_link_mod_races"] = len(base)
    fit = fit_bases(ctx, RS.get("fit_as"), base, set(forbidden) | dupes | mon) if RS.get("enabled") else {}
    st = {"base": base, "how": how, "fit": fit, "forbidden": set(forbidden), "dupes": dupes, "monsters": mon,
          "before": before_counts(ctx, {**fit, **base}) if (base or fit) and RS.get("enabled") else {}}
    if RD.get("enabled"):
        dedupe(ctx, s, RD)
    return st


# ---------------------------------------------------------------- placeholder races (T-010)
def _inert(type_name, cat, inert):
    return (type_name + "." + cat) in inert or (type_name + ".*") in inert


def dead_races(races, holders, RP):
    """Races of the listed mods that no live record needs. races: [(sid, origin, vanilla, playable)]; holders: iterable of
    (holder type, category, [target sids]) over the whole view. A race is needed when it is vanilla, playable, or named by a
    record that is neither an item list (RP.list_cats: unlinked here) nor inert (RP.inert: dialogue conditions, damage bonus):
    characters, animals, squads, starts, factions, race groups, buildings, other races."""
    origins = set(RP["origins"])
    cand = {sid for sid, org, van, play in races if org in origins and not van and not play} - set(RP.get("keep", []))
    lists = RP["list_cats"]
    inert = set(RP.get("inert", []))
    for tname, cat, targets in holders:
        if cat in lists.get(tname, ()) or _inert(tname, cat, inert):
            continue
        cand.difference_update(targets)
        if not cand:
            break
    return cand


def unlink_plan(lists, dead, allow_cats=("races",)):
    """lists: {(sid, cat): [targets]}. Returns {(sid, cat): [targets to drop]}: every dead race leaves every list; an allow list (an item that
    only the named races may use; empty = everybody) never becomes empty: when only dead races stand in it, the first one stays, so the
    item stays closed to every live race."""
    plan = {}
    for key, targets in lists.items():
        drop = [t for t in targets if t in dead]
        if not drop:
            continue
        if key[1] in allow_cats and len(drop) == len(targets):
            drop = drop[1:]
        if drop:
            plan[key] = drop
    return plan


def check_unlink(before, plan, dead, allow_cats=("races",)):
    """Problems of a plan (empty = fine): a live race keeps its place in every list, an allow list that had entries keeps at least one,
    nothing is dropped that is not there, no plan for a missing list."""
    bad = []
    for key, targets in before.items():
        drop = set(plan.get(key, ()))
        after = [t for t in targets if t not in drop]
        lost = [t for t in drop if t not in dead]
        if lost:
            bad.append("%s %s: live race dropped %s" % (key[0], key[1], lost[:3]))
        if key[1] in allow_cats and targets and not after:
            bad.append("%s %s: allow list emptied (open to every race)" % (key[0], key[1]))
        if any(t not in targets for t in drop):
            bad.append("%s %s: drops what is not there" % (key[0], key[1]))
    for key in plan:
        if key not in before:
            bad.append("%s %s: plan for a missing list" % key)
    return bad


def _view_refs(s, it, cat):
    """Targets of one ref list of a view record with this stream's own changes laid over it (eff() on a record already in hand)."""
    mine = s.mb.items.get(it.sid)
    if mine is None or mine is it:
        return [r.target for r in it.refs.get(cat, [])]
    if mine.change == kmod.CHANGE_NEW:
        return [r.target for r in mine.refs.get(cat, [])]
    out = [r.target for r in it.refs.get(cat, [])]
    gone = {r.target for r in mine.refs.get(cat, []) if (r.v0, r.v1, r.v2) == kmod.DELETED_REF}
    out = [t for t in out if t not in gone]
    have = set(out)
    out += [r.target for r in mine.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target not in have]
    return out


def _view_records(ctx, s):
    """Every in-game record of the view; records this stream created come as they are (they are not in ctx.M yet)."""
    for it in ctx.M.values():
        if ctx.in_game(it.sid):
            yield it
    for it in list(s.mb.items.values()):
        if it.change == kmod.CHANGE_NEW and it.sid not in ctx.M:
            yield it


def unlink_placeholders(ctx, s, RP):
    """T-010: placeholder races of Animation - Collection Pack that no live record needs leave the item race lists (ARMOUR, CONTAINER,
    WEAPON, CROSSBOW, LIMB_REPLACEMENT `races` / `races exclude`). The races and the items stay; nothing a live race may wear or
    carry changes (the plan is checked before it is written, the build fails otherwise). The mod's files are not touched: the refs
    are deleted in this layer."""
    if not RP or not RP.get("enabled"):
        return None
    race_rows = []
    for r in ctx.all("RACE"):
        mine = s.mb.items.get(r.sid)
        play = mine.values.get("playable") if mine is not None and "playable" in mine.values else r.values.get("playable")
        race_rows.append((r.sid, ctx.origin.get(r.sid), is_van(ctx, r.sid), bool(play)))
    all_races = {x[0] for x in race_rows}
    lists_cfg = RP["list_cats"]
    holders, lists = [], {}
    kind = {}
    for it in _view_records(ctx, s):
        for cat in it.refs:
            hit = [t for t in _view_refs(s, it, cat) if t in all_races]
            if not hit:
                continue
            if cat in lists_cfg.get(it.type_name, ()):
                lists[(it.sid, cat)] = hit
                kind[it.sid] = it.type_name
            holders.append((it.type_name, cat, hit))
    dead = dead_races(race_rows, holders, RP)
    plan = unlink_plan(lists, dead)
    bad = check_unlink(lists, plan, dead)
    if bad:
        raise RuntimeError("race_placeholders: %d problems: %s" % (len(bad), "; ".join(bad[:5])))
    for (sid, cat), drop in sorted(plan.items()):
        mine = s.mb.items.get(sid)
        if mine is not None and mine.change == kmod.CHANGE_NEW:
            gone = set(drop)
            mine.refs[cat] = [r for r in mine.refs.get(cat, []) if r.target not in gone]
        elif s.change(sid, del_refs={cat: drop}) is None:
            continue
        else:
            s.overrides.update((sid, "r:%s>%s" % (cat, t)) for t in drop)
        s.report["race_placeholder_refs_unlinked"] += len(drop)
        s.report["race_placeholder_refs_unlinked:%s.%s" % (kind[sid], cat)] += len(drop)
    s.report["race_placeholder_races"] = len(dead)
    s.report["race_placeholder_races_of_mods"] = sum(1 for x in race_rows if x[1] in set(RP["origins"]))
    s.report["race_placeholder_list_refs_before"] = sum(len(v) for v in lists.values())
    s.report["race_placeholder_lists_changed"] = len(plan)
    s.report["race_placeholder_allow_lists_kept_one"] = sum(1 for k, v in lists.items() if k[1] == "races" and all(t in dead for t in v))
    return {"dead": dead, "plan": plan}
