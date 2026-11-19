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
  bars       survivors of a dead boss's crew drink in the bars of the host factions (FACTION bar squads, gated by the same
             state) as drifters with the vanilla merc package (they can be hired the vanilla way); a gang fighter who met
             the player and gets up after a lost fight may ask to join (EV_GET_UP_PEACE, DC_MET_TARGET_BEFORE,
             DC_IS_RECRUITABLE, reply DA_JOIN_SQUAD_WITH_EDIT as the vanilla "Fine. I'll join you").
Wave B
  law        street patrols search for contraband: the vanilla gate-guard searches (HN, UC, Shek) also start when a patrol
             sees the player carrying an illegal item of its culture (DC_HAS_ILLEGAL_ITEM); bounty hunters roam the
             biomes of the big factions.
  prices     regional price gradient: the trade culture of a faction makes what its land produces cheaper and what it
             lacks dearer (ITEMS_CULTURE "trade prices", percent in val0 as vanilla); an item already listed keeps its value.
  slavery    the abolitionists answer: a territorial Anti-Slavers assault on the player who is an ally of the Slave Traders
             (a copy of the vanilla "Anti Slaver Assault (Enemy)" with that state).
  raids      raids by base strength: hostile territorial campaigns aimed at small bases get a bigger copy for big bases
             (target tech level >= / target population min, more forces).
"""
import collections
import json
import os
import re

from kmod import F32, Ref

import synergy as SY

RULES = os.path.join(SY.ROOT, "rules", "living.json")
T_ME, T_TARGET = 0, 1
CE_EQUALS = 0
EV_SEE_NEUTRAL, EV_HEAL_START, EV_HEAL_DONE, EV_GET_UP_PEACE = 3, 18, 20, 23
DC_TARGET_IN_TALKING_RANGE, DC_MET_TARGET_BEFORE, DC_IS_ENEMY, DC_IS_PLAYER = 16, 20, 25, 36
DC_HAS_ILLEGAL_ITEM, DC_IS_RECRUITABLE = 69, 77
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

    def line(self, key, speaker, texts, **fmt):
        texts = [texts] if isinstance(texts, str) else texts
        return self.s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=self.sid("line:" + key), values=dict(
            {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": speaker, "target is type": 0}, **{f"text{i}": t.format(**fmt) for i, t in enumerate(texts)}))

    def dialogue(self, key, name, chance, rep, monologue=True, enemies=False, score=0):
        return self.s.new("DIALOGUE", name, sid=self.sid("dlg:" + key), values={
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
        if fid is None:
            continue
        made = []
        for ev, key in ((EV_HEAL_START, "start"), (EV_HEAL_DONE, "done")):
            d = L.dialogue(f"heal:{key}:{fid}", f"KMM heals stranger {key}: {name}", R["chance"], R["repetition_limit"])
            L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
            d.refs["my faction"] = [Ref(fid, 0, 0, 0)]
            d.refs["lines"] = [Ref(L.line(f"heal:{key}:{fid}", T_ME, R["texts_" + key]).sid, 0, 0, 0)]
            made.append((d.sid, ev))
            L.rep("medicine", "dialogues")
        for p in L.packages_of_faction(fid):
            s.add_refs(p, "dialogs", [Ref(d, ev, 0, 0) for d, ev in made])
            L.rep("medicine", "packages")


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
        if fid not in pe:
            L.rep("rumors", "enemy_state_missing")
            continue
        d = L.dialogue(f"rumor:enemy:{fid}", f"KMM rumor: player is enemy of {fname}", R["chance"], R["repetition_limit"])
        L.cond(d, DC_IS_PLAYER, T_TARGET, 1)
        L.cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        d.refs["world state"] = [Ref(pe[fid], 1, 0, 0)]
        d.refs["lines"] = [Ref(L.line(f"rumor:enemy:{fid}", T_ME, texts).sid, 0, 0, 0)]
        made.append(d.sid)
        L.rep("rumors", "enemy_dialogues")
    for p in pks:
        s.add_refs(p, "dialogs", [Ref(d, EV_SEE_NEUTRAL, 0, 0) for d in made])
    L.rep("rumors", "packages", len(pks))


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


def _aftermath(L, R):
    s, M = L.s, L.M
    hb = _homeless_biomes(L)
    for v, f, wes in _gang_victims(L, R):
        biomes = hb.get(f, {})
        if not biomes or len(biomes) > int(R["max_biomes"]):
            L.rep("aftermath", "skip_no_region" if not biomes else "skip_wide_region")
            continue
        name = SY._clean(M[v].name or v)
        for kind in ("marauders", "drifters"):
            src = R[kind]
            if src not in M:
                L.rep("aftermath", "template_missing")
                continue
            q = _clone_squad(L, f"after:{kind}:{v}", src, f"KMM after {name}: {kind}", wes)
            for b, w in sorted(biomes.items()):
                s.add_refs(b, "homeless spawns", [Ref(q.sid, max(1, int(round(w * float(R["weight"])))), 0, 0)])
                L.rep("aftermath", "biome_spawns")
            L.rep("aftermath", "squads")
        L.rep("aftermath", "bosses")


def _bars(L, R):
    s, M = L.s, L.M
    drifters, pkg = R["remnant_faction"], R["remnant_package"]
    if drifters not in M or pkg not in M:
        L.rep("bars", "template_missing")
        return
    hosts = [fid for fid in (L.faction(n) for n in R["host_factions"]) if fid]
    fsq = L.syn.get("fac_squads", {})
    for v, f, wes in _gang_victims(L, R):
        best = None
        for q in fsq.get(f, []):
            mem = [r for c in ("squad", "squad2") for r in SY._live(M[q].refs.get(c, []))
                   if r.target in M and M[r.target].type_name == "CHARACTER" and not M[r.target].values.get("unique")
                   and not SY._live(M[r.target].refs.get("faction", []))]
            if mem and (best is None or (len(mem), SY._numkey(q)) > best[0]):
                best = ((len(mem), SY._numkey(q)), q)
        if best is None:
            L.rep("bars", "skip_no_crew")
            continue
        name = SY._clean(M[v].name or v)
        q = _clone_squad(L, f"bar:{v}", best[1], f"KMM survivors of {name}", wes, faction=drifters, drop_leader=True, package=pkg)
        if not any(q.refs.get(c) for c in ("squad", "squad2")):
            L.rep("bars", "skip_no_crew")
            continue
        for h in hosts:
            s.add_refs(h, "bar squads", [Ref(q.sid, 1, int(R["chance"]), 0)])
            L.rep("bars", "bar_refs")
        L.rep("bars", "squads")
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


def _raids(L, R):
    s, M = L.s, L.M
    owner = collections.defaultdict(list)
    for f in L.ctx.all("FACTION"):
        if L.ctx.in_game(f.sid):
            for r in SY._live(f.refs.get("campaigns", [])):
                owner[r.target].append(f.sid)
    skip = re.compile(R["skip_name_rx"], re.I)
    cands = []
    for c in sorted(L.ctx.all("FACTION_CAMPAIGN"), key=SY._key):
        v = c.values
        if (not L.ctx.in_game(c.sid) or not v.get("territorial triggers") or v.get("target characters") or not v.get("is hostile", True)
                or int(v.get("target tech level >=", 0) or 0) > 0 or int(v.get("target population min", 0) or 0) > 0
                or float(v.get("chance per day", 0) or 0) <= 0 or SY._live(c.refs.get("special leader", []))
                or len(owner.get(c.sid, [])) != 1 or skip.search(c.name or "") or (v.get("notes") or "").startswith(SY.MARK)):
            continue
        cands.append(c)
    for c in cands[:int(R["max_campaigns"])]:
        t = s.new("FACTION_CAMPAIGN", f"KMM raid on a fortress: {c.name}", template=c.sid, sid=L.sid("raid:" + c.sid))
        t.values["target tech level >="] = int(R["tech_level"])
        t.values["target population min"] = int(R["population_min"])
        t.values["num forces"] = max(int(c.values.get("num forces", 20) or 20) * int(R["force_mult"]), int(R["forces_min"]))
        if c.values.get("display name"):
            t.values["display name"] = R["display"].format(name=c.values["display name"])
        s.add_refs(owner[c.sid][0], "campaigns", [Ref(t.sid, 0, 0, 0)])
        L.rep("raids", "campaigns")
    L.rep("raids", "candidates", len(cands))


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
            mq = _clone_squad(L, f"weak:{f}", W["marauders"], f"KMM marauders in {name}'s land", w.sid)
            for b, wt in sorted(biomes.items()):
                s.add_refs(b, "homeless spawns", [Ref(mq.sid, max(1, int(round(wt * float(W["weight"])))), 0, 0)])
            weak[f] = {"ws": w.sid, "name": name}
            L.rep("bridge", "weak_factions")
    rp = R["ripple"]
    ripple = {"enabled": bool(rp.get("enabled")), "factions": {}, "ally_min": int(rp["ally_min"]), "mult": float(rp["mult"]),
              "cooldown_s": float(rp["cooldown_s"]), "harm_events": list(rp["harm_events"])}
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


ROWS = (("medicine", _medicine), ("rumors", _rumors), ("aftermath", _aftermath), ("bars", _bars),
        ("law", _law), ("prices", _prices), ("slavery", _slavery), ("raids", _raids), ("bridge", _bridge))


def apply(ctx, s, syn):
    R = json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        return
    L = _Ctx(ctx, s, syn)
    for row, fn in ROWS:
        if R[row].get("enabled"):
            fn(L, R[row])
            s.report[f"liv_{row}_on"] = 1
    # every world state a record of this stream names exists (invariant of the course: no ws out of thin air)
    bad = []
    for it in s.mb.items.values():
        for r in SY._live(it.refs.get("world state", [])):
            t = L.M.get(r.target) or s.mb.items.get(r.target)
            if t is None or t.type_name != "WORLD_EVENT_STATE":
                bad.append((it.sid, r.target))
    if bad:
        raise RuntimeError("living: world state missing %s" % bad[:5])
    L.reg.save()
