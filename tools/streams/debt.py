"""Debt: lenders, collectors and default, data side (docs/ideas/debt.md; rules/debt.json). Run by fix.build() after base_raids.

The ledger is the lender's own relation with the borrower, as the installed Imperial Bank does it: a loan line lowers it
(`change relations`), a payment raises it, DC_RELATIONS bands read it. No model of ours, no term, no reminder.
- bank: the Imperial Bank bouncer's answers to "I won't pay" also carry DA_ASSIGN_BOUNTY (the Traders Guild taxman's lever) and
  `trigger campaign` to "Guild debt recovery" (hostile, target characters: the noble revenge pattern), so a refusal makes the
  debt law and sends men into the field. band_fix: the bank's own -15 band ("less than -14" and "more than -15") never holds;
  its lower bound moves to -16.
- loanshark: Blackshifter casino dealers lend (player replies added under the dealer's opening line), Blackshifter squads stop
  a debtor in their towns (EV_I_SEE_NEUTRAL_SQUAD + DA_TALK_TO_LEADER) and demand the money when he talks (EV_PLAYER_TALK_TO_ME);
  broke or refusing: the debt grows and they beat him (ATTACK_CHASE_FOREVER, the vanilla collector scene 49278). Every line
  needs "Big Darkbrow is alive": his debts die with him (the in-game line of social lives (United Cities) 1481).
Fixed sids sid_base + offset of KMM_Fix.mod. Deterministic: rules order, no registry, no random."""
import json
import os

from kmod import F32, Ref

import payscript
import synergy as SY

RULES = os.path.join(SY.ROOT, "rules", "debt.json")
T_ME, T_TARGET = 0, 1                                                       # TalkerEnum
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2
DC_RELATIONS, DC_PLAYERMONEY, DC_IN_A_NON_PLAYER_TOWN, DC_IS_PLAYER, DC_IN_COMBAT = 1, 2, 31, 36, 56   # DialogConditionEnum
DA_TALK_TO_LEADER, DA_ATTACK_CHASE_FOREVER, DA_TAKE_MONEY, DA_GIVE_MONEY, DA_ASSIGN_BOUNTY = 2, 6, 8, 9, 32   # DialogActionEnum
EV_PLAYER_TALK, EV_SEE_NEUTRAL = 1, 3
SPAN = {"cond": (1, 100), "effect": (100, 150), "camp": (150, 200), "line": (200, 700), "dialogue": (700, 800)}


class _Maker:
    def __init__(self, ctx, s, base):
        self.ctx, self.s, self.M, self.base = ctx, s, ctx.M, base
        self.n = {k: v[0] for k, v in SPAN.items()}
        self.acts = {}

    def new(self, kind, tname, name, **kw):
        at = self.n[kind]
        if at >= SPAN[kind][1]:
            raise RuntimeError(f"debt: too many {kind} records")
        self.n[kind] += 1
        sid = f"{self.base + at}-{self.s.mb.filename}"
        if sid in self.M or sid in self.s.mb.items:
            raise RuntimeError(f"debt: sid {sid} is taken")
        self.s.report["debt_records"] += 1
        return self.s.new(tname, name, sid=sid, **kw)

    def cond(self, cname, cmp, who, value):
        key = ("c", cname, cmp, who)
        if key not in self.acts:
            self.acts[key] = self.new("cond", "DIALOG_ACTION", "DIALOG_ACTION",
                                      values={"compare by": cmp, "condition name": cname, "tag": 0, "who": who})
        return Ref(self.acts[key].sid, int(value), 0, 0)

    def effect(self, action, value=0):
        key = ("e", action)
        if key not in self.acts:
            self.acts[key] = self.new("effect", "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": action})
        return Ref(self.acts[key].sid, int(value), 0, 0)

    def script(self, faction, cats):
        """Dialogue script of a repayment: credits the lender's faction with the cats (tools/streams/payscript.py). One per (faction, cats)."""
        key = ("s", faction, int(cats))
        if key not in self.acts:
            at = self.n["effect"]
            if at >= SPAN["effect"][1]:
                raise RuntimeError("debt: too many effect records")
            self.n["effect"] += 1
            sid = f"{self.base + at}-{self.s.mb.filename}"
            if sid in self.M or sid in self.s.mb.items:
                raise RuntimeError(f"debt: sid {sid} is taken")
            self.acts[key] = payscript.item(self.s, sid, "faction", faction, cats)
        return self.acts[key]

    def line(self, speaker, texts, nxt=(), **refs):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": t for i, t in enumerate(texts)})
        refs = {k.replace("_", " "): x for k, x in refs.items() if x}
        if nxt:
            refs["lines"] = [Ref(x.sid, 0, 0, 0) for x in nxt]
        return self.new("line", "DIALOGUE_LINE", "DIALOGUE_LINE", values=v, refs=refs)

    def dialogue(self, name, monologue, chance, limit, score, conds, lines, **refs):
        return self.new("dialogue", "DIALOGUE", name, values={
            "for enemies": False, "locked": False, "monologue": monologue, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": int(limit),
            "score bonus": int(score), "target is type": 0, "tag": "KMM_Debt"},
            refs=dict({"conditions": conds, "lines": [Ref(x.sid, 0, 0, 0) for x in lines]}, **{k.replace("_", " "): x for k, x in refs.items()}))


def _is(M, sid, tname):
    return sid in M and M[sid].type_name == tname


def messenger(mk, spec, faction, template, leader, package, base, values_from, owes, repeat_limit):
    """End-of-term messenger: a one-man hostile target-characters campaign (the only kind the data has) whose arrival monologue
    ("dialog announcement", 303 vanilla users) is spoken only while the debt stands (`owes`). The campaign is triggered from the
    loan line with the term as delay; payment lines lock it, loan lines unlock it. Returns the campaign."""
    M = mk.M
    squad = mk.new("camp", "SQUAD_TEMPLATE", spec["name"], template=template)
    for cat in ("dialog leader", "dialog", "dialog squad", "AI packages", "faction", "leader", "squad", "vendors", "housemates", "special items"):
        squad.refs.pop(cat, None)
    squad.refs.update({"faction": [Ref(faction, 0, 0, 0)], "leader": [Ref(leader, 1, 0, 0)], "AI packages": [Ref(package, 0, 0, 0)]})
    last = mk.line(T_ME, spec["texts"]["last"], **spec.get("last_refs", {}))
    first = mk.line(T_ME, spec["texts"]["first"], [last], conditions=[owes])
    ann = mk.dialogue(spec["name"] + " (announcement)", True, 100, 0, 0, [], [first])
    src = M[values_from].values
    keep = ("ignores nogo zones", "is hostile", "target characters", "num forces", "travel speed loaded", "travel speed unloaded")
    camp = mk.new("camp", "FACTION_CAMPAIGN", spec["name"] + " (dialogue trigger)",
                  values=dict({k: src[k] for k in keep if k in src}, **{"repeat limit": F32(float(repeat_limit)), "display name": spec["display"]}),
                  refs={"inherits from": [Ref(base, 0, 0, 0)], "faction override": [Ref(faction, 0, 0, 0)],
                        "squads to use": [Ref(squad.sid, 100, 0, 0)], "dialog announcement": [Ref(ann.sid, 0, 0, 0)]})
    mk.s.report["debt_messengers"] += 1
    return camp


def term_lines(mk, camp, term, loans, payments):
    d0, d1, ch = (int(x) for x in term)
    for ln in loans:
        mk.s.add_refs(ln, "trigger campaign", [Ref(camp.sid, d0, d1, ch)])
        mk.s.add_refs(ln, "unlock campaign", [Ref(camp.sid, 0, 0, 0)])
    for ln in payments:
        mk.s.add_refs(ln, "lock campaign", [Ref(camp.sid, 0, 0, 0)])


def bank(mk, B):
    """Refusal of the bank's collector -> bounty + recovery campaign; the -15 band repaired. Returns the output summary."""
    M, s = mk.M, mk.s
    need = [(B["faction"], "FACTION"), (B["bouncer"], "SQUAD_TEMPLATE"), (B["hunter"], "CHARACTER"),
            (B["recovery_faction"], "FACTION"), (B["recovery_package"], "AI_PACKAGE"), (B["campaign_base"], "FACTION_CAMPAIGN"),
            (B["campaign_values_from"], "FACTION_CAMPAIGN")] + [(r["line"], "DIALOGUE_LINE") for r in B["refusals"]]
    if not all(_is(M, k, t) for k, t in need):
        s.report["debt_bank_missing"] += 1
        return None
    lo, hi = B["recovery_squad"]
    squad = mk.new("camp", "SQUAD_TEMPLATE", "Guild debt recovery", template=B["bouncer"])
    for cat in ("dialog leader", "dialog", "dialog squad", "AI packages", "faction", "leader", "squad"):
        squad.refs.pop(cat, None)
    squad.refs.update({"faction": [Ref(B["recovery_faction"], 0, 0, 0)], "leader": [Ref(B["hunter"], 1, 0, 0)],
                       "squad": [Ref(B["hunter"], int(lo), int(hi), 0)], "AI packages": [Ref(B["recovery_package"], 0, 0, 0)]})
    src = M[B["campaign_values_from"]].values
    keep = ("ignores nogo zones", "is hostile", "target characters", "num forces", "travel speed loaded", "travel speed unloaded")
    camp = mk.new("camp", "FACTION_CAMPAIGN", "Guild debt recovery (dialogue trigger)",
                  values=dict({k: src[k] for k in keep if k in src}, **{"repeat limit": F32(float(B["campaign_repeat_limit"])),
                                                                        "display name": "Debt Recovery"}),
                  refs={"inherits from": [Ref(B["campaign_base"], 0, 0, 0)], "faction override": [Ref(B["recovery_faction"], 0, 0, 0)],
                        "squads to use": [Ref(squad.sid, 100, 0, 0)]})
    d0, d1, ch = (int(x) for x in B["campaign_delay"])
    for r in B["refusals"]:
        s.add_refs(r["line"], "effects", [mk.effect(DA_ASSIGN_BOUNTY, r["bounty"])])
        s.add_refs(r["line"], "trigger campaign", [Ref(camp.sid, d0, d1, ch)])
        s.report["debt_bank_refusals"] += 1
    X = B.get("messenger")
    if X and all(_is(M, x, "DIALOGUE_LINE") for x in X["loans"] + X["payments"]):
        spec = dict(X, last_refs={"trigger_campaign": [Ref(camp.sid, *(int(v) for v in X["recovery_delay"]))]})
        mcamp = messenger(mk, spec, B["faction"], B["bouncer"], B["hunter"], B["recovery_package"], B["campaign_base"],
                          B["campaign_values_from"], mk.cond(DC_RELATIONS, CE_LESS_THAN, T_TARGET, 0), 1)
        term_lines(mk, mcamp, X["term"], X["loans"], X["payments"])
        s.report["debt_bank_messenger"] += 1
    elif X:
        s.report["debt_bank_messenger_missing"] += 1
    fx = B.get("band_fix")
    if fx and _is(M, fx["line"], "DIALOGUE_LINE"):
        hit = [r for r in M[fx["line"]].refs.get("conditions", []) if r.v0 == int(fx["from"]) and _is(M, r.target, "DIALOG_ACTION")
               and M[r.target].values.get("condition name") == DC_RELATIONS and M[r.target].values.get("compare by") == CE_MORE_THAN]
        if len(hit) == 1:
            s.change(fx["line"], set_refs={"conditions": [Ref(hit[0].target, int(fx["to"]), hit[0].v1, hit[0].v2)]})
            s.report["debt_bank_band_fixed"] += 1
        else:
            s.report["debt_bank_band_missing"] += 1
    return {"squad": squad.sid, "campaign": camp.sid, "refusals": [r["line"] for r in B["refusals"]]}


def loanshark(mk, L):
    """Blackshifter loans at the casino table and collection in their towns."""
    M, s = mk.M, mk.s
    need = [(L["faction"], "FACTION"), (L["alive"], "WORLD_EVENT_STATE"), (L["dealer_opening"], "DIALOGUE_LINE"),
            (L["gang_package"], "DIALOGUE_PACKAGE")]
    if not all(_is(M, k, t) for k, t in need):
        s.report["debt_loanshark_missing"] += 1
        return None
    T, f = L["texts"], L["faction"]
    alive = [Ref(L["alive"], 1, 0, 0)]
    rel = lambda delta: [Ref(f, int(delta), 0, 0)]   # noqa: E731  change relations: the borrower's relation with the lender
    owes = mk.cond(DC_RELATIONS, CE_LESS_THAN, T_TARGET, L["owes_below"])
    loans = sorted(L["loans"], key=lambda x: x["give"])

    def fmt(texts, x):
        return [t.format(give=f"{x['give']:,}", repay=f"{x['repay']:,}") for t in texts]

    X = L.get("messenger")
    mcamp = None
    if X and _is(M, X["leader"], "CHARACTER") and _is(M, X["package"], "AI_PACKAGE") and _is(M, X["base"], "FACTION_CAMPAIGN"):
        spec = dict(X, last_refs={"change_relations": rel(-int(X["growth"]))})
        mcamp = messenger(mk, spec, f, X["template"], X["leader"], X["package"], X["base"], X["values_from"], owes, 1)
        s.report["debt_loanshark_messenger"] += 1
    elif X:
        s.report["debt_loanshark_messenger_missing"] += 1

    def variant(alive, T):
        # the table: borrow
        takes = []
        for x in loans:
            given = mk.line(T_ME, fmt(T["given"], x), effects=[mk.effect(DA_GIVE_MONEY, x["give"])])
            extra = {}
            if mcamp:
                d0, d1, ch = (int(v) for v in X["term"])
                extra = {"trigger_campaign": [Ref(mcamp.sid, d0, d1, ch)], "unlock_campaign": [Ref(mcamp.sid, 0, 0, 0)]}
            takes.append(mk.line(T_TARGET, fmt(T["take"], x), [given], change_relations=rel(-x["ledger"]), **extra))
        decline = mk.line(T_TARGET, T["decline"], [mk.line(T_ME, T["declined"])])
        terms = mk.line(T_ME, T["terms"], takes + [decline])
        ask = mk.line(T_TARGET, T["ask"], [terms], world_state=alive,
                      conditions=[mk.cond(DC_RELATIONS, CE_MORE_THAN, T_TARGET, L["free_above"])])

        # the table and the street: pay
        def payments(texts_key, after):
            out = []
            for x in loans:
                # the repayment grows with the purse (economy-map 2): the contract sum for a small purse, then repay_share of each band in
                # repay_bands; every tier is its own line, the same ledger step, and credits the lender's faction with the cats (economy-map 3)
                tiers = [(0, x["repay"])] + [(int(b), int(round(b * float(L["repay_share"])))) for b in sorted(L["repay_bands"])
                                             if int(round(b * float(L["repay_share"]))) > x["repay"]]
                for i, (lo, cost) in enumerate(tiers):
                    cs = [mk.cond(DC_PLAYERMONEY, CE_MORE_THAN, T_TARGET, max(lo, cost) - 1),
                          mk.cond(DC_RELATIONS, CE_LESS_THAN, T_TARGET, -x["ledger"] + 1)]
                    if i + 1 < len(tiers):
                        cs.append(mk.cond(DC_PLAYERMONEY, CE_LESS_THAN, T_TARGET, tiers[i + 1][0]))
                    out.append(mk.line(T_TARGET, fmt(T[texts_key], dict(x, repay=cost)), [after], change_relations=rel(x["ledger"]),
                                       conditions=cs, effects=[mk.effect(DA_TAKE_MONEY, cost)],
                                       run_lua_script=[Ref(mk.script(f, cost), 0, 0, 0)]))
                    if mcamp:
                        out[-1].refs["lock campaign"] = [Ref(mcamp.sid, 0, 0, 0)]
                    s.report["debt_repay_tiers"] += 1
            return out

        paid = mk.line(T_ME, T["paid"])
        later = mk.line(T_TARGET, T["later"], [mk.line(T_ME, T["warned"])])
        count = mk.line(T_ME, T["count"], payments("pay", paid) + [later])
        bring = mk.line(T_TARGET, T["bring"], [count], world_state=alive, conditions=[owes])
        s.add_refs(L["dealer_opening"], "lines", [Ref(ask.sid, 0, 0, 0), Ref(bring.sid, 0, 0, 0)])

        beat = mk.line(T_ME, T["beat"], effects=[mk.effect(DA_ATTACK_CHASE_FOREVER)])
        beat_refuse = mk.line(T_ME, T["beat_refuse"], effects=[mk.effect(DA_ATTACK_CHASE_FOREVER)])
        broke = mk.line(T_TARGET, T["broke"], [beat], change_relations=rel(-L["broke_growth"]))
        refuse = mk.line(T_TARGET, T["refuse"], [beat_refuse], change_relations=rel(-L["refuse_growth"]))
        demand = mk.line(T_ME, T["demand"], payments("pay_now", paid) + [broke, refuse], world_state=alive)
        stop = mk.line(T_ME, T["stop"], world_state=alive, effects=[mk.effect(DA_TALK_TO_LEADER, 1)])
        return stop, demand, ask, bring

    stop, demand, ask, bring = variant(alive, T)
    stops, demands = [stop], [demand]
    # the house outlives its boss: when a successor leads the gang (the reserved state "led" of rules/gang_fates.json), the same
    # tables and collectors work, with the lines that name Darkbrow left out
    led = None
    hn = L.get("house_gang_n")
    if hn is not None:
        import gang_fates as GF
        GR = json.load(open(GF.RULES, encoding="utf-8"))
        led = f"{GF.block(GR, hn) + GF.STATES.index('led')}-{s.mb.filename}"
        if led not in s.mb.items:
            led = None
            s.report["debt_loanshark_house_missing"] += 1
    if led:
        Th = {k: ([t for t in v if "Darkbrow" not in t] or v) if isinstance(v, list) else v for k, v in T.items()}
        stop2, demand2, _a, _b = variant([Ref(led, 1, 0, 0)], Th)
        stops.append(stop2); demands.append(demand2)
        s.report["debt_loanshark_house"] += 1
    street = [mk.cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1), mk.cond(DC_IN_A_NON_PLAYER_TOWN, CE_EQUALS, T_TARGET, 1),
              mk.cond(DC_IN_COMBAT, CE_EQUALS, T_ME, 0), mk.cond(DC_IN_COMBAT, CE_EQUALS, T_TARGET, 0), owes]
    # item 20 (docs/ideas/demand-ladder.md): the collectors wait while the house's shared pause runs (a toll or another line paid
    # the Blackshifters): the turf state "KMM pause: <gang>" of the same faction, set by the conductor; an unpaid debt sets nothing (unproven edge: the house's own repayment is a credit too, so it pauses them as well)
    wait = {}
    if L.get("pause_gate"):
        import turf
        pz = turf.pause_sid(f, filename=s.mb.filename)
        if pz and pz in s.mb.items:
            wait = {"world_state": [Ref(pz, 0, 0, 0)]}
            s.report["debt_loanshark_paused_dialogues"] += 2
        else:
            s.report["debt_loanshark_pause_missing"] += 1
    see = mk.dialogue("KMM debt: Blackshifters stop a debtor", True, L["see_chance"], L["repetition_limit"], 0, street, stops,
                      my_faction=[Ref(f, 0, 0, 0)], **wait)
    talk = mk.dialogue("KMM debt: Blackshifters collect", False, 100, 0, L["talk_score"],
                       [mk.cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1), owes], [demand], my_faction=[Ref(f, 0, 0, 0)], **wait)
    s.add_refs(L["gang_package"], "dialogs", [Ref(see.sid, EV_SEE_NEUTRAL, 0, 0), Ref(talk.sid, EV_PLAYER_TALK, 0, 0)])
    s.report["debt_loanshark_dialogues"] += 2
    return {"ask": ask.sid, "bring": bring.sid, "see": see.sid, "talk": talk.sid}


def apply(ctx, s, syn=None, R=None):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        return None
    mk = _Maker(ctx, s, int(R["sid_base"]))
    out = {}
    if (R.get("bank") or {}).get("enabled"):
        out["bank"] = bank(mk, R["bank"])
    if (R.get("loanshark") or {}).get("enabled"):
        out["loanshark"] = loanshark(mk, R["loanshark"])
    return out
