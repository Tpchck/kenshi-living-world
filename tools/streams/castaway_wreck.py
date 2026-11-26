"""Castaway: the barge wreck on the lagoon shore and the talk of the convicts (docs/LORE_CASTAWAY.md, rules/streams/fix.json
castaway_wreck). Runs right after castaway.apply and needs its world flag (registry key "cast:state"); without the flag nothing is made.

Place: a small TOWN of type 9 (a point of interest, the format of the vanilla "Dust King Tower": debris, debris building, loot spawn,
no residents, no faction) placed by one instance in the KMM_Fix level file (leveldata.level, GAMESTATE_TOWN_INSTANCE_LIST, the same
file keep_towns writes). The base record carries the wreckage only (debris, barrels, chests, a cold camp). Its "override town" variant
carries the world state of the Castaway start and adds the loot spawn: rags, a little ration, scrap and one old blade. The vanilla
town override is the gate, so a placed town needs no gate of its own; Castaway is the only start, so the bare wreck is harmless anywhere.

Talk: monologues on seeing the player (EV_I_SEE_NEUTRAL_SQUAD, the pattern of the living stream rumors) of shopkeepers and barmen,
gate guards and nomads about the convicts the sea threw up and the magistrate's strongbox, gated by the Castaway world state.
Records keep their sids (synergy registry, prefix "cast:")."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import json
import os

import kmod
from kmod import F32, Ref

import living
import synergy as SY

LEVEL_OUT = os.path.join(KMM_ROOT, "build", "KMM_Fix", "leveldata", "leveldata.level")
GAME_LEVEL = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi\data\newland\leveldata\Dialogue\leveldata.level"
EV_SEE_NEUTRAL = 3


def _pick(ctx, tname, name):
    """The in-game record of that name; a vanilla one wins over a mod's namesake."""
    hits = [i for i in ctx.idx.get((tname, name), []) if ctx.in_game(i.sid) and not i.values.get("REMOVED")]
    hits.sort(key=lambda i: (ctx.origin.get(i.sid) != "gamedata.base", i.sid))
    return hits[0] if hits else None


def _refs(ctx, s, tnames, rows):
    """[Ref(sid, v0, v1, v2)] for [name, v0, v1, v2] rows (the first type that has the name); a missing name is counted and skipped."""
    out = []
    for name, a, b, c in rows:
        it = next((x for x in (_pick(ctx, tn, name) for tn in tnames) if x is not None), None)
        if it is None:
            s.report["cast_wreck_missing:" + name] = 1
            continue
        out.append(Ref(it.sid, int(a), int(b), int(c)))
    return out


def _wreck(ctx, s, T, reg, gate):
    sid = lambda k: reg.sid("cast:" + k)   # noqa: E731
    tpl = _pick(ctx, "TOWN", T["template"])
    if tpl is None:
        raise RuntimeError(f"castaway_wreck: template town '{T['template']}' not found")
    vals = {"distant mesh": False, "is public": True, "is secret": False, "residents override": False, "spawn in town centre": False,
            "no-foliage range": F32(T["no_foliage_range"]), "size radius": F32(T["size_radius"]), "num centrepoints": int(T["centrepoints"]),
            "gear artifacts max value": 0, "gear artifacts min value": 0, "item artifacts max value": 0, "item artifacts min value": 0,
            "type": int(T["type"]), "unexplored name": T["unexplored_name"]}
    wreckage = {"debris": _refs(ctx, s, ("NEST_ITEM",), T["debris"]), "debris building": _refs(ctx, s, ("BUILDING",), T["buildings"])}
    base = s.new("TOWN", T["name"], template=tpl.sid, sid=sid("wreck"), values=vals)
    base.refs = {k: list(v) for k, v in wreckage.items()}
    L = T["loot"]
    items = _refs(ctx, s, ("ITEM",), [[n, w, 0, 0] for n, w in L["items"]])
    if not items:
        raise RuntimeError("castaway_wreck: no cargo item found")
    lst = s.new("VENDOR_LIST", L["name"], sid=sid("wreck:loot"), values={
        "items count": int(L["items_count"]), "money item prob": F32(0.0), "money item min": 0, "money item max": 0}, refs={"items": items})
    spawn = [Ref(lst.sid, int(L["pick"][0]), int(L["pick"][1]), 0)]
    wl = _pick(ctx, "VENDOR_LIST", L["weapons"][0])
    if wl is not None:
        spawn.append(Ref(wl.sid, int(L["weapons"][1]), int(L["weapons"][2]), 0))
    else:
        s.report["cast_wreck_missing:" + L["weapons"][0]] = 1
    var = s.new("TOWN", T["variant_name"], template=tpl.sid, sid=sid("wreck:var"), values=vals)
    var.refs = {k: list(v) for k, v in wreckage.items()}
    var.refs["loot spawn"] = spawn
    var.refs["world state"] = [gate]
    base.refs["override town"] = [Ref(var.sid, 0, 0, 0)]
    s.report["cast_wreck_town"] += 1
    return base


def _place(T, base_sid):
    """One instance of the wreck in the KMM_Fix level file: added to the file keep_towns wrote, or a new file from the vanilla one."""
    if os.path.exists(LEVEL_OUT):
        m = kmod.read(LEVEL_OUT)
        lst = next(it for it in m.items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
    else:
        m = kmod.read(GAME_LEVEL)
        lst = next(it for it in m.items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
        lst.instances = []
        m.items = [lst]
    lst.instances = [x for x in lst.instances if x.id != T["instance_id"]]
    lst.instances.append(kmod.Instance(T["instance_id"], base_sid, tuple(float(v) for v in T["pos"]), (0.0, 0.0, 0.0, 0.0), []))
    os.makedirs(os.path.dirname(LEVEL_OUT), exist_ok=True)
    kmod.write(m, LEVEL_OUT)


class _Talk(living._Ctx):
    def sid(self, key):
        return self.reg.sid("cast:" + key)


def _talk(ctx, s, R, syn, gate):
    L = _Talk(ctx, s, syn)
    diplo = json.load(open(os.path.join(SY.ROOT, "rules", "streams", "diplo.json"), encoding="utf-8"))
    pk = lambda role: [p for p in sorted(diplo["world"]["packages"][role]) if p in L.M and L.M[p].type_name == "DIALOGUE_PACKAGE"]   # noqa: E731

    def make(key, texts, fid=None):
        made = []
        for i, text in enumerate(texts):
            d = L.dialogue(f"{key}:{i}", f"KMM Castaway talk: {key} {i}", R["chance"], R["repetition_limit"])
            L.cond(d, living.DC_IS_PLAYER, living.T_TARGET, 1)
            L.cond(d, living.DC_TARGET_IN_TALKING_RANGE, living.T_TARGET, 1)
            d.refs["world state"] = [gate]
            if fid:
                d.refs["my faction"] = [Ref(fid, 0, 0, 0)]
            d.refs["lines"] = [Ref(L.line(f"{key}:{i}", living.T_ME, text).sid, 0, 0, 0)]
            made.append(d.sid)
            s.report["cast_talk_dialogues"] += 1
        return made

    for role in R["packages"]:
        made = make(role, R[role])
        for p in pk(role):
            s.add_refs(p, "dialogs", [Ref(d, EV_SEE_NEUTRAL, 0, 0) for d in made])
            s.report["cast_talk_packages"] += 1
    for fname in R.get("factions", []):
        fid = L.faction(fname)
        if fid is None:
            s.report["cast_talk_missing:" + fname] = 1
            continue
        made = make("nomad", R["nomad"], fid)
        for p in L.packages_of_faction(fid):
            s.add_refs(p, "dialogs", [Ref(d, EV_SEE_NEUTRAL, 0, 0) for d in made])
            s.report["cast_talk_packages"] += 1


def apply(ctx, s, R, syn):
    if not R.get("enabled") or not syn:
        return
    reg = syn["reg"]
    if not reg.has("cast:state") or reg.sid("cast:state") not in s.mb.items:
        return   # the Castaway world flag is off (castaway_world.enabled)
    gate = Ref(reg.sid("cast:state"), 1, 0, 0)
    base = _wreck(ctx, s, R["town"], reg, gate)
    _place(R["town"], base.sid)
    _talk(ctx, s, R["talk"], syn, gate)
    reg.save()
