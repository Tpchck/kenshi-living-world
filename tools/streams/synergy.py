"""Synergy: data-only links between vanilla mechanics (rules/synergy.json). Called at the very end of fix.build().

Every part has its own switch and its own s.report counters (prefix syn_*). Nothing here invents a mechanic: the records copy
what vanilla already uses.
  revenge     named boss (unique CHARACTER leading a spawned squad) -> WORLD_EVENT_STATE "<name> is not alive (player)"
              (NPC is NOT + player involvement, like "Bayan is not alive (player)") and a FACTION_CAMPAIGN with the values of
              the vanilla revenge campaign ("Shek Esata seeks revenge - bayan"), the faction's own forces/AI packages,
              listed in FACTION "campaigns" so the territorial trigger works.
  ladder      revenge.loss trigger -> bigger follow-up campaign (120-180 h, 100%, as "Shek Assault Return"), victory trigger ->
              the faction's tribute/visit campaign when it has one.
  importance  unique leaders with "faction importance" 0 or unset get the rule value (never lowered, 100 untouched; a leader whose zero a
              mod sets on purpose, rules importance.respect_zero_of, keeps it).
  reactions   DIALOGUE monologues gated by the new world state and "my faction" (the pattern of the vanilla "you killed X" lines
              and of the KMM_World monologues: package "dialogs" ref, v0 = event): hostile for the victim faction, grateful for
              its enemies.
  loot        a boss without blueprints carries the blueprint-only RESEARCH that unlocks his own gear (CHARACTER "blueprints",
              as Dust King, Esata, Tinfist: 50 of the 54 vanilla boss blueprints are blueprint-only); only armour/weapon unlocks,
              never one another character already carries (the Queen's Black Carapace stays hers), never one that unlocks a
              RELIC-tier model (relics stay world-only).
  recognition (wave 2, 2026-11-18) gang leaders know the player again: monologues on seeing the player gated by the vanilla
              memory conditions DC_MET_TARGET_BEFORE (me, as the vanilla bandit "You again!") and DC_I_HATE_THIS_GUY (target),
              added to the leader packages of hostile gangs (squad "dialog leader", the leader's own "dialogue package").
              The engine sets no long-term LT_* tag toward the player in the 17.11 saves (0 of 90 squad memories of the
              player carry one; NPC-to-NPC memories do), so DC_HAS_TAG is not used.
  hunts       (wave 2) a hostile gang without any campaign aimed at characters gets one in the format of the Oni mod's
              "oni squad hunts player": target characters, its own squads, gated by the vanilla "player enemy" world
              state of that gang (an existing one is reused). It never starts at random (fcs.def: chance per day works
              only with territorial triggers, which need a player base): it is started by the encounter, as vanilla
              "Noble interrupted by player" / "give up chase oni" do it: a monologue of that gang ("my faction") whose
              speaker met the player before and sees him as an enemy carries "trigger campaign" (hours, % chance).
              After a lost hunt it may come again through its own loss trigger. A gang with no voice gets no hunt.
  posters     a boss with a bounty and no "WANTED:" poster gets one in the vanilla format (race, gender, who he leads, where he is
              seen, REWARD: c.N), put into the poster vendor list of a paying faction (bars and police stations sell them) and onto
              the poster boards; names that are not plain English are skipped.
The only existing records touched: FACTION "campaigns" (add; revenge and hunts), CHARACTER "faction importance" (raise) and "blueprints" (add to
bosses that have none), DIALOGUE_PACKAGE "dialogs" (add), VENDOR_LIST "items" and BUILDING "limit inventory" (posters, add).
Deterministic: sorted iteration, no random. Stable across builds: the fix stream sees atlas output, which the per-build world seed
changes (relations, garrisons), so every created record takes its sid from rules/synergy_sids.json and a chosen victim stays chosen
(the registry is append-only, as rules/elite_trophy_sids.json): the campaign save never sees a record renumbered or renamed."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
import collections
import copy
import json
import os
import re

from plural import is_plural  # noqa: E402
import kmod
from kmod import F32, Ref

ROOT = KMM_ROOT
RULES = os.path.join(ROOT, "rules", "synergy.json")
REG = os.path.join(ROOT, "rules", "synergy_sids.json")
REG_BASE = 710000   # synergy sids in KMM_Fix.mod start here (elite_trophy shop copies use 700000+)
MARK = "KMM synergy"
EV_SEE_NEUTRAL, EV_SEE_ENEMY_PLAYER = 3, 66
T_ME, T_TARGET = 0, 1
DC_TARGET_IN_TALKING_RANGE, DC_IS_PLAYER, CE_EQUALS = 16, 36, 0
DC_MET_TARGET_BEFORE, DC_I_HATE_THIS_GUY = 20, 53
COPY_REFS = ("inherits from", "squads to use", "pt1 AI leader", "pt1 AI others", "pt2 AI leader", "pt2 AI others",
             "retreat AI leader", "retreat AI others", "victory AI leader", "victory AI others")
SKIP_VALUES = ("display name", "repetition limit")
LOOT_CATS = ("enable armour", "enable weapon type", "enable weapon model", "enable crossbow")


def _named(ctx, s):
    """The world with names as this stream (fix) renamed them (rename_auto: 流血掠夺者 -> Reaver Blooded), so no line
    quotes a name the game no longer shows."""
    M = dict(ctx.M)
    for sid, it in s.mb.items.items():
        if sid in M and it.name and it.name != M[sid].name:
            M[sid] = copy.copy(M[sid])
            M[sid].raw_name = M[sid].name
            M[sid].name = it.name
    return M


def _raw(it, default):
    """The name a record had before this stream renamed it: KMM records keep it in their own (internal) names, which
    the save guard (tools/build/sid_lock.py) locks; only the texts the player reads take the new name."""
    return getattr(it, "raw_name", None) or it.name or default


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def _key(it):
    sid = it.sid
    head, _, tail = sid.partition("-")
    return (it.name or "", int(head) if head.isdigit() else 0, tail)


def _numkey(sid):
    head, _, tail = sid.partition("-")
    return (tail, int(head) if head.isdigit() else 0)


REVENGE_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build", "KMM_Conductor", "revenge.json")


class _Reg:
    """Record key -> sid, and chosen victim -> faction; append-only."""

    def __init__(self, mod_file):
        d = json.load(open(REG, encoding="utf-8")) if os.path.exists(REG) else {}
        self.file = mod_file
        self.sids = dict(d.get("sids", {}))
        self.victims = dict(d.get("victims", {}))
        owners = collections.defaultdict(list)
        for key, sid in self.sids.items():
            owners[sid].append(key)
        collisions = {sid: sorted(keys) for sid, keys in owners.items() if len(keys) > 1}
        if collisions:
            detail = "; ".join(f"{sid}: {', '.join(keys)}" for sid, keys in sorted(collisions.items()))
            raise ValueError(f"synergy SID registry has duplicate assignments: {detail}")
        self.nums = [int(x.split("-", 1)[0]) for x in self.sids.values()]

    def has(self, key):
        return key in self.sids

    def sid(self, key):
        if key not in self.sids:
            n = max(self.nums + [REG_BASE]) + 1
            self.nums.append(n)
            self.sids[key] = f"{n}-{self.file}"
        return self.sids[key]

    def save(self):
        out = {"_doc": "Synergy records (tools/streams/synergy.py): record key -> sid in KMM_Fix.mod, chosen victim -> faction. "
                       "A record keeps its sid and a victim stays chosen for good, so the campaign save stays valid whatever the "
                       "world seed does. Append only; do not edit by hand.",
               "victims": self.victims, "sids": self.sids}
        write_json(REG, out, ensure_ascii=False, indent=0, sort_keys=True)


def spawned_squads(ctx):
    """SQUAD_TEMPLATE sids the world spawns (same chain as tools/gear_reach.py)."""
    import gear_reach
    M = ctx.M
    towns = gear_reach.placed_towns(ctx)

    def typ(sid):
        it = M.get(sid)
        return it.type_name if it is not None and ctx.in_game(sid) else None

    squads = set()
    for tname, cats in gear_reach.SQUAD_FROM.items():
        for it in ctx.all(tname):
            if tname == "TOWN" and it.sid not in towns:
                continue
            for cat in cats:
                for r in _live(it.refs.get(cat, [])):
                    if "homeless" in cat and not (0 < r.v0 < gear_reach.MAXI):
                        continue
                    if typ(r.target) == "SQUAD_TEMPLATE":
                        squads.add(r.target)
    todo = sorted(squads)
    while todo:
        sq = M[todo.pop()]
        for cat in gear_reach.SQUAD_NEXT:
            for r in _live(sq.refs.get(cat, [])):
                if typ(r.target) == "SQUAD_TEMPLATE" and r.target not in squads:
                    squads.add(r.target)
                    todo.append(r.target)
    return squads, towns


def apply(ctx, s, write=None):
    R = json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        return
    if write is None:
        write = getattr(s, "write", False)
    M = _named(ctx, s)
    squads, towns = spawned_squads(ctx)
    pf = set(R["revenge"].get("skip_factions", []))

    # --- who leads a spawned squad ---------------------------------------------------------------------------------
    lead_sq = collections.defaultdict(list)       # character sid -> [squad]
    fac_squads = collections.defaultdict(list)    # faction sid -> [squad sid]
    for q in sorted(squads):
        sq = M[q]
        fr = _live(sq.refs.get("faction", []))
        f = fr[0].target if fr else None
        if f:
            fac_squads[f].append(q)
        for r in _live(sq.refs.get("leader", [])):
            c = M.get(r.target)
            if c is not None and c.type_name == "CHARACTER" and ctx.in_game(c.sid):
                lead_sq[c.sid].append(sq)

    def is_boss(c):
        v = c.values
        return bool(v.get("unique")) and not v.get("dumb") and not v.get("slave") and not v.get("is trader")

    def faction_of(c):
        for sq in lead_sq[c.sid]:
            fr = _live(sq.refs.get("faction", []))
            if fr and fr[0].target in M and ctx.in_game(fr[0].target):
                return fr[0].target
        fr = _live(c.refs.get("faction", []))
        return fr[0].target if fr and fr[0].target in M else None

    bosses = {}
    for sid in sorted(lead_sq, key=_numkey):
        c = M[sid]
        if not is_boss(c) or any(sq.values.get("is trader") for sq in lead_sq[sid]):
            continue
        f = faction_of(c)
        if f and f not in pf:
            bosses[sid] = f
    s.report["syn_bosses"] = len(bosses)

    # --- part 3 (computed first, applied in order below): importance ---------------------------------------------------
    covered = set()   # characters that already have a vanilla "player involvement" state about them
    for w in ctx.all("WORLD_EVENT_STATE"):
        if w.values.get("player involvement") is True and w.values.get("notes") != MARK:
            for cat in ("NPC is NOT", "NPC is"):
                covered.update(r.target for r in _live(w.refs.get(cat, [])))

    def fsize(f):
        return len(fac_squads.get(f, ()))

    new_camps = []   # (victim sid, faction, campaign sid, wes sid)
    tmpl = _load_templates(ctx, R)

    # --- part 1: revenge --------------------------------------------------------------------------------------------------
    rv = R["revenge"]
    reg = _Reg(s.mb.filename)
    wes_of, camp_of, ladder_of, rank, fac_of = {}, {}, {}, {}, {}
    if rv.get("enabled") and tmpl is not None:
        def order(sid, f):
            c = M[sid]
            return (-int(c.values.get("bounty amount") or 0), -fsize(f), -float(c.values.get("faction importance") or 0),
                    c.name or "", sid)

        chosen, per_f = [], collections.Counter()
        for sid, f in sorted(reg.victims.items(), key=lambda x: _numkey(x[0])):   # chosen in an earlier build: kept for good
            base = None
            if sid in M and M[sid].type_name == "CHARACTER" and f in M:
                base = _base_campaign(ctx, f, towns, dict(rv, town_fallback=True), fac_squads)
            if base is None:
                s.report["syn_revenge_registered_lost"] += 1   # its records vanish: sid_lock stops the build
                continue
            per_f[f] += 1
            chosen.append((sid, f, base))
        cands = []
        for sid, f in bosses.items():
            if sid in reg.victims:
                continue
            if sid in covered:
                s.report["syn_revenge_skip_covered"] += 1
                continue
            base = _base_campaign(ctx, f, towns, rv, fac_squads)
            if base is None:
                s.report["syn_revenge_skip_no_campaign_faction"] += 1
                continue
            cands.append((order(sid, f), sid, f, base))
        cands.sort(key=lambda x: x[0])
        for _, sid, f, base in cands:
            if len(chosen) >= int(rv["max_campaigns"]):
                s.report["syn_revenge_skip_cap"] += 1
                continue
            if per_f[f] >= int(rv["max_per_faction"]):
                s.report["syn_revenge_skip_faction_cap"] += 1
                continue
            per_f[f] += 1
            chosen.append((sid, f, base))
            reg.victims[sid] = f
        rank = {sid: i for i, (sid, f, _b) in enumerate(sorted(chosen, key=lambda x: order(x[0], x[1])))}   # importance order
        chosen.sort(key=lambda x: _numkey(x[0]))
        for sid, f, base in chosen:
            c = M[sid]
            name = c.name or sid
            fac_of[sid] = f
            w = s.new("WORLD_EVENT_STATE", f"{_raw(c, sid)} is not alive (player)", sid=reg.sid("wes:" + sid),
                      values={"player involvement": True, "notes": MARK}, refs={"NPC is NOT": [Ref(sid, 1, 0, 0)]})
            wes_of[sid] = w.sid
            ann = _announce(s, reg, sid, rv["announce"], _clean(name), rec=_clean(_raw(c, sid)))
            leader, how = _special_leader(M, c)
            s.report["syn_revenge_leader_" + how] += 1
            vals = dict(tmpl["revenge_values"])
            vals["display name"] = rv["display"].format(name=_clean(name))
            if "chance_per_day" in rv:   # calibration 19.11: the template's 0.8/day repeats while the boss stays dead
                vals["chance per day"] = F32(float(rv["chance_per_day"]))
            refs = _copy_refs(base["item"], tmpl["revenge_refs"])
            refs["world state"] = [Ref(w.sid, 1, 0, 0)]
            refs["dialog announcement"] = [Ref(ann.sid, 0, 0, 0)]
            if leader:
                refs["special leader"] = [Ref(leader, 0, 0, 0)]
            camp = s.new("FACTION_CAMPAIGN", f"KMM revenge: {_raw(c, sid)}", values=vals, refs=refs, sid=reg.sid("camp:" + sid))
            camp_of[sid] = camp.sid
            s.add_refs(f, "campaigns", [Ref(camp.sid, 0, 0, 0)])
            new_camps.append((sid, f, camp.sid, w.sid))
            s.report["syn_revenge_campaigns"] += 1
        s.report["syn_revenge_states"] = len(wes_of)
    elif rv.get("enabled"):
        s.report["syn_revenge_template_missing"] = 1

    # T-010 (2): one owner of "revenge for a dead boss" is this data. KMM_Nemesis reads this list and makes no avenger of its own for
    # a victim whose revenge world state exists (ours or the vanilla "player involvement" state of the same character).
    names = {}
    for sid in wes_of:
        names[_clean(M[sid].name or sid)] = "synergy"
    for sid in sorted(covered):
        c = M.get(sid)
        if c is not None and c.type_name == "CHARACTER" and c.name:
            names.setdefault(_clean(c.name), "vanilla")
    if write:
        doc = "T-010 (2) (tools/streams/synergy.py): character names whose revenge world state exists; KMM_Nemesis makes no avenger for them."
        write_json(REVENGE_OUT, {"_doc": doc, "victims": names}, ensure_ascii=False, indent=0, sort_keys=True)
    s.report["syn_revenge_victims_exported"] = len(names)

    # --- part 2: ladder ---------------------------------------------------------------------------------------------------
    ld = R["ladder"]
    if ld.get("enabled") and rv.get("enabled") and tmpl is not None:
        tre = re.compile(ld["tribute_name_regex"], re.I)
        for sid, f, camp_sid, wsid in new_camps:
            c, camp = M.get(sid), s.mb.items[camp_sid]
            name = c.name or sid
            vals = dict(tmpl["ladder_values"])
            vals["display name"] = ld["display"].format(name=_clean(name))
            vals["num forces"] = max(int(vals.get("num forces", 20)), int(round(float(camp.values["num forces"]) * float(ld["force_mult"]))))
            refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in camp.refs.items() if k in COPY_REFS}
            refs["world state"] = [Ref(wsid, 1, 0, 0)]
            if "dialog announcement" in camp.refs:
                refs["dialog announcement"] = [Ref(r.target, 0, 0, 0) for r in camp.refs["dialog announcement"]]
            trib = _tribute(ctx, f, tre)
            if trib:
                refs["victory trigger"] = [Ref(trib, ld["win_hours_ladder"][0], ld["win_hours_ladder"][1], 100)]
            lad = s.new("FACTION_CAMPAIGN", f"KMM revenge ladder: {_raw(c, sid)}", values=vals, refs=refs, sid=reg.sid("ladder:" + sid))
            ladder_of[sid] = lad.sid
            camp.refs["loss trigger"] = [Ref(lad.sid, ld["loss_hours"][0], ld["loss_hours"][1], int(ld["loss_chance"]))]
            s.report["syn_ladder_follow_ups"] += 1
            if trib:
                camp.refs["victory trigger"] = [Ref(trib, ld["win_hours_revenge"][0], ld["win_hours_revenge"][1], 100)]
                s.report["syn_ladder_victory_to_tribute"] += 1

    # --- part 3: importance -----------------------------------------------------------------------------------------------
    im = R["importance"]
    if im.get("enabled"):
        val = float(im["value"])
        # T-010 (14): one policy. A mod that zeroes "faction importance" on purpose (battles must not lower relations) keeps its zero;
        # the raise is only for leaders nobody decided about.
        zeroed = set()
        for n, m, _ in ctx.layers:
            if n in (im.get("respect_zero_of") or []):
                zeroed.update(it.sid for it in m.items if "faction importance" in it.values)
        for sid in sorted(bosses, key=_numkey):
            c = M[sid]
            if sid in zeroed:
                s.report["syn_importance_policy_kept"] += 1
                continue
            cur = c.values.get("faction importance")
            if cur is None:
                s.report["syn_importance_unset"] += 1
            elif float(cur) != 0.0:
                s.report["syn_importance_kept"] += 1
                continue
            s.change(sid, values={"faction importance": F32(val)})
            s.report["syn_importance_raised"] += 1

    # --- part 4: reactions ------------------------------------------------------------------------------------------------
    acts = {}   # DIALOG_ACTION per (condition, who), shared by every part that writes dialogue conditions
    ra = R["reactions"]
    if ra.get("enabled") and wes_of:
        _reactions(ctx, s, R, ra, fac_of, wes_of, fac_squads, rank, reg, acts, camp_of)

    # --- parts 7-8 (wave 2): gang recognition and hunts --------------------------------------------------------------------
    rc, hu = R.get("recognition", {}), R.get("hunts", {})
    gangs = {}
    if rc.get("enabled") or hu.get("enabled"):
        gangs = _gangs(ctx, s, R, fac_squads, pf)
        if rc.get("enabled"):
            _recognition(ctx, s, rc, gangs, reg, acts)
        if hu.get("enabled"):
            _hunts(ctx, s, hu, gangs, reg, acts)

    # --- part 5: loot -----------------------------------------------------------------------------------------------------
    lo = R.get("loot", {})
    if lo.get("enabled"):
        _loot(ctx, s, lo, bosses)

    # --- part 6: posters --------------------------------------------------------------------------------------------------
    po = R.get("posters", {})
    if po.get("enabled"):
        _posters(ctx, s, po, bosses, reg)
    pw = R.get("poster_wall", {})
    if pw.get("enabled"):
        import poster_wall
        poster_wall.apply(ctx, s, po, pw)
    if reg.sids:
        reg.save()
    # what the living stream (tools/streams/living.py) builds on: same registry, same condition records
    return {"reg": reg, "acts": acts, "wes_of": wes_of, "fac_of": fac_of, "bosses": bosses, "gangs": gangs,
            "fac_squads": fac_squads, "squads": squads, "towns": towns}


# ---------------------------------------------------------------------------------------------------------------------------
def _load_templates(ctx, R):
    """Values and reference lists copied from the vanilla revenge and loss-trigger campaigns."""
    rv = R["revenge"]
    names = (rv["template_campaign"], rv["template_ladder"])
    got = []
    for n in names:
        hits = [i for i in ctx.all("FACTION_CAMPAIGN") if i.name == n]
        if not hits:
            return None
        got.append(sorted(hits, key=_key)[0])
    a, b = got
    vals = lambda it: {k: v for k, v in it.values.items() if k not in SKIP_VALUES}   # noqa: E731
    return {"revenge_values": vals(a), "ladder_values": vals(b), "revenge_refs": COPY_REFS}


def _copy_refs(src, cats):
    return {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in src.refs.items() if k in cats and _live(v)}


def _base_campaign(ctx, f, towns, rv, fac_squads):
    """The faction's own assault campaign to take forces and AI packages from: -> {"item": FACTION_CAMPAIGN, "num forces": n}."""
    M = ctx.M
    fac = M[f]
    best = None
    for r in _live(fac.refs.get("campaigns", [])):
        c = M.get(r.target)
        if c is None or c.type_name != "FACTION_CAMPAIGN" or not ctx.in_game(c.sid):
            continue
        if c.name.startswith("KMM revenge"):
            continue
        if c.values.get("key", 0) != 0 or not c.values.get("is hostile", True):
            continue
        if not (_live(c.refs.get("squads to use", [])) or _live(c.refs.get("inherits from", []))):
            continue
        sc = (bool(c.values.get("target characters")), bool(c.values.get("territorial triggers")), int(c.values.get("num forces", 20)))
        if best is None or sc > best[0] or (sc == best[0] and _numkey(c.sid) < _numkey(best[1].sid)):
            best = (sc, c)
    if best is not None:
        return {"item": best[1], "num forces": best[0][2]}
    if rv.get("town_fallback") and any(M[t].refs.get("faction") and _live(M[t].refs["faction"])[0].target == f for t in towns):
        hits = [i for i in ctx.all("FACTION_CAMPAIGN") if i.name == "BASE normal assault"]
        if hits:
            return {"item": hits[0], "num forces": 20}
    return None


def _tribute(ctx, f, tre):
    """The faction's own tribute/visit campaign (non-hostile): prefer a trigger-only one."""
    M = ctx.M
    best = None
    for r in _live(M[f].refs.get("campaigns", [])):
        c = M.get(r.target)
        if c is None or c.type_name != "FACTION_CAMPAIGN" or not ctx.in_game(c.sid) or (c.name or "").startswith("KMM"):
            continue
        if c.values.get("is hostile", True) or not tre.search(c.name or ""):
            continue
        sc = (not c.values.get("territorial triggers"), _numkey(c.sid))
        if best is None or sc < best[0]:
            best = (sc, c.sid)
    return best[1] if best else None


def _loot(ctx, s, lo, bosses):
    import arms_audit
    M = _named(ctx, s)
    tier = {sid: p.get("t1") for sid, p in arms_audit.plan(ctx)["plan"].items()}
    skip = set(lo.get("skip_tiers", ["RELIC"]))
    unlock, banned = collections.defaultdict(set), set()
    for c in ctx.all("CHARACTER"):   # somebody's own drop already: not handed out again
        banned.update(x.target for x in _live(c.refs.get("blueprints", [])))
    for r in ctx.all("RESEARCH"):
        if r.values.get("REMOVED") or not r.values.get("blueprint only"):
            continue
        for cat, refs in r.refs.items():
            if cat in LOOT_CATS:
                for x in _live(refs):
                    unlock[x.target].add(r.sid)
                    if tier.get(x.target) in skip:
                        banned.add(r.sid)
    s.report["syn_loot_research_banned"] = len(banned)
    n = int(lo.get("max_per_boss", 1))
    for sid in sorted(bosses, key=_numkey):
        c = M[sid]
        if _live(c.refs.get("blueprints", [])):
            s.report["syn_loot_kept_own"] += 1
            continue
        gear = [x.target for cat in ("clothing", "weapons", "crossbows") for x in _live(c.refs.get(cat, []))]
        hits = collections.Counter(r for g in gear for r in unlock.get(g, ()) if r not in banned)
        if not hits:
            s.report["syn_loot_none"] += 1
            continue
        best = sorted(hits, key=lambda r: (-int(M[r].values.get("level") or 0), -hits[r], _numkey(r)))[:n]
        s.change(sid, set_refs={"blueprints": [Ref(r, 1, 0, 0) for r in best]})
        s.report["syn_loot_bosses"] += 1
        s.report["syn_loot_blueprints"] += len(best)


def _plain(text):
    return bool(text) and all(32 <= ord(ch) < 127 for ch in text)


def _homes(ctx):
    """squad sid -> sorted names of the placed towns / regions that spawn it (directly)."""
    import gear_reach
    M = ctx.M
    towns = gear_reach.placed_towns(ctx)
    out = collections.defaultdict(set)
    for tname in ("TOWN", "BIOME_GROUP"):
        for it in ctx.all(tname):
            if tname == "TOWN" and it.sid not in towns:
                continue
            for cat in gear_reach.SQUAD_FROM[tname]:
                for r in _live(it.refs.get(cat, [])):
                    if "homeless" in cat and not (0 < r.v0 < gear_reach.MAXI):
                        continue
                    n = (it.name or "").strip()
                    if r.target in M and _plain(n) and "(" not in n and all(w[:1].isupper() or w in ("of", "the") for w in n.split()):
                        out[r.target].add(n)   # clean place names only: no "(override)" variants, no internal tags
    return out


def _poster_text(M, po, c, payers, fname, where, amount, who_override=None):
    """The vanilla poster format for a character: race, gender, who he leads, payers, last seen, reward. Shared by the boss posters and the
    poster wall (tools/streams/poster_wall.py), so both read the same."""
    lines = []
    rr = _live(c.refs.get("race", []))
    race = next((b for b in po["races"] if rr and b.lower() in (M[rr[0].target].name or "").lower()), None)
    if race:
        lines.append("Race: " + race)
    fc = c.values.get("female chance")
    if race in ("Hive", "Skeleton"):
        lines.append("Gender: N/A")
    elif fc in (0, 100):
        lines.append("Gender: " + ("Female" if fc == 100 else "Male"))
    who = f"The leader of {_gram(fname)['the']}." if _plain(fname) and fname else "A dangerous leader of armed men."
    if who_override == "":
        who = ""   # the wall: a character who leads nobody in the data is not called a leader
    pnames = sorted({p.name.strip() for p in payers})[:3]
    body = (who + " " if who else "") + "Wanted dead or alive by " + (" and ".join(pnames) if len(pnames) < 3 else ", ".join(pnames[:-1]) + " and " + pnames[-1]) + "."
    if who_override:
        body = who_override + " Wanted dead or alive by " + " and ".join(pnames) + "."
    text = "\n".join(lines) + ("\n\n" if lines else "") + body
    if where:
        text += "\n\nLast seen around " + where[0] + "."
    return text + "\n\n\nREWARD: c.{:,}".format(max(amount, 0))


def _posters(ctx, s, po, bosses, reg):
    M = _named(ctx, s)
    def words(x):
        return set(re.sub(r"[^a-z0-9 ]", " ", x.lower().replace("-", " ")).split())

    have, texts = [], []
    for it in ctx.all("ITEM"):
        n = (it.name or "").strip()
        if n.upper().startswith("WANTED"):
            have.append(words(n.split(":", 1)[-1]))
            texts.append(str(it.values.get("description") or "").lower())
    skip_rx = re.compile(po.get("skip_name_rx", "^$"), re.I)
    lists = {}
    for v in ctx.all("VENDOR_LIST"):
        if v.name in po["lists"].values():
            lists.setdefault(v.name, v.sid)
    tmpl = next((i for i in ctx.all("ITEM") if i.name == po["template"]), None)
    if tmpl is None or po["lists"]["*"] not in lists:
        s.report["syn_posters_template_missing"] = 1
        return
    boards = []
    for b in ctx.all("BUILDING"):
        n = sum(1 for r in _live(b.refs.get("limit inventory", [])) if r.target in M and (M[r.target].name or "").upper().startswith("WANTED"))
        if n >= int(po["board_min_posters"]):
            boards.append(b.sid)
    homes = _homes(ctx)
    lead = collections.defaultdict(list)
    for it in ctx.all("SQUAD_TEMPLATE"):
        for r in _live(it.refs.get("leader", [])):
            lead[r.target].append(it.sid)
    starters = dict(getattr(ctx, "_start_wanted", []))   # start characters: records of this stream, texts from the start rules
    M = dict(M)
    for sid in starters:
        M[sid] = s.mb.items[sid]
    import poster_wall
    wall_chars = poster_wall.chars()
    cand = sorted(set(bosses) | set(starters) | {k.split(":", 1)[1] for k in reg.sids if k.startswith("poster:")}, key=_numkey)
    new_by_list, new_all = collections.defaultdict(list), []
    for sid in cand:
        c = M.get(sid)
        if c is None or c.type_name != "CHARACTER":
            continue
        key = "poster:" + sid
        name = _clean(c.name or "").replace('"', "").strip()
        amount = int(c.values.get("bounty amount") or 0)
        payers = [M[r.target] for r in _live(c.refs.get("bounty factions", [])) if r.target in M and M[r.target].type_name == "FACTION"]
        payers = [f for f in payers if _plain(f.name or "")]
        if not reg.has(key) and sid not in starters:
            if sid in wall_chars:   # the poster wall already has his poster
                continue
            if amount <= 0 or not payers:
                continue
            if not _plain(name) or skip_rx.search(name):
                s.report["syn_posters_skip_name"] += 1
                continue
            fn = (M[bosses[sid]].name or "").strip().lower() if bosses.get(sid) in M else ""
            if any(words(name) <= h for h in have) or (fn and any(fn in t for t in texts)):   # a poster already names him or his band
                s.report["syn_posters_skip_have"] += 1
                continue
        where = sorted({h for q in lead.get(sid, ()) for h in homes.get(q, ())})
        if sid in starters:
            where = [starters[sid]["last_seen"]]
        text = _poster_text(M, po, c, payers, (M[bosses[sid]].name or "").strip() if bosses.get(sid) in M else "", where, amount,
                            starters[sid]["who"] if sid in starters else None)
        item = s.new("ITEM", f"WANTED: {name}", template=tmpl.sid, values={"description": text, "value": 0}, sid=reg.sid(key))
        new_all.append(item.sid)
        targets = sorted({po["lists"].get(p.name.strip(), po["lists"]["*"]) for p in payers} or {po["lists"]["*"]})
        for ln in targets:
            if ln in lists:
                new_by_list[ln].append(item.sid)
        s.report["syn_posters"] += 1
    for ln, sids in sorted(new_by_list.items()):
        s.add_refs(lists[ln], "items", [Ref(x, 100, 0, 0) for x in sids])
    for b in boards:
        s.add_refs(b, "limit inventory", [Ref(x, 0, 0, 0) for x in new_all])
    s.report["syn_posters_lists"] = len(new_by_list)
    s.report["syn_posters_boards"] = len(boards)


def _clean(name):
    """Name as shown in a line of text: no underscores, no double quotes (a nickname in quotes would leave a lone one), no edge apostrophes."""
    return " ".join(name.replace("_", " ").replace('"', "").strip(" '").split())


def _plural(name):
    """Is a group name plural in English ("United Cities", "Reavers") as against a body ("Holy Nation", "Hive"): tools/plural.py, one owner."""
    return is_plural(name)


def _gram(name):
    """One place for the number/article of a group name in a text template: {the} 'the Holy Nation' (no 'the The'), {has} {send} {its} by number."""
    pl = _plural(name)
    the = ("the " + name[4:]) if name[:4].lower() == "the " else ("the " + name)
    return {"the": the, "has": "have" if pl else "has", "send": "send" if pl else "sends", "its": "their" if pl else "its"}


def _special_leader(M, c):
    """The victim's own successor (unique replacement spawn), as vanilla Esata leads the revenge for Bayan. No other unique
    character: one who lives elsewhere in the world would be pulled out of his place or doubled."""
    rep = [r.target for r in _live(c.refs.get("unique replacement spawn", []))
           if r.target in M and M[r.target].type_name == "CHARACTER" and M[r.target].values.get("unique")]
    if rep:
        return sorted(rep, key=_numkey)[0], "replacement"
    return None, "none"


def _announce(s, reg, victim, texts, name, title="KMM revenge announce", rec=None):
    d = s.new("DIALOGUE", f"{title}: {rec or name}", sid=reg.sid("ann:" + victim), values={
        "for enemies": True, "locked": False, "monologue": True, "one at a time": True, "chance permanent": F32(100.0),
        "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "target is type": 0, "tag": "KMM_Synergy"})
    ln = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=reg.sid("annline:" + victim), values=dict(
        {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "speaker": T_ME,
         "target is type": 0}, **{f"text{i}": t.format(name=name, **_gram(name)) for i, t in enumerate(texts)}))
    d.refs.setdefault("lines", []).append(Ref(ln.sid, 0, 0, 0))
    return d


def _taken_packages():
    """Packages another stream (diplo) already extends: synergy leaves them alone."""
    diplo = json.load(open(os.path.join(ROOT, "rules", "streams", "diplo.json"), encoding="utf-8"))
    taken = set()
    for pks in diplo["world"].get("packages", {}).values():
        taken.update(pks)
    return taken


def _cond(s, reg, acts, d, cname, who, val):
    if (cname, who) not in acts:
        acts[(cname, who)] = s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=reg.sid(f"act:{cname}:{who}"), values={
            "compare by": CE_EQUALS, "condition name": cname, "tag": -1, "who": who, "stringvar": ""})
    d.refs.setdefault("conditions", []).append(Ref(acts[(cname, who)].sid, val, 0, 0))


def _relation(M, f, p):
    for a, b in ((f, p), (p, f)):
        for r in (_live(M[a].refs.get("relations", [])) if a in M else []):
            if r.target == b:
                return r.v0
    return None


def _gangs(ctx, s, R, fac_squads, pf):
    """Hostile gangs: faction -> {"squads": [squad sid with a leader], "packages": [leader packages], "rel": relation}.
    A gang is a faction the world spawns at least min_squads squads of, at relation_max or worse to the player faction, whose
    leaders exist; its packages are the leader packages outside the ones diplo extends and said by gangs only."""
    M = _named(ctx, s)
    G = R["gangs"]
    pfac = G["player_faction"]
    skip = re.compile(G.get("skip_name_rx") or "$^", re.I)
    pskip = re.compile(G.get("skip_package_rx") or "$^", re.I)   # hire/recruit/trader packages: not the voice of a gang on the road
    taken = _taken_packages()
    out = {}
    for f in sorted(fac_squads, key=_numkey):
        if f in pf or f == pfac or f not in M or skip.search(M[f].name or ""):
            continue
        rel = _relation(M, f, pfac)
        if rel is None or rel > int(G["relation_max"]) or len(fac_squads[f]) < int(G["min_squads"]):
            continue
        sq_ok, pk = [], set()
        for q in sorted(fac_squads[f], key=_numkey):
            sq = M[q]
            lead = [M[r.target] for r in _live(sq.refs.get("leader", [])) if r.target in M and M[r.target].type_name == "CHARACTER"]
            if not lead:
                continue
            sq_ok.append(q)
            pk.update(r.target for r in _live(sq.refs.get("dialog leader", [])))
            for c in lead:
                pk.update(r.target for r in _live(c.refs.get("dialogue package", [])))
        pk = sorted((p for p in pk if p in M and M[p].type_name == "DIALOGUE_PACKAGE" and ctx.in_game(p) and p not in taken), key=_numkey)
        if not sq_ok:
            s.report["syn_gangs_skip_leaderless"] += 1
            continue
        out[f] = {"squads": sq_ok, "packages": pk, "rel": rel}
    # a package also said by anyone outside the gangs (town folk, mercenaries, drifters: "Npc CIVILIAN Basic 1", "MODRP - Merc")
    # is not a gang voice: recognition stays out of it
    users = collections.defaultdict(set)
    for c in ctx.all("CHARACTER"):
        fr = _live(c.refs.get("faction", []))
        for r in _live(c.refs.get("dialogue package", [])):
            users[r.target].add(fr[0].target if fr else None)
    for sq in ctx.all("SQUAD_TEMPLATE"):
        fr = _live(sq.refs.get("faction", []))
        for r in _live(sq.refs.get("dialog leader", [])) + _live(sq.refs.get("dialog squad", [])):
            users[r.target].add(fr[0].target if fr else None)
    for f, g in out.items():
        own = [p for p in g["packages"] if users[p] - {None} <= set(out) and not pskip.search(M[p].name or "")]
        s.report["syn_gangs_shared_packages_skipped"] += len(g["packages"]) - len(own)
        g["packages"] = own
    s.report["syn_gangs"] = len(out)
    return out


def _recognition(ctx, s, rc, gangs, reg, acts):
    """Gang leaders know the player again (vanilla memory conditions, see the module doc)."""
    kinds = (("met", [(DC_MET_TARGET_BEFORE, T_ME, 1)]), ("hate", [(DC_I_HATE_THIS_GUY, T_TARGET, 1)]))
    made = []
    for kind, conds in kinds:
        ln = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=reg.sid(f"recog:line:{kind}"), values=dict(
            {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": T_ME, "target is type": 0}, **{f"text{i}": t for i, t in enumerate(rc[kind])}))
        for ev in (EV_SEE_ENEMY_PLAYER, EV_SEE_NEUTRAL):
            d = s.new("DIALOGUE", f"KMM recognition {kind}" + ("" if ev == EV_SEE_ENEMY_PLAYER else " (neutral)"),
                      sid=reg.sid(f"recog:{kind}:{ev}"), values={
                          "for enemies": ev == EV_SEE_ENEMY_PLAYER, "locked": False, "monologue": True, "one at a time": True,
                          "chance permanent": F32(100.0), "chance temporary": F32(float(rc["chance"])),
                          "repetition limit": int(rc["repetition_limit"]), "score bonus": int(rc["score_bonus"]),
                          "target is type": 0, "tag": "KMM_Synergy"})
            _cond(s, reg, acts, d, DC_IS_PLAYER, T_TARGET, 1)
            _cond(s, reg, acts, d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
            for cname, who, val in conds:
                _cond(s, reg, acts, d, cname, who, val)
            d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
            made.append((d.sid, ev))
            s.report["syn_recognition_dialogues"] += 1
    pks = sorted({p for g in gangs.values() for p in g["packages"]}, key=_numkey)
    for p in pks:
        s.add_refs(p, "dialogs", [Ref(d, ev, 0, 0) for d, ev in made])
    s.report["syn_recognition_packages"] = len(pks)


def _hunts(ctx, s, hu, gangs, reg, acts):
    """A gang with no campaign aimed at characters hunts the player while it is his enemy (see the module doc)."""
    M = _named(ctx, s)
    tpl = sorted([c for c in ctx.all("FACTION_CAMPAIGN") if c.name == hu["template"]], key=_key)
    if not tpl:
        s.report["syn_hunts_template_missing"] = 1
        return
    tpl = tpl[0]
    enemy_wes = {}
    for w in sorted(ctx.all("WORLD_EVENT_STATE"), key=_key):
        pe = _live(w.refs.get("player enemy", []))
        if len(pe) == 1 and pe[0].v0 == 1 and {k for k, v in w.refs.items() if _live(v)} == {"player enemy"}:
            enemy_wes.setdefault(pe[0].target, w.sid)

    def aimed(f):
        for r in _live(M[f].refs.get("campaigns", [])):
            c = M.get(r.target)
            if (c is not None and c.type_name == "FACTION_CAMPAIGN" and ctx.in_game(c.sid) and c.values.get("target characters")
                    and c.values.get("is hostile", True) and not (c.name or "").startswith("KMM")):
                return True
        return False

    chosen = [f for f in sorted(gangs, key=_numkey) if reg.has("hunt:" + f)]   # chosen in an earlier build: kept for good
    for f in sorted({k[5:] for k in reg.sids if k.startswith("hunt:")} - set(gangs), key=_numkey):
        # registered gang that is no gang any more (Children of Kenshi out: The Hollow Feast has no squads): the save keeps
        # the sids, so the records stay, asleep: no squads, not in the faction's campaigns, the trigger on no package
        if f not in M:
            continue
        rname = _clean(_raw(M[f], f))
        for key, t, nm in (("ann:hunt:", "DIALOGUE", f"KMM hunt announce: {rname}"), ("annline:hunt:", "DIALOGUE_LINE", "DIALOGUE_LINE"),
                           ("hunt:", "FACTION_CAMPAIGN", f"KMM hunt: {rname}"), ("hunttrigline:", "DIALOGUE_LINE", "DIALOGUE_LINE"),
                           ("hunttrig:", "DIALOGUE", f"KMM hunt trigger: {rname}"), ("huntwes:", "WORLD_EVENT_STATE", f"Player Enemy of {rname}")):
            if reg.has(key + f):
                s.new(t, nm, sid=reg.sid(key + f), values={"notes": MARK + ": asleep, the gang has no squads in game"} if t in ("FACTION_CAMPAIGN", "WORLD_EVENT_STATE") else {})
        s.report["syn_hunts_asleep"] += 1
    cands = []
    for f, g in gangs.items():
        if f in chosen:
            continue
        if aimed(f):
            s.report["syn_hunts_skip_own_campaign"] += 1
            continue
        if not g["packages"]:
            s.report["syn_hunts_skip_mute"] += 1   # nobody of the gang could start it
            continue
        if not _plain(M[f].name or ""):
            s.report["syn_hunts_skip_name"] += 1
            continue
        cands.append(((g["rel"], -len(g["squads"]), _numkey(f)), f))
    for _, f in sorted(cands):
        if len(chosen) >= int(hu["max_campaigns"]):
            s.report["syn_hunts_skip_cap"] += 1
            continue
        chosen.append(f)
    for f in sorted(chosen, key=_numkey):
        g = gangs[f]
        name = _clean(M[f].name or f)
        rname = _clean(_raw(M[f], f))
        ws = enemy_wes.get(f)
        if ws is None:
            ws = s.new("WORLD_EVENT_STATE", f"Player Enemy of {rname}", sid=reg.sid("huntwes:" + f),
                       values={"player involvement": False, "notes": MARK}, refs={"player enemy": [Ref(f, 1, 0, 0)]}).sid
            s.report["syn_hunts_states_new"] += 1
        sq = sorted(g["squads"], key=lambda q: (-len(_live(M[q].refs.get("squad", []))), _numkey(q)))[:int(hu["max_squads"])]
        ann = _announce(s, reg, "hunt:" + f, hu["announce"], name, "KMM hunt announce", rec=rname)
        vals = {k: v for k, v in tpl.values.items() if k not in SKIP_VALUES}
        vals.update({"display name": hu["display"].format(name=name), "chance per day": F32(0.0),
                     "num forces": int(hu["num_forces"]), "target characters": True, "territorial triggers": False, "is hostile": True})
        csid = reg.sid("hunt:" + f)
        refs = _copy_refs(tpl, ("inherits from",))
        refs.update({"squads to use": [Ref(q, 100, 0, 0) for q in sq], "world state": [Ref(ws, 1, 0, 0)],
                     "dialog announcement": [Ref(ann.sid, 0, 0, 0)],
                     "loss trigger": [Ref(csid, hu["loss_hours"][0], hu["loss_hours"][1], int(hu["loss_chance"]))]})
        s.new("FACTION_CAMPAIGN", f"KMM hunt: {rname}", values=vals, refs=refs, sid=csid)
        s.add_refs(f, "campaigns", [Ref(csid, 0, 0, 0)])
        s.report["syn_hunts_campaigns"] += 1
        # the encounter that starts it: a gang member who met the player before sees him as an enemy
        tr = hu["trigger"]
        ln = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=reg.sid("hunttrigline:" + f), values=dict(
            {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": T_ME, "target is type": 0}, **{f"text{i}": t for i, t in enumerate(tr["texts"])}),
            refs={"trigger campaign": [Ref(csid, tr["hours"][0], tr["hours"][1], int(tr["campaign_chance"]))]})
        d = s.new("DIALOGUE", f"KMM hunt trigger: {rname}", sid=reg.sid("hunttrig:" + f), values={
            "for enemies": True, "locked": False, "monologue": True, "one at a time": True,
            "chance permanent": F32(float(tr["chance_permanent"])), "chance temporary": F32(float(tr["chance"])),
            "repetition limit": int(tr["repetition_limit"]), "score bonus": int(tr["score_bonus"]), "target is type": 0,
            "tag": "KMM_Synergy"})
        _cond(s, reg, acts, d, DC_IS_PLAYER, T_TARGET, 1)
        _cond(s, reg, acts, d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
        _cond(s, reg, acts, d, DC_MET_TARGET_BEFORE, T_ME, 1)
        d.refs["my faction"] = [Ref(f, 0, 0, 0)]
        d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
        for p in g["packages"]:
            s.add_refs(p, "dialogs", [Ref(d.sid, EV_SEE_ENEMY_PLAYER, 0, 0)])
        if not g["packages"]:
            pkg = s.new("DIALOGUE_PACKAGE", f"KMM hunt package: {rname}", sid=reg.sid("huntpkg:" + f),
                        refs={"dialogs": [Ref(d.sid, EV_SEE_ENEMY_PLAYER, 0, 0)]})
            for q in sq:
                s.add_refs(q, "dialog leader", [Ref(pkg.sid, 0, 0, 0)])
        s.report["syn_hunts_triggers"] += 1


def _reactions(ctx, s, R, ra, fac_of, wes_of, fac_squads, rank, reg, acts, camp_of):
    M = _named(ctx, s)
    taken = _taken_packages()   # packages another stream already extends

    def cond(d, cname, who, val):
        _cond(s, reg, acts, d, cname, who, val)

    def packages(f):
        out = set()
        for q in fac_squads.get(f, ()):
            sq = M[q]
            for cat in ("dialog squad", "dialog leader"):
                out.update(r.target for r in _live(sq.refs.get(cat, [])))
            for cat in ("squad", "squad2"):
                for r in _live(sq.refs.get(cat, [])):
                    ch = M.get(r.target)
                    if ch is not None and ch.type_name == "CHARACTER" and not ch.values.get("unique"):
                        out.update(x.target for x in _live(ch.refs.get("dialogue package", [])))
        return sorted(p for p in out if p in M and M[p].type_name == "DIALOGUE_PACKAGE" and ctx.in_game(p) and p not in taken)

    def enemies(f):
        rel = []
        for r in _live(M[f].refs.get("relations", [])):
            if r.target in M and r.target != f and r.v0 <= int(ra["enemy_relation_max"]) and ctx.in_game(r.target) and fac_squads.get(r.target):
                rel.append((r.v0, _numkey(r.target), r.target))
        rel.sort()
        return [t for _, _, t in rel[:int(ra["max_enemies"])]]

    plan = collections.defaultdict(list)   # package sid -> [(rank, dialogue sid, event)]
    for sid in sorted(wes_of, key=lambda x: rank[x]):
        f = fac_of[sid]
        name = _clean(M[sid].name or sid)
        rname = _clean(_raw(M[sid], sid))
        en = enemies(f)
        for kind, fl, events in (("hostile", [f], (EV_SEE_ENEMY_PLAYER, EV_SEE_NEUTRAL)), ("grateful", en, (EV_SEE_NEUTRAL,))):
            pk = sorted({p for x in fl for p in packages(x)})
            keys = [f"react:{kind}:{ev}:{sid}" for ev in events]
            if not (fl and pk) and not any(reg.has(k) for k in keys):   # a registered dialogue stays, even with nobody to say it
                s.report[("syn_reactions_skip_no_package_" if fl else "syn_reactions_skip_") + kind] += 1
                continue
            lines = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=reg.sid(f"line:{kind}:{sid}"), values=dict(
                {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
                 "speaker": T_ME, "target is type": 0}, **{f"text{i}": t.format(name=name) for i, t in enumerate(ra[kind])}))
            rt = ra.get("revenge_trigger") or {}
            if kind == "hostile" and rt.get("enabled") and sid in camp_of:
                # wave 2: the victim's faction meets his killer -> his revenge campaign (as vanilla "Noble interrupted by player");
                # the territorial start of the campaign needs a player base, this one reaches a player without one
                lines.refs["trigger campaign"] = [Ref(camp_of[sid], rt["hours"][0], rt["hours"][1], int(rt["chance"]))]
                s.report["syn_reactions_revenge_triggers"] += 1
            for ev, key in zip(events, keys):
                d = s.new("DIALOGUE", f"KMM react {kind}: {rname}" + ("" if ev == events[0] else " (neutral)"), sid=reg.sid(key), values={
                    "for enemies": ev == EV_SEE_ENEMY_PLAYER, "locked": False, "monologue": True, "one at a time": True,
                    "chance permanent": F32(100.0), "chance temporary": F32(float(ra["chance"])),
                    "repetition limit": int(ra["repetition_limit"]), "score bonus": int(ra.get("score_bonus", 20)), "target is type": 0, "tag": "KMM_Synergy"})
                cond(d, DC_IS_PLAYER, T_TARGET, 1)
                cond(d, DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1)
                d.refs["world state"] = [Ref(wes_of[sid], 1, 0, 0)]
                if fl:
                    d.refs["my faction"] = [Ref(x, 0, 0, 0) for x in fl]
                d.refs["lines"] = [Ref(lines.sid, 0, 0, 0)]
                s.report["syn_reactions_" + kind] += 1
                for p in (pk if fl else []):
                    plan[p].append((d.sid, ev))
    cap = int(ra["max_dialogs_per_package"])
    for p in sorted(plan, key=_numkey):
        items = plan[p][:cap]
        s.report["syn_reactions_dropped_by_cap"] += len(plan[p]) - len(items)
        s.add_refs(p, "dialogs", [Ref(d, ev, 0, 0) for d, ev in items])
    s.report["syn_reactions_packages"] = len(plan)
