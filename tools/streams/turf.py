"""Turf and market wars, data side (docs/decisions/0013 stage 8; rules/turf.json). Run by fix.build() right after
gang_fates, before every step that checks or dresses squads. The runtime (KC.TF in the conductor) only decides who holds a
hashish market and who fights for it, and sets the reserved world states; everything the player meets is made here.

Per market and contender (block of 10 fixed sids of KMM_Fix.mod):
  states    "holds <market>" and "fights for <market>": reserved, never true for vanilla; a silent bridge leaves the data
            as vanilla.
  runners   a copy of the gang's own road squad, with a hashish stock list: walks the market's ground while the gang
            holds it.
  crew      a copy on a patrol package, in numbers: walks the same ground while the gang fights for the market, and goes
            for the other side's people on sight (dialogue on EV_SEE_NEUTRAL, "target faction" = the rival, only while
            both fight for the same market). Faction relations are not changed by data: town neighbours stay calm.
Gates: the source squad's own world states stay; a gang with a fate (rules/gang_fates.json) is off while gone or starving,
every other gang is off once its boss falls. Deterministic: fixed sids, rules order, no registry, no random."""
import collections
import json
import os

from kmod import Ref

import synergy as SY
import living
import frontline
from paths import write_json

RULES = os.path.join(SY.ROOT, "rules", "turf.json")
GANG_FATES = os.path.join(SY.ROOT, "rules", "gang_fates.json")
OUT = os.path.join(SY.ROOT, "build", "KMM_Conductor", "turf.json")
BLOCK, SLOT, COMMON = 100, 10, 990
HOLDS, FIGHTS, RUNNERS, CREW, PACKAGE, DLG, LINE = 0, 1, 2, 3, 4, 5, 7   # DLG and LINE: one per rival, 2 rivals at most
FATE_BLOCK, FATE_GONE, FATE_STARVING = 50, 3, 4   # tools/streams/gang_fates.py STATES slots "gone" and "starving"
PEOPLE = ("housemates", "slaves", "prisoners")
MEMBERS = ("squad", "squad2", "leader")
EV_SEE_NEUTRAL, DA_ATTACK_CHASE_FOREVER, T_ME = 3, 6, 0


def _live(it, cat):
    return SY._live(it.refs.get(cat, []))


def _copy(refs):
    return [Ref(r.target, r.v0, r.v1, r.v2) for r in refs]


def _fate_gates(path=GANG_FATES):
    """faction -> world state sids that switch a gang with a fate off (gone, starving)."""
    G = json.load(open(path, encoding="utf-8"))
    if not G.get("enabled"):
        return {}
    base = int(G["sid_base"])
    return {g["faction"]: [f"{base + int(g['n']) * FATE_BLOCK + k}-KMM_Fix.mod" for k in (FATE_GONE, FATE_STARVING)]
            for g in G["gangs"]}


def apply(ctx, s, syn, R=None, out=OUT):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        if out:
            write_json(out, {"_doc": "tools/streams/turf.py: switched off (rules/turf.json)", "enabled": False})
        return None
    L = living._Ctx(ctx, s, syn)
    M = L.M
    base = int(R["sid_base"])
    where = frontline.biomes(L)
    fates = _fate_gates()

    def rep(key, n=1):
        s.report[f"turf_{key}"] += n

    def sid(n):
        return f"{base + n}-{s.mb.filename}"

    def new(tname, name, at, **kw):
        k = sid(at)
        if k in M or k in s.mb.items:
            raise RuntimeError(f"turf: sid {k} is taken")
        return s.new(tname, name, sid=k, **kw)

    def known(k, tname):
        it = s.mb.resolve(k)
        return it is not None and it.type_name == tname

    cargo = []
    if R.get("cargo_list_from") in M:
        cargo = _copy(_live(M[R["cargo_list_from"]], "vendors"))
    attack = new("DIALOG_ACTION", "DIALOG_ACTION", COMMON, values={"action name": DA_ATTACK_CHASE_FOREVER})
    markets, added, extra = [], collections.Counter(), collections.Counter()
    for market in R["markets"]:
        mn = int(market["n"])
        gangs = []
        for key in market["gangs"]:
            g = R["gangs"][key]
            gates = fates.get(g["faction"]) or ([g["boss"]] if g.get("boss") else [])
            ok = (g["faction"] in M and all(g[c] in M and M[g[c]].type_name == "SQUAD_TEMPLATE" and ctx.in_game(g[c])
                                            and any(r.target == g["faction"] for r in _live(M[g[c]], "faction"))
                                            for c in ("runners", "crew"))
                  and all(known(w, "WORLD_EVENT_STATE") for w in gates))
            if ok:
                gangs.append((key, g))
            else:
                rep("gang_missing")
        missing = [b for c in ("runner_weight", "crew_weight") for b in market[c] if b not in where]
        if not 2 <= len(gangs) <= 3 or missing:
            rep("market_skipped")
            continue
        block = {key: mn * BLOCK + k * SLOT for k, (key, _) in enumerate(gangs)}
        states = {}
        for key, g in gangs:
            for slot, what in ((HOLDS, "holds"), (FIGHTS, "fights for")):
                states[key, slot] = new("WORLD_EVENT_STATE", f"KMM turf: {g['name']} {what} {market['name']}",
                                        block[key] + slot, values={"notes": SY.MARK}, refs=living._never(L, g["faction"])).sid
                rep("states")
        entry = {"key": market["key"], "name": market["name"], "town": market["town"], "gangs": []}
        for key, g in gangs:
            made = {}
            for slot, role, state in ((RUNNERS, "runners", HOLDS), (CREW, "crew", FIGHTS)):
                from_sid = g[role]
                name = f"{g['name']} {'runners' if slot == RUNNERS else 'turf crew'} ({market['name']})"
                q = new("SQUAD_TEMPLATE", name, block[key] + slot, template=from_sid)
                gate = [Ref(states[key, state], 1, 0, 0)]
                if g["faction"] in fates:
                    gate += [Ref(w, 0, 0, 0) for w in fates[g["faction"]]]
                elif g.get("boss"):
                    gate.append(Ref(g["boss"], 1, 0, 0))
                have = {r.target for r in gate}
                q.refs["world state"] = [r for r in _copy(_live(M[from_sid], "world state")) if r.target not in have] + gate
                for cat in PEOPLE:
                    q.refs.pop(cat, None)
                for cat in MEMBERS:   # a copy never doubles a named character
                    if cat in q.refs:
                        q.refs[cat] = [r for r in _live(q, cat) if r.target not in M or not M[r.target].values.get("unique")]
                        if not q.refs[cat]:
                            q.refs.pop(cat)
                q.values.pop("is trader", None)
                if slot == RUNNERS and cargo and not _live(q, "vendors"):
                    q.refs["vendors"] = _copy(cargo)
                    rep("cargo_added")
                if slot == CREW:
                    q.refs["AI packages"] = [Ref(R["crew_package"], 0, 0, 0)]
                    low = int(R.get("crew_min", 0))
                    q.refs["squad"] = [Ref(r.target, max(r.v0, min(low, r.v1)) if r.v0 > 0 else r.v0, r.v1, r.v2)
                                       for r in _live(q, "squad")]
                made[slot] = q
                rep("squads")
            # the crew goes for the rival on sight: its own copy of the leader's talk package plus one dialogue per rival
            talk = [r.target for r in _live(made[CREW], "dialog leader") if r.target in M]
            kw = {"template": talk[0]} if talk and M[talk[0]].type_name == "DIALOGUE_PACKAGE" else {}
            pack = new("DIALOGUE_PACKAGE", f"KMM turf talk: {g['name']} ({market['name']})", block[key] + PACKAGE, **kw)
            for j, (k2, g2) in enumerate([x for x in gangs if x[0] != key]):
                ln = L.line("turf", T_ME, R["attack_lines"], sid=sid(block[key] + LINE + j))
                ln.refs["effects"] = [Ref(attack.sid, 0, 0, 0)]
                d = L.dialogue("turf", f"KMM turf: {g['name']} go for {g2['name']} ({market['name']})", R["attack_chance"], 0,
                               sid=sid(block[key] + DLG + j))
                d.values["tag"] = "KMM_Turf"
                d.refs["my faction"] = [Ref(g["faction"], 0, 0, 0)]
                d.refs["target faction"] = [Ref(g2["faction"], 0, 0, 0)]
                d.refs["world state"] = [Ref(states[key, FIGHTS], 1, 0, 0), Ref(states[k2, FIGHTS], 1, 0, 0)]
                d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
                s.add_refs(pack.sid, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
                rep("attack_dialogues")
            made[CREW].refs["dialog leader"] = [Ref(pack.sid, 0, 0, 0)]
            for slot, weights in ((RUNNERS, market["runner_weight"]), (CREW, market["crew_weight"])):
                for b, w in weights.items():
                    s.add_refs(where[b][0], "homeless spawns", [Ref(made[slot].sid, int(w), 0, 0)])
                    rep("biome_spawns")
            entry["gangs"].append({"faction": g["faction"], "name": g["name"],
                                   "holds": states[key, HOLDS], "fights": states[key, FIGHTS]})
        for b, w in market["runner_weight"].items():
            added[b] += int(w)
            extra[b] = max(extra[b], 2 * int(market["crew_weight"].get(b, 0)) - int(w))
        entry["holder"] = R["gangs"][market["holder"]]["faction"]
        markets.append(entry)
        rep("markets")
    for b in sorted(added):   # the most at once: every market's runners, and one war in the world
        if added[b] + extra[b] > int(where[b][1] * float(R["cap"])):
            raise RuntimeError(f"turf: {b}: {added[b] + extra[b]} of weight {where[b][1]} is over the cap {R['cap']}")
    data = {"_doc": "tools/streams/turf.py from rules/turf.json", "enabled": True, "params": R["runtime"], "markets": markets}
    if out:
        write_json(out, data, ensure_ascii=False, indent=1, sort_keys=True)
    return data
