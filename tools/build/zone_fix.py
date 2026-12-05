"""World zone patch (leveldata/*.zone) for KMM_Fix: restores intentional building edits that later mods rolled back with "snapshots".

Fact (2026-11-13, the owner's saves): the FCS editor writes into a mod's zone file copies of ALL instances of the zone, including foreign
unchanged ones. A later mod uses such a copy to resurrect a building deleted by an earlier mod, or to undo its move.
Example: CATO V4 deletes 119 vanilla Heng buildings and places its own; Towns Expansion loads later and carries unchanged
copies of those 119 - in the save all 119 stand under CATO buildings (overlap). The model predicts the save exactly (119/119).
Solution: KMM_Fix loads last; for an instance whose final state is an unchanged copy of the original while earlier there was
an intentional editor (deletion or another position/model), we repeat the intentional state. We place no new buildings.
python -I -X utf8 tools/build/zone_fix.py [--write]  - report / write to build/KMM_Fix/leveldata."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import glob
import json
import math
import os
import shutil
import sys

ROOT = KMM_ROOT
GAME = _kp.GAME
for _p in ("", "build"):
    _d = os.path.join(ROOT, "tools", _p)
    if _d not in sys.path:
        sys.path.insert(0, _d)
import kmod  # noqa: E402
import mods_cfg  # noqa: E402


def layers():
    """[(layer name, {zone: path})] in load order: vanilla (data/__mods.list), then mods.cfg."""
    out = []
    base = os.path.join(GAME, "data", "newland", "leveldata")
    out.append(("vanilla:base", {os.path.basename(f): f for f in glob.glob(os.path.join(base, "*.zone"))}))
    try:
        vlist = [l.strip() for l in open(os.path.join(GAME, "data", "__mods.list"), encoding="utf-8", errors="replace") if l.strip()]
    except OSError:
        vlist = []
    vdirs = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
    vorder = [os.path.splitext(v)[0] for v in vlist if os.path.splitext(v)[0] in vdirs] + sorted(d for d in vdirs if d + ".mod" not in vlist and d not in [os.path.splitext(v)[0] for v in vlist])
    for d in vorder:
        out.append(("vanilla:" + d, {os.path.basename(f): f for f in glob.glob(os.path.join(base, d, "*.zone"))}))
    paths = mods_cfg.mod_paths()
    for name in mods_cfg.generate():
        if name == "KMM_Fix.mod":
            continue
        p = paths.get(name)
        if not p:
            continue
        zs = {os.path.basename(f): f for f in glob.glob(os.path.join(os.path.dirname(p), "leveldata", "*.zone"))}
        if zs:
            out.append((name, zs))
    return out


def _same(a, b):
    return (a.target == b.target and all(abs(x - y) < 0.05 for x, y in zip(a.pos, b.pos))
            and all(abs(x - y) < 1e-3 for x, y in zip(a.rot, b.rot)))


def plan(losers=(), camps=(), camp_factor=3.0):
    """{zone: [(Instance of the intentional state, path of the source file)]}, report.
    losers: later mods that yield a contested instance (their intentional edit over an intentional edit of an earlier
    non-vanilla mod) - the earlier edit is repeated (Reactive World against the CATO V4 layout etc., rules zone_fix.late_losers)."""
    L = layers()
    by_zone = collections.defaultdict(list)
    for name, zs in L:
        for z, f in zs.items():
            by_zone[z].append((name, f))
    res, rep = {}, {"layers_with_zones": len(L), "zones_multi": 0, "zones": 0, "deletions": 0, "restored_edits": 0,
                    "lost_by_late": 0, "by_pair": collections.Counter(), "bad": []}
    losers = set(losers)
    for z, chain in sorted(by_zone.items()):
        if len(chain) < 2:
            continue
        rep["zones_multi"] += 1
        orig, intended, actual, hist = {}, {}, {}, collections.defaultdict(list)
        for name, f in chain:
            try:
                m = kmod.read(f)
            except Exception as e:
                rep["bad"].append(f"{name}:{z}:{type(e).__name__}")
                continue
            for it in m.items:
                if it.type_name != "INSTANCE_COLLECTION":
                    continue
                for ins in it.instances:
                    if ins.id not in orig:
                        if ins.target:
                            orig[ins.id] = ins
                        actual[ins.id] = (name, ins, f)
                        continue
                    if not ins.target or not _same(ins, orig[ins.id]):
                        intended[ins.id] = (name, ins, f)
                        hist[ins.id].append((name, ins, f))
                    actual[ins.id] = (name, ins, f)
        fix = []
        for k, (iname, ins, f) in intended.items():
            aname = actual[k][0]
            if aname in losers and iname == aname:
                early = [x for x in hist[k] if x[0] not in losers and not x[0].startswith("vanilla")]
                if early:
                    ename, eins, ef = early[-1]
                    fix.append((eins, ef))
                    rep["by_pair"][f"late: {ename} <- {aname}"] += 1
                    rep["lost_by_late"] += 1
                continue
            aname, ains, _ = actual[k]
            if aname != iname and ains.target and _same(ains, orig[k]):
                fix.append((ins, f))
                rep["by_pair"][f"{'del' if not ins.target else 'edit'}: {iname} <- {aname}"] += 1
                rep["deletions" if not ins.target else "restored_edits"] += 1
        if fix:
            res[z] = fix
            rep["zones"] += 1
    rep["by_pair"] = dict(rep["by_pair"].most_common())
    if camps:
        cz, _, _, rep["camps"] = camp_plan(camps, camp_factor, L)
        for z, dels in cz.items():
            have = {ins.id for ins, _ in res.get(z, [])}
            res.setdefault(z, []).extend(d for d in dels if d[0].id not in have)
        rep["zones"] = len(res)
    return res, rep


def _level_files():
    """[(layer name, leveldata.level path)]: vanilla (newland/leveldata.level, newland/leveldata/*/) then mods.cfg order."""
    out = []
    nl = os.path.join(GAME, "data", "newland")
    for f in [os.path.join(nl, "leveldata.level")] + sorted(glob.glob(os.path.join(nl, "leveldata", "*", "leveldata.level"))) + [os.path.join(nl, "leveldata", "leveldata.level")]:
        if os.path.exists(f):
            out.append(("vanilla:" + os.path.basename(os.path.dirname(f)), f))
    paths = mods_cfg.mod_paths()
    for name in mods_cfg.generate():
        p = paths.get(name)
        if p and name != "KMM_Fix.mod":
            f = os.path.join(os.path.dirname(p), "leveldata", "leveldata.level")
            if os.path.exists(f):
                out.append((name, f))
    return out


def _empty(iid):
    return kmod.Instance(iid, "", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), [])


def camp_plan(camps, factor=3.0, L=None):
    """Removal of whole camps (relics.json remove_camps: TOWN REMOVED leaves the camp mod's buildings standing and the engine still
    reports a town). camps: [town sid]. For each: deletion of every town instance whose target is the sid, and deletion of the
    building instances that the camp's own mod added in its zone files (id absent from earlier layers) within
    size radius * town radius mult * factor of the town (the mod's own zone files hold other camps too).
    Returns ({zone: [(Instance deletion, source file)]}, [town Instance deletions], level template path, report list)."""
    L = L if L is not None else layers()
    lvl = _level_files()
    towns = []   # (layer, sid, Instance)
    for lname, f in lvl:
        for it in kmod.read(f).items:
            if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST":
                towns += [(lname, i) for i in it.instances if i.target]
    zones, tdel, rep, tmpl = collections.defaultdict(list), [], [], None
    names = [n for n, _ in L]
    for sid in camps:
        mine = [(ln, i) for ln, i in towns if i.target == sid]
        if not mine:
            rep.append({"camp": sid, "error": "no town instance"})
            continue
        for lname, ti in mine:
            tmpl = tmpl or next(f for n, f in lvl if n == lname)
            if not any(d.id == ti.id for d in tdel):   # one deletion per instance id across layers
                tdel.append(_empty(ti.id))
            sr, mult = 350.0, 1.0
            mp = mods_cfg.mod_paths().get(lname)
            if mp:
                for it in kmod.read(mp).items:
                    if it.sid == sid and it.type_name == "TOWN":
                        sr, mult = float(it.values.get("size radius", sr)), float(it.values.get("town radius mult", mult))
            rad = sr * mult * factor
            x, z0 = ti.pos[0], ti.pos[2]
            r = {"camp": sid, "town_instance": ti.id, "radius": rad, "buildings": 0, "unattributed_in_radius": 0}
            od = [(math.hypot(o.pos[0] - x, o.pos[2] - z0), o.target) for ln, o in towns if o.target != sid and o.id != ti.id]
            r["nearest_other_town"] = min(od) if od else None
            if od and min(od)[0] <= rad:   # review T-016: the radius must never reach another town's buildings
                raise RuntimeError(f"zone_fix camps: {sid} radius {rad:.0f} reaches town {min(od)[1]} at {min(od)[0]:.0f}; lower radius_factor")
            if lname in names:
                idx = names.index(lname)
                for z, f in L[idx][1].items():
                    seen = set()
                    for _, zs in L[:idx]:
                        if z in zs:
                            seen |= {i.id for it in kmod.read(zs[z]).items if it.type_name == "INSTANCE_COLLECTION" for i in it.instances}
                    for it in kmod.read(f).items:
                        if it.type_name != "INSTANCE_COLLECTION":
                            continue
                        for i in it.instances:
                            if i.target and math.hypot(i.pos[0] - x, i.pos[2] - z0) <= rad:
                                if i.id in seen:
                                    r["unattributed_in_radius"] += 1   # a vanilla/earlier building that the mod copied: stays
                                else:
                                    zones[z].append((_empty(i.id), f))
                                    r["buildings"] += 1
            rep.append(r)
    return zones, tdel, tmpl, rep


def add_camp_towns(level_out, camps, factor=3.0):
    """Merge the camp town-instance deletions into build/KMM_Fix/leveldata/leveldata.level (written by rw_world.keep_towns; created if absent)."""
    _, tdel, tmpl, rep = camp_plan(camps, factor)
    if not tdel:
        return rep
    if os.path.exists(level_out):
        m = kmod.read(level_out)
        lst = next(it for it in m.items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
    else:
        m = kmod.read(tmpl)
        lst = next(it for it in m.items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
        lst.instances = []
        m.items = [lst]
    have = {i.id for i in lst.instances}
    lst.instances = list(lst.instances) + [d for d in tdel if d.id not in have]
    os.makedirs(os.path.dirname(level_out), exist_ok=True)
    kmod.write(m, level_out)
    return rep


def write(out_dir=os.path.join(ROOT, "build", "KMM_Fix", "leveldata"), losers=(), camps=(), camp_factor=3.0):
    res, rep = plan(losers, camps, camp_factor)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    if not res:
        return rep
    os.makedirs(out_dir)
    for z, fix in res.items():
        tf = next((f for ins, f in fix if not ins.target), fix[0][1])
        m = kmod.read(tf)
        ic = next(it for it in m.items if it.type_name == "INSTANCE_COLLECTION")
        ic.instances, states, cache = [], [], {}
        for ins, f in fix:
            if not ins.target:
                ic.instances.append(kmod.Instance(ins.id, "", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), []))
                continue
            ic.instances.append(kmod.Instance(ins.id, ins.target, tuple(ins.pos), tuple(ins.rot), list(ins.states)))
            src = cache.get(f) or cache.setdefault(f, {it.sid: it for it in kmod.read(f).items})
            states += [src[sid] for sid in ins.states if sid in src]
        m.items = [ic] + states
        kmod.write(m, os.path.join(out_dir, z))
    rep["written"] = sorted(res)
    return rep


if __name__ == "__main__":
    _R = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8")).get("astartes_chapters", {})
    _C = [x[0] for x in _R.get("remove_camps", [])] if _R.get("enabled") else []
    if "--write" in sys.argv:
        r = write(camps=_C)
    else:
        _, r = plan(camps=_C)
    print(json.dumps(r, ensure_ascii=False, indent=1)[:4000])
