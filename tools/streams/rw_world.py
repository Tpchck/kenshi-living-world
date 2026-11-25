"""Reactive World (Shidan, workshop 1358096888) in the build: one owner for every record (playtest 21.11, docs/architecture.md
"Внешние оверхолы мира - разбор 21.11"). RW loads late (tools/build/lo.py EXTRA), its FASTR and CATO patches right after it.

RW wins only in its intended edits (values that differ from vanilla). What this step does in KMM_Fix:
  1. owned towns: a TOWN where RW sets "override town" refs is owned by RW. Overrides that the strip_from mods (Kaizo) add
     there leave the town; the KMM_Elite LINKN variants are not linked to it at all (tools/streams/ws_own.py, sid kept).
     Other mods keep theirs (UPK Blister Hill: UC takeover is a trigger RW does not cover; Side Quest: quest states).
  2. explicit deletions: RW deletes a ref that another mod set before it.
     BIOME_GROUP homeless spawns / nests: the deletion stays only if RW puts in the same biome and list a replacement
       conditioned by world state (target name starts with the deleted one's and has "world state" refs); else the ref
       comes back with the earlier value (the world must not empty).
     CHARACTER weapons / clothing: the deletion stays only if the slot keeps an item (weapons: any weapon left; clothing:
       an item of the same slot left); else the ref comes back.
     Any other type: RW's deletion stays (its town ownership logic).
     Every ref that comes back is a line of rules "restore"; the build fails if the rule computes another list.
  3. keep_towns: RW swaps 94 vanilla town instances for its own copies. Where the save has something on the vanilla
     instance (squads homed there, player buildings or prisoners), the vanilla instance stays and RW's copy goes:
     build/KMM_Fix/leveldata/leveldata.level (written after zone_fix, which clears that folder).
RW is a late world mod (rules/late_world.json): streams do not see it, so KMM sids keep their meaning; this step reads it
from ctx.late. Off: rules/excluded_mods.json "Reactive World.mod" (the patches go with it) - then this step does nothing."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import os

import kmod
from kmod import Ref

RW = "Reactive World.mod"
VANILLA = ("gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod")
LEVEL_OUT = os.path.join(KMM_ROOT, "build", "KMM_Fix", "leveldata", "leveldata.level")
W = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860"


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def rw_mod(ctx):
    """The RW ModFile (ctx.late: late world mods stay out of the streams' view, tools/build/kmm_build.py Ctx), or None."""
    return next((m for n, m in getattr(ctx, "late", []) if n == RW), None)


def full_view(ctx):
    """ctx.M with the late world mods on top (copy on write, cached)."""
    F = getattr(ctx, "_rw_full", None)
    if F is None:
        F = dict(ctx.M)
        for _, m in ctx.late:
            for it in m.items:
                if it.sid in F and F[it.sid] is ctx.M.get(it.sid):
                    F[it.sid] = kmod._copy(F[it.sid])
            kmod.apply(F, m)
        ctx._rw_full = F
    return F


def owned_towns(ctx):
    """TOWN sids where RW sets live "override town" refs."""
    rw = rw_mod(ctx)
    if rw is None:
        return set()
    return {it.sid for it in rw.items if it.type_name == "TOWN" and _live(it.refs.get("override town", []))}


def _pre_rw_refs(ctx, keys):
    """{(sid, cat, target): (Ref, layer name)} - the last live value of each ref before RW (all stream layers)."""
    want = collections.defaultdict(set)
    for sid, cat, t in keys:
        want[sid].add((cat, t))
    out = {}
    for n, m, _ in ctx.layers:
        if m is None:
            continue
        for it in m.items:
            w = want.get(it.sid)
            if not w:
                continue
            for cat, refs in it.refs.items():
                for r in refs:
                    if (cat, r.target) in w:
                        if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                            out.pop((it.sid, cat, r.target), None)
                        else:
                            out[(it.sid, cat, r.target)] = (r, n)
    return out


def strip_overrides(ctx, s, R, owned):
    strip = set(R.get("strip_from", []))
    adds = collections.defaultdict(lambda: collections.defaultdict(set))   # town -> target -> layers that set it
    for n, m, _ in ctx.layers:
        if m is None:
            continue
        for it in m.items:
            if it.sid in owned and it.type_name == "TOWN":
                for r in _live(it.refs.get("override town", [])):
                    adds[it.sid][r.target].add(n)
    rw_targets = {it.sid: {r.target for r in _live(it.refs.get("override town", []))} for it in rw_mod(ctx).items if it.sid in owned}
    for sid in sorted(owned):
        cur = {r.target for r in ctx.M[sid].refs.get("override town", [])} if sid in ctx.M else set()
        hit = sorted(t for t, ns in adds[sid].items()
                     if t in cur and t not in rw_targets.get(sid, ()) and ns & strip and not (ns - strip))
        if hit and s.change(sid, del_refs={"override town": hit}) is not None:
            s.report["rw_override_stripped"] += len(hit)
            s.report["rw_override_towns"] += 1


def _slot(M, sid):
    it = M.get(sid)
    return it.values.get("slot") if it is not None else None


def deletions(ctx, s, R):
    """Computed list of refs that come back (rule 2), as sorted (sid, cat, target) rows."""
    rw = rw_mod(ctx)
    M = full_view(ctx)   # RW's own squads and nests, and the slots after its deletions
    dels = []
    for it in rw.items:
        for cat, refs in it.refs.items():
            for r in refs:
                if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                    dels.append((it.sid, cat, r.target))
    pre = _pre_rw_refs(ctx, dels)
    back, kept = [], 0
    rw_items = {it.sid: it for it in rw.items}
    for sid, cat, t in dels:
        hit = pre.get((sid, cat, t))
        if hit is None or hit[1] in VANILLA:   # nothing before RW, or RW deletes a vanilla ref nobody touched: RW's intent
            continue
        typ = M[sid].type_name if sid in M else None
        restore = False
        if typ == "BIOME_GROUP" and cat in ("homeless spawns", "nests"):
            name = ((M.get(t).name if t in M else "") or "").strip().lower()
            repl = [x for x in _live(rw_items[sid].refs.get(cat, []))
                    if x.target in M and (M[x.target].name or "").strip().lower().startswith(name)
                    and _live(M[x.target].refs.get("world state", []))]
            restore = not (name and repl)
        elif typ == "CHARACTER" and cat in ("weapons", "clothing"):
            left = [x.target for x in M[sid].refs.get(cat, []) if x.target != t]
            if cat == "clothing":
                left = [x for x in left if _slot(M, x) == _slot(M, t)]
            restore = not left
        if restore:
            back.append((sid, cat, t, hit[0]))
        else:
            kept += 1
    s.report["rw_deletions_applied"] += kept
    return back


def apply(ctx, s, R):
    """Steps 1-2 (refs); step 3 is keep_towns, after zone_fix."""
    if not R.get("enabled", True) or rw_mod(ctx) is None:
        s.report["rw_off"] += 1
        return
    owned = owned_towns(ctx)
    s.report["rw_owned_towns"] = len(owned)
    strip_overrides(ctx, s, R, owned)
    back = deletions(ctx, s, R)
    got = sorted((sid, cat, t) for sid, cat, t, _ in back)
    want = sorted((x["sid"], x["cat"], x["target"]) for x in R.get("restore", []))
    if got != want:
        raise RuntimeError("rw_world: rules restore differs from the rule: missing %s, extra %s"
                           % (sorted(set(got) - set(want))[:6], sorted(set(want) - set(got))[:6]))
    for sid, cat, t, ref in back:
        # the value the streams before fix left (ctx.M has no RW): e.g. relics reweights Dreg's Cannibal scrawny
        cur = next((r for r in ctx.M[sid].refs.get(cat, []) if r.target == t), ref)
        if s.change(sid, set_refs={cat: [Ref(t, cur.v0, cur.v1, cur.v2)]}) is not None:
            s.overrides.add((sid, f"r:{cat}>{t}"))   # set again over RW on purpose, with the earlier stream's value
            s.report["rw_refs_restored"] += 1


def keep_towns(ctx, s, R):
    """Step 3: the vanilla town instance stays and RW's copy goes, for the instances in rules keep_towns."""
    keep = R.get("keep_towns", [])
    if not R.get("enabled", True) or rw_mod(ctx) is None or not keep:
        return
    rw_level = os.path.join(W, "1358096888", "leveldata", "leveldata.level")
    G = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi\data\newland\leveldata"
    rwl = kmod.read(rw_level)
    rw_list = next(it for it in rwl.items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
    placed = [x for x in rw_list.instances if x.target]
    van = {}
    for sub in ("", "Newwworld", "Dialogue", "rebirth"):
        p = os.path.join(G, sub, "leveldata.level")
        if os.path.exists(p):
            for it in kmod.read(p).items:
                if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST":
                    van.update({x.id: x for x in it.instances if x.target})
    out = []
    for k in keep:
        v = van.get(k["instance"])
        if v is None or not any(x.id == k["instance"] and not x.target for x in rw_list.instances):
            raise RuntimeError(f"rw_world keep_towns: {k['instance']} is not a vanilla instance RW deletes")
        F = full_view(ctx)
        name = (F[v.target].name if v.target in F else "").strip()
        cand = [x for x in placed if x.target in F and (F[x.target].name or "").strip() == name
                and ((x.pos[0] - v.pos[0]) ** 2 + (x.pos[2] - v.pos[2]) ** 2) ** 0.5 <= R.get("copy_radius", 300)]
        if len(cand) != 1:
            raise RuntimeError(f"rw_world keep_towns: {k['instance']} {name}: RW copies found {len(cand)} (need 1)")
        out.append(kmod.Instance(v.id, v.target, tuple(v.pos), tuple(v.rot), list(v.states)))
        out.append(kmod.Instance(cand[0].id, "", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), []))
        s.report["rw_kept_vanilla_towns"] += 1
    import lorefit   # T-011 C9: a town placed twice on one spot loses one instance
    out += lorefit.drop_town_instances(lorefit.rules()) if lorefit.rules().get("enabled") else []
    rw_list.instances = out
    rwl.items = [rw_list]
    os.makedirs(os.path.dirname(LEVEL_OUT), exist_ok=True)
    kmod.write(rwl, LEVEL_OUT)
