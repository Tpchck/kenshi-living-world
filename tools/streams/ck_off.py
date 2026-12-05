"""Children of Kenshi out of the game (playtest 21.11), step of the fix stream (rules/streams/fix.json "ck_off").

CK (workshop 3792417331) leaves mods.cfg (rules/excluded_mods.json "mods"), and with it its init scripts (KenshiLua loads
scripts of active mods only), its edits of vanilla records (AI_TASK, squads, biomes) and all its own records. The streams
still see it at its old place (excluded_mods "view_only"; tools/build/kmm_build.py Ctx.ghost), so the sequential sids of
KMM records keep their meaning for the running save; ghost_filter cuts KMM refs to CK records and KMM edits of them.

This step:
  1. stubs: CK records the save holds (keep: factions with GAMESTATE_FACTION, the template of a live NPC) become NEW
     records of KMM_Fix with the same sid, copied from the view (refs to CK records are cut by ghost_filter);
     child races of CK found in saves (races) become NEW records with the same sid and the data of the adult vanilla race
     of the same kind (meshes, skeleton, animations, scale), not playable: a child left in a save loads as an adult.
  2. paths ./mods/ChildrenOfKenshi in live records (other mods, stubs): fields of clear_fields become "" (nothing to
     load); any other such field fails the build.
  3. a live record of another mod that refs a CK record (not a stub) fails the build.
Personal records are not deleted or killed here: characters of the save keep their sid."""
import re

import kmod
from kmod import Item, Ref

RX = re.compile(r"mods[\\/]+childrenofkenshi[\\/]", re.I)


def _copy_as_new(src, sid, name=None):
    return Item(src.type, 0, name if name is not None else src.name, sid, kmod.CHANGE_NEW | (1 << 4), dict(src.values),
                {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items()})


def _live_index(ctx):
    """Values with a CK path and refs to CK records as the game has them: last state over the layers that are in game."""
    ghost_mods = set(ctx.ghost_mods)
    vals, refs = {}, {}
    for n, m, _ in ctx.layers:
        if m is None or n in ghost_mods:
            continue
        for it in m.items:
            if it.sid in ctx.ghost:
                continue
            for k, v in it.values.items():
                key = (it.sid, k)
                if isinstance(v, str) and RX.search(v):
                    vals[key] = (n, v)
                elif key in vals:
                    del vals[key]
            for cat, rs in it.refs.items():
                for r in rs:
                    if r.target not in ctx.ghost:
                        continue
                    key = (it.sid, cat, r.target)
                    if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                        refs.pop(key, None)
                    else:
                        refs[key] = n
    return vals, refs


def apply(ctx, s, R):
    if not R.get("enabled"):
        return
    mod = R["mod"]
    if mod not in ctx.ghost_mods:
        raise RuntimeError(f"ck_off: {mod} is not a view-only mod (rules/excluded_mods.json mods + view_only)")
    ckm = next(m for n, m, _ in ctx.layers if n == mod)
    made = {it.sid for it in ckm.items if not it.change & 1}
    keep = [x["sid"] for x in R.get("keep", [])]
    races = R.get("races", {})
    bad = [x for x in keep + list(races) if x not in made or x not in ctx.M]
    if bad:
        raise RuntimeError(f"ck_off: not records of {mod}: {bad}")
    clear = set(R.get("clear_fields", []))
    errors = []
    # 1. stubs
    for sid in keep:
        it = _copy_as_new(s.mb.resolve(sid), sid)
        s.mb.items[sid] = it
        s.report["ck_stubs"] += 1
    for sid, adult in sorted(races.items()):
        a = s.mb.resolve(adult)
        if a is None or a.type_name != "RACE" or ctx.M[sid].type_name != "RACE":
            raise RuntimeError(f"ck_off: race {sid} -> {adult}: not both RACE")
        it = _copy_as_new(a, sid, ctx.M[sid].name)
        it.values["playable"] = False
        s.mb.items[sid] = it
        s.report["ck_race_stubs"] += 1
    # 2. CK paths: stubs, then live records of other mods
    for sid in keep + sorted(races):
        it = s.mb.items[sid]
        for k, v in list(it.values.items()):
            if isinstance(v, str) and RX.search(v):
                if k in clear:
                    it.values[k] = ""
                    s.report["ck_paths_cleared"] += 1
                else:
                    errors.append(f"{sid} {k} = {v}")
    vals, refs = _live_index(ctx)
    for (sid, k), (n, v) in sorted(vals.items()):
        own = s.mb.items.get(sid)
        if own is not None and k in own.values and not (isinstance(own.values[k], str) and RX.search(own.values[k])):
            continue   # an earlier step of this stream already set it
        if k in clear:
            if s.change(sid, values={k: ""}) is not None:
                s.report["ck_paths_cleared"] += 1
        else:
            errors.append(f"{n}: {sid} {k} = {v}")
    # 3. refs of other mods to CK records
    errors += [f"{n}: {sid} {cat} -> {t}" for (sid, cat, t), n in sorted(refs.items())]
    s.report["ck_ghost_records"] = len(ctx.ghost)
    if errors:
        raise RuntimeError("ck_off: %d live CK paths or refs: %s" % (len(errors), "; ".join(errors[:8])))
