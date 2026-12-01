"""Raids on a base and hunger, data side (docs/ideas/criminal-paths.md 4 items 8 and 10; rules/base_raids.json). Run by
fix.build right after turf. Three parts, each its own switch, fixed sids from `sid_base`:
  relink  a campaign no start reaches (fix.campaign_reach) is listed by its own faction: only dead links are mended
  pact    one reserved state per tribute-taking power; its territorial hostile campaigns need the state at 0 (inert until the
          runtime sets it for a term)
  hunger  per region: a reserved state and a Starving bandit mob copy gated by it, in the region's homeless spawns
Also writes the audit to the build report: per faction its hostile campaigns, how many start by themselves and the regions of
its towns. Blocks: hunger region i is sid_base + i*10 (state) and +1 (squad); pact state j is sid_base + 800 + j."""
import re
import collections
import json
import os
import sys

import kmod
from kmod import F32, FilePath, Ref

import synergy as SY
import living
import payscript
import frontline
from paths import write_json

RULES = os.path.join(SY.ROOT, "rules", "base_raids.json")
OUT = os.path.join(SY.ROOT, "build", "KMM_Conductor", "base_raids.json")
FARM_WORDS = ("farm", "field", "plantation")
GANG_FATES = os.path.join(SY.ROOT, "rules", "gang_fates.json")
LUA_SCRIPT_TYPE = 322   # itemType.LUA_SCRIPT (KenshiLua fcs.def), as tools/streams/diplo.py writes it
T_ME, T_TARGET = 0, 1                                   # TalkerEnum
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2                 # CompareEnum
DC_PLAYERMONEY, DC_TARGET_IN_TALKING_RANGE, DC_IS_ENEMY, DC_IS_PLAYER = 2, 16, 25, 36   # DialogConditionEnum
DA_TAKE_MONEY = 8                                       # DialogActionEnum
OFFER_BLOCK = 100                                       # sids of one power's offer; shared actions from OFFER_ACTIONS
OFFER_ACTIONS = 900


def _live(it, cat):
    return SY._live(it.refs.get(cat, []))


def town_regions(ctx):
    """-> (region name -> [placed town names], faction sid -> {region names of its towns})."""
    d = os.path.join(SY.ROOT, "tools", "conductor")
    if d not in sys.path:
        sys.path.insert(0, d)
    import gen_conductor
    import gear_reach
    import areas
    pos = gen_conductor.town_positions(ctx.lo)
    placed = gear_reach.placed_towns(ctx)
    rm = getattr(ctx, "_pa_rm", None) or areas.RegionMap(ctx.M)
    ctx._pa_rm = rm
    by_region, by_faction = collections.defaultdict(list), collections.defaultdict(set)
    for t in sorted(ctx.all("TOWN"), key=SY._key):
        if t.sid not in placed or t.sid not in pos:
            continue
        reg = rm.at(*pos[t.sid])
        if not reg:
            continue
        by_region[reg.name].append(t.name)
        for r in _live(t, "faction"):
            by_faction[r.target].add(reg.name)
    return by_region, by_faction


def offer_leaders(key_faction, max_n):
    """Named leaders of a power, in the order of rules/gang_fates.json: a state's leaders or a gang's chief."""
    G = json.load(open(GANG_FATES, encoding="utf-8"))
    out = []
    for g in (G.get("states") or []):
        if g["faction"] == key_faction:
            out += list(g.get("leaders") or [])
    for g in (G.get("gangs") or []):
        if g["faction"] == key_faction and g.get("chief"):
            out.append(g["chief"])
    return list(dict.fromkeys(out))[:max_n]


def pact_offer(ctx, s, PA, pact_rows):
    """The offer conversation of each power (rules pact.offer): its named leaders say the price and the term; the paying line takes the
    cats and runs the power's script (KMM_Conductor.pact_sign). Sids offer.sid_base + j*100 + k, j = the power's place in key order."""
    O = PA["offer"]
    M = ctx.M
    base = int(O["sid_base"])
    T = O["text"]
    acts = {}

    def new(at, tname, name, **kw):
        k = f"{base + at}-{s.mb.filename}"
        if k in M or k in s.mb.items:
            raise RuntimeError(f"base_raids: sid {k} is taken")
        return s.new(tname, name, sid=k, **kw)

    def dcond(ln, cname, cmp, who, val):   # one DIALOG_ACTION per kind of condition; the value sits in the reference, as in vanilla
        key = (cname, cmp, who)
        if key not in acts:
            acts[key] = new(OFFER_ACTIONS + len(acts), "DIALOG_ACTION", "DIALOG_ACTION",
                            values={"compare by": cmp, "condition name": cname, "tag": -1, "who": who, "stringvar": ""})
        ln.refs.setdefault("conditions", []).append(Ref(acts[key].sid, val, 0, 0))

    def line(at, speaker, text):
        return new(at, "DIALOGUE_LINE", "DIALOGUE_LINE", values={"chance permanent": F32(100.0), "chance temporary": F32(100.0),
                   "repetition limit": 0, "score bonus": 0, "speaker": speaker, "target is type": 0, "text0": text})

    def child(parent, ln):
        parent.refs.setdefault("lines", []).append(Ref(ln.sid, 0, 0, 0))
        return ln

    take = new(OFFER_ACTIONS + 50, "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": DA_TAKE_MONEY})
    for j, row in enumerate(pact_rows):
        key, g = row["key"], row["name"]
        t = (O.get("terms") or {}).get(key)
        if not t:
            raise RuntimeError(f"base_raids: no offer terms for {key}")
        price, days = int(t["price"]), int(t["days"])
        row["price"], row["days"] = price, days
        leaders = [x for x in offer_leaders(row["faction"], int(O["max_leaders"])) if x in M and M[x].type_name == "CHARACTER"]
        if not leaders:
            s.report["base_raids_offer_no_leader"] += 1
            continue
        at = j * OFFER_BLOCK
        dlg = new(at, "DIALOGUE", f"KMM pact offer: {g}", values={
            "for enemies": False, "locked": False, "monologue": False, "one at a time": False, "chance permanent": F32(100.0),
            "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "target is type": 0, "tag": "KMM_Pact"})
        dcond(dlg, DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)
        dcond(dlg, DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1)
        dcond(dlg, DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0)
        # the price grows with the purse (economy-map 2): the base price for a small purse, then band_share of each band, as the vanilla
        # robbery table bands by wealth; the greeting of each band says its own price, pay or decline stays
        tiers = [(price, price)] + [(int(b), int(round(b * float(O["band_share"])))) for b in sorted(O["bands"])
                                    if int(round(b * float(O["band_share"]))) > price]
        if len(tiers) * 10 > OFFER_BLOCK:
            raise RuntimeError("base_raids: too many pact bands for one block")
        scripts = []
        for i, (lo, cost) in enumerate(tiers):
            o = at + 10 * i
            fmt = {"name": g, "n": cost, "days": days}
            greet = child(dlg, line(o + 1, T_ME, T["greet"].format(**fmt)))
            dcond(greet, DC_PLAYERMONEY, CE_MORE_THAN, T_ME, lo - 1)
            if i + 1 < len(tiers):
                dcond(greet, DC_PLAYERMONEY, CE_LESS_THAN, T_ME, tiers[i + 1][0])
            script = f"{base + o + 6}-{s.mb.filename}"
            if script in M or script in s.mb.items:
                raise RuntimeError(f"base_raids: sid {script} is taken")
            fn = payscript.write("pact", key, cost)
            s.mb.items[script] = kmod.Item(LUA_SCRIPT_TYPE, 0, f"KMM pact script ({key} {cost})", script, kmod.CHANGE_NEW | (1 << 4),
                                           {"file": FilePath(O["script_dir"] + fn), "description": "KMM_Conductor: the pact was paid (KMM_Conductor.pay_script)"})
            scripts.append((fn, script))
            pay = child(greet, line(o + 2, T_TARGET, T["pay"].format(**fmt)))
            dcond(pay, DC_PLAYERMONEY, CE_MORE_THAN, T_ME, cost - 1)
            pay.refs.setdefault("effects", []).append(Ref(take.sid, cost, 0, 0))
            pay.refs.setdefault("run lua script", []).append(Ref(script, 0, 0, 0))
            child(pay, line(o + 3, T_ME, T["ack"].format(**fmt)))
            no = child(greet, line(o + 4, T_TARGET, T["decline"].format(**fmt)))
            child(no, line(o + 5, T_ME, T["decline_ack"].format(**fmt)))
        E = O.get("enemy") or {}
        if E.get("enabled"):   # R4: the same leaders offer an enemy a pact at a higher flat price
            ecost = price * int(E["price_mult"])
            fmt = {"name": g, "n": ecost, "days": days}
            ET = E["text"]
            eb = int(E["sid_base"]) + j * 10

            def enew(o, tname, name, **kw):
                k = f"{eb + o}-{s.mb.filename}"
                if k in M or k in s.mb.items:
                    raise RuntimeError(f"base_raids: sid {k} is taken")
                return s.new(tname, name, sid=k, **kw)

            def eline(o, speaker, text):
                return enew(o, "DIALOGUE_LINE", "DIALOGUE_LINE", values={"chance permanent": F32(100.0), "chance temporary": F32(100.0),
                            "repetition limit": 0, "score bonus": 0, "speaker": speaker, "target is type": 0, "text0": text})
            edlg = enew(0, "DIALOGUE", f"KMM pact offer to an enemy: {g}", values={
                "for enemies": True, "locked": False, "monologue": False, "one at a time": False, "chance permanent": F32(100.0),
                "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "target is type": 0, "tag": "KMM_Pact"})
            dcond(edlg, DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)
            dcond(edlg, DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1)
            dcond(edlg, DC_IS_ENEMY, CE_EQUALS, T_TARGET, 1)
            greet = child(edlg, eline(1, T_ME, ET["greet"].format(**fmt)))
            escript = f"{eb + 6}-{s.mb.filename}"
            if escript in M or escript in s.mb.items:
                raise RuntimeError(f"base_raids: sid {escript} is taken")
            efn = payscript.write("pact", key, ecost)
            s.mb.items[escript] = kmod.Item(LUA_SCRIPT_TYPE, 0, f"KMM pact script ({key} {ecost})", escript, kmod.CHANGE_NEW | (1 << 4),
                                            {"file": FilePath(O["script_dir"] + efn), "description": "KMM_Conductor: the pact was paid (KMM_Conductor.pay_script)"})
            pay = child(greet, eline(2, T_TARGET, ET["pay"].format(**fmt)))
            dcond(pay, DC_PLAYERMONEY, CE_MORE_THAN, T_ME, ecost - 1)
            pay.refs.setdefault("effects", []).append(Ref(take.sid, ecost, 0, 0))
            pay.refs.setdefault("run lua script", []).append(Ref(escript, 0, 0, 0))
            child(pay, eline(3, T_ME, ET["ack"].format(**fmt)))
            no = child(greet, eline(4, T_TARGET, ET["decline"].format(**fmt)))
            child(no, eline(5, T_ME, ET["decline_ack"].format(**fmt)))
            for x in leaders:
                s.add_refs(x, "dialogue", [Ref(edlg.sid, 0, 0, 0)])
            row.update({"enemy_dialogue": edlg.sid, "enemy_price": ecost})
            s.report["base_raids_offers_enemy"] += 1
        for x in leaders:
            s.add_refs(x, "dialogue", [Ref(dlg.sid, 0, 0, 0)])
        row.update({"dialogue": dlg.sid, "script": scripts[0][1], "script_file": scripts[0][0], "leaders": leaders, "tiers": [list(x) for x in tiers]})
        s.report["base_raids_offers"] += 1
        s.report["base_raids_offer_leaders"] += len(leaders)


def land_audit(ctx, s, LA, items, reach, fac_of, rep):
    """BP12-BP16 / ADR 0016 answers 1-3, read in the merged data, nothing doubled. The place decides whom a base defends against: the engine
    measures a territorial campaign's range near/far from the starting faction's own towns, so an ordinary raid reaches a base only from
    the land around its faction's towns (counter land_raids). Every campaign wider than land.max_far is an event revenge or rescue (a
    world state gates it); one that is not (land_wide_ungated) has its range far cut to max_far. A gang's raids wait for its chief
    (gang_fates: free, not gone; a successor copy: led): counted as gang_raids_gated of gang_raids. Outcome (goods, prisoners, return of the
    beaten) lives in the vanilla phase packages and victory/loss triggers, which no stream here or in gang_fates edits."""
    if not LA.get("enabled"):
        return
    M = ctx.M
    far_max = float(LA["max_far"])
    gangs = {g["faction"] for g in json.load(open(GANG_FATES, encoding="utf-8")).get("gangs") or []}
    for c, it in sorted(items.items()):
        if it.type_name != "FACTION_CAMPAIGN" or not it.values.get("is hostile") or reach.get(c) != "territorial":
            continue
        cur = s.mb.items.get(c) or it
        far = float(it.values.get("range far") or 0)
        if far <= far_max:
            rep("land_raids")
        elif _live(it, "world state") or any(M[x].type_name == "WORLD_EVENT_STATE" for x in [r.target for r in _live(cur, "world state")] if x in M):
            rep("land_wide_event")
        else:
            rep("land_wide_ungated")
            s.change(c, values={"range far": F32(far_max)})
        if gangs & set(fac_of.get(c, ())):
            rep("gang_raids")
            if any((M.get(r.target) or s.mb.items.get(r.target)) is not None
                   and ((M.get(r.target) or s.mb.items.get(r.target)).name or "").startswith("KMM gang fate:")
                   for r in _live(cur, "world state")):
                rep("gang_raids_gated")


def world_items(ctx):
    return {k: v for k, v in ctx.M.items() if v is not None and ctx.in_game(k) and k not in ctx.ghost}


def vanilla_pay(ctx, s, VP, rep):
    """E11 item 20: a vanilla paying line of a faction collector (the tax men, the Dust demands, the gang extortions) gets our pay script
    ("run lua script" on the line, as the pact and the turf toll lines do), so the cats reach KC.PAY.credit: the faction's wealth grows and a
    payment of pause_min_cats or more arms the shared pause. A line counts when its effects hold a DA_TAKE_MONEY action; the sums are
    those of the line. Scripts are shared by (faction, cats); fixed sids sid_base..sid_base+max-1."""
    M = ctx.M
    base, cap = int(VP["sid_base"]), int(VP["max_scripts"])
    made, seen = {}, set()
    for x in VP["dialogues"]:
        d, fid = M.get(x["dialogue"]), x["faction"]
        if d is None or d.type_name != "DIALOGUE" or fid not in M or M[fid].type_name != "FACTION":
            rep("vanpay_missing")
            continue
        stack = [r.target for r in _live(d, "lines")]
        while stack:
            k = stack.pop()
            it = M.get(k)
            if it is None or k in seen or it.type_name != "DIALOGUE_LINE":
                continue
            seen.add(k)
            stack.extend(r.target for r in _live(it, "lines"))
            for e in _live(it, "effects"):
                a = M.get(e.target)
                if a is None or a.type_name != "DIALOG_ACTION" or a.values.get("action name") != DA_TAKE_MONEY or int(e.v0) <= 0:
                    continue
                key = (fid, int(e.v0))
                if key not in made:
                    if len(made) >= cap:
                        raise RuntimeError("base_raids: vanilla pay scripts over max_scripts")
                    sid = f"{base + len(made)}-{s.mb.filename}"
                    if sid in M or sid in s.mb.items:
                        raise RuntimeError(f"base_raids: sid {sid} is taken")
                    payscript.item(s, sid, "faction", fid, key[1])
                    made[key] = sid
                    rep("vanpay_scripts")
                s.add_refs(k, "run lua script", [Ref(made[key], 0, 0, 0)])
                rep("vanpay_lines")
                break
    return len(seen)


def apply(ctx, s, syn, R=None, out=OUT):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        if out:
            write_json(out, {"_doc": "tools/streams/base_raids.py: switched off (rules/base_raids.json)", "enabled": False})
        return None
    import fix
    M = ctx.M
    base = int(R["sid_base"])

    def rep(key, n=1):
        s.report[f"base_raids_{key}"] += n

    items = world_items(ctx)
    reach = fix.campaign_reach(items)
    fac_of = collections.defaultdict(list)
    for f in ctx.all("FACTION"):
        if f.sid in items:
            for r in _live(f, "campaigns"):
                fac_of[r.target].append(f.sid)
    data = {"_doc": "tools/streams/base_raids.py from rules/base_raids.json", "enabled": True, "pact": [], "hunger": []}
    L = living._Ctx(ctx, s, syn)

    def new(tname, name, at, **kw):
        k = f"{base + at}-{s.mb.filename}"
        if k in M or k in s.mb.items:
            raise RuntimeError(f"base_raids: sid {k} is taken")
        return s.new(tname, name, sid=k, **kw)

    RL = R.get("relink") or {}
    if RL.get("enabled"):
        done = 0
        for x in RL["links"]:
            c, f = M.get(x["campaign"]), M.get(x["faction"])
            if (c is None or c.type_name != "FACTION_CAMPAIGN" or f is None or f.type_name != "FACTION"
                    or x["campaign"] not in items or x["faction"] not in items):
                rep("relink_missing")
                continue
            if reach.get(x["campaign"]) is not None or fac_of.get(x["campaign"]):
                rep("relink_already_started")
                continue
            if done >= int(RL["max"]):
                raise RuntimeError("base_raids: relink over max")
            s.add_refs(x["faction"], "campaigns", [Ref(x["campaign"], 0, 0, 0)])
            fac_of[x["campaign"]].append(x["faction"])
            reach[x["campaign"]] = "territorial" if c.values.get("territorial triggers") else "relinked"
            done += 1
            rep("relinked")
    PA = R.get("pact") or {}
    if PA.get("enabled"):
        total = 0
        # one owner of the peace payment: a vanilla tax/tribute/prayer visit is paid to its collector, never gated by the pact
        vis = re.compile(PA["vanilla_visit_names"], re.I) if PA.get("vanilla_visit_names") else None
        for j, (key, g) in enumerate(sorted(PA["factions"].items())):
            if g["faction"] not in items or M[g["faction"]].type_name != "FACTION":
                rep("pact_faction_missing")
                continue
            st = new("WORLD_EVENT_STATE", f"KMM pact: {g['name']}", 800 + j, values={"notes": SY.MARK},
                     refs=living._never(L, g["faction"]))
            camps = sorted(c for c, fl in fac_of.items() if g["faction"] in fl and c in items
                           and items[c].type_name == "FACTION_CAMPAIGN" and items[c].values.get("is hostile")
                           and items[c].values.get("territorial triggers") and reach.get(c) == "territorial"
                           and not (vis and vis.search(items[c].name or "")))
            for c in camps:
                s.add_refs(c, "world state", [Ref(st.sid, 0, 0, 0)])
            total += len(camps)
            data["pact"].append({"key": key, "faction": g["faction"], "name": g["name"], "state": st.sid, "campaigns": len(camps)})
            rep("pact_states")
        if total > int(PA["max_campaigns"]):
            raise RuntimeError(f"base_raids: pact gates {total} campaigns, over {PA['max_campaigns']}")
        rep("pact_campaigns", total)
        if (PA.get("offer") or {}).get("enabled"):
            pact_offer(ctx, s, PA, data["pact"])
    LD = R.get("ladder") or {}
    if LD.get("enabled"):   # ADR 0016 item 20: the shared pause after a payment (runtime reader KC.PACT.held)
        data["ladder"] = {"enabled": True, "pause_days": int(LD["pause_days"]), "pause_min_cats": int(LD.get("pause_min_cats", 0))}
        rep("ladder_pause_days", int(LD["pause_days"]))
    VP = R.get("vanilla_pay") or {}
    if VP.get("enabled"):
        vanilla_pay(ctx, s, VP, rep)
    by_region, by_faction = town_regions(ctx)
    HU = R.get("hunger") or {}
    if HU.get("enabled"):
        where = frontline.biomes(L)
        src = HU["squad"]
        if src not in M or M[src].type_name != "SQUAD_TEMPLATE" or HU["faction"] not in M:
            raise RuntimeError("base_raids: hunger squad or faction missing")
        added = collections.Counter()
        for i, x in enumerate(HU["regions"]):
            name, w = x["region"], int(x["weight"])
            towns = by_region.get(name, [])
            if name not in where or len(towns) < int(HU["min_towns"]) or any(k in t.lower() for t in towns for k in FARM_WORDS):
                rep("hunger_region_skipped")
                continue
            st = new("WORLD_EVENT_STATE", f"KMM hunger: {name}", i * 10, values={"notes": SY.MARK}, refs=living._never(L, HU["faction"]))
            q = new("SQUAD_TEMPLATE", f"Starving bandit mob ({name})", i * 10 + 1, template=src)
            q.refs["world state"] = [r for r in _live(M[src], "world state")] + [Ref(st.sid, 1, 0, 0)]
            s.add_refs(where[name][0], "homeless spawns", [Ref(q.sid, w, 0, 0)])
            added[name] += w
            if added[name] > int(where[name][1] * float(HU["cap"])):
                raise RuntimeError(f"base_raids: hunger {name}: weight {added[name]} over the cap of {where[name][1]}")
            data["hunger"].append({"region": name, "state": st.sid, "squad": q.sid, "weight": w})
            rep("hunger_regions")
    land_audit(ctx, s, R.get("land") or {}, items, reach, fac_of, rep)
    per = collections.defaultdict(lambda: [0, 0, 0])
    for c, fl in fac_of.items():
        if c in items and items[c].type_name == "FACTION_CAMPAIGN" and items[c].values.get("is hostile"):
            for f in fl:
                per[f][0] += 1
                per[f][1] += 1 if reach.get(c) else 0
                per[f][2] += 1 if reach.get(c) == "territorial" else 0
    for f, (n, started, terr) in sorted(per.items()):
        s.report[f"base_raids_reach:{M[f].name} [{f}] hostile {n}, started {started}, territorial {terr}, "
                 f"towns in {','.join(sorted(by_faction.get(f, ()))) or 'none'}"] = 1
    if out:
        write_json(out, data, ensure_ascii=False, indent=1, sort_keys=True)
    return data
