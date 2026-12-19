"""D RELICS stream: WH factions and squads in the world - remnants of the Imperium (a faction + patrols in dangerous zones), an orc warband.
Equipment tiers, tier clones and T0 items moved to WARDROBE (DECISIONS 2026-11-11): it gives characters their equipment.
Ownership: BIOME_GROUP, military/WH SQUAD_TEMPLATE, WEAPON/ARMOUR/CROSSBOW/WEAPON_MANUFACTURER (fields of the items themselves)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
from kmod import F32, Ref, DELETED_REF, CHANGE_NEW


def build(ctx, s, rules):
    # --- remnants of the Imperium ------------------------------------------------------------
    ir = rules["imperial_remnants"]
    tmpl = ctx.find(*ir["faction_template"])
    fac = s.new("FACTION", ir["faction_name"], template=tmpl.sid, values={
        "fundamental type": 2, "trustworthy": F32(30.0), "run away ratio of squad size": F32(0.2),
        "run away ratio relative to enemy": F32(0.4), "heals strangers": True, "anti slavery": True})
    fac.refs = {k: v for k, v in fac.refs.items() if k in ("races", "personality", "color", "dialog default")}
    fac.refs["relations"] = [Ref(ctx.find(t, n).sid, val, 0, 0) for t, n, val in ir["hostile"] + ir["friendly"]]
    s.report["relations_own"] = len(fac.refs["relations"])
    patrol_ai = [Ref(ctx.find(*a).sid) for a in ir["patrol_ai"]]
    squad_tmpl = ctx.find("SQUAD_TEMPLATE", "TC Shek Warrior Patrol")
    for sq in ir["squads"]:
        leader = ctx.find(*sq["leader"])
        q = s.new("SQUAD_TEMPLATE", sq["name"], template=squad_tmpl.sid)
        q.refs = {"AI packages": list(patrol_ai), "faction": [Ref(fac.sid)], "leader": [Ref(leader.sid, 1, 0, 0)]}
        for t, n, sid, lo, hi in sq["members"]:
            q.refs["squad"] = [Ref(ctx.find(t, n, sid).sid, lo, hi, 0)]
        for biome, w in ir["spawns"]:
            s.add_refs(ctx.find("BIOME_GROUP", biome).sid, "homeless spawns", [Ref(q.sid, w, 0, 0)])
            s.report["spawn_entries"] += 1
        fac.refs.setdefault("squads", []).append(Ref(q.sid))
        s.report["squads_new"] += 1

    # --- orc warband ---------------------------------------------------------------
    gw = rules["greenskin_warband"]
    gfac = ctx.find(*gw["faction"])
    ai_src = ctx.find(*gw["ai_from_squad"])
    q = s.new("SQUAD_TEMPLATE", gw["name"], template=ai_src.sid)
    q.refs = {k: v for k, v in q.refs.items() if k in ("AI packages", "dialog leader", "dialog squad")}
    q.refs["faction"] = [Ref(gfac.sid)]
    q.refs["leader"] = [Ref(ctx.find(*gw["leader"]).sid, 1, 0, 0)]
    (t1, n1, _, a1, b1), (t2, n2, _, a2, b2) = gw["members"]
    q.refs["squad"] = [Ref(ctx.find(t1, n1).sid, a1, b1, 0)]
    q.refs["squad2"] = [Ref(ctx.find(t2, n2).sid, a2, b2, 0)]
    for biome, w in gw["spawns"]:
        s.add_refs(ctx.find("BIOME_GROUP", biome).sid, "homeless spawns", [Ref(q.sid, w, 0, 0)])
        s.report["spawn_entries"] += 1
    s.add_refs(gfac.sid, "squads", [Ref(q.sid)])
    s.report["squads_new"] += 1

    # --- ARMS (2026-11-13): gear mathematics. Normalisation of the values of existing catalog ARMOUR/WEAPON (tools/arms_audit.py:plan) ---------
    AR = rules.get("arms") or {}
    if AR.get("enabled"):
        import sys as _sys2
        _sys2.path.insert(0, (KMM_ROOT + "/tools"))
        import arms_audit as _aa
        P = _aa.plan(ctx, AR)
        # item_scale (playtest 2026-11-13: "weaken the Crown of the Emperor 2 times"): on top of ARMS the item effect × scale -
        # multipliers 1+(m-1)·k, resistances let through 1/k times more damage, integer bonuses ×k
        SC = {k: v for k, v in (AR.get("item_scale") or {}).items() if not k.startswith("_")}

        def _scaled(sid, ch):
            sp = SC.get(sid)
            if not sp or sid not in ctx.M:
                return ch, {}
            it, k_, out, typ = ctx.M[sid], float(sp["scale"]), dict(ch), {}
            for key, x in it.values.items():
                cur = out.get(key, x)
                if isinstance(cur, bool) or not isinstance(cur, (int, float)):
                    continue
                if key in sp["mult_fields"] and cur > 1:
                    out[key] = round(1 + (cur - 1) * k_, 3)
                elif key in sp["resist_fields"] and 0 < cur < 1:
                    out[key] = round(max(0.0, 1 - (1 - cur) / k_), 3)
                elif key in sp["int_fields"] and cur > 0:
                    out[key] = int(round(cur * k_))
                else:
                    continue
                typ[key] = isinstance(x, int)
            s.report["arms_item_scaled"] += 1
            return out, typ

        for sid_ in [k for k in SC if k not in P["plan"]]:
            P["plan"][sid_] = {"ch": {}, "info": {"relic": True}}
        # item_set (T-016, playtest 26.11): a mod item made as a copy of a vanilla piece with its costs cut gets the vanilla values back
        SET = {k: {f: x for f, x in v.items() if not f.startswith("_")} for k, v in (AR.get("item_set") or {}).items() if not k.startswith("_")}
        for sid_ in [k for k in SET if k not in P["plan"]]:
            if sid_ not in ctx.M:
                raise KeyError(f"arms item_set: {sid_} not in the world")
            P["plan"][sid_] = {"ch": {}, "info": {}}
        for sid_, v_ in P["plan"].items():
            ch_, typ_ = _scaled(sid_, v_["ch"])
            if sid_ in SET:
                ch_ = dict(ch_, **SET[sid_])
                typ_ = dict(typ_, **{f: isinstance(x, int) for f, x in SET[sid_].items()})
                s.report["arms_item_set"] += 1
            cap_ = (SC.get(sid_) or {}).get("caps") or {}
            if cap_.get("enabled") and sid_ in ctx.M:
                over_ = {k: x for k, x in cap_["max"].items() if ch_.get(k, ctx.M[sid_].values.get(k, 0)) > x + 1e-6}
                ch_ = dict(ch_, **over_)
                typ_ = dict(typ_, **{k: isinstance(ctx.M[sid_].values.get(k), int) for k in over_})
                s.report["arms_item_capped_fields"] += len(over_)
            if not ch_:
                continue
            fl = {k: (int(x) if typ_.get(k) or (k not in typ_ and k in AR["int_fields"]) else F32(x)) for k, x in ch_.items()}
            s.change(sid_, values=fl)
            s.report["arms_items_changed"] += 1
            s.report["arms_relic_uplift" if v_["info"]["relic"] else "arms_outlier_clamped"] += 1
        # bearers of power armour and relics: roaming squads only in dangerous edge biomes (lore_hard power_armor + relic factions of the conductor)
        import json as _j2
        _w = _kp.expand_root(_j2.load(open((KMM_ROOT + "/rules/streams/wardrobe.json"), encoding="utf-8")))
        _c = __import__("conductor_data").load()
        rnames = set(_w["context"]["lore_hard"]["power_armor"]["factions"]) | {f_["name"] for f_ in _c["factions"].values() if f_.get("relic")} | set(AR["relic_faction_extra"])
        rf = {f_.sid for f_ in ctx.all("FACTION") if f_.name in rnames} | {fac.sid}
        allow_b = set(AR["relic_biomes"])
        moved = {}
        for bg in ctx.all("BIOME_GROUP"):
            if bg.name in allow_b:
                continue
            dele = []
            for r in bg.refs.get("homeless spawns", []):
                sq = ctx.M.get(r.target)
                if sq is None or sq.type_name != "SQUAD_TEMPLATE" or not (0 < r.v0 < 2147483647) or not sq.refs.get("faction"):
                    continue
                if sq.refs["faction"][0].target in rf:
                    dele.append(r.target)
                    moved[r.target] = moved.get(r.target, 0) + r.v0
            if dele:
                s.change(bg.sid, del_refs={"homeless spawns": dele})
                s.report["arms_relic_spawns_removed"] += len(dele)
        edge = [bg for bg in ctx.all("BIOME_GROUP") if bg.name in allow_b]
        for sq_sid, w_ in moved.items():
            nw_ = max(1, int(round(w_ * AR["relic_spawn_move_frac"] / max(1, len(edge)))))
            for bg in edge:
                if any(r.target == sq_sid for r in bg.refs.get("homeless spawns", [])):
                    continue
                s.add_refs(bg.sid, "homeless spawns", [Ref(sq_sid, nw_, 0, 0)])
                s.report["arms_relic_spawns_added"] += 1

    # --- FIREARMS GRIMDARK: boost underpowered black-powder / shoddy firearms so unarmored targets drop fast ---
    FG = rules.get("firearms_grimdark") or {}
    if FG.get("enabled"):
        fg_mods = set(FG.get("mods", []))
        dmult = float(FG.get("damage_mult", 1.35))
        b0_min = float(FG.get("bleed_floor", 1.5))
        b1_min = float(FG.get("bleed_floor_hi", 2.0))
        dmg_fields = ("pierce damage min 0", "pierce damage max 0", "pierce damage min 1", "pierce damage max 1")
        for it in ctx.all("CROSSBOW"):
            if ctx.origin.get(it.sid) not in fg_mods or not ctx.in_game(it.sid):
                continue
            upd = {}
            for fld in dmg_fields:
                v = it.values.get(fld)
                if isinstance(v, (int, float)) and v > 0:
                    upd[fld] = F32(round(float(v) * dmult, 1))
            b0 = it.values.get("bleed mult")
            if isinstance(b0, (int, float)) and b0 < b0_min:
                upd["bleed mult"] = F32(b0_min)
            b1 = it.values.get("bleed mult 1")
            if isinstance(b1, (int, float)) and b1 < b1_min:
                upd["bleed mult 1"] = F32(b1_min)
            if upd:
                s.change(it.sid, values=upd)
                s.report["firearms_grimdark_tuned"] += 1

    # --- origin budget: share of WH-faction NPCs in biome spawns ≤ target (rules/budget.json) ---------------------
    import json
    # --- crystal beetles: rare and only in suitable places (rules crystal_spawns) ---
    import re as _re
    CS = rules.get("crystal_spawns") or {}
    if CS:
        crx = _re.compile(CS["name_rx"], _re.I)
        crys = {i.sid for t in ("SQUAD_TEMPLATE", "TOWN") for i in ctx.all(t) if crx.search(i.name or "")}
        allow = set(CS["allow_biomes"])
        for bg in ctx.all("BIOME_GROUP"):
            dele, upd = {}, {}
            for cat, key in (("nests", "nests"), ("homeless spawns", "homeless")):
                for r in bg.refs.get(cat, []):
                    if r.target not in crys:
                        continue
                    if bg.name not in allow:
                        dele.setdefault(cat, []).append(r.target)
                    else:
                        w = max(1, min(CS[key]["cap"], round(r.v0 * CS[key]["factor"])))
                        if w != r.v0:
                            upd.setdefault(cat, []).append(Ref(r.target, w, r.v1, r.v2))
            if dele or upd:
                s.change(bg.sid, set_refs=upd, del_refs=dele)
                s.report["crystal_spawn_removed"] += sum(map(len, dele.values()))
                s.report["crystal_spawn_reduced"] += sum(map(len, upd.values()))
    # --- mod spawn skews (audit_classes D, 2026-11-13): HTDEnforcers 2000 at a median of 2 in Deadlands and the like.
    SK = rules.get("spawn_skew") or {}
    if SK:
        import statistics as _st
        van = set(SK.get("vanilla_mods", []))
        skip_rx = _re.compile(SK.get("skip_name_rx", "^$"), _re.I)
        done = {(sid, r.target) for sid, it in s.mb.items.items() if getattr(it, "type_name", "") == "BIOME_GROUP"
                for rs in it.refs.values() for r in rs}
        for bg in ctx.all("BIOME_GROUP"):
            upd = {}
            for cat in ("nests", "homeless spawns"):
                ws = [r for r in bg.refs.get(cat, []) if 0 < r.v0 < 2147483647]
                if len(ws) < 4:
                    continue
                med = _st.median(r.v0 for r in ws)
                for r in ws:
                    t = ctx.M.get(r.target)
                    if t is None or ctx.origin.get(r.target) in van or skip_rx.search(t.name or "") or (bg.sid, r.target) in done:
                        continue
                    if r.v0 >= SK["min_weight"] and r.v0 > SK["ratio"] * med:
                        nv = max(SK["floor"], int(round(SK["cap_x_median"] * med)))
                        upd.setdefault(cat, []).append(Ref(r.target, nv, r.v1, r.v2))
                        s.report["spawn_skew_capped"] += 1
            if upd:
                s.change(bg.sid, set_refs=upd)
    # --- faction proportions by biome (BALANCE, rules faction_balance): archetype structure - to vanilla ± tol ---------------
    FB = rules.get("faction_balance") or {}
    fb_ref = {}   # (biome sid, cat) -> reference of archetype shares (as a safeguard for rival_danger below)
    if FB.get("enabled"):
        import collections as _co
        import statistics as _st
        import json as _js
        import sys as _sys
        _sys.path.insert(0, (KMM_ROOT + r"\tools"))
        import balance_lib as _bl
        import kmod as _km
        wr = _js.load(open((KMM_ROOT + r"\rules\streams\behavior.json"), encoding="utf-8"))["world_relations"]
        vmods = set(FB["vanilla_mods"])
        Mv = {}
        for _n, _m, _ in ctx.layers:
            if _n in vmods:
                _km.apply(Mv, _m)
        fc_f, uc_f, fc_v, uc_v = {}, {}, {}, {}
        skip_rx = _re.compile(FB["skip_name_rx"], _re.I)
        skip_arch = set(FB["skip_archetypes"])
        tol, floor = FB["tol"], FB["floor"]

        def live(src, own, cat):
            rm = {r.target: r for r in src.refs.get(cat, [])} if src is not None else {}
            for r in (own.refs.get(cat, []) if own else []):
                rm[r.target] = r
            return [r for r in rm.values() if 0 < r.v0 < 2147483647 and (r.v1, r.v2) != (2147483647, 2147483647)]

        def shares(rs, M_, fc, uc, wmap=None):
            acc = _co.Counter()
            for r in rs:
                for a, sz in _bl.entry_units(M_, r.target, wr, fc, uc):
                    acc[a] += (wmap[r.target] if wmap else r.v0) * sz
            tot = sum(acc.values()) or 1
            return {a: v / tot for a, v in acc.items()}

        world_ref = {}
        for cat in ("nests", "homeless spawns"):
            acc = _co.Counter()
            for b in Mv.values():
                if b.type_name == "BIOME_GROUP":
                    for a, sh in shares(live(b, None, cat), Mv, fc_v, uc_v).items():
                        acc[a] += sh
            tt = sum(acc.values()) or 1
            world_ref[cat] = {a: v / tt for a, v in acc.items()}
        for bg in ctx.all("BIOME_GROUP"):
            for cat in ("nests", "homeless spawns"):
                own = s.mb.items.get(bg.sid)
                rs = live(bg, own, cat)
                if len(rs) < 2:
                    continue
                vb = Mv.get(bg.sid)
                n_van = len(live(vb, None, cat))
                sparse = n_van < FB["sparse_min"]
                if sparse and cat == "nests":
                    continue
                ref = world_ref[cat] if sparse else shares(live(vb, None, cat), Mv, fc_v, uc_v)
                fb_ref[bg.sid, cat] = ref
                ent = []   # archetype of the scaled record (added by mods to this biome, not an event, not KMM) or None
                van_t = {x.target: x.v0 for x in live(vb, None, cat)}   # vanilla weights of the record in this biome
                for r in rs:
                    t_ = ctx.M.get(r.target)
                    org = ctx.origin.get(r.target, "KMM")
                    if t_ is None or (r.target in van_t and r.v0 <= van_t[r.target]) or str(org).startswith("KMM") or skip_rx.search(t_.name or ""):
                        ent.append(None)
                        continue
                    dom = _co.Counter()
                    for a, sz in _bl.entry_units(ctx.M, r.target, wr, fc_f, uc_f):
                        dom[a] += sz
                    ent.append(dom.most_common(1)[0][0] if dom else None)
                def nw(r, k):   # new weight; a vanilla record inflated by a mod - not below the vanilla weight and not above the current one
                    v = max(1, int(round(r.v0 * k)))
                    if r.target in van_t:
                        v = min(r.v0, max(van_t[r.target], v))
                    return v
                K = _co.defaultdict(lambda: 1.0)
                kmax = FB.get("max_factor", 2.5)
                for _ in range(80):
                    wmap = {r.target: (nw(r, K[ent[i]]) if ent[i] and ent[i] not in skip_arch else r.v0) for i, r in enumerate(rs)}
                    sh = shares(rs, ctx.M, fc_f, uc_f, wmap)
                    moved = False
                    for a in set(e for e in ent if e and e not in skip_arch):
                        cap = max(ref.get(a, 0.0) * (1 + tol), floor)
                        low = ref.get(a, 0.0) * (1 - tol)
                        cur = sh.get(a, 0.0)
                        if cur > cap and K[a] > FB["min_factor"] + 1e-9:
                            K[a] = max(FB["min_factor"], K[a] * max(0.6, (cap * FB["aim"] / cur) ** 0.7))
                            moved = True
                        elif low > 0.05 and cur < low and K[a] < kmax - 1e-9:
                            K[a] = min(kmax, K[a] * min(1.5, (ref[a] / max(cur, 1e-6)) ** 0.5))
                            moved = True
                    if not moved:
                        break
                fresh, n_upd = [], 0
                mine = {x.target: x for x in (own.refs.get(cat, []) if own else [])}
                med = _st.median(r.v0 for r in rs)
                for i, r in enumerate(rs):
                    if ent[i] and ent[i] not in skip_arch and K[ent[i]] != 1.0:
                        nv = nw(r, K[ent[i]])
                        if nv > r.v0:
                            nv = min(nv, max(r.v0, int(3 * med)))
                        if nv != r.v0:
                            n_upd += 1
                            if r.target in mine:
                                mine[r.target].v0 = nv
                            else:
                                fresh.append(Ref(r.target, nv, r.v1, r.v2))
                if fresh:
                    s.change(bg.sid, set_refs={cat: fresh})
                if n_upd:
                    s.report["balance_entries_scaled"] += n_upd
                    s.report["balance_slots_changed"] += 1
                    for a in K:
                        if K[a] < 1.0:
                            s.report["balance_scaled_arch:" + a] += 1
                        elif K[a] > 1.0:
                            s.report["balance_raised_arch:" + a] += 1
    # --- RIVALS by danger (R5): weights of fortune seekers (fix.json rivals) by tier × biome danger; up to the WH budget (it cuts after) ---
    RD = rules.get("rival_danger") or {}
    if RD.get("enabled"):
        _rival_danger(ctx, s, RD, set((rules.get("arms") or {}).get("relic_biomes", [])), fb_ref,
                      dict(shares=shares, fc=fc_f, uc=uc_f, Mv=Mv, tol=tol, floor=floor) if FB.get("enabled") else None,
                      FB.get("vanilla_mods", []))
    # --- K5 wild ecology: older beasts and a milder second season far from walls (data only)
    _wild_ecology(ctx, s, rules.get("wild_ecology") or {})
    # --- T-003 HUNTERS (P1, the hunted world): hunter squads take a fixed share of the humanoid road spawns; before the WH budget ---
    _hunters(ctx, s, rules.get("hunters") or {})
    import sys
    sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
    import budget
    target = budget.RULES["share_max"] * 0.92
    whf = budget.wh_factions(ctx) | {fac.sid}
    new_sq = {it.sid: it for it in s.mb.items.values() if it.type_name == "SQUAD_TEMPLATE"}
    entries = []   # (biome_sid, ref, weight*size, wh?)
    for b in ctx.all("BIOME_GROUP"):
        own = s.mb.items.get(b.sid)
        rm = {r.target: r for r in b.refs.get("homeless spawns", [])}   # final weights: edits of this stream over the originals
        for r in (own.refs.get("homeless spawns", []) if own else []):
            rm[r.target] = r
        refs = list(rm.values())
        for r in refs:
            sq = ctx.M.get(r.target) or new_sq.get(r.target)
            if sq is None or (r.v0, r.v1, r.v2) == (2147483647,) * 3:
                continue
            is_wh = bool(sq.refs.get("faction")) and sq.refs["faction"][0].target in whf
            entries.append((b.sid, r, max(0, r.v0) * budget.squad_size(sq), is_wh))
    wh = sum(e[2] for e in entries if e[3])
    non = sum(e[2] for e in entries if not e[3])
    s.report["spawn_share_before"] = round(wh / max(1, wh + non), 4)
    if wh and wh / (wh + non) > target:
        f = target * non / ((1 - target) * wh)
        for bsid, r, _, is_wh in entries:
            if not is_wh or r.v0 <= 1:
                continue
            nv = max(1, int(round(r.v0 * f)))
            if nv == r.v0:
                continue
            own = s.mb.items.get(bsid)
            mine = own is not None and any(x is r for x in own.refs.get("homeless spawns", []))
            if mine:
                r.v0 = nv
            else:
                s.change(bsid, set_refs={"homeless spawns": [Ref(r.target, nv, r.v1, r.v2)]})
            s.report["spawn_weights_trimmed"] += 1
    # --- S1 ECHO OF THE FALLEN (2026-11-15): glowing soul bodies (Soul World, faction Soulbodies) - not a random biome spawn but an echo of battle:
    # weights of their records in biome spawns x weight_mult (last pass, on top of balance and budget).
    _soul_echo(ctx, s, rules.get("soul_echo") or {})
    # --- A1 SPACE MARINE ORDERS (2026-11-15): Mark-X camps removed, the orders are factions with a hierarchy and roaming squads in their own dangerous region.
    # Last pass: order weights touch neither balance nor the WH budget (their mass is small, report astartes_*).
    _astartes_chapters(ctx, s, rules.get("astartes_chapters") or {})
    # --- EXPEDITIONS (2026-11-17): strong parties of the big factions in the relic regions. Must stay the last pass (new records at the end).
    _expeditions(ctx, s, rules.get("expeditions") or {})
    # Keep targeted biome spawn weights after every relics balancing pass.
    for x in rules.get("spawn_ref_weights", {}).get("items", []):
        parent, cat, target = x["parent"], x["cat"], x["target"]
        if parent not in ctx.M:
            raise KeyError(f"relics spawn_ref_weights: missing parent {parent}")
        cur = [r for r in ctx.M[parent].refs.get(cat, []) if r.target == target]
        if not cur:
            raise KeyError(f"relics spawn_ref_weights: {parent} has no {cat} -> {target}")
        s.change(parent, set_refs={cat: [Ref(target, int(x["v0"]), cur[0].v1, cur[0].v2)]})
        s.report["spawn_ref_weights_set"] += 1


def _astartes_chapters(ctx, s, AC):
    """A1 (docs/LORE_ASTARTES.md). Only vanilla data levers: TOWN.REMOVED, BIOME_GROUP.homeless spawns, FACTION (a clone of a template
    with relations), CHARACTER (clones of order armour bearers), SQUAD_TEMPLATE (roaming squads with a vanilla patrol AI package).
    Existing records: only REMOVED on camps and removal of spawn records; everything else - new records."""
    import kmod as _km
    if not AC.get("enabled"):
        return
    M = ctx.M
    DEL = _km.DELETED_REF
    live = lambda r: (r.v0, r.v1, r.v2) != DEL  # noqa: E731

    # 1. space marine camps: the vanilla REMOVED flag (reversible)
    for sid, why in AC["remove_camps"]:
        t = M.get(sid)
        if t is None or t.type_name != "TOWN":
            raise KeyError(f"astartes: TOWN {sid} ({why}) not found")
        if t.values.get("REMOVED") is not True:
            s.change(sid, values={"REMOVED": True})
            s.report["astartes_camps_removed"] += 1
    # 2. random spawns: squad records remove_spawn_factions in all biomes (original + already edited by this stream)
    rmf = {f.sid for f in ctx.all("FACTION") if f.name in set(AC["remove_spawn_factions"])}
    rms = {q.sid for q in ctx.all("SQUAD_TEMPLATE") if q.refs.get("faction") and q.refs["faction"][0].target in rmf}
    for b in ctx.all("BIOME_GROUP"):
        own = s.mb.items.get(b.sid)
        for cat in ("homeless spawns", "nests"):
            mine = [x for x in (own.refs.get(cat, []) if own else []) if x.target in rms]
            for x in mine:
                if live(x):
                    x.v0, x.v1, x.v2 = DEL
                    s.report["astartes_spawns_removed"] += 1
            have = {x.target for x in mine}
            orig = sorted({r.target for r in b.refs.get(cat, []) if r.target in rms and live(r) and r.target not in have})
            if orig:
                s.change(b.sid, del_refs={cat: orig})
                s.report["astartes_spawns_removed"] += len(orig)

    # 3. order factions
    tmpl = ctx.find("FACTION", AC["faction_template"])
    by_name = {}
    for f in ctx.all("FACTION") + [it for it in s.mb.items.values() if it.type_name == "FACTION" and it.change == _km.CHANGE_NEW]:   # + remnants of the Imperium from this stream
        by_name.setdefault(f.name, []).append(f.sid)

    def fsids(n):
        if n not in by_name:
            raise KeyError(f"astartes: FACTION {n!r} not found")
        return by_name[n]

    race = {k: ctx.find("RACE", AC[k]).sid for k in ("faction_race", "default_race", "elite_race")}
    base_rel = {r.target: r.v0 for r in tmpl.refs.get("relations", []) if r.target in M and live(r)}
    facs = {}
    for ch in AC["chapters"]:
        f = s.new("FACTION", ch["faction"], template=tmpl.sid, values=dict(AC["faction_values"]))
        f.refs = {k: v for k, v in f.refs.items() if k in ("personality", "color", "dialog default")}   # without the camp, campaigns, residents, neighbourhood
        f.refs["races"] = [Ref(race["faction_race"], 100, 0, 0)]
        facs[ch["key"]] = f
    for ch in AC["chapters"]:
        f = facs[ch["key"]]
        rel = dict(base_rel)
        for n, v in AC["relations_override"]:
            for x in fsids(n):
                rel[x] = v
        for n in AC["allies"]:
            for x in fsids(n):
                rel[x] = AC["ally_value"]
        for k2, f2 in facs.items():
            if k2 != ch["key"]:
                rel[f2.sid] = AC["chapter_value"]
        rel.pop(f.sid, None)
        f.refs["relations"] = [Ref(t, v, 0, 0) for t, v in sorted(rel.items())]
        s.report["astartes_relations"] += len(rel)

    # 4. ranks: clones of order armour bearers; 5. squads and spawns only in the order region
    squad_tmpl = ctx.find(*AC["squad_template"])
    patrol = [Ref(ctx.find(*AC["patrol_ai"]).sid, 0, 0, 0)]

    def src_char(spec):
        t, n, sid = spec
        c = M.get(sid)
        if c is None or c.type_name != t or c.name != n or not ctx.in_game(sid):
            raise KeyError(f"astartes: {t} {n!r} ({sid}) not found")
        return c

    for ch in AC["chapters"]:
        fac = facs[ch["key"]]
        rank = {}
        for rk, sp in ch["ranks"].items():
            src = src_char(sp["src"])
            c = s.new("CHARACTER", sp["name"], template=src.sid, values={"unique": bool(sp.get("unique")), "named": False})
            if not c.refs.get("race"):
                c.refs["race"] = [Ref(race["elite_race" if sp.get("elite") else "default_race"], 100, 0, 0)]
            c.refs.pop("dialogue package player", None)
            if sp.get("pkg_from"):
                c.refs["dialogue package"] = [Ref(r.target, r.v0, r.v1, r.v2) for r in M[sp["pkg_from"]].refs.get("dialogue package", [])]
            c.refs["faction"] = [Ref(fac.sid, 0, 0, 0)]
            if sp.get("unique"):
                c.values["faction importance"] = F32(100.0)
                s.report["astartes_masters"] += 1
            rank[rk] = c.sid
            s.report["astartes_characters"] += 1

        def who(x):
            return rank[x] if isinstance(x, str) else src_char(x).sid

        role_sq = {}
        for sq in ch["squads"]:
            q = s.new("SQUAD_TEMPLATE", sq["name"], template=squad_tmpl.sid, values=dict(AC["squad_values"]))
            q.refs = {"AI packages": list(patrol), "faction": [Ref(fac.sid, 0, 0, 0)], "leader": [Ref(who(sq["leader"]), 1, 0, 0)],
                      "squad": [Ref(who(m), lo, hi, 0) for m, lo, hi in sq["members"]]}
            fac.refs.setdefault("squads", []).append(Ref(q.sid, 0, 0, 0))
            role_sq[sq["role"]] = q.sid
            s.report["astartes_squads"] += 1
        for biome, ws in ch["spawns"]:
            bsid = ctx.find("BIOME_GROUP", biome).sid
            for role, w in sorted(ws.items()):
                s.add_refs(bsid, "homeless spawns", [Ref(role_sq[role], int(w), 0, 0)])
                s.report["astartes_spawn_entries"] += 1
                s.report["astartes_spawn_weight"] += int(w)
        s.report[f"astartes:{ch['faction']} -> {', '.join(b for b, _ in ch['spawns'])}"] = len(ch["squads"])


def _soul_echo(ctx, s, SE):
    """S1: squads of the faction SE["faction"] rarer in biomes + a vanilla movement package.
    Weights: final weights of the template records (edits of this stream over the originals) over all biomes x weight_mult; weights are integers, so the mass
    of the template T = round(W*mult) is distributed by the largest remainder method (floor(w*mult) + units to records with a larger fractional part, on a tie -
    by biome name); a record with 0 is removed from the biome. So x0.3 is exact even at weights 1-3. Package: faction templates with a package from pkg_from and
    CHARACTER members get pkg_to with the same reference numbers (pkg_from has signal func 0 / unloaded func 0: "Patrol" without a route ?)."""
    import kmod as _km
    if not SE.get("enabled"):
        return
    M, MAXI = ctx.M, 2147483647
    fid = SE["faction"]
    if fid not in M or not ctx.in_game(fid):
        s.report["soul_echo_skip_no_faction"] = 1
        return
    sq = {i.sid for i in ctx.all("SQUAD_TEMPLATE") if i.refs.get("faction") and i.refs["faction"][0].target == fid}
    s.report["soul_echo_squads"] = len(sq)
    k = float(SE["weight_mult"])
    ent = {}   # template -> [(biome, cat, ref)]
    for b in ctx.all("BIOME_GROUP"):
        own = s.mb.items.get(b.sid)
        for cat in SE.get("cats", ["homeless spawns"]):
            rm = {r.target: r for r in b.refs.get(cat, []) if r.target in sq}
            for r in (own.refs.get(cat, []) if own else []):
                if r.target in sq:
                    rm[r.target] = r
            for r in rm.values():
                if 0 < r.v0 < MAXI and (r.v0, r.v1, r.v2) != _km.DELETED_REF:
                    ent.setdefault(r.target, []).append((b, cat, r))
    for tsid in sorted(ent):
        rows = ent[tsid]
        W = sum(r.v0 for _, _, r in rows)
        T = int(round(W * k))
        base = [int(r.v0 * k) for _, _, r in rows]
        order = sorted(range(len(rows)), key=lambda i: (-(rows[i][2].v0 * k - base[i]), rows[i][0].name or rows[i][0].sid))
        for i in order[:max(0, T - sum(base))]:
            base[i] += 1
        s.report["soul_echo_weight_before"] += W
        s.report["soul_echo_weight_after"] += sum(base)
        s.report[f"soul_echo:{M[tsid].name} {W}->{sum(base)} in {sum(1 for x in base if x)}/{len(rows)} biomes"] = 1
        for (b, cat, r), nv in zip(rows, base):
            if nv == r.v0:
                continue
            own = s.mb.items.get(b.sid)
            mine = [x for x in (own.refs.get(cat, []) if own else []) if x.target == r.target and 0 < x.v0 < MAXI]
            if nv <= 0:
                if mine:
                    for x in mine:
                        x.v0, x.v1, x.v2 = _km.DELETED_REF
                else:
                    s.change(b.sid, del_refs={cat: [r.target]})
                s.report["soul_echo_spawns_dropped"] += 1
                continue
            if mine:
                for x in mine:
                    x.v0 = nv
            else:
                s.change(b.sid, set_refs={cat: [Ref(r.target, nv, r.v1, r.v2)]})
            s.report["soul_echo_spawns_scaled"] += 1
    src, dst = set(SE.get("pkg_from", [])), SE.get("pkg_to")
    if not dst:
        return
    if dst not in M or M[dst].type_name != "AI_PACKAGE":
        raise KeyError(f"soul_echo: AI_PACKAGE {dst} not found")
    for sid in sorted(sq):
        q = M[sid]
        old = [r for r in q.refs.get("AI packages", []) if r.target in src]
        if not old or any(r.target == dst for r in q.refs.get("AI packages", [])):
            continue
        mem = [M.get(x.target) for c in ("leader", "squad", "squad2") for x in q.refs.get(c, [])]
        if not any(m_ is not None and m_.type_name == "CHARACTER" for m_ in mem):
            s.report["soul_echo_pkg_skip_animals:" + (q.name or sid)] = 1
            continue
        s.change(sid, set_refs={"AI packages": [Ref(dst, old[0].v0, old[0].v1, old[0].v2)]}, del_refs={"AI packages": [r.target for r in old]})
        s.report["soul_echo_pkg_swapped"] += 1
        s.report["soul_echo_pkg:" + (q.name or sid)] = 1


def _rival_danger(ctx, s, RD, relic_biomes, fb_ref, fb, vanilla_mods):
    """R5 (2026-11-15, continuation of Q1): levelling through encounters. Rivals = roaming fortune-seeker squads from rules/streams/fix.json
    rivals (prospectors + wanderers), tier by _shared.rival_tier (the same thresholds as in fix.rivals). No new spawns: only the weights
    of already existing BIOME_GROUP.homeless spawns records.
    Biome danger d = mean combat stats of the members of roaming squads of the biome (record weight x number of members) over the vanilla layers
    (vanilla_mods; independent of mods and of this pass); if the vanilla mass is < min_vanilla_mass, then by the current state.
    t = (d - safe_at)/(danger_at - safe_at) in [0,1]; biomes arms.relic_biomes ("dangerous edge", relic bearers) not below
    relic_biome_floor. Tier multiplier: a broken line by t (0 / 0.5 / 1). keep_rival_mass: the mass of rivals in the biome (weight x size)
    is kept, what changes is not the encounter frequency but who is met. faction_balance safeguard: if the archetype share goes out of its
    corridor (cap/low), the shift strength is weakened (fb_guard_steps). Weights are integers and often = 1: to express x0.4, all records
    of the biome are multiplied by a common integer Q <= max_upscale (relative chances of other records do not change)."""
    import json as _j
    import sys as _sys
    _sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
    import budget
    import _shared
    import kmod as _km
    MAXI, cat = 2147483647, "homeless spawns"
    M = ctx.M
    RV = _j.load(open((KMM_ROOT + r"\rules\streams\fix.json"), encoding="utf-8"))["rivals"]
    tier = {}
    for sid in list(RV["prospectors"]) + list(RV["wanderers"]):
        sq = M.get(sid)
        if sq is None or sq.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid):
            continue
        tr, pw = _shared.rival_tier(M, sq, RV["tiers"])
        if pw <= 0:   # stats not set: tier unknown, the weight is untouched
            s.report["rival_danger_skip_nostats:" + (sq.name or sid)] = 1
            continue
        tier[sid] = tr
    if fb:
        Mv = fb["Mv"]
    else:
        Mv, vm = {}, set(vanilla_mods)
        for _n, _m, _ in ctx.layers:
            if _n in vm:
                _km.apply(Mv, _m)
    D, TM, QR = RD["danger"], RD["tier_mult"], RD["quant"]

    def live(b):
        own = s.mb.items.get(b.sid)
        rm = {r.target: r for r in b.refs.get(cat, [])}
        for r in (own.refs.get(cat, []) if own else []):
            rm[r.target] = r
        return [r for r in rm.values() if 0 < r.v0 < MAXI]

    def mean_pw(Mx, refs):
        acc = w = 0.0
        for r in refs:
            sq = Mx.get(r.target)
            if sq is None or sq.type_name != "SQUAD_TEMPLATE":
                continue
            tot = n = 0
            for c in ("leader", "squad", "squad2"):
                for x in sq.refs.get(c, []):
                    ch = Mx.get(x.target)
                    if ch is None or ch.type_name != "CHARACTER" or (x.v0, x.v1, x.v2) == _km.DELETED_REF:
                        continue
                    k = 1 if c == "leader" else max(1, x.v0, x.v1)
                    tot += (ch.values.get("combat stats", 0) or 0) * k
                    n += k
            if n:
                acc += tot * r.v0
                w += r.v0 * n
        return (acc / w if w else None), w

    def mult(tr, t, a):
        p = TM[tr]
        m = p[0] + (p[1] - p[0]) * 2 * t if t < 0.5 else p[1] + (p[2] - p[1]) * (2 * t - 1)
        return 1 + a * (m - 1)

    def setw(b, r, nv):
        own = s.mb.items.get(b.sid)
        mine = [x for x in (own.refs.get(cat, []) if own else []) if x.target == r.target and 0 < x.v0 < MAXI]
        for x in mine:
            x.v0 = nv
        if not mine:
            s.change(b.sid, set_refs={cat: [Ref(r.target, nv, r.v1, r.v2)]})

    def band(t):
        return "safe" if t < 1 / 3 else ("danger" if t > 2 / 3 else "mid")

    for b in ctx.all("BIOME_GROUP"):
        rs = live(b)
        riv = [r for r in rs if r.target in tier]
        if not riv:
            continue
        vb = Mv.get(b.sid)
        d, wv = mean_pw(Mv, [r for r in (vb.refs.get(cat, []) if vb else []) if 0 < r.v0 < MAXI])
        if d is None or wv < D["min_vanilla_mass"]:
            d, _ = mean_pw(M, rs)
        t = 0.5 if d is None else min(1.0, max(0.0, (d - D["safe_at"]) / (D["danger_at"] - D["safe_at"])))
        if b.name in relic_biomes:
            t = max(t, D["relic_biome_floor"])
        s.report[f"rival_danger_t:{b.name}"] = round(t, 2)
        size = {r.target: budget.squad_size(M[r.target]) for r in riv}
        mass0 = sum(r.v0 * size[r.target] for r in riv)
        ref = fb_ref.get((b.sid, cat)) if fb else None
        f, why, sl = None, "", RD["fb_slack"]   # sl: shift tolerance of the archetype share (abs.) when it is already outside the faction_balance corridor
        for a in RD["fb_guard_steps"]:
            if a <= 0:
                break
            fr = {r.target: r.v0 * mult(tier[r.target], t, a) for r in riv}
            if RD["keep_rival_mass"]:
                k = mass0 / max(1e-9, sum(fr[x] * size[x] for x in fr))
                fr = {x: v * k for x, v in fr.items()}
            if ref is not None:
                sh0 = fb["shares"](rs, M, fb["fc"], fb["uc"])
                sh1 = fb["shares"](rs, M, fb["fc"], fb["uc"], {r.target: fr.get(r.target, r.v0) for r in rs})
                bad = False
                for arch in set(sh0) | set(sh1):
                    x0, x1, rf = sh0.get(arch, 0.0), sh1.get(arch, 0.0), ref.get(arch, 0.0)
                    hi, lo = max(rf * (1 + fb["tol"]), fb["floor"]), rf * (1 - fb["tol"])
                    if x1 > max(hi, x0) + sl or (lo > 0.05 and x1 < min(lo, x0) - sl):
                        bad, why = True, f"{arch} {x0:.3f}->{x1:.3f} ref{rf:.3f}"
                        break
                if bad:
                    s.report["rival_danger_fb_softened"] += 1
                    continue
            f = fr
            break
        if f is None:
            s.report[f"rival_danger_fb_blocked:{b.name} t{t:.2f} ({why})"] = 1
            continue
        Q = 1
        for Q in range(1, int(QR["max_upscale"]) + 1):
            if all(abs(max(1, round(Q * v)) - Q * v) <= QR["tol"] * Q * v for v in f.values()):
                break
        new = {r.target: (max(1, int(round(Q * f[r.target]))) if r.target in f else r.v0 * Q) for r in rs}
        if all(new[r.target] == r.v0 for r in rs):
            continue
        sz = {r.target: (budget.squad_size(M[r.target]) if r.target in M and M[r.target].type_name == "SQUAD_TEMPLATE" else 1) for r in rs}
        bd = band(t)
        tw0, tw1 = sum(x.v0 * sz[x.target] for x in rs), sum(new[x.target] * sz[x.target] for x in rs)
        s.report[f"rival_danger_n_{bd}"] += 1
        for r in riv:
            tr = tier[r.target]
            s.report[f"rival_danger_share_{bd}_{tr}_before"] += r.v0 * size[r.target] / tw0
            s.report[f"rival_danger_share_{bd}_{tr}_after"] += new[r.target] * size[r.target] / tw1
        line = ", ".join(f"{(M[r.target].name or '').strip()}[{tier[r.target][0]}] {r.v0}->{new[r.target]}" for r in riv)
        s.report[f"rival_danger:{b.name} d{round(d) if d is not None else '?'} t{t:.2f} Q{Q}: {line}"] = 1
        for r in rs:
            if new[r.target] != r.v0:
                setw(b, r, new[r.target])
                s.report["rival_danger_entries_set"] += 1
        s.report["rival_danger_biomes"] += 1
        s.report["rival_danger_upscaled_biomes"] += Q > 1


def _wild_ecology(ctx, s, WE):
    """K5 (roadmap, docs/ideas/ecology-world.md 9 and 10), data only, existing records. Remote biomes = the 41 biomes with no
    civilised town (pa_zone zones, the same rule as power armour).
    ages: an animal squad template whose only users are homeless spawns or nests of remote biomes (no town, faction, campaign,
      start or other template refers to it) raises the age (third number of an `animals` ref) of adult members in
      [min_age, max_age] by `bonus` up to `cap`; babies and ages above max_age stay. Templates shared with civilised places stay.
    mild_season: a remote biome with one season that holds weathers and a steady strength (min == max) gets a second season, a
      copy of it with the strength limits `strength_min`..`strength_max` (the Desert Summer range is 0.5..1.0), same length weight.
      One copy per original season, fixed sids `sid_base` + n. The region keeps its weather family: no new weather record."""
    if not WE.get("enabled"):
        return
    import collections
    import pa_zone
    M = ctx.M
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    _, _, remote, _ = W.zones()
    rem = set(remote)
    AG = WE.get("ages") or {}
    if AG.get("enabled"):
        use = collections.defaultdict(list)
        for it in M.values():
            for cat, rs in it.refs.items():
                for x in rs:
                    if M.get(x.target) is not None and M[x.target].type_name == "SQUAD_TEMPLATE":
                        use[x.target].append((it, cat))
        for sq in ctx.all("SQUAD_TEMPLATE"):
            an = [r for r in sq.refs.get("animals", []) if (r.v0, r.v1, r.v2) != DELETED_REF]
            if not an or not ctx.in_game(sq.sid):
                continue
            u = use.get(sq.sid, [])
            if not u:
                s.report["wild_age_unused"] += 1
                continue
            if not all(it.type_name == "BIOME_GROUP" and cat in ("homeless spawns", "nests") and it.sid in rem for it, cat in u):
                s.report["wild_age_shared"] += 1
                continue
            new, n = [], 0
            for r in sq.refs["animals"]:
                v2 = r.v2
                if (r.v0, r.v1, r.v2) != DELETED_REF and AG["min_age"] <= v2 <= AG["max_age"]:
                    v2 = min(AG["cap"], v2 + AG["bonus"])
                    n += v2 != r.v2
                new.append(Ref(r.target, r.v0, r.v1, v2))
            if n:
                s.change(sq.sid, set_refs={"animals": new})
                s.report["wild_age_squads"] += 1
                s.report["wild_age_members"] += n
            else:
                s.report["wild_age_nothing"] += 1
    MS = WE.get("mild_season") or {}
    if MS.get("enabled"):
        twin, k = {}, 0
        for bid in sorted(rem):
            b = M.get(bid)
            ss = [r for r in (b.refs.get("seasons", []) if b else []) if (r.v0, r.v1, r.v2) != DELETED_REF]
            if len(ss) != 1:
                continue
            se = M.get(ss[0].target)
            lo, hi = float(se.values.get("weather strength limit min", 1.0)), float(se.values.get("weather strength limit max", 1.0))
            if not se.refs.get("weathers") or lo != hi:
                s.report["wild_season_skipped"] += 1
                continue
            if se.sid not in twin:
                sid = f"{int(MS['sid_base']) + k}-{s.mb.filename}"
                k += 1
                c = s.new("SEASON", f"{se.name} (mild)", template=se.sid, sid=sid,
                          values={"weather strength limit min": F32(MS["strength_min"]), "weather strength limit max": F32(MS["strength_max"])})
                twin[se.sid] = c.sid
                s.report["wild_season_copies"] += 1
            s.change(bid, set_refs={"seasons": [ss[0], Ref(twin[se.sid], ss[0].v0, ss[0].v1, ss[0].v2)]})
            s.report["wild_season_biomes"] += 1
        if k > int(MS.get("sid_count", 100)):
            raise RuntimeError("wild_ecology: season copies over the sid range")
    UC = WE.get("unused_creatures") or {}
    if UC.get("enabled"):
        # existing animal squads that no biome, town or template uses join the homeless spawns of the remote biomes where their
        # kin squad (same animals, listed in the rules) already spawns, at `ratio` of the kin weight, at least 1. No new record.
        ratio = float(UC.get("ratio", 0.25))
        for e in UC.get("squads", []):
            q, kin = M.get(e["squad"]), M.get(e["like"])
            if q is None or kin is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(q.sid):
                s.report["wild_unused_missing"] += 1
                continue
            if any(x.target == q.sid for it in M.values() for rs in it.refs.values() for x in rs):
                s.report["wild_unused_now_used"] += 1
                continue
            placed = 0
            for b in ctx.all("BIOME_GROUP"):
                if b.sid not in rem:
                    continue
                for r in b.refs.get("homeless spawns", []):
                    if r.target == kin.sid and (r.v0, r.v1, r.v2) != DELETED_REF and r.v0 > 0:
                        s.add_refs(b.sid, "homeless spawns", [Ref(q.sid, max(1, round(r.v0 * ratio)), 0, 0)])
                        placed += 1
                        break
            s.report["wild_unused_placed" if placed else "wild_unused_no_biome"] += 1
            s.report["wild_unused_entries"] += placed


def _hunters(ctx, s, HR):
    """T-003 part 2 step 3 (P1): outside the walls a weak squad is prey. In every biome that holds a placed town (outpost, town,
    village: where the roads run) the homeless spawns of hunter squads (templates carrying a hunter package of HR["packages"]:
    manhunters patrol, slaver delivery, cannibal patrol, looting patrol, reavers) are raised to HR["target"] of the biome's
    humanoid spawn weight (squads with members; animal squads have only "animals"). Raise only, by one factor per biome, at most
    HR["max_factor"]; a biome without hunter entries gets none (no new spawn places). The WH budget pass runs after this one.
    Report: hunters_share_before/after over the town biomes, hunters_biomes_raised, hunters_patrol_no_towns (templates whose
    "patrol approaches towns" is false: left as they are)."""
    if not HR.get("enabled"):
        return
    import collections as _co
    import sys as _sys
    _sys.path.insert(0, _kp_os.path.join(KMM_ROOT, "tools"))
    _sys.path.insert(0, _kp_os.path.join(KMM_ROOT, "tools", "conductor"))
    import areas
    import gear_reach
    import gen_conductor
    MAXI, cat = 2147483647, "homeless spawns"
    M = ctx.M
    pk = set(HR["packages"])
    for sid in pk:
        if sid not in M or M[sid].type_name != "AI_PACKAGE":
            raise KeyError(f"hunters: AI_PACKAGE {sid} not found")
    rm = getattr(ctx, "_pa_rm", None) or areas.RegionMap(M)
    ctx._pa_rm = rm
    pos = gen_conductor.town_positions(ctx.lo)
    placed = gear_reach.placed_towns(ctx)
    tb = _co.defaultdict(list)
    for sid in sorted(placed):
        tw = M.get(sid)
        if tw is None or tw.type_name != "TOWN" or sid not in pos or tw.values.get("type", 2) not in HR["town_types"]:
            continue
        b = rm.at(*pos[sid])
        if b is not None and (b.name or "") != "NONE":
            tb[b.sid].append(tw.name)

    def dead(r):
        return (r.v0, r.v1, r.v2) == (MAXI, MAXI, MAXI) or not (0 < r.v0 < MAXI)

    def members(q):   # humanoid squad: people in leader/squad/squad2 (an animal squad lists only "animals")
        return any((x.v0, x.v1, x.v2) != (MAXI, MAXI, MAXI) for c in ("leader", "squad", "squad2") for x in q.refs.get(c, []))

    def hunter(q):
        return any(r.target in pk and (r.v0, r.v1, r.v2) != (MAXI, MAXI, MAXI) for r in q.refs.get("AI packages", []))

    def live(b):
        own = s.mb.items.get(b.sid)
        m = {r.target: r for r in b.refs.get(cat, [])}
        for r in (own.refs.get(cat, []) if own else []):
            m[r.target] = r
        return [r for r in m.values() if not dead(r)]

    T, KMAX = float(HR["target"]), float(HR["max_factor"])
    h0 = H0 = h1 = H1 = 0
    nopat = set()
    for bsid in sorted(tb):
        b = M[bsid]
        rs = [r for r in live(b) if r.target in M and M[r.target].type_name == "SQUAD_TEMPLATE" and ctx.in_game(r.target)
              and members(M[r.target])]
        hs = [r for r in rs if hunter(M[r.target])]
        H, h = sum(r.v0 for r in rs), sum(r.v0 for r in hs)
        h0 += h; H0 += H
        for r in hs:
            if M[r.target].values.get("patrol approaches towns") is False:
                nopat.add(r.target)
        if not hs or H <= 0 or h / H >= T:
            h1 += h; H1 += H
            continue
        k = min(KMAX, T * (H - h) / (h * (1 - T)))
        add = 0
        for r in hs:
            nv = max(r.v0, int(round(r.v0 * k)))
            if nv == r.v0:
                continue
            add += nv - r.v0
            own = s.mb.items.get(bsid)
            mine = [x for x in (own.refs.get(cat, []) if own else []) if x.target == r.target and not dead(x)]
            if mine:
                mine[0].v0 = nv
            else:
                s.change(bsid, set_refs={cat: [Ref(r.target, nv, r.v1, r.v2)]})
            s.report["hunters_entries_raised"] += 1
        h1 += h + add; H1 += H + add
        if add:
            s.report["hunters_biomes_raised"] += 1
            s.report[f"hunters:{b.name} {h}/{H} -> {h + add}/{H + add} k{k:.2f}"] = 1
    s.report["hunters_town_biomes"] = len(tb)
    s.report["hunters_share_before"] = round(h0 / max(1, H0), 3)
    s.report["hunters_share_after"] = round(h1 / max(1, H1), 3)
    s.report["hunters_patrol_no_towns"] = len(nopat)


def _finds(ctx, s, EX, p, lead):
    """criminal-paths item 11 (playtest 29.11): the party leader carries what the ruins give (research items), so the dead
    leader is a find for the player and the items stay in the world. Fixed sids `finds_sid_base` + n (815500-815999), the
    registry numbers do not move. A leader that is not an own clone gets a plain copy (sources are not unique characters)."""
    own = s.mb.items.get(lead)
    if own is None or own.change != CHANGE_NEW:
        n = EX.setdefault("_finds_n", [0])[0]
        sid = f"{int(EX['finds_sid_base']) + n}-{s.mb.filename}"
        src = ctx.M[lead]
        own = s.new("CHARACTER", f"{src.name} (relic hunter)", template=lead, sid=sid)
        EX["_finds_n"][0] += 1
        lead = own.sid
    have = [r for r in own.refs.get("inventory", []) if (r.v0, r.v1, r.v2) != DELETED_REF]
    got = {r.target for r in have}
    own.refs["inventory"] = have + [Ref(i, int(n), 0, 0) for i, n in p["finds"] if i not in got and i in ctx.M]
    s.report["expedition_finds"] += 1
    return lead


def _expeditions(ctx, s, EX):
    """EXPEDITIONS (2026-11-17). The big factions send strong parties into the relic regions (rules: expeditions).
    Vanilla levers only: a new SQUAD_TEMPLATE of an existing faction in BIOME_GROUP "homeless spawns", the vanilla looting
    patrol package, the faction leader's WORLD_EVENT_STATE as the spawn condition. Stronger members are clones of an existing
    character of the faction with higher "combat stats"; the outfit comes from the source character.
    Weight of a party = share of the region's live spawn weight (at least 1). Runs after the balance, budget and chapter passes."""
    if not EX.get("enabled"):
        return
    MAXI, cat = 2147483647, "homeless spawns"
    ai = [Ref(ctx.find(*a).sid) for a in EX["ai"]]
    base = ctx.find(*EX["squad_template"])
    made = {}

    def char(spec):
        src = ctx.find("CHARACTER", None, spec["sid"])
        if "new" not in spec:
            return src.sid
        if spec["new"] not in made:
            vals = {k: v for k, v in spec.items() if k not in ("new", "sid", "n")}
            made[spec["new"]] = s.new("CHARACTER", spec["new"], template=src.sid, values=vals).sid
            s.report["expedition_characters_new"] += 1
        return made[spec["new"]]

    for p in EX["parties"]:
        fac = ctx.find(*p["faction"])
        q = s.new("SQUAD_TEMPLATE", p["name"], template=base.sid)
        lead = char(p["leader"])
        if EX.get("finds_enabled") and p.get("finds"):
            lead = _finds(ctx, s, EX, p, lead)
        q.refs = {"AI packages": list(ai), "faction": [Ref(fac.sid)], "leader": [Ref(lead, 1, 0, 0)],
                  "squad": [Ref(char(m), int(m["n"][0]), int(m["n"][1]), 0) for m in p["members"]]}
        if p.get("world_state"):
            ws = ctx.find("WORLD_EVENT_STATE", None, p["world_state"][0])
            q.refs["world state"] = [Ref(ws.sid, int(p["world_state"][1]), 0, 0)]
        s.report["expedition_squads_new"] += 1
        for biome in p["biomes"]:
            b = ctx.find("BIOME_GROUP", biome)
            own = s.mb.items.get(b.sid)
            rm = {r.target: r for r in b.refs.get(cat, [])}
            for r in (own.refs.get(cat, []) if own else []):
                rm[r.target] = r
            total = sum(r.v0 for r in rm.values() if 0 < r.v0 < MAXI)
            w = max(1, int(round(float(EX["share"]) * total)))
            s.add_refs(b.sid, cat, [Ref(q.sid, w, 0, 0)])
            s.report["expedition_spawn_entries"] += 1
            s.report[f"expedition:{p['name']} @ {biome} w{w}/{total}"] = 1
