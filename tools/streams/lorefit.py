"""LOREFIT (T-011 step 3 C8-C10 / D13-D14, T-010 step 6 part 1): what the player sees matches the vanilla world and has one owner.
Runs inside the fix stream (fix.build) after faction_merge and junk_unlink; rules in rules/streams/lorefit.json. Nothing here deletes a
record: a stub faction, a character copy or a squad stays in the data (sids) and loses its references or its name.

Operations (each one a block of the rules file):
  retarget_factions    every non-FACTION record naming a stub faction names the real one (same values); FACTION relations stay
  retarget_characters  a character copy in squads is replaced by the original (same counts)
  retarget_states      a world state defined twice: every reference names the one definition (the target may be a late world mod record, late_to)
  unlink               one reference of one record removed
  unlink_town_squads   a squad out of every TOWN list (bars, residents, roaming) in every town variant
  unlink_member        a character out of the squads whose name matches a pattern
  absent_subjects      a world state about a character no list places asks about the one who holds the seat instead; a town variant
                       that would then contradict itself loses that condition (switch "enabled"; fails on a variant true at start)
  renames              sid -> name (any type; also records of the late world mods, which the streams cannot see)
  clean_names          editor-note names of the listed mods: regex steps
Helpers for the other streams: folded_factions() (Diplo, Behavior, Traces skip them), rules()."""
import json
import os
import re

from kmod import Ref
import kmod

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
_R = None


def rules():
    global _R
    if _R is None:
        _R = json.load(open(os.path.join(ROOT, "rules", "streams", "lorefit.json"), encoding="utf-8"))
    return _R


def folded_factions():
    """Sids of the stub / twin factions retargeted to a real faction: empty by design, no policy of their own."""
    R = rules()
    if not R.get("enabled"):
        return set()
    return {x["from"] for x in R.get("retarget_factions", {}).get("items", [])}


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def _pending_deleted(s, sid, cat):
    cur = s.mb.items.get(sid)
    if cur is None:
        return set()
    return {r.target for r in cur.refs.get(cat, []) if (r.v0, r.v1, r.v2) == kmod.DELETED_REF}


def _swap(ctx, s, sid, cat, hit, remap, rep):
    """Replace the references `hit` (targets in remap) of record sid in category cat by their remapped targets."""
    done = _pending_deleted(s, sid, cat)
    hit = [x for x in hit if x.target not in done]
    if not hit:
        return 0
    have = {x.target for x in _live(ctx.M[sid].refs.get(cat, []))}
    add, seen = [], set()
    for x in hit:
        t = remap[x.target]
        if t not in have and t not in seen and t != sid:
            add.append(Ref(t, x.v0, x.v1, x.v2))
            seen.add(t)
    s.change(sid, del_refs={cat: [x.target for x in hit]}, set_refs={cat: add} if add else None)
    for x in hit:
        s.overrides.add((sid, f"r:{cat}>{x.target}"))
    for r in add:
        s.overrides.add((sid, f"r:{cat}>{r.target}"))
    rep[sid] = rep.get(sid, 0) + len(hit)
    return len(hit)


def retarget(ctx, s, items, kind, skip_types=(), skip_sids=()):
    M = ctx.M
    remap = {}
    late = None
    for x in items:
        tgt = M.get(x["to"])
        if tgt is None and x.get("late_to"):   # T-010 (21): the one definition lives in a late world mod (Reactive World): the streams see it only as a target
            if late is None:
                late = {it.sid: it for _, lm in ctx.late for it in lm.items}
            tgt = late.get(x["to"])
            if tgt is not None:
                ctx.late_items[x["to"]] = tgt
        if x["from"] not in M or tgt is None:
            raise KeyError(f"lorefit {kind}: {x['from']} or {x['to']} is not in the world")
        if M[x["from"]].type_name != tgt.type_name:
            raise ValueError(f"lorefit {kind}: {x['from']} and {x['to']} differ in type")
        remap[x["from"]] = x["to"]
    n = 0
    seen = {}
    for it in sorted(M.values(), key=lambda t: t.sid):
        if it.sid in remap or it.sid in skip_sids or not ctx.in_game(it.sid) or it.type_name in skip_types:
            continue
        for cat, xs in list(it.refs.items()):
            hit = [x for x in _live(xs) if x.target in remap]
            if hit:
                n += _swap(ctx, s, it.sid, cat, hit, remap, seen)
    s.report[f"lorefit_{kind}_refs"] += n
    s.report[f"lorefit_{kind}_records"] += len(seen)
    return remap


def _cleanup_refaction_squads(ctx, remap):
    rules_path = os.path.join(ROOT, "rules", "cleanup.json")
    rules = json.load(open(rules_path, encoding="utf-8"))
    if not rules.get("refaction"):
        return set()
    M = ctx.M
    skipped = set()
    for spec in rules.get("camps", []):
        mode = spec.get("mode")
        if mode == "roam":
            continue
        camp, host = M.get(spec.get("camp")), M.get(spec.get("host"))
        if camp is None or host is None:
            continue
        host_factions = _live(host.refs.get("faction", []))
        if not host_factions:
            continue
        host_faction = host_factions[0].target
        wanted = set(spec.get("squads") or [])
        for cat in ("residents", "bar squads", "roaming squads"):
            for ref in _live(camp.refs.get(cat, [])):
                q = M.get(ref.target)
                if q is None or q.type_name != "SQUAD_TEMPLATE" or (wanted and q.sid not in wanted) or cat == "roaming squads":
                    continue
                if mode == "shop" and not q.values.get("is trader"):
                    continue
                if mode == "spawn" and (q.values.get("is trader") or not _live(q.refs.get("leader", []))):
                    continue
                factions = _live(q.refs.get("faction", []))
                if factions and factions[0].target in remap and factions[0].target != host_faction:
                    skipped.add(q.sid)
    return skipped


def _unlink(ctx, s, parent, cat, target):
    M = ctx.M
    if parent not in M or target not in {x.target for x in _live(M[parent].refs.get(cat, []))}:
        raise KeyError(f"lorefit unlink: {parent} has no {cat} -> {target}")
    if target in _pending_deleted(s, parent, cat):
        return 0
    s.change(parent, del_refs={cat: [target]})
    s.report["lorefit_unlinked"] += 1
    return 1


def _renamed(s, sid):
    it = s.mb.items.get(sid)
    return it is not None and bool(it.save_data & kmod.CHANGE_RENAMED)


def rename(ctx, s, sid, name):
    """Rename one record. Records of the late world mods (Reactive World: invisible to the streams) are renamed by a hand-made delta."""
    if _renamed(s, sid):
        return False
    if sid in ctx.M:
        cur = ctx.M[sid]
        if (cur.name or "") == name:
            return False
        s.change(sid, rename=name)
        s.report["lorefit_renamed"] += 1
        return True
    import rw_world
    src = rw_world.full_view(ctx).get(sid)
    if src is None:
        raise KeyError(f"lorefit rename: {sid} is in no mod")
    it = kmod.Item(src.type, 0, name, sid, kmod.CHANGE_CHANGED | (1 << 4))
    it.save_data |= kmod.CHANGE_RENAMED
    s.mb.items[sid] = it
    s.report["lorefit_renamed_late"] += 1
    return True


def clean_names(ctx, s, CN):
    """Editor notes in names of the listed mods ('(equipped with a power hammer)', 'Terminator 03', 'AGESC - Recruit Human Worker ...')."""
    n = 0
    for blk in CN["blocks"]:
        mods = tuple("-" + m for m in blk["mods"])
        steps = [(re.compile(a, re.I), b) for a, b in blk["steps"]]
        for it in sorted(ctx.M.values(), key=lambda t: t.sid):
            if it.type_name != "CHARACTER" or not it.sid.endswith(mods) or not ctx.in_game(it.sid) or it.values.get("REMOVED"):
                continue
            new = it.name or ""
            for rx, rep in steps:
                new = rx.sub(rep, new)
            new = re.sub(r"\s+", " ", new).strip(" -")
            if new and new != it.name and rename(ctx, s, it.sid, new):
                n += 1
    s.report["lorefit_clean_names"] += n


def placed_instances(ctx):
    """{instance id: (town sid, x, z)} of the towns standing in the world after the whole chain (vanilla, mods in load order, late mods)."""
    import glob
    import mods_cfg
    game = os.path.join(mods_cfg.GAME, "data", "newland")
    files = [os.path.join(game, "leveldata.level")] + sorted(glob.glob(os.path.join(game, "leveldata", "*", "leveldata.level")))
    for b in list(ctx.lo["base"]) + list(ctx.lo["wh"]) + list(ctx.lo.get("extra", [])):
        files.append(os.path.join(os.path.dirname(b["path"]), "leveldata", "leveldata.level"))
    inst = {}
    for lf in files:
        if not os.path.isfile(lf):
            continue
        try:
            m = kmod.read(lf)
        except Exception:
            continue
        for it in m.items:
            if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST":
                for ins in it.instances:
                    if ins.target:
                        inst[ins.id] = (ins.target, ins.pos[0], ins.pos[2])
                    else:
                        inst.pop(ins.id, None)
    return inst


_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def town_names(ctx, s, TN):
    """T-011 C9: two towns of one name read the same on the map: every town of such a group gets its region as a suffix, a second one
    of the same region a numeral ('Lost Library (Shun II)'). Marker records and one record placed twice are left alone."""
    import areas
    import rw_world
    F = rw_world.full_view(ctx)
    rmap = areas.RegionMap(ctx.M)
    skip = re.compile(TN.get("skip_rx", "$^"), re.I)
    groups = {}
    for iid, (tgt, x, z) in placed_instances(ctx).items():
        t = F.get(tgt)
        if t is None or t.type_name != "TOWN" or t.values.get("REMOVED") or skip.search(t.name or ""):
            continue
        groups.setdefault((t.name or "").strip(), []).append((tgt, x, z))
    done = left = 0
    for name, lst in sorted(groups.items()):
        if len(lst) < 2:
            continue
        if len({g[0] for g in lst}) < len(lst):   # one record at several places: its name cannot tell them apart
            left += 1
            s.report["lorefit_town_names_one_record:" + name] = len(lst)
            continue
        reg = {}
        for tgt, x, z in sorted(lst, key=lambda g: (g[1], g[2], g[0])):
            r = rmap.at(x, z)
            reg.setdefault(r.name if r else "Unmapped", []).append(tgt)
        for rname, tl in sorted(reg.items()):
            for i, tgt in enumerate(tl):
                suffix = rname if len(tl) == 1 else f"{rname} {_ROMAN[i] if i < len(_ROMAN) else i + 1}"
                if rename(ctx, s, tgt, f"{name} ({suffix})"):
                    done += 1
    s.report["lorefit_town_names"] += done
    s.report["lorefit_town_name_groups_left"] += left


def drop_town_instances(R):
    """Instance ids of towns placed twice on one spot (rules delete_town_instances), written by rw_world.keep_towns into the KMM_Fix level file."""
    return [kmod.Instance(x["instance"], "", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), []) for x in R.get("delete_town_instances", {}).get("items", [])]


def _start_value(state):
    """The value of a WORLD_EVENT_STATE in an untouched world (everyone alive, nobody imprisoned, every town okay); None when it asks
    about the player's standing. fcs.def: NPC state 1 alive, 0 dead, 2 imprisoned; the conditions of a state are ANDed."""
    out = True
    for cat, xs in state.refs.items():
        for r in _live(xs):
            if cat in ("NPC is", "town okay"):
                out = out and r.v0 == 1
            elif cat == "NPC is NOT":
                out = out and r.v0 != 1
            else:
                return None
    return out


def variant_check(get, town):
    """(true at start, contradicts itself) of a town variant. get: sid -> record of the final world. Two conditions with the same
    content that ask for different values can never both hold."""
    asked, at_start = {}, []
    for r in _live(town.refs.get("world state", [])):
        st = get(r.target)
        if st is None:
            return False, False
        sig = tuple(sorted((c, x.target, x.v0) for c, xs in st.refs.items() for x in _live(xs))) + (bool(st.values.get("player involvement")),)
        asked.setdefault(sig, set()).add(bool(r.v0))
        v = _start_value(st)
        at_start.append(v is not None and v == bool(r.v0))
    never = any(len(v) > 1 for v in asked.values())
    return bool(at_start) and all(at_start) and not never, never


def absent_subjects(ctx, s, AS):
    """T1: town variants and squads waiting for a character that stands nowhere (his squad was unlinked, one holder per seat) ask about
    the holder of the seat. Changes the state records (their sids stay) and the listed town conditions."""
    import pa_zone
    M = ctx.M
    late = {it.sid: it for _, lm in ctx.late for it in lm.items}
    changed = set()
    for x in AS["items"]:
        st = M.get(x["state"])
        tgt = M.get(x["to"]) or late.get(x["to"])
        if st is None or st.type_name != "WORLD_EVENT_STATE" or tgt is None or tgt.type_name != "CHARACTER":
            raise KeyError(f"lorefit absent_subjects: {x['state']} / {x['to']} not found")
        if x["to"] not in M:
            ctx.late_items[x["to"]] = tgt
        hit = 0
        for cat in ("NPC is", "NPC is NOT"):
            refs = [r for r in _live(st.refs.get(cat, [])) if r.target == x["from"]]
            if refs:
                hit += _swap(ctx, s, st.sid, cat, refs, {x["from"]: x["to"]}, {})
        if not hit:
            raise KeyError(f"lorefit absent_subjects: {x['state']} does not ask about {x['from']}")
        changed.add(st.sid)
        s.report["lorefit_absent_states"] += 1
    for x in AS.get("drop", []):
        town = M.get(x["town"])
        if town is None or x["state"] not in {r.target for r in _live(town.refs.get("world state", []))}:
            raise KeyError(f"lorefit absent_subjects drop: {x['town']} has no condition {x['state']}")
        s.change(town.sid, del_refs={"world state": [x["state"]]})
        s.overrides.add((town.sid, f"r:world state>{x['state']}"))
        s.report["lorefit_absent_dropped"] += 1
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    dropped = {x["town"] for x in AS.get("drop", [])}
    for sid in sorted(W.F):
        town = W.F[sid]
        if town.type_name != "TOWN" or not ctx.in_game(sid) or town.values.get("REMOVED"):
            continue
        if sid not in dropped and not any(r.target in changed for r in _live(town.refs.get("world state", []))):
            continue
        start, never = variant_check(W.get, W.get(sid))
        if start:
            raise RuntimeError(f"lorefit absent_subjects: town variant {sid} ({town.name}) would hold from the first day")
        s.report["lorefit_absent_variants"] += 1
        if never:
            s.report["lorefit_absent_never:%s [%s]" % (town.name, sid)] = 1


def build(ctx, s, fix_rules=None):
    R = rules()
    if not R.get("enabled"):
        return
    M = ctx.M
    RF = R.get("retarget_factions", {})
    if RF.get("items"):
        remap = {x["from"]: x["to"] for x in RF["items"]}
        retarget(ctx, s, RF["items"], "factions", skip_types=("FACTION",),
                 skip_sids=_cleanup_refaction_squads(ctx, remap))
    RC = R.get("retarget_characters", {})
    if RC.get("items"):
        retarget(ctx, s, RC["items"], "characters")
    RI = R.get("retarget_items", {})
    if RI.get("items"):
        retarget(ctx, s, RI["items"], "items")
    RS = R.get("retarget_states", {})
    if RS.get("items"):   # T-010 (21): a world state defined twice (Hiver_Expansion and Reactive World): references name the one in Reactive World
        retarget(ctx, s, RS["items"], "states")
    if R.get("absent_subjects", {}).get("enabled"):
        absent_subjects(ctx, s, R["absent_subjects"])
    for x in R.get("unlink", {}).get("items", []):
        _unlink(ctx, s, x["parent"], x["cat"], x["target"])
    for x in R.get("unlink_town_squads", {}).get("items", []):
        sq = x["squad"]
        if sq not in M or M[sq].type_name != "SQUAD_TEMPLATE":
            raise KeyError(f"lorefit unlink_town_squads: {sq} is not a squad")
        hit = 0
        for t in sorted((i for i in M.values() if i.type_name == "TOWN" and ctx.in_game(i.sid)), key=lambda i: i.sid):
            for cat, xs in t.refs.items():
                if any(r.target == sq for r in _live(xs)) and sq not in _pending_deleted(s, t.sid, cat):
                    s.change(t.sid, del_refs={cat: [sq]})
                    hit += 1
        if not hit:
            raise KeyError(f"lorefit unlink_town_squads: {sq} is in no town list")
        s.report["lorefit_town_unlinked"] += hit
    for x in R.get("unlink_member", {}).get("items", []):
        ch, rx = x["char"], re.compile(x["squad_rx"])
        hit = 0
        for q in sorted((i for i in M.values() if i.type_name == "SQUAD_TEMPLATE" and ctx.in_game(i.sid) and rx.search(i.name or "")), key=lambda i: i.sid):
            for cat in ("leader", "squad", "squad2", "squad3"):
                if any(r.target == ch for r in _live(q.refs.get(cat, []))) and ch not in _pending_deleted(s, q.sid, cat):
                    s.change(q.sid, del_refs={cat: [ch]})
                    hit += 1
        if not hit:
            raise KeyError(f"lorefit unlink_member: {ch} is in no squad matching {x['squad_rx']}")
        s.report["lorefit_member_unlinked"] += hit
    for x in R.get("renames", {}).get("items", []):
        rename(ctx, s, x["sid"], x["name"])
    if R.get("clean_names"):
        clean_names(ctx, s, R["clean_names"])
    if R.get("town_names", {}).get("enabled"):
        town_names(ctx, s, R["town_names"])
