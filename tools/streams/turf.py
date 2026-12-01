"""Turf and market wars, data side (docs/decisions/0013 stage 8; rules/turf.json). Run by fix.build() right after
gang_fates, before every step that checks or dresses squads. The runtime (KC.TF in the conductor) only decides who holds a
drug market and who fights for it, and sets the reserved world states; everything the player meets is made here.

Per market and contender (block of 10 fixed sids of KMM_Fix.mod):
  states    "holds <market>" and "fights for <market>": reserved, never true for vanilla; a silent bridge leaves the data
            as vanilla.
  runners   a copy of the gang's own road squad, with a drug stock list (its own vendor list): walks the market's ground while the gang
            holds it.
  crew      a copy on a patrol package, in numbers: walks the same ground while the gang fights for the market, and goes
            for the other side's people on sight (dialogue on EV_SEE_NEUTRAL, "target faction" = the rival, only while
            both fight for the same market). Faction relations are not changed by data: town neighbours stay calm.
Gates: the source squad's own world states stay; a gang with a fate (rules/gang_fates.json) is off while gone or starving,
every other gang is off once its boss falls. Deterministic: fixed sids, rules order, no registry, no random."""
import collections
import json
import os

from kmod import F32, Ref

import payscript
import robbery

import synergy as SY
import living
import frontline
from paths import write_json

RULES = os.path.join(SY.ROOT, "rules", "turf.json")
GANG_FATES = os.path.join(SY.ROOT, "rules", "gang_fates.json")
OUT = os.path.join(SY.ROOT, "build", "KMM_Conductor", "turf.json")
BLOCK, SLOT, COMMON = 100, 10, 990
HOLDS, FIGHTS, RUNNERS, CREW, PACKAGE, DLG, LINE = 0, 1, 2, 3, 4, 5, 7   # DLG and LINE: one per rival, 2 rivals at most
FATE_GONE, FATE_STARVING = 3, 4   # tools/streams/gang_fates.py STATES slots "gone" and "starving"
PEOPLE = ("housemates", "slaves", "prisoners")
MEMBERS = ("squad", "squad2", "leader")
EV_SEE_NEUTRAL, DA_ATTACK_CHASE_FOREVER, T_ME = 3, 6, 0
DC_PLAYERMONEY, DC_IS_IMPRISONED, DC_TARGET_IN_TALKING_RANGE, DC_IS_LEADER = 2, 14, 16, 19   # DialogConditionEnum
DC_IS_ALLY, DC_IS_ENEMY, DC_IN_A_NON_PLAYER_TOWN, DC_IS_PLAYER, DC_IS_KO, DC_IN_COMBAT = 24, 25, 31, 36, 41, 56
DA_TAKE_MONEY = 8
TOLL_STRIDE, TOLL_DRUG_SLOTS = 300, 4   # toll sids: market n * 300 + gang k * 30 (+ 2 + 4 per drug)
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2
T_TARGET = 1


def _live(it, cat):
    return SY._live(it.refs.get(cat, []))


def _copy(refs):
    return [Ref(r.target, r.v0, r.v1, r.v2) for r in refs]


def pause_sid(faction, R=None, filename="KMM_Fix.mod"):
    """The reserved state "KMM pause: <gang>" of a toll-taking gang (ADR 0016 item 20, docs/ideas/demand-ladder.md): true while the
    gang's shared pause after a payment runs (set by KC.PACT.sync from build/KMM_Conductor/turf.json `pause`). Fixed sid COMMON+1+i
    of the turf block by the gang's order in rules; None when the toll or its pause gate is off or the faction takes no toll."""
    R = R or json.load(open(RULES, encoding="utf-8"))
    T = R.get("toll") or {}
    if not (R.get("enabled") and T.get("enabled") and T.get("pause_gate")):
        return None
    for i, g in enumerate(R["gangs"].values()):
        if g["faction"] == faction:
            return f"{int(R['sid_base']) + COMMON + 1 + i}-{filename}"
    return None


def _fate_gates(path=GANG_FATES):
    """faction -> world state sids that switch a gang with a fate off (gone, starving)."""
    G = json.load(open(path, encoding="utf-8"))
    if not G.get("enabled"):
        return {}
    import gang_fates   # one rule for the fixed blocks (docs/decisions/0015: two sid ranges)
    return {g["faction"]: [f"{gang_fates.block(G, g['n']) + k}-KMM_Fix.mod" for k in (FATE_GONE, FATE_STARVING)]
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

    def cargo_of(g):   # the gang's own vendor list when the rules name one, else the shared one
        src = g.get("cargo") or R.get("cargo_list_from")
        return _copy(_live(M[src], "vendors")) if src in M else []
    attack = new("DIALOG_ACTION", "DIALOG_ACTION", COMMON, values={"action name": DA_ATTACK_CHASE_FOREVER})
    markets, added, extra = [], collections.Counter(), collections.Counter()
    toll = _Toll(ctx, s, M, R["toll"], attack, rep) if (R.get("toll") or {}).get("enabled") else None
    pause = []   # item 20: one pause state per toll-taking gang; its toll to the player waits while the state is true
    if toll and R["toll"].get("pause_gate"):
        if len(R["gangs"]) > 1000 - COMMON - 1:
            raise RuntimeError("turf: too many gangs for the pause states")
        for i, g in enumerate(R["gangs"].values()):
            if g["faction"] in M:
                st = new("WORLD_EVENT_STATE", f"KMM pause: {g['name']}", COMMON + 1 + i, values={"notes": SY.MARK},
                         refs=living._never(L, g["faction"]))
                assert st.sid == pause_sid(g["faction"], R, s.mb.filename)
                toll.pause[g["faction"]] = st.sid
                pause.append({"faction": g["faction"], "name": g["name"], "state": st.sid})
                rep("pause_states")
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
        missing = [b for c in ("runner_weight", "crew_weight", "road_weight", "toll_weight") for b in market.get(c, {}) if b not in where]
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

            def squad(make, at, role, name, state, crew):
                from_sid = g[role]
                q = make("SQUAD_TEMPLATE", name, at, template=from_sid)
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
                if crew:
                    q.refs["AI packages"] = [Ref(R["crew_package"], 0, 0, 0)]
                    low = int(R.get("crew_min", 0))
                    q.refs["squad"] = [Ref(r.target, max(r.v0, min(low, r.v1)) if r.v0 > 0 else r.v0, r.v1, r.v2)
                                       for r in _live(q, "squad")]
                rep("squads")
                return q

            for slot, role, state in ((RUNNERS, "runners", HOLDS), (CREW, "crew", FIGHTS)):
                nm = f"{g['name']} {'runners' if slot == RUNNERS else 'turf crew'} ({market['name']})"
                q = squad(new, block[key] + slot, role, nm, state, slot == CREW)
                if slot == RUNNERS and not _live(q, "vendors") and cargo_of(g):
                    q.refs["vendors"] = cargo_of(g)
                    rep("cargo_added")
                made[slot] = q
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
            for b, w in (market.get("road_weight") or {}).items():   # runners on the road between the swamp and the far fences
                s.add_refs(where[b][0], "homeless spawns", [Ref(made[RUNNERS].sid, int(w), 0, 0)])
                rep("road_spawns")
            for slot, weights in ((RUNNERS, market["runner_weight"]), (CREW, market["crew_weight"])):
                for b, w in weights.items():
                    s.add_refs(where[b][0], "homeless spawns", [Ref(made[slot].sid, int(w), 0, 0)])
                    rep("biome_spawns")
            if toll:
                toll.gang(key, g, [x[1] for x in gangs if x[0] != key], block[key] * TOLL_STRIDE // BLOCK, states[key, HOLDS], market, squad,
                          where, kw)
            entry["gangs"].append({"faction": g["faction"], "name": g["name"],
                                   "holds": states[key, HOLDS], "fights": states[key, FIGHTS]})
        for b, w in list(market["runner_weight"].items()) + list((market.get("road_weight") or {}).items()) +                 list(((market.get("toll_weight") or {}) if toll else {}).items()):
            added[b] += int(w)
            extra[b] = max(extra[b], 2 * int(market["crew_weight"].get(b, 0)) - int(w))
        entry["holder"] = R["gangs"][market["holder"]]["faction"]
        markets.append(entry)
        rep("markets")
    for b in sorted(added):   # the most at once: every market's runners, and one war in the world
        if added[b] + extra[b] > int(where[b][1] * float(R["cap"])):
            raise RuntimeError(f"turf: {b}: {added[b] + extra[b]} of weight {where[b][1]} is over the cap {R['cap']}")
    data = {"_doc": "tools/streams/turf.py from rules/turf.json", "enabled": True, "params": R["runtime"], "markets": markets, "pause": pause}
    if out:
        write_json(out, data, ensure_ascii=False, indent=1, sort_keys=True)
    return data


class _Toll:
    """Ground toll (docs/ideas/criminal-paths.md 4.1). While a gang holds a market, a small crew of it walks the ground. A squad
    of any kind that carries a toll item (any drug of rules `toll.items`: Hashish, Garru Dust) is stopped on sight (EV_SEE_NEUTRAL, the crew's leader, never in a
    town): an ally of the gang is let be; a rival gang's carrier is attacked at once; the player is offered a toll in cats by
    the size of his purse (or the fight); another squad is attacked at a low chance (what an NPC answers to a toll is not
    known [?]). One dialogue set per drug, because an OR over several "target has item" records is not proven. Fixed
    sids of KMM_Fix.mod from rules `toll.sid_base`: per gang n*300 + k*30 + (0 squad, 1 package, then per drug i
    2+4i player talk, 3+4i NPC attack, 4+4i and 5+4i rival attack); shared records from 901 (conditions), 919 (take money), 920 (lines)."""

    def __init__(self, ctx, s, M, T, attack, rep):
        self.ctx, self.s, self.M, self.T, self.attack, self.rep = ctx, s, M, T, attack, rep
        self.base = int(T["sid_base"])
        self.acts, self.nc, self.nl = {}, 900, 919
        self.pause = {}   # faction -> its pause state (item 20), filled by apply
        self.items = list(T["items"])
        if not 1 <= len(self.items) <= 4 or any(i not in M or M[i].type_name != "ITEM" for i in self.items):
            raise RuntimeError("turf toll: a toll item is missing")
        for sid, value in T["money_items"]:
            m = M.get(sid)
            if m is None or m.type_name != "ITEM" or int(m.values.get("item function", 0)) != 14 or int(m.values.get("value", 0)) != value:
                raise RuntimeError(f"turf toll: {sid} is not a money item worth {value}")
        self.take = self._new(919, "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": DA_TAKE_MONEY})
        tiers = sorted((int(x) for x in T["tiers"]), reverse=True)
        self.fight = self._line(T_ME, T["fight_lines"], effects=[Ref(attack.sid, 0, 0, 0)])
        self.thanks = self._line(T_ME, T["pass_lines"])
        self.refuse = self._line(T_TARGET, T["refuse_lines"], lines=[Ref(self.fight.sid, 0, 0, 0)])
        mult = int(T.get("tier_purse_mult", 1))
        self.tiers = tiers
        self.need = [a * mult if i < len(tiers) - 1 else a for i, a in enumerate(tiers)]   # the purse that meets a tier
        if len(tiers) > 4:
            raise RuntimeError("turf toll: at most 4 tiers fit a gang's offer block")

    def offer(self, at, faction):
        """The toll offer of one gang (sids at+20..at+28 of its block): the same tiers for every gang, but each paying line runs a dialogue
        script that credits this gang's faction with the cats (docs/ideas/economy-map.md 3), so the taker is known per line."""
        T, tiers, replies = self.T, self.tiers, []
        for i, amount in enumerate(tiers):
            band = [self.cond(DC_PLAYERMONEY, CE_MORE_THAN, T_ME, self.need[i] - 1)]
            if i:
                band.append(self.cond(DC_PLAYERMONEY, CE_LESS_THAN, T_ME, self.need[i - 1]))
            sid = self._sid(at + 5 + i)
            if sid in self.M or sid in self.s.mb.items:
                raise RuntimeError(f"turf toll: sid {sid} is taken")
            payscript.item(self.s, sid, "faction", faction, amount)
            replies.append(self._new(at + 1 + i, "DIALOGUE_LINE", "DIALOGUE_LINE", values=self._lv(
                T_TARGET, [x.format(n=amount) for x in T["pay_lines"]]),
                refs={"conditions": band, "effects": [Ref(self.take.sid, amount, 0, 0)], "lines": [Ref(self.thanks.sid, 0, 0, 0)],
                      "give item": [Ref(a, n, 0, 0) for a, n in robbery.coins(amount, T["money_items"])],
                      "run lua script": [Ref(sid, 0, 0, 0)]}))
            self.rep("toll_pay_scripts")
        return self._new(at, "DIALOGUE_LINE", "DIALOGUE_LINE", values=self._lv(T_ME, T["open_lines"]),
                         refs={"lines": [Ref(r.sid, 0, 0, 0) for r in replies + [self.refuse]]})

    @staticmethod
    def _lv(speaker, texts):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": x for i, x in enumerate(texts)})
        return v

    def _sid(self, at):
        if not 0 <= at < 1000:
            raise RuntimeError(f"turf toll: sid offset {at} out of range")
        return f"{self.base + at}-{self.s.mb.filename}"

    def _new(self, at, tname, name, **kw):
        k = self._sid(at)
        if k in self.M or k in self.s.mb.items:
            raise RuntimeError(f"turf toll: sid {k} is taken")
        return self.s.new(tname, name, sid=k, **kw)

    def cond(self, cname, cmp, who, value=1):
        key = (cname, cmp, who, value)
        if key not in self.acts:
            self.nc += 1
            if self.nc >= 919:
                raise RuntimeError("turf toll: too many conditions")
            self.acts[key] = self._new(self.nc, "DIALOG_ACTION", "DIALOG_ACTION",
                                       values={"compare by": cmp, "condition name": cname, "tag": 0, "who": who})
        return Ref(self.acts[key].sid, value, 0, 0)

    def _line(self, speaker, texts, **refs):
        self.nl += 1
        v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": x for i, x in enumerate(texts)})
        return self._new(self.nl, "DIALOGUE_LINE", "DIALOGUE_LINE", values=v,
                         refs={k.replace("_", " "): x for k, x in refs.items() if x})

    def _dialogue(self, at, name, item, monologue, chance, enemies, score, conds, lines, faction, extra):
        T = self.T
        d = self._new(at, "DIALOGUE", name, values={
            "for enemies": enemies, "locked": False, "monologue": monologue, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": int(T["repetition_limit"]),
            "score bonus": int(score), "target is type": 0, "tag": "KMM_Toll"},
            refs=dict({"conditions": conds, "lines": [Ref(x.sid, 0, 0, 0) for x in lines], "my faction": [Ref(faction, 0, 0, 0)],
                       "target has item": [Ref(item, 0, 0, 0)]}, **extra))
        self.rep("toll_dialogues")
        return d

    def _paused(self, faction):   # the toll to the player needs the gang's pause state at 0 (a vanilla DIALOGUE "world state" ref)
        st = self.pause.get(faction)
        if not st:
            return {}
        self.rep("toll_paused_dialogues")
        return {"world state": [Ref(st, 0, 0, 0)]}

    def gang(self, key, g, rivals, at, holds, market, squad, where, kw):
        T = self.T
        mid = [self.cond(DC_IN_A_NON_PLAYER_TOWN, CE_EQUALS, T_ME, 0), self.cond(DC_IS_LEADER, CE_EQUALS, T_ME, 1),
               self.cond(DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1), self.cond(DC_IS_KO, CE_EQUALS, T_TARGET, 0),
               self.cond(DC_IS_IMPRISONED, CE_EQUALS, T_TARGET, 0), self.cond(DC_IN_COMBAT, CE_EQUALS, T_ME, 0)]
        q = squad(lambda tn, nm, a, **k2: self._new(a, tn, nm, **k2), at, "crew",
                  f"{g['name']} toll crew ({market['name']})", HOLDS, True)
        pack = self._new(at + 1, "DIALOGUE_PACKAGE", f"KMM toll talk: {g['name']} ({market['name']})", **kw)
        opening = self.offer(at + 20, g["faction"])
        dl = []
        for i, item in enumerate(self.items):   # one set per drug the gang's ground tolls
            nm, a = self.M[item].name, at + 2 + TOLL_DRUG_SLOTS * i
            dl.append(self._dialogue(a, f"KMM toll: {g['name']} stop the {nm} ({market['name']})", item, False, T["chance"], False,
                                     T["score_bonus"], mid + [self.cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1),
                                                              self.cond(DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0),
                                                              self.cond(DC_IS_ALLY, CE_EQUALS, T_TARGET, 0)],
                                     [opening], g["faction"], self._paused(g["faction"])))
            dl.append(self._dialogue(a + 1, f"KMM toll: {g['name']} take the {nm} ({market['name']})", item, True, T["npc_chance"],
                                     True, T["score_bonus"], mid + [self.cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 0),
                                                                    self.cond(DC_IS_ALLY, CE_EQUALS, T_TARGET, 0)],
                                     [self.fight], g["faction"], {}))
            for j, g2 in enumerate(rivals):   # a rival's carrier is fought on sight
                dl.append(self._dialogue(a + 2 + j, f"KMM toll: {g['name']} go for {g2['name']} carriers of {nm} ({market['name']})",
                                         item, True, 100, True, T["rival_score"], mid, [self.fight], g["faction"],
                                         {"target faction": [Ref(g2["faction"], 0, 0, 0)]}))
        for d in dl:
            self.s.add_refs(pack.sid, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
        q.refs["dialog leader"] = [Ref(pack.sid, 0, 0, 0)]
        for b, w in (market.get("toll_weight") or {}).items():
            self.s.add_refs(where[b][0], "homeless spawns", [Ref(q.sid, int(w), 0, 0)])
            self.rep("toll_spawns")
        self.rep("toll_crews")
