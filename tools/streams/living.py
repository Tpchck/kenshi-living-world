"""Living world on the core (course 19.11, rules/living.json): vanilla mechanics made deeper by data only.

Called by fix.build() right after synergy: it reads synergy's world states ("<boss> is not alive (player)"), its gangs and
its sid registry (rules/synergy_sids.json, append-only: new records get sids after every existing one, a record keeps its
sid for good). Every row has its own switch and its own s.report counters (prefix liv_<row>_). Nothing is stored in the
save, nothing spawns from Lua: the engine reads these records like vanilla ones.

Wave A
  medicine   FACTION "heals strangers" (fcs.def: "give first aid to unconscious strangers/neutrals"; the field name is in
             the exe and 10 vanilla factions set it) on for the listed factions that lack it; their characters say a line
             when they start and finish first aid on a player character (EV_HEALING_OTHER_START / _FINISHED, "my faction").
  rumors     shopkeepers and barmen (the diplo trade packages) talk about real events: a revenge boss is dead (synergy
             world state), the player is an enemy of a big faction (vanilla "Player is enemy of ..." states).
  aftermath  a dead gang boss changes his region: marauders and drifters spawn in the biomes where his faction's squads
             roam (BIOME_GROUP homeless spawns, gated by the boss's world state, as 278 of 754 vanilla spawns are).
  arrival    the player's own people comment when the squad enters a biome where a dead boss's crew roams (vanilla
             BIOME_GROUP "arrival dialog", a monologue of a Player package, gated by the boss's world state; the region is
             the biomes of his faction's homeless spawns).
  bars       survivors of a dead boss's crew drink in the bars of the host factions (FACTION bar squads, gated by the same
             state) as drifters with the vanilla merc package (they can be hired the vanilla way); a gang fighter who met
             the player and gets up after a lost fight may ask to join (EV_GET_UP_PEACE, DC_MET_TARGET_BEFORE,
             DC_IS_RECRUITABLE, reply DA_JOIN_SQUAD_WITH_EDIT as the vanilla "Fine. I'll join you").
Wave B
  law        street patrols search for contraband: the vanilla gate-guard searches (HN, UC, Shek) also start when a patrol
             sees the player carrying an illegal item of its culture (DC_HAS_ILLEGAL_ITEM); bounty hunters roam the
             biomes of the big factions.
  street     rare random street checks inside non-player towns by the same four patrol packages (tools/streams/street.py): a face
             check by the target's bounty (arrest, crime alarm), the vanilla search for the player target, NPC targets too;
             the `law` carrier searches then fire on roads only.
  prices     regional price gradient: the trade culture of a faction makes what its land produces cheaper and what it
             lacks dearer (ITEMS_CULTURE "trade prices", percent in val0 as vanilla); an item already listed keeps its value.
  slavery    the abolitionists answer: a territorial Anti-Slavers assault on the player who is an ally of the Slave Traders
             (a copy of the vanilla "Anti Slaver Assault (Enemy)" with that state).
  races_add  FACTION races: a small weight of a race the lore ties to the faction (Enforcer in Shek Kingdom; Skeleton and
             Hive Worker Drone among the Nomads); the list is used for characters without a race of their own.
Criminal world (docs/decisions/0013, stage 1)
  road_hunters  the road bounty hunter squads take the wanted alive: their road packages are replaced by own copies that add
             the vanilla tasks of the law add-on (urgent cage, put the carried one in a bed or set him down, medic), and an own dialogue package on their leaders answers "bounty spotted" with the arrest action for any
             target type, by bounty tier with a permanent chance. Shared packages and vanilla dialogues stay as they are.
"""
import collections
import json
import os
import re

import kmod
from kmod import F32, Ref

import synergy as SY
import _shared
import weapon_share
import roads

RULES = os.path.join(SY.ROOT, "rules", "living.json")
T_ME, T_TARGET = 0, 1
CE_EQUALS = 0
EV_SEE_NEUTRAL, EV_HEAL_START, EV_HEAL_DONE, EV_GET_UP_PEACE = 3, 18, 20, 23
DC_TARGET_IN_TALKING_RANGE, DC_MET_TARGET_BEFORE, DC_IS_ENEMY, DC_IS_PLAYER = 16, 20, 25, 36
DC_HAS_ILLEGAL_ITEM, DC_IS_RECRUITABLE = 69, 77
DC_IN_A_NON_PLAYER_TOWN = 31
DC_IS_IMPRISONED, DC_IS_IN_LOCKED_CAGE, DC_WEARING_LOCKED_SHACKLES = 14, 63, 64   # Enums.h DialogConditionEnum (T-010 15)
DC_CARRYING_BOUNTY_ALIVE, DC_IS_LEADER, DC_BROKEN_LEG, DC_BROKEN_ARM, DC_IS_KO, DC_SQUAD_IS_DOWN = 4, 19, 27, 28, 41, 43
DC_BOUNTY_AMOUNT_ACTUAL, DC_I_LOVE_THIS_GUY, DC_IN_COMBAT, DC_IS_SLAVE = 47, 52, 56, 59
DC_IS_ALLY = 24
DC_IN_A_NON_PLAYER_TOWN, DC_HAS_AI_CONTRACT = 31, 78
CE_LESS_THAN, CE_MORE_THAN = 1, 2
EV_BOUNTY_SPOTTED, DA_ATTACK_CHASE_FOREVER, DA_ARREST_TARGET = 44, 6, 29
DA_JOIN_SQUAD_WITH_EDIT = 3


class _Ctx:
    def __init__(self, ctx, s, syn):
        self.ctx, self.s = ctx, s
        self.M = SY._named(ctx, s)
        self.reg = syn["reg"] if syn else SY._Reg(s.mb.filename)
        self.acts = syn["acts"] if syn else {}
        self.syn = syn or {}
        self.eff = {}

    def rep(self, row, key, n=1):
        self.s.report[f"liv_{row}_{key}"] += n

    def sid(self, key):
        return self.reg.sid("liv:" + key)

    def faction(self, name):
        # vanilla record first, then the one the world uses most (two "The Holy Nation": gamedata and a cooking mod's copy)
        fs = sorted((f for f in self.ctx.all("FACTION") if f.name == name and self.ctx.in_game(f.sid)),
                    key=lambda f: (not f.sid.endswith("-gamedata.base") and f.sid != "defaultEmpireFactionSID",
                                   -len(f.refs.get("campaigns", [])) - len(f.refs.get("squads", [])), SY._key(f)))
        return fs[0].sid if fs else None

    def cond(self, d, cname, who, val):
        SY._cond(self.s, self.reg, self.acts, d, cname, who, val)

    def effect(self, ln, action, val):
        if action not in self.eff:
            self.eff[action] = self.s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=self.sid(f"eff:{action}"), values={"action name": action})
        ln.refs.setdefault("effects", []).append(Ref(self.eff[action].sid, val, 0, 0))

    def line(self, key, speaker, texts, sid=None, **fmt):
        texts = [texts] if isinstance(texts, str) else texts
        return self.s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=sid or self.sid("line:" + key), values=dict(
            {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": speaker, "target is type": 0}, **{f"text{i}": t.format(**fmt) for i, t in enumerate(texts)}))

    def dialogue(self, key, name, chance, rep, monologue=True, enemies=False, score=0, sid=None):
        return self.s.new("DIALOGUE", name, sid=sid or self.sid("dlg:" + key), values={
            "for enemies": enemies, "locked": False, "monologue": monologue, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": int(rep),
            "score bonus": int(score), "target is type": 0, "tag": "KMM_Living"})

    def packages_of_faction(self, fid):
        """DIALOGUE_PACKAGE said by characters of this faction: its default package, its members' own packages and the
        squad overrides of its squads (a "my faction" condition keeps a shared package safe)."""
        M, out = self.M, set()
        out.update(r.target for r in SY._live(M[fid].refs.get("dialog default", [])))
        for c in self.ctx.all("CHARACTER"):
            if any(r.target == fid for r in SY._live(c.refs.get("faction", []))):
                out.update(r.target for r in SY._live(c.refs.get("dialogue package", [])))
        for q in self.ctx.all("SQUAD_TEMPLATE"):
            if not any(r.target == fid for r in SY._live(q.refs.get("faction", []))):
                continue
            for cat in ("dialog leader", "dialog squad"):
                out.update(r.target for r in SY._live(q.refs.get(cat, [])))
            for cat in ("leader", "squad", "squad2"):
                for r in SY._live(q.refs.get(cat, [])):
                    c = M.get(r.target)
                    if c is not None and c.type_name == "CHARACTER" and not SY._live(c.refs.get("faction", [])):
                        out.update(x.target for x in SY._live(c.refs.get("dialogue package", [])))
        return sorted((p for p in out if p in M and M[p].type_name == "DIALOGUE_PACKAGE" and self.ctx.in_game(p)), key=SY._numkey)


def _medicine(L, R):
    s, M = L.s, L.M
    for name in R["heal_factions"]:
        fid = L.faction(name)
        if fid is None:
            L.rep("medicine", "faction_missing")
            continue
        if M[fid].values.get("heals strangers") is True:
            L.rep("medicine", "heals_kept")
            continue
        s.change(fid, values={"heals strangers": True})
        L.rep("medicine", "heals_on")
    for name in R["dialog_factions"]:
        fid = L.faction(name)
        if fid is not None:
            _heal_lines(L, R, name, fid)
    # fixed-sid blocks. successors: factions of the late world mod that replace towns of a listed faction (field and lines);
    # modded: factions of third-party mods whose own record already heals strangers (lines only, the field is never set)
    for block, one, many, turn_on in (("successors", "successor", "successors", True), ("modded", "modded", "modded", False)):
        X = R.get(block) or {}
        for e in X.get("factions", []):
            fid = L.faction(e["name"])
            if fid is None:
                L.rep("medicine", one + "_missing")
                continue
            if M[fid].values.get("heals strangers") is not True:
                if not turn_on:
                    L.rep("medicine", one + "_no_heals")
                    continue
                s.change(fid, values={"heals strangers": True})
                L.rep("medicine", one + "_heals_on")
            first = int(X["sid_base"]) + 10 * int(e["n"])
            _heal_lines(L, R, e["name"], fid, [f"{first + i}-{s.mb.filename}" for i in range(4)])
            L.rep("medicine", many)


def _heal_lines(L, R, name, fid, sids=(None, None, None, None)):
    made = []
    for i, (ev, key) in enumerate(((EV_HEAL_START, "start"), (EV_HEAL_DONE, "done"))):
        d = L.dialogue(f"heal:{key}:{fid}", f"KMM heals stranger {key}: {name}", R["chance"], R["repetition_limit"], sid=sids[2 * i])
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        d.refs["my faction"] = [Ref(fid, 0, 0, 0)]
        d.refs["lines"] = [Ref(L.line(f"heal:{key}:{fid}", T_ME, R["texts_" + key], sid=sids[2 * i + 1]).sid, 0, 0, 0)]
        made.append((d.sid, ev))
        L.rep("medicine", "dialogues")
    for p in L.packages_of_faction(fid):
        L.s.add_refs(p, "dialogs", [Ref(d, ev, 0, 0) for d, ev in made])
        L.rep("medicine", "packages")


def _races_add(L, R):
    """FACTION races: a small weight for a race that the lore ties to the faction (rules/living.json races_add). The list
    makes the characters of the faction's squads that carry no race of their own; entries of forbidden races, missing
    records and races the faction already lists are passed over."""
    import fix
    s, M = L.s, L.M
    forbidden = set(fix.forbidden_races(L.ctx))
    for e in R["add"]:
        fid = L.faction(e["faction"])
        if fid is None:
            L.rep("races_add", "faction_missing")
            continue
        rid = e["race"]
        if rid not in M or M[rid].type_name != "RACE" or not L.ctx.in_game(rid):
            L.rep("races_add", "race_missing")
            continue
        if rid in forbidden:
            L.rep("races_add", "race_forbidden")
            continue
        if any(r.target == rid for r in SY._live(M[fid].refs.get("races", []))):
            L.rep("races_add", "kept")
            continue
        s.add_refs(fid, "races", [Ref(rid, int(e["weight"]), 0, 0)])
        L.rep("races_add", "added")


def _player_enemy_states(L):
    out = {}
    for w in sorted(L.ctx.all("WORLD_EVENT_STATE"), key=SY._key):
        pe = SY._live(w.refs.get("player enemy", []))
        if L.ctx.in_game(w.sid) and len(pe) == 1 and pe[0].v0 == 1 and {k for k, v in w.refs.items() if SY._live(v)} == {"player enemy"}:
            out.setdefault(pe[0].target, w.sid)
    return out


def _rumors(L, R):
    s, M = L.s, L.M
    diplo = json.load(open(os.path.join(SY.ROOT, "rules", "streams", "diplo.json"), encoding="utf-8"))
    pks = [p for p in sorted(diplo["world"]["packages"][R["packages_role"]]) if p in M and M[p].type_name == "DIALOGUE_PACKAGE"]
    made = []
    for victim, wes in sorted(L.syn.get("wes_of", {}).items(), key=lambda x: SY._numkey(x[0])):
        name = SY._clean(M[victim].name or victim)
        d = L.dialogue(f"rumor:boss:{victim}", f"KMM rumor: {SY._raw(M[victim], victim)} is dead", R["chance"], R["repetition_limit"])
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        d.refs["world state"] = [Ref(wes, 1, 0, 0)]
        d.refs["lines"] = [Ref(L.line(f"rumor:boss:{victim}", T_ME, R["boss_dead"], name=name).sid, 0, 0, 0)]
        made.append(d.sid)
        L.rep("rumors", "boss_dialogues")
    pe = _player_enemy_states(L)
    for fname, texts in sorted(R["player_enemy"].items()):
        fid = L.faction(fname)
        if fid not in pe:   # T-003: the Elite lock is no longer a pure "player enemy" state; the rumor keeps its own
            w = s.new("WORLD_EVENT_STATE", f"KMM rumor state: player enemy of {fname}", sid=L.sid(f"ws:rumor:enemy:{fid}"),
                      values={"notes": "KMM rumor: the player is an enemy of the faction (vanilla condition)"},
                      refs={"player enemy": [Ref(fid, 1, 0, 0)]})
            pe[fid] = w.sid
            L.rep("rumors", "enemy_state_own")
        d = L.dialogue(f"rumor:enemy:{fid}", f"KMM rumor: player is enemy of {fname}", R["chance"], R["repetition_limit"])
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        d.refs["world state"] = [Ref(pe[fid], 1, 0, 0)]
        d.refs["lines"] = [Ref(L.line(f"rumor:enemy:{fid}", T_ME, texts).sid, 0, 0, 0)]
        made.append(d.sid)
        L.rep("rumors", "enemy_dialogues")
    made += _papers(L, R.get("papers"))
    for p in pks:
        s.add_refs(p, "dialogs", [Ref(d, EV_SEE_NEUTRAL, 0, 0) for d in made])
    L.rep("rumors", "packages", len(pks))


def _named_live(L, typ, name):
    return [i for i in L.ctx.all(typ) if i.name == name and L.ctx.in_game(i.sid) and not i.values.get("REMOVED")]


def _papers(L, P):
    """T4 (lore-events 7): a barman or trader says where a series of written history lies. The place is the data's own: the
    item series sits in the carrier template's special items (or a character's inventory); an entry whose item or carrier is
    missing from the merged data is skipped. No world state, no script: a plain monologue on the trade packages."""
    out = []
    for e in (P or {}).get("entries", []):
        item = _named_live(L, "ITEM", e["item"])
        carrier = _named_live(L, "SQUAD_TEMPLATE", e["carrier"])
        held = [c for c in carrier if any(r.target == i.sid for refs in c.refs.values() for r in refs for i in item)]
        if not held:
            L.rep("rumors", "papers_skip")
            continue
        sid = int(P["sid_base"]) + 2 * int(e["n"])
        d = L.dialogue(f"rumor:papers:{e['n']}", f"KMM rumor: papers {e['item']}", P["chance"], P["repetition_limit"], sid=f"{sid}-{L.s.mb.filename}")
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        d.refs["lines"] = [Ref(L.line(f"rumor:papers:{e['n']}", T_ME, e["texts"], sid=f"{sid + 1}-{L.s.mb.filename}").sid, 0, 0, 0)]
        out.append(d.sid)
        L.rep("rumors", "papers_dialogues")
    return out


def _gang_victims(L, R):
    """Revenge bosses of factions outside the big ones (those keep their own vanilla reactions)."""
    skip = {L.faction(n) for n in R["skip_factions"]}
    return [(v, f, L.syn["wes_of"][v]) for v, f in sorted(L.syn.get("fac_of", {}).items(), key=lambda x: SY._numkey(x[0]))
            if v in L.syn.get("wes_of", {}) and f not in skip]


def _clone_squad(L, key, src, name, wes, faction=None, drop_leader=False, package=None):
    M = L.M
    q = L.s.new("SQUAD_TEMPLATE", name, template=src, sid=L.sid("sq:" + key))
    q.refs["world state"] = [Ref(wes, 1, 0, 0)]
    if faction:
        q.refs["faction"] = [Ref(faction, 0, 0, 0)]
    if drop_leader:
        q.refs.pop("leader", None)
    for cat in ("squad", "squad2", "leader"):   # a member with his own faction would bring the gang back
        if faction and cat in q.refs:
            q.refs[cat] = [r for r in q.refs[cat] if r.target in M and not SY._live(M[r.target].refs.get("faction", []))]
            if not q.refs[cat]:
                q.refs.pop(cat)
    if package:
        q.refs["dialog squad"] = [Ref(package, 0, 0, 0)]
        q.refs["dialog leader"] = [Ref(package, 0, 0, 0)]
    for cat in ("housemates", "slaves", "prisoners"):
        q.refs.pop(cat, None)
    return q


def _homeless_biomes(L):
    out = collections.defaultdict(dict)   # faction -> {biome sid: weight}
    for b in sorted(L.ctx.all("BIOME_GROUP"), key=SY._key):
        if not L.ctx.in_game(b.sid):
            continue
        for r in SY._live(b.refs.get("homeless spawns", [])):
            q = L.M.get(r.target)
            if q is None:
                continue
            for fr in SY._live(q.refs.get("faction", [])):
                out[fr.target][b.sid] = max(out[fr.target].get(b.sid, 0), r.v0 or 1)   # val0: relative chance
    return out


def _squad_force(L, q):
    """Strength of a squad template: members x their level (the count rule of _boss_tier). None when it holds a unique
    character, a trader or nobody: such a squad is never copied (a copy would double a unique character)."""
    M, tot, n = L.M, 0.0, 0
    sq = M[q]
    if sq.values.get("is trader"):
        return None
    for c in ("squad", "squad2", "leader"):
        for r in SY._live(sq.refs.get(c, [])):
            ch = M.get(r.target)
            if ch is None or ch.type_name != "CHARACTER" or ch.values.get("unique"):
                return None
            k = 1 if c == "leader" else max(r.v0, r.v1, 1)
            n += k
            tot += k * _level(M, ch)
    return tot if n else None


def _own_squads(L, f, biomes):
    """The faction's own roaming squads (homeless spawns of its biomes, faction f), weakest first: [(force, squad sid)]."""
    M, out = L.M, {}
    for b in biomes:
        for r in SY._live(M[b].refs.get("homeless spawns", [])):
            q = M.get(r.target)
            if q is None or q.type_name != "SQUAD_TEMPLATE" or not any(x.target == f for x in SY._live(q.refs.get("faction", []))):
                continue
            force = _squad_force(L, q.sid)
            if force is not None:
                out[q.sid] = force
    return sorted(((v, k) for k, v in out.items()), key=lambda x: (x[0], SY._numkey(x[1])))


def _carrion(L, CR, crx, v, name, wes, take, total, placed):
    """T8 (roadmap, "every fall leaves a hungry gap that someone fills"): one pack of carrion eaters (hyenas, jackals, wild dogs,
    named by rules aftermath.carrion.name_rx) joins the roaming squads of the biomes of a dead boss, gated by the same world state.
    The species is the region's own: an animal-only squad of the boss's biomes' homeless spawns (no human member, no unique
    character), the one with the most spawn weight in `take`; its copy spawns only in the biomes where the source already spawns, at
    `weight` of its own chance, inside the aftermath share cap. A boss whose region has no such pack gets none. -> True when made."""
    s, M = L.s, L.M
    if crx is None:
        return False
    cand = {}   # source squad sid -> {biome: weight}
    for b in take:
        for r in SY._live(M[b].refs.get("homeless spawns", [])):
            q = M.get(r.target)
            if q is None or q.type_name != "SQUAD_TEMPLATE" or not crx.search(q.name or "") or re.search(CR.get("skip_rx", "^$"), q.name or "", re.I):
                continue
            if any(SY._live(q.refs.get(c, [])) for c in ("squad", "squad2", "leader")) or not any(SY._live(q.refs.get(c, [])) for c in ("animals", "animals2")):
                continue
            cand.setdefault(q.sid, {})[b] = max(cand.get(q.sid, {}).get(b, 0), r.v0 or 1)
    if not cand:
        L.rep("aftermath", "carrion_none")
        return False
    src = sorted(cand, key=lambda k: (-sum(cand[k].values()), SY._numkey(k)))[0]
    plan = []
    for b, w in sorted(cand[src].items()):
        wt = max(1, int(round(w * float(CR.get("weight", 0.4)))))
        if total.get(b):
            wt = min(wt, int(total[b] * float(CR.get("share_cap", 0.04))) - placed[b])
        if wt >= 1:
            plan.append((b, wt))
    if not plan:
        L.rep("aftermath", "carrion_skip_cap")
        return False
    q = _clone_squad(L, f"after:carrion:{v}", src, f"Carrion pack after {name}", wes)
    for b, wt in plan:
        s.add_refs(b, "homeless spawns", [Ref(q.sid, wt, 0, 0)])
        placed[b] += wt
        L.rep("aftermath", "carrion_spawns")
    L.rep("aftermath", "carrion_squads")
    return True


def _aftermath(L, R):
    """Remnants of a dead boss spawn where his gang roams, copied from the weakest own roaming squads of his faction (E3: the
    faceless marauder and drifter templates are gone; "marauders" takes the weakest squad, "drifters" the next one, or the same
    when the faction has one; a faction with no such squad or no region makes none). T-010 step 6: identical copies of many dead
    bosses stacked their weight in shared biomes, so a biome takes at most `max_per_biome` bosses (in boss order) and all
    remnants together at most `share_cap` of the biome's spawn weight; a boss with no room anywhere makes no squad."""
    s, M = L.s, L.M
    hb = _homeless_biomes(L)
    cap_n = int(R.get("max_per_biome", 0))
    share = float(R.get("share_cap", 0))
    total, used, placed = {}, collections.Counter(), collections.Counter()
    if share or cap_n:
        for b in L.ctx.all("BIOME_GROUP"):
            total[b.sid] = sum(max(0, r.v0 or 0) for r in SY._live(b.refs.get("homeless spawns", [])))
    CR = R.get("carrion") or {}
    cplaced = collections.Counter()   # carrion packs keep their own share of a biome
    crx = re.compile(CR["name_rx"], re.I) if CR.get("enabled") and CR.get("name_rx") else None
    for v, f, wes in _gang_victims(L, R):
        biomes = hb.get(f, {})
        if not biomes or len(biomes) > int(R["max_biomes"]):
            L.rep("aftermath", "skip_no_region" if not biomes else "skip_wide_region")
            continue
        own = _own_squads(L, f, biomes)
        if not own:
            L.rep("aftermath", "skip_no_squad")
            continue
        name = SY._clean(M[v].name or v)
        take = {b: w for b, w in sorted(biomes.items()) if not cap_n or used[b] < cap_n}
        if len(take) < len(biomes):
            L.rep("aftermath", "biome_full", len(biomes) - len(take))
        made = False
        for i, kind in enumerate(("marauders", "drifters")):
            src = own[min(i, len(own) - 1)][1]
            plan = []
            for b, w in take.items():
                wt = max(1, int(round(w * float(R["weight"]))))
                if share:
                    wt = min(wt, int(total.get(b, 0) * share) - placed[b])
                if wt >= 1:
                    plan.append((b, wt))
            if not plan:
                L.rep("aftermath", "skip_share_cap")
                continue
            q = _clone_squad(L, f"after:{kind}:{v}", src, f"Remnants of {name} ({kind})", wes)
            for b, wt in plan:
                s.add_refs(b, "homeless spawns", [Ref(q.sid, wt, 0, 0)])
                placed[b] += wt
                L.rep("aftermath", "biome_spawns")
            L.rep("aftermath", "squads")
            made = True
        if CR.get("enabled") and take:   # T8: carrion eaters fill the gap the fallen gang leaves (own species of the region)
            made = _carrion(L, CR, crx, v, name, wes, take, total, cplaced) or made
        if made:
            for b in take:
                used[b] += 1
        L.rep("aftermath", "bosses")


def _region_names(L, biomes, limit):
    """Readable biome names of a region, most common spawn first (a placeholder name like NONE is no name)."""
    out = []
    for b, _w in sorted(biomes.items(), key=lambda x: (-x[1], SY._numkey(x[0]))):
        n = SY._clean(L.M[b].name or "").strip()
        if n and n.upper() != "NONE" and n not in out:
            out.append(n)
    return out[:int(limit)]


def _arrival(L, R):
    """The squad of the player speaks when it enters a biome where a dead boss's crew roams: a vanilla arrival dialog
    (BIOME_GROUP "arrival dialog": a monologue said by a Player package character, package and state on the line as
    in the vanilla ones) gated by the boss's world state. Boss and region as in _aftermath; name and region words come
    from the data."""
    s, M = L.s, L.M
    pks = [p.sid for n in R["packages"] for p in sorted(L.ctx.all("DIALOGUE_PACKAGE"), key=SY._key)
           if p.name == n and L.ctx.in_game(p.sid)]
    if not pks:
        L.rep("arrival", "package_missing")
        return
    hb = _homeless_biomes(L)
    cap_n = int(R["max_per_biome"])
    used = collections.Counter()
    for v, f, wes in _gang_victims(L, R):
        biomes = hb.get(f, {})
        if not biomes or len(biomes) > int(R["max_biomes"]):
            L.rep("arrival", "skip_no_region" if not biomes else "skip_wide_region")
            continue
        take = [b for b in sorted(biomes, key=SY._numkey) if used[b] < cap_n]
        if not take:
            L.rep("arrival", "biome_full")
            continue
        name = SY._clean(M[v].name or v)
        region = _region_names(L, biomes, R["region_names"])
        texts = list(R["texts"]) + (list(R["region_texts"]) if region else [])
        words = ", ".join(region[:-1]) + (" and " if len(region) > 1 else "") + region[-1] if region else ""
        d = L.dialogue(f"arrival:{v}", f"KMM arrival: {SY._raw(M[v], v)} is dead", R["chance"], R["repetition_limit"])
        d.refs["world state"] = [Ref(wes, 1, 0, 0)]
        ln = L.line(f"arrival:{v}", T_ME, texts, name=name, region=words)
        ln.refs["has package"] = [Ref(p, 0, 0, 0) for p in pks]
        ln.refs["world state"] = [Ref(wes, 1, 0, 0)]
        d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
        for b in take:
            s.add_refs(b, "arrival dialog", [Ref(d.sid, 0, 0, 0)])
            used[b] += 1
            L.rep("arrival", "biome_links")
        L.rep("arrival", "dialogues")


def _beasts(L, R):
    """K7 (lore-events 10): the player's own people remark on entering a biome where a beast of a book walks. Only entries whose
    biome group holds the creature's homeless spawn and whose book exists in the merged data are built (rules `beasts`)."""
    s = L.s
    pks = [p.sid for n in R["packages"] for p in sorted(L.ctx.all("DIALOGUE_PACKAGE"), key=SY._key)
           if p.name == n and L.ctx.in_game(p.sid)]
    if not pks:
        L.rep("beasts", "package_missing")
        return
    for e in R["entries"]:
        groups = _named_live(L, "BIOME_GROUP", e["biome"])
        book = _named_live(L, "ITEM", e["book"])
        spawns = {x.sid for x in _named_live(L, "SQUAD_TEMPLATE", e["spawn"])}
        groups = [g for g in groups if any(r.target in spawns for r in g.refs.get("homeless spawns", []))]
        if not book or not groups:
            L.rep("beasts", "skip_no_match")
            continue
        sid = int(R["sid_base"]) + 2 * int(e["n"])
        d = L.dialogue(f"beast:{e['n']}", f"KMM beast: {e['book']}", R["chance"], R["repetition_limit"], sid=f"{sid}-{L.s.mb.filename}")
        ln = L.line(f"beast:{e['n']}", T_ME, e["texts"], sid=f"{sid + 1}-{L.s.mb.filename}")
        ln.refs["has package"] = [Ref(p, 0, 0, 0) for p in pks]
        d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
        for g in groups:
            s.add_refs(g.sid, "arrival dialog", [Ref(d.sid, 0, 0, 0)])
            L.rep("beasts", "biome_links")
        L.rep("beasts", "dialogues")


GEAR_CATS = ("clothing", "weapons", "crossbows")
STAT_F = _shared.STAT_F


def _tiers(L):
    t = getattr(L, "_tier", None)
    if t is None:
        import arms_audit
        t = L._tier = {sid: p.get("t1") for sid, p in arms_audit.plan(L.ctx)["plan"].items()}
    return t


def _bad_gear(L, max_tier, S, sid):
    """Gear above a variant's tier: RELIC, a tier over max_tier (tools/arms_audit.py), power armour by name."""
    M, tier = L.M, _tiers(L)
    t = tier.get(sid)
    if t == "RELIC" or (t in TIER_ORDER and TIER_ORDER.index(t) > TIER_ORDER.index(max_tier)):
        return True
    return bool(re.search(S["power_rx"], (M[sid].name or "") if sid in M else "", re.I))


TIER_ORDER = ("T0", "T1", "T2", "T3", "T4", "T5", "RELIC")


def _level(M, ch):
    """Strength of a template (moved to _shared.level, T-007 step 4)."""
    return _shared.level(M, ch)


def _rel(M, a, b):
    """Lowest of the two directed FACTION relations (unset = 0)."""
    def one(x, y):
        for r in SY._live(M[x].refs.get("relations", [])) if x in M else ():
            if r.target == y:
                return r.v0
        return 0
    return min(one(a, b), one(b, a))


def _bar_towns(L, S):
    """Placed towns and villages with a bar (TOWN bar squads), position from the level data."""
    import gear_reach
    sys_path = os.path.join(SY.ROOT, "tools", "conductor")
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    import gen_conductor
    pos = gen_conductor.town_positions(L.ctx.lo)
    placed = gear_reach.placed_towns(L.ctx)
    out = []
    for t in sorted(L.ctx.all("TOWN"), key=SY._key):
        f = SY._live(t.refs.get("faction", []))
        if (t.sid in placed and t.sid in pos and L.ctx.in_game(t.sid) and f and SY._live(t.refs.get("bar squads", []))
                and t.values.get("type", 2) in S["town_types"] and "(override)" not in (t.name or "").lower()):
            out.append((t.sid, f[0].target, pos[t.sid]))
    return out, pos


def _gang_center(L, f, squads, pos, hb):
    """Where the gang lives: its own towns and the towns that spawn its squads; else the middle of its biomes."""
    M, pts = L.M, []
    for t in sorted(L.ctx.all("TOWN"), key=SY._key):
        if t.sid not in pos:
            continue
        own = any(r.target == f for r in SY._live(t.refs.get("faction", [])))
        spawns = any(r.target in squads for c in ("residents", "bar squads", "roaming squads") for r in SY._live(t.refs.get(c, [])))
        if own or spawns:
            pts.append(pos[t.sid])
    if not pts and hb.get(f):
        import areas
        rm = getattr(L, "_rm", None)
        if rm is None:
            rm = L._rm = areas.RegionMap(M)
        want = set(hb[f])
        for x in range(rm.W):
            for y in range(rm.H):
                c = rm.cell[x][y]
                if c is not None and c.sid in want:
                    pts.append(((x + 0.5) * areas.PX - areas.ORIGIN, (y + 0.5) * areas.PX - areas.ORIGIN))
    if not pts:
        return None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def _fighters(L, S, f, squads):
    """Plain fighters of the gang's squads, weakest first: CHARACTER, not unique, no own faction, not a beast (exclude_rx
    on name or race), not of forbidden races only; squads and characters of a non-fighting role (role_rx, is trader) are
    passed over. -> [(level, character sid)]."""
    M, rx, role = L.M, re.compile(S["exclude_rx"], re.I), re.compile(S["role_rx"], re.I)
    out = {}
    for q in sorted(squads, key=SY._numkey):
        if M[q].values.get("is trader") or role.search(M[q].name or ""):   # shops, barmen, bouncers: not the gang's fighters
            continue
        for c in ("squad", "squad2", "leader"):
            for r in SY._live(M[q].refs.get(c, [])):
                ch = M.get(r.target)
                if ch is None or ch.type_name != "CHARACTER" or ch.values.get("unique") or SY._live(ch.refs.get("faction", [])):
                    continue
                races = [M[x.target].name or "" for x in SY._live(ch.refs.get("race", [])) if x.target in M]
                if rx.search(ch.name or "") or any(rx.search(n) for n in races) or role.search(ch.name or ""):
                    continue
                rr = [x.target for x in SY._live(ch.refs.get("race", []))]   # race_unlink drops forbidden entries; only-forbidden is out
                if rr and all(x in L.forbidden for x in rr):
                    continue
                out[ch.sid] = _level(M, ch)
    return sorted(((lv, sid) for sid, lv in out.items()), key=lambda x: (x[0], SY._numkey(x[1])))


def _boss_tier(L, S, v, squads):
    """T1-T4 of a dead boss from the core data: his combat skill (STATS, else the stat fields), the arms tier of his gear
    (tools/arms_audit.py) and the strength of his gang (fighters x their mean gear tier). -> (tier 1..4, score 0..1)."""
    import math
    M, tier, B = L.M, _tiers(L), S["boss"]
    b = M[v]
    gi = [TIER_ORDER.index(tier[r.target]) for c in GEAR_CATS for r in SY._live(b.refs.get(c, [])) if tier.get(r.target) in TIER_ORDER]
    n, gsum, gcnt = 0, 0.0, 0
    for q in squads:
        for c in ("squad", "squad2", "leader"):
            for r in SY._live(M[q].refs.get(c, [])):
                ch = M.get(r.target)
                if ch is None or ch.type_name != "CHARACTER":
                    continue
                n += 1 if c == "leader" else max(r.v0, r.v1, 1)
                for g in (x.target for cc in GEAR_CATS for x in SY._live(ch.refs.get(cc, []))):
                    if tier.get(g) in TIER_ORDER:
                        gsum, gcnt = gsum + TIER_ORDER.index(tier[g]), gcnt + 1
    skill = min(1.0, _level(M, b) / float(B["skill_full"]))
    gear = min(1.0, (sum(gi) / len(gi) if gi else 0.0) / float(B["gear_full"]))
    force = min(1.0, math.log10(1 + n * (1 + (gsum / gcnt if gcnt else 0.0))) / math.log10(float(B["force_full"])))
    score = (skill + gear + force) / 3.0
    return 1 + sum(score >= x for x in B["bounds"]), round(score, 3)


def _successor_bars(L, S, town, sides):
    """Records of the late world mod (ctx.late) that replace a town under a world state ("override town", chains included),
    take the place of its bar squads and pass the row's own checks: town type, a bar list of their own, an owner not at
    hostile_max or lower with any of `sides` (the owner's unset relation is its "default relation")."""
    import rw_world
    lm = rw_world.rw_mod(L.ctx)
    if lm is None:
        return []
    F = rw_world.full_view(L.ctx)
    made = {it.sid for it in lm.items if not it.change & kmod.CHANGE_CHANGED}

    def rel(a, b, unset):
        it = F.get(a)
        return next((r.v0 for r in SY._live(it.refs.get("relations", [])) if r.target == b), unset) if it else unset

    out, todo, seen = [], [town], {town}
    while todo:
        for r in SY._live(F[todo.pop(0)].refs.get("override town", [])):
            if r.target in seen or r.target not in F:
                continue
            seen.add(r.target)
            todo.append(r.target)
            t = F[r.target]
            f = SY._live(t.refs.get("faction", []))
            if (r.target in made and L.ctx.in_game(r.target) and f and SY._live(t.refs.get("bar squads", []))
                    and F[f[0].target].name not in S.get("successor_skip", [])
                    and t.values.get("type", 2) in S["town_types"]
                    and all(min(rel(a, f[0].target, 0), rel(f[0].target, a, F[f[0].target].values.get("default relation", 0)))
                            > S["hostile_max"] for a in sides)):
                out.append((r.target, t))
    return out


def _late_bar(L, sid, src, ref):
    """A bar squad added to a record of the late world mod: a change outside the streams' view (behavior.tribes_seed)."""
    it = L.s.mb.items.get(sid)
    if it is None:
        it = L.s.mb.items[sid] = kmod.Item(src.type, 0, src.name, sid, kmod.CHANGE_CHANGED | (1 << 4))
        L.s.late_sids.add(sid)
        L.ctx.late_items[sid] = src
        L.ctx.origin.setdefault(sid, sid.split("-", 1)[1])
    refs = it.refs.setdefault("bar squads", [])
    if all(x.target != ref.target for x in refs):
        refs.append(ref)
        L.rep("bars", "successor_bar_refs")


def _bars(L, R):
    s, M = L.s, L.M
    S = R["survivors"]
    drifters, pkg = R["remnant_faction"], R["remnant_package"]
    if drifters not in M or pkg not in M or S["ai_from"] not in M:
        L.rep("bars", "template_missing")
        return
    import fix
    L.forbidden = set(fix.forbidden_races(L.ctx))
    ai = [r for r in SY._live(M[S["ai_from"]].refs.get("AI packages", []))
          if r.target in M and re.search(S["ai_rx"], M[r.target].name or "", re.I)]
    towns, pos = _bar_towns(L, S)
    hb = _homeless_biomes(L)
    fsq = L.syn.get("fac_squads", {})
    V, RM = S["variants"], S["remote"]
    import cyber
    import pa_zone
    PZ = pa_zone.load_rules()
    PW = pa_zone.World(L.ctx, s, PZ) if PZ.get("enabled") else None
    L.bar_plan = {}
    for v, f, wes in _gang_victims(L, R):
        name = SY._clean(M[v].name or v)
        sq = fsq.get(f, [])
        fl = _fighters(L, S, f, sq)
        tier, score = _boss_tier(L, S, v, sq)
        L.rep("bars", f"boss_T{tier}")
        center = _gang_center(L, f, set(sq), pos, hb)
        near = [] if center is None else sorted(
            (t for t in towns if _rel(M, f, t[1]) > S["hostile_max"] and _rel(M, drifters, t[1]) > S["hostile_max"]),
            key=lambda t: ((t[2][0] - center[0]) ** 2 + (t[2][1] - center[1]) ** 2, SY._numkey(t[0])))[:int(S["towns"])]
        # rank groups of the gang: recruits (weakest third), middles, veterans (strongest third)
        k = len(fl)
        groups = {"recruit": fl[:max(1, k // 3)], "middle": fl[k // 3:max(k // 3 + 1, 2 * k // 3)], "veteran": fl[max(0, 2 * k // 3):]}
        boss_pa = [r for r in SY._live(M[v].refs.get("clothing", []))
                   if r.target in M and (_tiers(L).get(r.target) == "RELIC" or re.search(S["power_rx"], M[r.target].name or "", re.I))]
        plan = L.bar_plan[v] = {"name": name, "tier": tier, "score": score, "towns": [t[0] for t in near], "variants": {}}
        for kind in ("recruits", "seasoned", "veterans", "returners"):
            P = V[kind]
            key = f"sq:bar:{v}" if kind == "recruits" else f"sq:bar:{kind}:{v}"   # recruits: the record already in the save
            chance = int(P["chance"].get(f"T{tier}", 0)) if k else 0
            if kind == "returners" and not boss_pa:
                chance = 0
            srcs = []
            for grp, lo, hi in P["members"]:
                g = groups[grp]
                if g:
                    srcs.append((grp, lo, hi, M[g[0][1]] if grp == "recruit" else M[g[-1][1]] if grp == "veteran" else M[g[len(g) // 2][1]]))
            # power armour or RELIC (pa_zone, playtest 21.11): the returners and veterans who wear it leave the bars for a
            # remote biome near the gang (homeless spawn, weight 1, patrol without towns); with pa_zone off they stay out
            remote = kind == "returners" or (kind == "veterans" and PW is not None and any(PW.wears(x[3].sid, relic=True) for x in srcs))
            far = []
            if not remote and not near:
                chance = 0
            if chance and remote:
                far = PW.remote_near(center)[:1] if PW is not None and center is not None else []
                if not far:
                    chance = 0
                    L.rep("bars", "remote_no_biome")
            if not chance and not L.reg.has("liv:" + key):
                continue
            # the record keeps its sid and name for the save; an unused variant stays with no member and no bar
            q = s.new("SQUAD_TEMPLATE", f"Survivors of {name}" + ("" if kind == "recruits" else f" ({kind})"),
                      template=S["ai_from"], sid=L.sid(key))
            q.refs = {"world state": [Ref(wes, 1, 0, 0)], "faction": [Ref(drifters, 0, 0, 0)],
                      "AI packages": ([Ref(RM["ai"], 0, 0, 0)] if remote else [Ref(r.target, r.v0, r.v1, r.v2) for r in ai]),
                      "dialog squad": [Ref(pkg, 0, 0, 0)], "dialog leader": [Ref(pkg, 0, 0, 0)]}
            if remote:
                q.values["patrol approaches towns"] = False
            if not chance:
                L.rep("bars", "variant_empty")
                continue
            members, shared = [], {}
            for grp, lo, hi, src in srcs:
                if src.sid in shared:   # T-010 step 6: two rank groups took the same fighter: one copy, the counts add up
                    m0 = shared[src.sid]
                    members[m0] = Ref(members[m0].target, members[m0].v0 + int(lo), members[m0].v1 + int(hi), 0)
                    L.rep("bars", "member_copy_shared")
                    continue
                shared[src.sid] = len(members)
                c = s.new("CHARACTER", src.name, template=src.sid, sid=L.sid(f"ch:bar:{kind}:{grp}:{v}"),
                          values={"bounty amount": 0, "bounty amount fuzz": 0, "bounty chance": 0, "unique": False})
                if not remote:   # bar variants: gear below power armour, up to the variant's tier
                    for cat in GEAR_CATS:
                        if cat in c.refs:
                            had = SY._live(c.refs[cat])
                            c.refs[cat] = [r for r in had if r.target in M and not _bad_gear(L, P["max_tier"], S, r.target)]
                            if cat == "weapons" and src.sid in getattr(L.ctx, "weapon_dealt", ()):
                                new = weapon_share.refill(had, c.refs[cat])
                                c.refs[cat] = [new.get(r.target, r) for r in c.refs[cat]]
                            L.rep("bars", "gear_dropped", len(SY._live(src.refs.get(cat, []))) - len(c.refs[cat]))
                # A09: metal or a stump by the dead boss's side and the rank
                cyber.returned_limbs(L.ctx, s, c, M[f].name if f in M else "", kind, c.sid)
                if kind == "returners":   # the dead boss's own relic or power armour on his returning men
                    c.refs["clothing"] = [Ref(r.target, r.v0, r.v1, r.v2) for r in boss_pa] + c.refs.get("clothing", [])
                for cat in ("dialogue package", "dialogue package player", "faction", "blueprints"):
                    c.refs.pop(cat, None)
                members.append(Ref(c.sid, int(lo), int(hi), 0))
            q.refs["squad"] = members
            if remote:
                for b in far:
                    s.add_refs(b, "homeless spawns", [Ref(q.sid, int(RM["weight"]), 0, 0)])
                    L.rep("bars", "remote_refs")
                plan["remote"] = plan.get("remote", []) + [(kind, far)]
            else:
                for t in near:
                    s.add_refs(t[0], "bar squads", [Ref(q.sid, 1, chance, 0)])
                    L.rep("bars", "bar_refs")
                    if S.get("successor_towns"):   # the variant stands instead of the town: the 3-town cap holds
                        for vsid, vt in _successor_bars(L, S, t[0], (f, drifters)):
                            _late_bar(L, vsid, vt, Ref(q.sid, 1, chance, 0))
            plan["variants"][kind] = (q.sid, chance, sum(m.v1 for m in members))
            L.rep("bars", "variants_" + kind + ("_remote" if remote else ""))
        if not near:
            L.rep("bars", "skip_no_region")
        L.rep("bars", "bosses")
    # a beaten gang fighter who met the player before may ask to join
    J = R["join"]
    pks = sorted({p for g in L.syn.get("gangs", {}).values() for p in g["packages"]}, key=SY._numkey)
    if not J.get("enabled") or not pks:
        return
    d = L.dialogue("join", "KMM beaten fighter asks to join", J["chance"], J["repetition_limit"], monologue=False, enemies=True,
                   score=J["score_bonus"])
    L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
    L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
    L.cond(d, DC_MET_TARGET_BEFORE, T_ME, 1)
    L.cond(d, DC_IS_RECRUITABLE, T_ME, 1)
    # T-010 (15): a prisoner (cage, shackles, prison) is RecruitPrisoners' talk (232 leaders); this line is for a fighter who got up free
    for dc in (DC_IS_IMPRISONED, DC_IS_IN_LOCKED_CAGE, DC_WEARING_LOCKED_SHACKLES):
        L.cond(d, dc, T_ME, 0)
    ask = L.line("join:ask", T_ME, J["ask"])
    yes, no = L.line("join:yes", T_TARGET, J["yes"]), L.line("join:no", T_TARGET, J["no"])
    ok, bye = L.line("join:ok", T_ME, J["ok"]), L.line("join:bye", T_ME, J["bye"])
    L.effect(ok, DA_JOIN_SQUAD_WITH_EDIT, 1)
    d.refs["lines"] = [Ref(ask.sid, 0, 0, 0)]
    ask.refs["lines"] = [Ref(yes.sid, 0, 0, 0), Ref(no.sid, 0, 0, 0)]
    yes.refs["lines"] = [Ref(ok.sid, 0, 0, 0)]
    no.refs["lines"] = [Ref(bye.sid, 0, 0, 0)]
    for p in pks:
        s.add_refs(p, "dialogs", [Ref(d.sid, EV_GET_UP_PEACE, 0, 0)])
    L.rep("bars", "join_packages", len(pks))


def guard_bars(ctx, s):
    """Build invariant (playtest 19.11, Sho-Battai): a KMM squad that sits in the bar of another faction (TOWN or FACTION
    bar squads) or fights for the Drifters on a data spawn path has no RELIC gear, no power armour and no member of a
    forbidden race. Since 21.11 (pa_zone) no variant wears its armour in a bar; a Drifters squad whose only spawn path is
    the homeless spawns of remote biomes (returners, veterans in power armour) may wear it: pa_zone.guard holds where and
    how often, its size cap stays here. Runs after race_unlink.
    T-006 step 3: the gear of every bar squad and town staff squad (KMM or not) is held by the gear map check
    (tools/gear_map.py, place_caps); here the bar squads keep the race check, the Drifters squads on spawn paths outside
    bars keep the gear check, the returners keep the size cap."""
    import kmod
    import fix
    R = json.load(open(RULES, encoding="utf-8"))
    if not (R.get("enabled") and R["bars"].get("enabled")):
        return
    S, M = R["bars"]["survivors"], ctx.M
    L = _Ctx(ctx, s, None)
    forbidden = set(fix.forbidden_races(ctx))

    def refs(sid, cat):
        own, base = s.mb.items.get(sid), M.get(sid)
        if own is not None and own.change == kmod.CHANGE_NEW:
            return [r.target for r in SY._live(own.refs.get(cat, []))]
        out = [r.target for r in SY._live(base.refs.get(cat, []))] if base is not None else []
        for r in (own.refs.get(cat, []) if own is not None else []):
            if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                out = [t for t in out if t != r.target]
            elif r.target not in out:
                out.append(r.target)
        return out

    def typ(sid):
        it = s.mb.items.get(sid) if sid not in M else M[sid]
        return it.type_name if it is not None else None

    kmm = lambda sid: re.search(r"-KMM_\w+\.mod$", sid) is not None   # noqa: E731
    drifters = {f.sid for f in ctx.all("FACTION") if (f.name or "") == "Drifters"} | {R["bars"]["remnant_faction"]}
    sids = set(M) | set(s.mb.items)
    import pa_zone
    PZ = pa_zone.load_rules()
    remote = set(pa_zone.World(ctx, s, PZ).zones()[2]) if PZ.get("enabled") else set()
    held = collections.defaultdict(set)   # squad -> (holder, category) of every live ref
    for it in list(M.values()) + list(s.mb.items.values()):
        for c, rs in it.refs.items():
            for r in SY._live(rs):
                held[r.target].add((it.sid, c))
    used = set(held)
    scope, in_bar = set(), set()
    for sid in sids:
        t = typ(sid)
        if t in ("TOWN", "FACTION"):   # outsiders in a bar; a faction's own veterans in its own camp are at home
            home = {sid} if t == "FACTION" else set(refs(sid, "faction"))
            sq = {q for q in refs(sid, "bar squads") if kmm(q) and not set(refs(q, "faction")) & home}
            scope |= sq
            in_bar |= sq
        elif t == "SQUAD_TEMPLATE" and kmm(sid) and sid in used and set(refs(sid, "faction")) & drifters:
            scope.add(sid)   # a Drifters squad on a data spawn path (runtime-only tables are not)
    # a squad held only by remote biomes' homeless spawns may wear power armour (pa_zone); the returners stay few (size cap)
    far = {q for q in scope if held[q] and all(h in remote and c == "homeless spawns" for h, c in held[q])}
    RV = S["variants"]["returners"]
    ret = {sid for k, sid in L.reg.sids.items() if k.startswith("liv:sq:bar:returners:")}
    bad = []
    for q in sorted(scope):
        if q in ret:
            size = sum(r.v1 for r in SY._live((s.mb.items.get(q) or M.get(q)).refs.get("squad", [])))
            if size > RV["max_size"] or q not in far:
                bad.append("%s returners: size %d (cap %d), only in remote biomes: %s" % (q, size, RV["max_size"], q in far))
        for cat in ("squad", "squad2", "leader"):
            for ch in refs(q, cat):
                if typ(ch) != "CHARACTER":
                    continue
                gear = [] if (q in far or q in in_bar) else [g for c in GEAR_CATS for g in refs(ch, c)
                                            if g in M and (_tiers(L).get(g) == "RELIC" or re.search(S["power_rx"], M[g].name or "", re.I))]
                race = [r for r in refs(ch, "race") if r in forbidden]
                if gear or race:
                    bad.append("%s %s: %s" % (q, ch, ", ".join(M[g].name for g in gear[:3]) or "race " + race[0]))
    s.report["liv_bars_guard_squads"] = len(scope)
    if bad:
        raise RuntimeError("living.guard_bars: %d bar/Drifters squads of KMM carry RELIC, power armour or a forbidden race: %s"
                           % (len(bad), "; ".join(bad[:6])))


def _law(L, R):
    s, M = L.s, L.M
    for sr in R["searches"]:
        src, pk = sr["dialogue"], sr["package"]
        if src not in M or pk not in M or M[src].type_name != "DIALOGUE" or M[pk].type_name != "DIALOGUE_PACKAGE":
            L.rep("law", "search_missing")
            continue
        d = L.dialogue(f"search:{pk}", f"KMM patrol search: {M[pk].name}", R["chance"], R["repetition_limit"],
                       monologue=bool(M[src].values.get("monologue")), score=R["score_bonus"])
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        L.cond(d, DC_IS_ENEMY, T_TARGET, 0)
        L.cond(d, DC_HAS_ILLEGAL_ITEM, T_TARGET, 1)
        if R.get("roads_only"):   # inside towns the `street` row owns the searches (one loop, one owner)
            L.cond(d, DC_IN_A_NON_PLAYER_TOWN, T_ME, 0)
        d.refs["lines"] = [Ref(r.target, r.v0, r.v1, r.v2) for r in SY._live(M[src].refs.get("lines", []))]   # the vanilla search itself
        if not d.refs["lines"]:
            L.rep("law", "search_missing")
            continue
        s.add_refs(pk, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
        L.rep("law", "searches")
    bh = R["bounty_hunters"]
    if bh.get("enabled") and bh["squad"] in M:
        hb = _homeless_biomes(L)
        biomes = set()
        for n in bh["factions"]:
            fid = L.faction(n)
            biomes.update(hb.get(fid, {}) if fid else ())
        for b in sorted(biomes):
            if any(r.target == bh["squad"] for r in SY._live(M[b].refs.get("homeless spawns", []))):
                L.rep("law", "hunters_kept")
                continue
            s.add_refs(b, "homeless spawns", [Ref(bh["squad"], int(bh["weight"]), 0, 0)])
            L.rep("law", "hunter_biomes")


def _own_package(L, base, src, name, add):
    """Own copy of a shared AI package with goals added (a goal already listed is kept); fixed sid base+n."""
    p = L.s.new("AI_PACKAGE", name + (L.s.mb.resolve(src).name or src), template=src, sid=base)
    for cat, goal in add:
        have = SY._live(p.refs.get(cat, []))
        if goal[0] not in {r.target for r in have}:
            p.refs[cat] = have + [Ref(goal[0], int(goal[1]), int(goal[2]), int(goal[3]))]
    return p.sid


def _wardens(L, R):
    """docs/ideas/cages-and-beasts.md: L11 Holy and Shek road patrols free prisoners (own copies of the shared road patrol
    packages with LIBERATE_ALL_THE_PRISONERS, one law for all captives); L12 the cannibal keepers eat captives over
    time (EAT_A_RANDOM_CAGE_OCCUPANT at a sensible rate, added in place to the Cannibals at home packages that hold cages)."""
    s, M = L.s, L.M
    base = int(R["sid_base"])
    fr, bt = R["free"], R["eat"]
    for t in (fr["task"], bt["task"]):
        if t not in M or M[t].type_name != "AI_TASK":
            L.rep("wardens", "task_missing")
            return
    facs = {f.sid for f in L.ctx.all("FACTION") if f.name in fr["factions"] and L.ctx.in_game(f.sid)}
    copies = {}
    for q in sorted(L.ctx.all("SQUAD_TEMPLATE"), key=SY._key):
        if not L.ctx.in_game(q.sid) or q.values.get("REMOVED"):
            continue
        if not any(r.target in facs for r in SY._live(q.refs.get("faction", []))):
            continue
        for r in SY._live(q.refs.get("AI packages", [])):
            if r.target not in fr["packages"]:
                continue
            if r.target not in copies:
                add = [(c, [fr["task"], 0, 24, 0]) for c in ("Leader AI Goals", "Squad AI Goals")]
                copies[r.target] = _own_package(L, f"{base + 10 + len(copies)}-{s.mb.filename}", r.target, R["prefix"], add)
            _swap_package(L, q.sid, r.target, copies[r.target])
            L.rep("wardens", "patrols_swapped")
    L.rep("wardens", "free_packages", len(copies))
    for sid in bt["packages"]:
        if sid not in M or M[sid].type_name != "AI_PACKAGE":
            L.rep("wardens", "eat_missing")
            continue
        it = s.change(sid)
        if it is None:
            L.rep("wardens", "eat_missing")
            continue
        kill = int(bt.get("skip_enum", 0))   # vanilla KILL_A_RANDOM_CAGE_OCCUPANT (135) already empties the cages: not doubled
        if kill and any(M[r.target].values.get("enum") == kill for cat in ("Leader AI Goals", "Squad AI Goals")
                        for r in SY._live(M[sid].refs.get(cat, [])) if r.target in M):
            L.rep("wardens", "eat_skipped_kill")
            continue
        for cat in ("Leader AI Goals", "Squad AI Goals"):
            if cat in M[sid].refs and bt["task"] not in {r.target for r in SY._live(M[sid].refs[cat])}:
                it.refs[cat] = list(it.refs.get(cat, [])) + [Ref(bt["task"], int(bt["from"]), int(bt["to"]), int(bt["weight"]))]
        L.rep("wardens", "eat_packages")


def _ko_eat(L, R):
    """docs/ideas/cages-and-beasts.md K6(b): one wolf package (aggressive, no smell) gets the vanilla task EAT_A_RANDOM_KO_BODY
    (eating any bodies, enum 233, no vanilla user) in place, below corpses and below the attack goal, so a pack eats a downed body
    only when no fight is left. No new record. Counters liv_ko_eat_{packages,squads,missing}."""
    M = L.M
    task, sid = R["task"], R["package"]
    if task not in M or M[task].type_name != "AI_TASK" or sid not in M or M[sid].type_name != "AI_PACKAGE":
        L.rep("ko_eat", "missing")
        return
    it = L.s.change(sid)
    if it is None:
        L.rep("ko_eat", "missing")
        return
    for cat, w in (("Leader AI Goals", int(R["weight"])), ("Squad AI Goals", 0)):
        if cat in M[sid].refs and task not in {r.target for r in SY._live(M[sid].refs[cat])}:
            it.refs[cat] = list(it.refs.get(cat, [])) + [Ref(task, int(R["from"]), int(R["to"]), w)]
    L.rep("ko_eat", "packages")
    L.rep("ko_eat", "squads", sum(1 for q in L.ctx.all("SQUAD_TEMPLATE") if L.ctx.in_game(q.sid) and not q.values.get("REMOVED")
                                  and any(r.target == sid for r in SY._live(q.refs.get("AI packages", [])))))


def _road_package(L, R, src):
    """Own copy of one road package of the hunters with the arrest and cage goals added (a goal already listed is kept)."""
    base = L.s.mb.resolve(src)
    p = L.s.new("AI_PACKAGE", R["package_prefix"] + (base.name or src), template=src, sid=L.sid("pkg:hunt:" + src))
    for cat, goals in R["goals"].items():
        have = SY._live(p.refs.get(cat, []))
        held = {r.target for r in have}
        p.refs[cat] = have + [Ref(t, int(a), int(b), int(w)) for t, a, b, w in goals if t not in held]
    L.rep("road_hunters", "packages")
    return p.sid


def _swap_package(L, squad, old, new):
    """Replace one "AI packages" ref of a squad at the same priority. A ref this stream added itself leaves the pending
    record; a ref of an earlier layer gets the delete marker."""
    s = L.s
    pri = next(r for r in SY._live(s.mb.resolve(squad).refs["AI packages"]) if r.target == old)
    it = s.change(squad)
    refs = [r for r in it.refs.get("AI packages", []) if r.target != old]
    if squad in L.ctx.M and any(r.target == old for r in SY._live(L.ctx.M[squad].refs.get("AI packages", []))):
        refs.append(Ref(old, *kmod.DELETED_REF))
    it.refs["AI packages"] = refs + [Ref(new, pri.v0, pri.v1, pri.v2)]


def _road_hunters(L, R):
    """docs/decisions/0013 stage 1: road bounty hunters recognise a wanted face, arrest and cage (data only; whether the
    hunt task works away from a town and whether the line fires between NPCs is not seen in game yet)."""
    own_sid = L.sid, L.eff
    L.eff = {}
    try:
        _road_records(L, R)
    finally:
        L.sid, L.eff = own_sid


def _road_records(L, R):
    s = L.s
    base, keys = int(R["sid_base"]), {}

    def fixed(key, n):   # fixed sids: no number is taken from the synergy registry, other streams' new records never move them
        keys[key] = f"{base + n}-{s.mb.filename}"
        return keys[key]

    L.sid = keys.__getitem__
    squads = [q for q in R["squads"] if q in L.M and L.M[q].type_name == "SQUAD_TEMPLATE" and L.ctx.in_game(q)]
    if len(squads) < len(R["squads"]):
        L.rep("road_hunters", "squad_missing", len(R["squads"]) - len(squads))
    tasks = sorted({g[0] for goals in R["goals"].values() for g in goals})
    if any(t not in L.M or L.M[t].type_name != "AI_TASK" for t in tasks):
        L.rep("road_hunters", "task_missing")
        return
    if not squads:
        return
    copies = {}
    for q in squads:
        roads = []
        for r in SY._live(s.mb.resolve(q).refs.get("AI packages", [])):
            p = s.mb.resolve(r.target)
            if p is not None and p.values.get("signal func", 0) in R["road_signals"]:
                roads.append(r.target)
        if not roads:
            L.rep("road_hunters", "no_road_package")
            continue
        for n, src in enumerate(roads):
            if src not in copies:
                fixed("pkg:hunt:" + src, 10 * R["squads"].index(q) + n)
                copies[src] = _road_package(L, R, src)
            _swap_package(L, q, src, copies[src])
            L.rep("road_hunters", "swaps")
    D = R["dialogue"]
    acts, made = {}, []

    def cond(d, name, who, val, compare=CE_EQUALS):
        key = (name, who, compare)
        if key not in acts:
            sid = fixed(f"act:hunt:{name}:{who}:{compare}", 200 + 6 * name + 3 * who + compare)
            acts[key] = s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=sid, values={
                "compare by": compare, "condition name": name, "tag": -1, "who": who, "stringvar": ""})
        d.refs.setdefault("conditions", []).append(Ref(acts[key].sid, val, 0, 0))

    fixed(f"eff:{DA_ARREST_TARGET}", 120)
    fixed(f"eff:{DA_ATTACK_CHASE_FOREVER}", 121)
    for i, t in enumerate(D["tiers"]):
        fixed("dlg:hunt:" + t["key"], 100 + i)
        fixed("line:hunt:" + t["key"], 110 + i)
        d = L.dialogue("hunt:" + t["key"], f"KMM road hunters spot a bounty: {t['key']}", 100, D["repetition_limit"],
                       score=D["score_bonus"])
        d.values["chance permanent"] = F32(float(t["chance_permanent"]))
        d.values["one at a time"] = False   # as the vanilla "small fry" 18435
        cond(d, DC_IN_A_NON_PLAYER_TOWN, T_ME, 0)   # town arrests stay with the town's own law
        cond(d, DC_HAS_AI_CONTRACT, T_ME, 0)   # a hired hunter never arrests
        cond(d, DC_IS_LEADER, T_ME, 1)
        cond(d, DC_BOUNTY_AMOUNT_ACTUAL, T_TARGET, int(t["over"]), CE_MORE_THAN)
        if t.get("under"):
            cond(d, DC_BOUNTY_AMOUNT_ACTUAL, T_TARGET, int(t["under"]), CE_LESS_THAN)
        for name in (DC_IS_IMPRISONED, DC_IN_COMBAT):
            cond(d, name, T_ME, 0)
            cond(d, name, T_TARGET, 0)
        for name in (DC_CARRYING_BOUNTY_ALIVE, DC_BROKEN_LEG, DC_BROKEN_ARM, DC_SQUAD_IS_DOWN):
            cond(d, name, T_ME, 0)
        for name in (DC_IS_KO, DC_I_LOVE_THIS_GUY, DC_IS_ALLY, DC_IS_SLAVE):
            cond(d, name, T_TARGET, 0)
        ln = L.line("hunt:" + t["key"], T_ME, t["texts"])
        L.effect(ln, DA_ARREST_TARGET, 0)
        if t.get("chase"):
            L.effect(ln, DA_ATTACK_CHASE_FOREVER, 0)
        d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
        made.append(d.sid)
        L.rep("road_hunters", "dialogues")
    pk = s.new("DIALOGUE_PACKAGE", D["package_name"], sid=fixed("pk:hunt", 130), values={"tag": ""},
               refs={"dialogs": [Ref(d, EV_BOUNTY_SPOTTED, 0, 0) for d in made]})
    for q in squads:
        s.add_refs(q, "dialog leader", [Ref(pk.sid, 0, 0, 0)])
        L.rep("road_hunters", "squads")


def _street(L, R):
    import street   # ADR 0013 stage 7: fixed sids, so its place in the order moves no other record
    street.apply(L.ctx, L.s, R, L.R_law["searches"])


def _carriers(L, R):
    import carriers   # criminal-paths item 6: fixed sids 815000+, no registry numbers taken
    carriers.apply(L.ctx, L.s, R, L.R_law["searches"])


def _beggars(L, R):
    import beggars   # hunger on the roads: fixed sids 817000+, no registry numbers taken
    beggars.apply(L.ctx, L.s, R)


def _prices(L, R):
    s, M = L.s, L.M
    items = collections.defaultdict(list)
    for it in L.ctx.all("ITEM"):
        if L.ctx.in_game(it.sid):
            items[it.name].append(it.sid)
    for cul, table in sorted(R["cultures"].items()):
        cs = sorted((c for c in L.ctx.all("ITEMS_CULTURE") if c.name == cul and L.ctx.in_game(c.sid)), key=SY._key)
        if not cs:
            L.rep("prices", "culture_missing")
            continue
        c = cs[0]
        have = {r.target for r in SY._live(c.refs.get("trade prices", []))}
        add = []
        for name, pct in sorted(table.items()):
            sids = sorted(items.get(name, []), key=lambda x: (not x.endswith("-gamedata.base"), SY._numkey(x)))
            if not sids:
                L.rep("prices", "item_missing")
                continue
            if sids[0] in have:
                L.rep("prices", "kept")
                continue
            add.append(Ref(sids[0], int(pct), 0, 0))
        if add:
            s.add_refs(c.sid, "trade prices", add)
            L.rep("prices", "items", len(add))
            L.rep("prices", "cultures")


def _slavery(L, R):
    s, M = L.s, L.M
    src, wes, fac = R["campaign"], R["world_state"], L.faction(R["faction"])
    if src not in M or wes not in M or fac is None:
        L.rep("slavery", "template_missing")
        return
    c = s.new("FACTION_CAMPAIGN", R["name"], template=src, sid=L.sid("camp:abolition"))
    c.refs["world state"] = [Ref(wes, 1, 0, 0)] + [Ref(r.target, r.v0, 0, 0) for r in SY._live(M[src].refs.get("world state", []))
                                                   if not re.search(R["drop_state_rx"], M[r.target].name or "" if r.target in M else "", re.I)]
    c.values["chance per day"] = F32(float(R["chance_per_day"]))
    s.add_refs(fac, "campaigns", [Ref(c.sid, 0, 0, 0)])
    L.rep("slavery", "campaigns")


def _never(L, fid):
    """A world state the vanilla engine never finds true (player ally AND enemy of one faction): the bridge alone can make
    it true; when the bridge is silent the data behaves as vanilla."""
    return {"player ally": [Ref(fid, 1, 0, 0)], "player enemy": [Ref(fid, 1, 0, 0)]}


def _bridge(L, R):
    """R-bridge (KMM_Native, scripts/init/kmm_bridge.lua): reserved world states answered from the live core through the
    ws_set hook. Data side: the states (false for vanilla), a faction's homeless squads stop spawning while it is weak and
    marauders take its biomes; the Lua side gets build/KMM_Native/scripts/kmm_bridge_data.lua."""
    s, M = L.s, L.M
    anchor = L.faction(R["anchor_faction"])
    probe = s.new("WORLD_EVENT_STATE", "KMM bridge probe", sid=L.sid("ws:probe"), values={"notes": SY.MARK}, refs=_never(L, anchor))
    hb = _homeless_biomes(L)
    weak = {}
    W = R["weak"]
    if W.get("enabled"):
        gangs = sorted(L.syn.get("gangs", {}), key=SY._numkey)
        for f in gangs:
            biomes = hb.get(f, {})
            if not biomes or len(biomes) > int(W["max_biomes"]) or len(weak) >= int(W["max_factions"]):
                L.rep("bridge", "weak_skip")
                continue
            name = SY._clean(M[f].name or f)
            w = s.new("WORLD_EVENT_STATE", f"KMM bridge: {SY._raw(M[f], f)} is weak", sid=L.sid("ws:weak:" + f),
                      values={"notes": SY.MARK}, refs=_never(L, f))
            own = sorted({r.target for b in biomes for r in SY._live(M[b].refs.get("homeless spawns", []))
                          if r.target in M and any(x.target == f for x in SY._live(M[r.target].refs.get("faction", [])))}, key=SY._numkey)
            for q in own:
                s.add_refs(q, "world state", [Ref(w.sid, 0, 0, 0)])
                L.rep("bridge", "weak_gated_squads")
            mq = _clone_squad(L, f"weak:{f}", W["marauders"], f"Marauders in {name}'s land", w.sid)
            for b, wt in sorted(biomes.items()):
                s.add_refs(b, "homeless spawns", [Ref(mq.sid, max(1, int(round(wt * float(W["weight"])))), 0, 0)])
            weak[f] = {"ws": w.sid, "name": name}
            L.rep("bridge", "weak_factions")
    rp = R["ripple"]
    ripple = {"enabled": bool(rp.get("enabled")), "factions": {}, "ally_min": int(rp["ally_min"]), "mult": float(rp["mult"]),
              "cooldown_s": float(rp["cooldown_s"]), "harm_events": list(rp["harm_events"])}
    hp = rp.get("help")
    if isinstance(hp, dict):   # help costs with sworn enemies (docs/ideas/criminal-paths.md 4.7): numbers only, no prose
        ripple["help"] = {k: (bool(v) if isinstance(v, bool) else list(v) if isinstance(v, list) else float(v))
                          for k, v in hp.items() if not k.startswith("_")}
        L.rep("bridge", "help_on", 1 if hp.get("enabled") else 0)
    for n in rp["factions"]:
        fid = L.faction(n)
        if fid:
            ripple["factions"][fid] = SY._clean(n)
    data = {"probe": probe.sid, "player_faction": R["player_faction"], "weak": weak,
            "weak_params": {k: W[k] for k in ("enabled", "period_s", "ratio", "min_total")}, "ripple": ripple}
    _write_lua(os.path.join(SY.ROOT, "build", "KMM_Native", "scripts", "kmm_bridge_data.lua"), data)
    L.rep("bridge", "ripple_factions", len(ripple["factions"]))


def _lua(v, ind=""):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=True)
    if isinstance(v, list):
        return "{ " + ", ".join(_lua(x, ind) for x in v) + " }"
    nxt = ind + "  "
    return "{\n" + "".join(f"{nxt}[{json.dumps(k)}] = {_lua(v[k], nxt)},\n" for k in sorted(v)) + ind + "}"


def _write_lua(path, data):
    txt = "-- generated by tools/streams/living.py (rules/living.json, row bridge); do not edit\nreturn " + _lua(data) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != txt:
        open(path, "w", encoding="utf-8", newline="\n").write(txt)


ROWS = (("medicine", _medicine), ("rumors", _rumors), ("aftermath", _aftermath), ("arrival", _arrival), ("beasts", _beasts), ("bars", _bars),
        ("law", _law), ("road_hunters", _road_hunters), ("street", _street), ("carriers", _carriers), ("beggars", _beggars),
        ("prices", _prices), ("slavery", _slavery), ("wardens", _wardens), ("ko_eat", _ko_eat), ("mob", lambda L, R: __import__("lawrank").mob(L, R)),
        ("rank", lambda L, R: __import__("lawrank").rank(L, R)), ("bribe", lambda L, R: __import__("lawrank").bribe(L, R)),
        ("races_add", _races_add),
        ("frontline", lambda L, R: __import__("frontline").apply(L, R)),
        ("roads", roads.apply),   # tools/streams/roads.py
        ("bridge", _bridge))


def apply(ctx, s, syn):
    R = json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        return
    L = _Ctx(ctx, s, syn)
    L.R_law = R["law"]
    for row, fn in ROWS:
        if R[row].get("enabled"):
            fn(L, R[row])
            s.report[f"liv_{row}_on"] = 1
    # every world state a record of this stream names exists (invariant of the course: no ws out of thin air)
    bad = []
    for it in s.mb.items.values():
        for r in SY._live(it.refs.get("world state", [])):
            t = L.M.get(r.target) or s.mb.items.get(r.target) or ctx.late_items.get(r.target)   # late world mods (Reactive World) named by lorefit retarget_states
            if t is None or t.type_name != "WORLD_EVENT_STATE":
                bad.append((it.sid, r.target))
    if bad:
        raise RuntimeError("living: world state missing %s" % bad[:5])
    L.reg.save()
