"""FIX stream (integrator): point compatibility fixes (rules/streams/fix.json)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os

import kmod
from kmod import Ref, F32
from _shared import rival_tier


def start_inventory(T, P1, get):
    """CHARACTER inventory of a start member (fcs.def: ITEM, val0 = quantity; every entry is given). members[].inventory is
    [type, name, sid, quantity]; the template's squad count multiplies it. Switch: the start's inventory.enabled."""
    if not (T.get("inventory") or {}).get("enabled"):
        return []
    return [Ref(get(x[:3]).sid, int(x[3]), 0, 0) for x in P1.get("inventory", [])]


def build(ctx, s, rules):
    race_state = race_link(ctx, s, rules)
    faction_merge(ctx, s, rules)
    junk_unlink(ctx, s, rules)
    import lorefit   # T-011 step 3 / T-010 step 6: stubs, copies, names; rules/streams/lorefit.json
    lorefit.build(ctx, s, rules)
    import grimdark   # F5: floors on existing victory / looting barks; rules/streams/grimdark.json
    grimdark.build(ctx, s)
    town_squads(ctx, s, rules.get("town_squads") or {})   # refs only; before the caps and race steps, which then cover the squad
    homeless_faction(ctx, s, rules)
    xp_curve(ctx, s, rules)
    rivals(ctx, s, rules)
    beast_hunters(ctx, s, rules)
    text_en(ctx, s, rules)
    house_loot(ctx, s, rules.get("house_loot") or {})
    bounty_one_source(ctx, s, rules)
    tk_named(ctx, s, rules)
    vendor_cash_cap(ctx, s, rules)
    import fix_income   # economy map 4.7, 4.8: income caps, one house price scale
    fix_income.income_caps(ctx, s, rules)
    fix_income.house_price_scale(ctx, s, rules)
    production_cap(ctx, s, rules)
    owner_restore(ctx, s, rules)
    spawn_restore(ctx, s, rules)
    ex_mods_roa = set(json.load(open(KMM_ROOT + r"\rules\excluded_mods.json", encoding="utf-8")).get("mods", []))
    for spec in rules["race_own_animations"]["items"]:
        race = ctx.find(*spec["race"])
        af = ctx.find(*spec["animation_file"])
        if spec.get("attach_own", True) and not any(x.target == af.sid for x in race.refs.get("animation files", [])):
            s.add_refs(race.sid, "animation files", [Ref(af.sid, 0, 0, 0)])
            s.report["race_animation_files"] += 1
        if spec.get("inherit_from"):   # crash 2026-11-13 (orc shaman conversation): the race had only its own file -> idle "-25" not found
            donor = ctx.find(*spec["inherit_from"])
            have = {x.target for x in race.refs.get("animation files", [])} | {af.sid}
            add = [Ref(r.target, r.v0, r.v1, r.v2) for r in donor.refs.get("animation files", [])
                   if r.target not in have and r.target.split("-", 1)[-1] not in ex_mods_roa]
            if add:
                s.add_refs(race.sid, "animation files", add)
                s.report["race_animation_files_inherited"] += len(add)

    # --- atmosphere: a bit grimmer, desert grimdark (after playtest 2026-11-13: +2..13 %, no ReShade, dust is not removed) ---
    AT = rules.get("atmosphere") or {}
    if AT.get("enabled"):
        def grade(c, g):
            r, gg, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
            l = 0.299 * r + 0.587 * gg + 0.114 * b
            out = []
            for ch, t in zip((r, gg, b), g.get("tint", [1, 1, 1])):
                v = ch + (l - ch) * g.get("desat", 0)          # desaturation towards brightness
                v = v * (1 - g.get("tint_mix", 0) + g.get("tint_mix", 0) * t)   # hue shift (tint)
                out.append(max(0, min(255, int(round(v * g.get("bright", 1))))))
            return (out[0] << 16) | (out[1] << 8) | out[2]
        for se in ctx.all("SEASON"):
            c = se.values.get("sunlight color")
            if isinstance(c, int):
                nc = grade(c, AT["sunlight"])
                if nc != c:
                    s.change(se.sid, values={"sunlight color": nc}); s.report["atmos_seasons"] += 1
        for w in ctx.all("WEATHER"):
            v = {}
            for k, g in (("sky color mult", AT["sky"]), ("fog color", AT["fog"])):
                c = w.values.get(k)
                if isinstance(c, int) and grade(c, g) != c:
                    v[k] = grade(c, g)
            for k, mul, cap in (("fog distance min", AT["fog_distance_mult"], None), ("fog distance max", AT["fog_distance_mult"], None),
                                ("clouds density", AT["clouds_mult"], 1.0), ("dust", AT["dust_mult"], 1.0)):
                x = w.values.get(k)
                if x is not None and float(x) > 0:
                    nx = float(x) * mul
                    v[k] = F32(min(cap, nx) if cap else nx)
            if v:
                s.change(w.sid, values=v); s.report["atmos_weathers"] += 1
        BM = AT.get("biomes") or {}
        if BM.get("enabled"):   # sandy biomes: ground and sun dimmer (vanilla biome fields, the texture colour is untouched)
            import re as _re
            rx, ex = _re.compile(BM["texture_rx"], _re.I), _re.compile(BM.get("exclude_rx") or "$^", _re.I)
            for b in ctx.all("BIOMES"):
                t = _re.split(r"[\/]", str(b.values.get("texture base") or ""))[-1]
                if not rx.search(t) or ex.search(t):
                    continue
                v = {}
                for k, mul in (("brightness fix", BM.get("brightness_mult", 1)), ("sun brightness", BM.get("sun_mult", 1))):
                    x = b.values.get(k)
                    if x is not None and float(x) >= BM.get("min_value", 0.95) and mul != 1:   # already darkened biomes are untouched
                        v[k] = F32(float(x) * mul)
                if v:
                    s.change(b.sid, values=v); s.report["atmos_biomes"] += 1

    # --- races with a human mesh without animation files (audit_classes C, kind of the orc shaman crash) ---
    import races
    races.anim_auto(ctx, s, rules.get("race_anim_auto") or {})   # T-012 step 3: human mesh -> donor list; other robot/humanoid meshes -> vanilla race of the same mesh or a named donor
    races.strip_dropped_anims(ctx, s)   # neutralize dropped animation mod refs on active/used/playable races (e.g. from Animation - Collection Pack.mod)

    # --- playtest start (rules/streams/fix.json survival_start) ---
    def get(spec):
        tname, name, sid = spec
        if sid and sid in ctx.M:
            return ctx.M[sid]
        return ctx.find(tname, name, sid if sid and not name else None)

    posters = []   # (CHARACTER sid, poster texts) of start members

    def make_start(T):   # start squad, town or the force_pos point; returns the sid of NEW_GAME_STARTOFF
        SD = T.get("sids") or {}   # permanent sids (second start): do not shift the sequential sids of the other new KMM_Fix records
        st_t = get(T["stats_template"])
        combat = set(T.get("combat_fields") or [])   # combat skills have their own base value
        tpl = get(T["char_template"])
        refs = {"clothing": [Ref(get(x).sid, 1, 100, 0) for x in T.get("clothing", [])]}
        # weapons: val0 count, val1 slot (0 belt, 1 back), val2 absolute chance (fcs.def: sum < 100 - chance of being left without a weapon);
        # spec [type, name, sid] or [type, name, sid, slot, chance]: several with sum 100 - one at random
        refs["weapons"] = [Ref(get(x[:3]).sid, 1, int(x[3]) if len(x) > 3 else int(T.get("weapon_slot", 0)), int(x[4]) if len(x) > 4 else 100)
                           for x in T.get("weapons", [])]
        if T.get("robot_limbs"):   # robot limbs: val0 quality, val1 relative chance; without an "own limb" in the list - a prosthetic always
            refs["robot limbs"] = [Ref(get(x).sid, int(T.get("limb_quality", 100)), 100, 0) for x in T["robot_limbs"]]
        if T.get("weapon_level"):
            refs["weapon level"] = [Ref(get(T["weapon_level"]).sid, 100, 0, 0)]   # val0 - relative chance
        if T.get("backpack"):
            refs["backpack"] = [Ref(get(T["backpack"]).sid, 1, 100, 0)]
        # members: one CHARACTER + STATS per template, count of each in the squad; the first keeps the start's own sids,
        # the others have fixed sids; without members - one template from the start's own fields
        P = T.get("members") or [{"char_name": T["char_name"], "count": 1, "combat_value": T.get("combat_value", T["stat_value"]),
                                  "stat_value": T["stat_value"], "stats_randomise": T.get("stats_randomise", 0)}]
        lim = T.get("combat_limits")
        chars = []
        for n, P1 in enumerate(P):
            MS = P1.get("sids") or (SD if n == 0 else {})   # fixed sids of a member win; the start's own sids go to a first member without them
            cv, sv0, rnd = P1.get("combat_value", P1["stat_value"]), P1["stat_value"], int(P1.get("stats_randomise", 0))
            if lim and combat and not (lim[0] <= cv - rnd and cv + rnd <= lim[1]):   # guard: combat skills after the spread in the limits
                raise RuntimeError(f"start {T['name']}: {P1['char_name']} combat {cv} +/- {rnd} out of {lim}")
            fields = [k for k, v in st_t.values.items() if isinstance(v, float)]
            per = P1.get("stats") or {}   # playtest 29.11: a value per STATS field over combat_value / stat_value
            bad = sorted(set(per) - set(fields))
            if bad:
                raise RuntimeError(f"start {T['name']}: {P1['char_name']} unknown STATS fields {bad}")
            sv = {k: per.get(k, cv if k in combat else sv0) for k in fields}
            slim = T.get("stats_limits")
            out = [k for k, x in sv.items() if slim and not (slim[0] <= x - rnd and x + rnd <= slim[1])]
            if out:   # guard: every field after the spread stays in stats_limits
                raise RuntimeError(f"start {T['name']}: {P1['char_name']} fields {out} +/- {rnd} out of {slim}")
            stats = s.new("STATS", P1["char_name"] + " stats", sid=MS.get("stats"), values={k: F32(x) for k, x in sv.items()})
            vals = dict(tpl.values)
            vals.update({"armour grade": int(T.get("armour_grade", 0)), "armour upgrade chance": 0, "unique": False,
                         "named": bool(T.get("named", True)),   # fcs.def: True = a random name from the name list
                         "money min": 0, "money max": 0,
                         "stats randomise": rnd})   # fcs.def: +/- this amount on every STATS field
            if "female_chance" in T:
                vals["female chance"] = int(T["female_chance"])
            B = P1.get("bounty") if "bounty" in P1 else T.get("bounty")   # fcs.def CHARACTER bounty: per-member or start default; amount +/- fuzz, chance 0-100
            if B:
                vals.update({"bounty amount": int(B["amount"]), "bounty amount fuzz": int(B["fuzz"]), "bounty chance": int(B["chance"])})
            r1 = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in refs.items()}
            r1["stats"] = [Ref(stats.sid, 0, 0, 0)]
            if T.get("race"):
                r1["race"] = [Ref(get(T["race"]).sid, 100, 0, 0)]
            if T.get("bounty_factions"):
                r1["bounty factions"] = [Ref(get(x).sid, 0, 0, 0) for x in T["bounty_factions"]]
            inv = start_inventory(T, P1, get)
            if inv:
                r1["inventory"] = inv
                s.report["start_inventory_items"] += sum(r.v0 for r in inv) * int(P1.get("count", 1))
            chars.append((s.new("CHARACTER", P1["char_name"], values=vals, refs=r1, sid=MS.get("char")), int(P1.get("count", 1))))
            s.report["start_member_templates"] += 1
            if T.get("posters"):
                posters.append((chars[-1][0].sid, T["posters"]))
        # the last template leads (one of it); the rest of every template goes in squad with its count
        lead = chars[-1][0]
        rest = [Ref(ch.sid, k - (ch is lead), k - (ch is lead), 0) for ch, k in chars if k - (ch is lead) > 0]
        if T.get("squad_size", 1) > 1 and len(chars) == 1:   # one template: the leader and squad_size - 1 more of it
            rest = [Ref(lead.sid, int(T["squad_size"]) - 1, int(T["squad_size"]) - 1, 0)]
        sq_refs = dict({"leader": [Ref(lead.sid, 1, 0, 0)]}, **({"squad": rest} if rest else {}))
        sq_t = ctx.M["46039-rebirth.mod"]   # Rock Bottom start squad - values of the player squad
        sq = s.new("SQUAD_TEMPLATE", "start- " + T["char_name"], values=dict(sq_t.values, **{"malnourished": bool(T.get("malnourished", False))}),
                   refs=sq_refs, sid=SD.get("squad"))
        so_t = next(i for i in ctx.M.values() if i.type_name == "NEW_GAME_STARTOFF" and i.name == "Rock Bottom")
        sv = dict(so_t.values, **{"force start pos": False, "money": int(T["money"]), "description": T["description"],
                                  "difficulty": T.get("difficulty", "Test"), "style": T.get("style", "Test"),
                                  "REMOVED": bool(T.get("hidden"))})   # hidden: the records stay for the save, the menu does not show it
        srefs = {"squad": [Ref(sq.sid, 0, 0, 0)]}
        if T.get("force_race") and T.get("race"):   # fcs.def: limits character creation to these races
            srefs["force race"] = [Ref(get(T["race"]).sid, 0, 0, 0)]
        if T.get("force_pos"):   # native Rock Bottom mechanism: a point in the world instead of a town
            sv.update({"force start pos": True, "start pos X": int(T["force_pos"][0]), "start pos Z": int(T["force_pos"][1])})
        else:
            srefs["town"] = [Ref(get(T["town"]).sid, 0, 0, 0)]
        return s.new("NEW_GAME_STARTOFF", T["name"], values=sv, refs=srefs, sid=SD.get("start")).sid

    # --- playtest starts (rules/streams/fix.json survival_start, test_start, extra_starts); other NEW_GAME_STARTOFF are hidden by the REMOVED flag ---
    mine = [make_start(T) for T in (rules.get("survival_start") or {}, rules.get("test_start") or {}, *(rules.get("extra_starts") or [])) if T.get("enabled")]
    ctx._start_wanted = list(posters)   # start characters whose WANTED posters synergy makes
    ctx._castaway_start = mine[0] if mine and (rules.get("survival_start") or {}).get("enabled") else None
    if mine:
        for it in list(ctx.M.values()):
            if it.type_name == "NEW_GAME_STARTOFF" and it.sid not in mine and it.values.get("REMOVED") is not True:
                s.change(it.sid, values={"REMOVED": True})
                s.report["starts_hidden"] += 1
        s.report["own_starts"] = len(mine)

    # --- crystal beetles: rarity and numbers (rules crystal) ---
    import re, random
    C = rules.get("crystal") or {}
    if C:
        rx = re.compile(C["name_rx"], re.I)
        cfacs = {f.sid for f in ctx.all("FACTION") if f.name in C["squad_factions"]}
        for sq in ctx.all("SQUAD_TEMPLATE"):
            if not any(r.target in cfacs for r in sq.refs.get("faction", [])):
                continue
            new = {}
            for cat in ("squad", "squad2"):
                for r in sq.refs.get(cat, []):
                    lo, hi = max(1, round(r.v0 * C["squad_factor"])), max(1, round(r.v1 * C["squad_factor"]))
                    if (lo, hi) != (r.v0, r.v1):
                        new.setdefault(cat, []).append(Ref(r.target, lo, max(lo, hi), r.v2))
            if new:
                s.change(sq.sid, set_refs=new)
                s.report["crystal_squads_halved"] += 1

    # --- treasure in the lairs of chiefs with a bounty (rules treasure) ---
    TR = rules.get("treasure") or {}
    if TR:
        ex = re.compile(TR["exclude_rx"], re.I)
        book = re.compile(TR["book_rx"], re.I)
        pool = []
        for it in ctx.all("ITEM"):
            v, fn, nm = it.values.get("value", 0), it.values.get("item function", 0), it.name or ""
            if not isinstance(v, int) or v <= 0 or it.values.get("REMOVED") or fn not in TR["functions"] or ex.search(nm):
                continue
            if fn == 13 and (not book.search(nm) or v > TR.get("book_vmax", 10**9)):
                continue   # books: after the economy price rise (to 2500) must not fall into the expensive tiers
            pool.append((v, it.sid, nm))
        rng = random.Random(TR["seed"])
        lists = []
        tier_lists = {}   # T-009 step 3: tier id -> (list sid, spawn), for tools/streams/loot_places.py
        for t in TR["tiers"]:
            cand = sorted({p for p in pool if t["vmin"] <= p[0] <= t["vmax"]})
            if not cand:
                continue
            pick = rng.sample(cand, min(t["size"], len(cand)))
            vals = {"items count": 40, "money item prob": F32(0.0), "money item min": 0, "money item max": 0}
            if t.get("money"):
                vals.update({"money item prob": F32(t["money"][0]), "money item min": t["money"][1], "money item max": t["money"][2]})
            vl = s.new("VENDOR_LIST", "KMM Treasure " + t["id"], values=vals, refs={"items": [Ref(p[1], 100, 0, 0) for p in pick]})
            lists.append((vl.sid, t["spawn"]))
            tier_lists[t["id"]] = (vl.sid, t)
            s.report["treasure_items:" + t["id"]] = len(pick)
        lrx = re.compile(TR["leader_rx"], re.I)
        def lair_leader(sq):
            for r in sq.refs.get("leader", []):
                ch = ctx.M.get(r.target)
                if ch is not None and ch.type_name == "CHARACTER" and ch.values.get("unique") and (ch.refs.get("bounty factions") or lrx.search(ch.name or "")):
                    return True
            return False
        lair_sids = set()
        lair_owner = {}   # lair town sid -> faction name of its boss squad
        for town in ctx.all("TOWN"):
            sqs = [ctx.M[r.target] for c in ("residents", "roaming squads", "bar squads") for r in town.refs.get(c, []) if r.target in ctx.M]
            if not any(sq.type_name in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") and lair_leader(sq) for sq in sqs):
                continue
            lair_owner[town.sid] = next((ctx.M[r.target].name for sq in sqs if sq.type_name in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") and lair_leader(sq)
                                         for r in sq.refs.get("faction", []) if r.target in ctx.M), None)
            if town.refs.get("bar squads") or any(sq.values.get("is trader") for sq in sqs):
                s.report["treasure_skip_city"] += 1   # towns with bars/traders: the barrels have owners
                continue
            s.add_refs(town.sid, "loot spawn", [Ref(sid, sp[0], sp[1], 0) for sid, sp in lists])
            s.report["treasure_lairs"] += 1
            lair_sids.add(town.sid)
        ctx._treasure = {"pool": pool, "tiers": tier_lists, "owner": {k: v for k, v in lair_owner.items() if k in lair_sids}, "rules": TR}
        ruins_fill(ctx, s, TR.get("ruins") or {}, lair_sids)
        # relic weapon at dangerous/ancient points (rules treasure.edge_lairs): one item per point, small chance
        EL = TR.get("edge_lairs") or {}
        if EL:
            erng = random.Random(TR["seed"] + 7)
            # one source per relic: lair spawn items and the RelicRace champion prize are disjoint sets
            _lair = {i for g in EL["groups"] for i in g["items"]}
            _prize = {i for g in EL["groups"] for i in g.get("prize", [])}
            if _lair & _prize:
                raise RuntimeError("edge_lairs: relics in both lair spawn and champion prize: %s" % sorted(_lair & _prize)[:6])
            s.report["edge_relics_lair_only"] = len(_lair)
            s.report["edge_relics_prize_only"] = len(_prize)
            s.report["edge_relics_overlap"] = 0
            for g in EL["groups"]:
                grx = re.compile(g["name_rx"], re.I)
                items = [i for i in g["items"] if i in ctx.M]
                s.report["edge_missing_items:" + g["id"]] = len(g["items"]) - len(items)
                erng.shuffle(items)
                k = 0
                for town in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
                    if not items or not grx.search(town.name or "") or "override" in (town.name or "").lower():
                        continue
                    fres = (ctx.M[town.refs["faction"][0].target].refs.get("residents", []) if town.refs.get("faction") and town.refs["faction"][0].target in ctx.M and not town.values.get("residents override") else [])   # default faction shops too (The Eternal Laboratory)
                    if town.refs.get("bar squads") or any(ctx.M[r.target].values.get("is trader") for c in ("residents", "roaming squads") for r in town.refs.get(c, []) if r.target in ctx.M) or any(r.target in ctx.M and ctx.M[r.target].values.get("is trader") for r in fres):
                        continue
                    it = items[k % len(items)]
                    k += 1
                    vl = s.new("VENDOR_LIST", "KMM Relic " + g["id"] + " " + town.sid[:24], values={"items count": 1, "money item prob": F32(0.0), "money item min": 0, "money item max": 0}, refs={{"WEAPON": "weapons", "CROSSBOW": "crossbows", "ARMOUR": "clothing", "CONTAINER": "containers"}.get(ctx.M[it].type_name, "items"): [Ref(it, EL["chance"], 0, 0)]})
                    s.add_refs(town.sid, "loot spawn", [Ref(vl.sid, EL["spawn"][0], EL["spawn"][1], 0)])
                    s.report["edge_lairs:" + g["id"]] += 1

    # ZONE_FIX (2026-11-13, buildings overlapping in Heng): late mods restore deleted buildings with zone "snapshots" / roll back
    # moved buildings of an early mod (CATO <- Towns Expansion etc.) - KMM_Fix loads last and repeats
    # the intended state (tools/build/zone_fix.py). Switch: fix.json zone_fix.enabled.
    # ICON_FIX (2026-11-16): huge mod icons (1600-2500 px) render blank -> downscaled copies in KMM_Fix (tools/build/icon_fix.py)
    if rules.get("icon_fix", {}).get("enabled", True):
        import sys as _sys2
        if (KMM_ROOT + r"\tools\build") not in _sys2.path:
            _sys2.path.insert(0, (KMM_ROOT + r"\tools\build"))
        import icon_fix
        IF = rules.get("icon_fix", {})
        pairs = [(it.sid, it.values.get("icon")) for it in ctx.M.values()
                 if it.type_name == "ITEM" or isinstance(it.values.get("icon"), str)]
        pairs = [(sid, ic) for sid, ic in pairs if isinstance(ic, str) and ic and ctx.in_game(sid)]
        newv, ist = icon_fix.run(pairs, (KMM_ROOT + r"\build\KMM_Fix\icons"), IF.get("limit", 1024), IF.get("target", 512))
        for sid, v in newv.items():
            s.change(sid, values={"icon": v})
        # 19.11 (MyGUI 106x 'default_icon.png' not found): a 2D ITEM with no icon has nothing to draw (vanilla ITEMs all
        # carry one; ARMOUR/WEAPON are drawn from the model). An ITEM gets the vanilla icon of its class (item function:
        # the most common ./data icon of vanilla ITEMs), else the fallback icon (rules icon_fix.fallback).
        import collections as _col
        out_icons = (KMM_ROOT + r"\build\KMM_Fix\icons")
        fb = os.path.join(icon_fix.KENSHI, *IF.get("fallback", "data/items/icons/default_icon2.png").split("/"))
        vsrc = ("gamedata.base", "rebirth.mod", "Newwworld.mod", "Dialogue.mod")
        cls = _col.defaultdict(_col.Counter)
        for it in ctx.all("ITEM"):
            ic = (it.values.get("icon") or "").replace("/", "\\")
            if it.sid.split("-", 1)[-1] in vsrc and ic.lower().startswith(".\\data\\") and icon_fix.exists(ic):
                cls[it.values.get("item function")][ic] += 1
        best = {f: sorted(c.items(), key=lambda x: (-x[1], x[0]))[0][0] for f, c in cls.items() if f not in (0, None)}
        # icon file exists nowhere: ARMOUR, WEAPON and the like with a model get an empty icon (the game renders the
        # model, as for vanilla ones); an ITEM goes to the rescue below
        fmap = {k: v for k, v in (IF.get("map") or {}).items() if not k.startswith("_")}
        for sid in ist.pop("lost_sids", []):
            vv = ctx.M[sid].values
            if ctx.M[sid].type_name != "ITEM" and sid not in fmap and any(isinstance(vv.get(k), str) and vv.get(k).strip() for k in ("ground mesh", "mesh")):
                s.change(sid, values={"icon": ""})
                newv[sid] = ""
                s.report["icon_fix_auto"] += 1
        # any other icon the game cannot find: rules map, '.png' added, the class icon of an ITEM, or the fallback icon,
        # copied into KMM_Fix/icons
        for sid, ic in sorted(pairs):
            if sid in newv or icon_fix.exists(ic):
                continue
            nv, how = icon_fix.rescue(sid, ic, fmap, out_icons, fb)
            if how == "fallback" and ctx.M[sid].type_name == "ITEM" and best.get(ctx.M[sid].values.get("item function")):
                nv, how = best[ctx.M[sid].values.get("item function")], "class"
            if s.change(sid, values={"icon": nv}) is not None:
                newv[sid] = nv
                s.report["icon_fix_rescue_" + how] += 1
        # an ITEM that never had an icon
        for it in sorted(ctx.all("ITEM"), key=lambda x: x.sid):
            cur = newv.get(it.sid, it.values.get("icon"))
            if not ctx.in_game(it.sid) or (isinstance(cur, str) and cur.strip()):
                continue
            nv = best.get(it.values.get("item function"))
            how = "class"
            if nv is None:
                nv, how = icon_fix.rescue(it.sid, "none.png", {}, out_icons, fb)
            if s.change(it.sid, values={"icon": nv}) is not None:
                s.report["icon_fix_empty_item_" + how] += 1
        for k, v in ist.items():
            s.report["icon_fix_" + k] = v
        if ist["failed"]:
            raise RuntimeError("icon_fix: failed to write %d icons" % ist["failed"])
    if rules.get("zone_fix", {}).get("enabled", True):
        import os as _os
        import sys as _sys
        _d = (KMM_ROOT + r"\tools\build")
        if _d not in _sys.path:
            _sys.path.insert(0, _d)
        import zone_fix
        _rc = rules["zone_fix"].get("remove_camps") or {}
        _ac = json.load(open(_os.path.join(KMM_ROOT, "rules", "streams", "relics.json"), encoding="utf-8")).get("astartes_chapters", {})
        _camps = [x[0] for x in _ac.get("remove_camps", [])] if _rc.get("enabled") and _ac.get("enabled") else []
        _rf = float(_rc.get("radius_factor", 3.0))
        zr = zone_fix.write(_os.path.join(KMM_ROOT, "build", "KMM_Fix", "leveldata"), rules["zone_fix"].get("late_losers", []), _camps, _rf)
        if zr.get("bad"):
            raise RuntimeError("zone_fix: unreadable zone files: " + "; ".join(zr["bad"][:5]))
        s.report["zone_fix_zones"] = zr["zones"]
        s.report["zone_fix_deletions"] = zr["deletions"]
        s.report["zone_fix_restored_edits"] = zr["restored_edits"]
        s.report["zone_fix_lost_by_late"] = zr.get("lost_by_late", 0)
    import rw_world
    rw_world.apply(ctx, s, rules.get("reactive_world") or {})        # Reactive World: one owner per town override, explicit deletions
    rw_world.keep_towns(ctx, s, rules.get("reactive_world") or {})   # after zone_fix (it clears build/KMM_Fix/leveldata)
    if rules.get("zone_fix", {}).get("enabled", True) and _camps:
        s.report["camp_towns_removed"] = len(_camps)
        for _r in zone_fix.add_camp_towns(_os.path.join(KMM_ROOT, "build", "KMM_Fix", "leveldata", "leveldata.level"), _camps, _rf):
            if _r.get("error"):
                raise RuntimeError("remove_camps: " + _r["camp"] + ": " + _r["error"])   # merges after keep_towns (it rewrites the level file)
    import elite_trophy
    off_shelf = {x["sid"] for x in (rules.get("junk_unlink") or {}).get("unlink", []) if x.get("shop_copies")}
    elite_trophy.apply(ctx, s, off_shelf)   # rules/elite_trophy.json, off by default; must stay the last step (new records at the end)
    import synergy
    syn = synergy.apply(ctx, s)   # rules/synergy.json; after elite_trophy so every other stream's output is visible; new records go after all existing ones
    import living
    living.apply(ctx, s, syn)   # rules/living.json (course 19.11); after synergy: its world states and registry
    import wanted
    wanted.apply(ctx, s)   # rules/wanted.json: rewards, posters, slaver and liberator captains, death items; before the steps that copy characters and squads
    import gang_fates
    gang_fates.apply(ctx, s, syn)   # rules/gang_fates.json (docs/decisions/0014); after living: it gates the squads and campaigns of both; fixed sids
    import turf
    turf.apply(ctx, s, syn)   # rules/turf.json (docs/decisions/0013 stage 8); after gang_fates: it reads its states; fixed sids
    import base_raids
    base_raids.apply(ctx, s, syn)   # rules/base_raids.json (criminal-paths 4 items 8, 10): dead campaign links, pact switches, hunger spawns; fixed sids 810000+
    import war
    war.apply(ctx, s)   # rules/war.json: a war campaign per landed faction without a usable assault, asked for by the director only; fixed sids 831000+
    import medical
    medical.apply(ctx, s)   # rules/medical.json (docs/ideas/substances.md 5-6): Apothecary trader and prices, Flesh Shop list; fixed sids 812000+
    import debt
    debt.apply(ctx, s, syn)   # rules/debt.json (docs/ideas/debt.md): bank refusals become bounty and recovery, Blackshifter loans and collection; fixed sids 813000+
    import castaway
    castaway.apply(ctx, s, rules.get("castaway_world") or {}, ctx._castaway_start, syn)   # the Castaway world flag
    import pa_zone
    pa_zone.apply(ctx, s, rules.get("pa_zone") or {})   # power armour out of civilization (playtest 21.11); refs only
    stronghold_fortification(ctx, s, rules.get("stronghold_fortification") or {})   # v7.8 purposeful fortification of iconic faction strongholds (Rebirth, Blister Hill, World's End); before bar_caps so added residents stay capped
    import bar_caps
    bar_caps.apply(ctx, s, syn)   # T-006 step 3: bars and town staff within their place cap; after every step that dresses them
    import loot_places
    loot_places.apply_shops(ctx, s, syn)   # T-009 step 3: one shop list per culture for its traders; after elite_trophy so a list is never swapped for a shop copy
    loot_places.apply(ctx, s, syn)   # T-009 step 3: lair treasure by the owner's loot group (rewrites the refs the treasure step added)
    import cyber
    cyber.apply(ctx, s, syn)   # T-014 step 2: limb prices, limb shops and loot, augmented warbands (rules/streams/cyber.json)
    import economy
    economy.ammo_supply(ctx, s)   # B9: a list that sells a gun sells its ammo; after every step that fills or copies shop lists
    RSr = rules.get("race_slots") or {}
    mon_rep = {}
    if race_state is not None and RSr.get("enabled"):
        import races
        races.fit_lists(ctx, s, race_state["fit"])   # equipment-only link (race_slots.fit_as), after every step that adds items
        races.astartes_bonus(ctx, s, rules.get("astartes_bonus"))   # decision 54: Greenlander bonus weapons act on Astartes
        mon_rep = races.monsters(ctx, s, RSr, race_state["forbidden"])   # T-012 step 4: monsters bare except their own gear (after every step that adds characters)
    import astartes
    astartes.apply(ctx, s, rules.get("astartes") or {})   # Astartes as humans who arouse wariness; after every step that adds dialogues (fixed sids)
    import start_content
    start_content.apply(ctx, s, start_content.load_rules())   # start_content: start squads of mods into their own start town (rules/start_content.json; no new records); before recruits
    import recruits
    recruits.apply(ctx, s, recruits.load_rules())   # recruits: audit, join coverage, hire contracts, price bands (rules/recruits.json; fixed sids 826000+); after astartes and bar_caps
    race_unlink(ctx, s, rules)   # refs only (no new records); after every step that adds squads or characters
    if race_state is not None and RSr.get("enabled"):
        races.report(ctx, s, race_state, mon_rep)   # per-race slot report data/race_slots.json; fails when a mod race lacks an item of its base
    import races as _races
    _races.unlink_placeholders(ctx, s, rules.get("race_placeholders") or {})   # T-010: unused placeholder races leave the item race lists; refs only, after the race report
    living.guard_bars(ctx, s)   # bar and Drifters squads of KMM: no RELIC, no power armour, no forbidden race
    pa_zone.guard(ctx, s, rules.get("pa_zone") or {})   # no power-armour squad in civilized towns and biomes
    import visitor_strength
    visitor_strength.apply(ctx, s)   # T-007 step 4: foreign visitors of civilized towns not stronger than the guards (cull, then fail on the rest)
    town_crowd_cap(ctx, s, rules.get("town_crowd_cap") or {})   # v3.1 unified town squad consolidation: prevent 300+ NPC overcrowding in The Hub & towns
    roaming_spawn_unifier(ctx, s, rules.get("roaming_spawn_unifier") or {})   # v5.0 unified roaming ecosystem: normalize 29 overlapping homeless-spawn mods under one weight budget
    wanted.follow(ctx, s, syn)   # after the last step that copies or strips characters: states follow the placed body, lost research gets a carrier
    asset_fix(ctx, s, rules)   # values only (no new records)
    mesh_swap(ctx, s, rules)   # values only (no new records)
    tex_fix(ctx, s, rules)   # values only (no new records)
    vanilla_combat(ctx, s, rules.get("vanilla_combat") or {})   # values and ref values only; before ck_off, whose child stubs copy adult races
    race_part_health(ctx, s, rules.get("race_part_health") or {})   # ref values only
    race_editor(ctx, s, rules.get("race_editor") or {})   # values only; after the race reports, which read `playable`
    balance_clamp(ctx, s, rules.get("balance_clamp") or {})   # Phase 6 surgical cross-mod balance pass
    import ck_off
    ck_off.apply(ctx, s, rules.get("ck_off") or {})   # Children of Kenshi out of the game: stubs with sids of the save (no sequential sids)
    field_fold(ctx, s, rules)   # T-015 D1: other visible text fields (unexplored town names, campaign display names) to English
    font_fold(ctx, s, rules)   # last: sees every text written above, changes values only (no new records)
    names_audit(ctx, s, rules)   # the check behind it: the final world, late world mods included, has no foreign-script visible text
    world_checks(ctx, s, rules)   # read only: which campaigns can start, and the relation table of the powers


def balance_clamp(ctx, s, BC):
    """Phase 6 surgical cross-mod balance pass (rules/streams/fix.json -> balance_clamp):
    clamps extreme 40K/mod outliers, broken zero prices, early-zone spawns/nests, crafting exploits, and dangling refs."""
    if not BC.get("enabled"):
        return
    import re as _re
    F32 = kmod.F32
    # Skip fields explicitly owned by KMM_Relics to avoid cross-stream CONFLICT errors in verify_all
    relics_owned = {}
    relics_path = os.path.join(KMM_ROOT, "build", "KMM_Relics", "KMM_Relics.mod")
    if os.path.exists(relics_path):
        rm = kmod.read(relics_path)
        for rit in rm.items:
            if rit.values:
                relics_owned[rit.sid] = set(rit.values.keys())
    def _relics_owns(sid, fld):
        return fld in relics_owned.get(sid, ())
    def _vget(it, k, d=0.0):
        ov = s.mb.items.get(it.sid)
        if ov and k in ov.values:
            val = ov.values[k]
        else:
            val = it.values.get(k, d)
        return val
    def _is_num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool)
    def _live_refs(it, cat):
        ov = s.mb.items.get(it.sid)
        if ov and cat in ov.refs:
            return [r for r in ov.refs[cat] if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
        return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]

    # 1. Character stat sanity (incl. Beep trader 200->35)
    cap = float(BC.get("char_stat_cap", 110))
    for sid, vals in (BC.get("char_overrides") or {}).items():
        if sid in ctx.M or sid in s.mb.items:
            s.change(sid, values={k: int(v) if isinstance(v, int) else F32(v) for k, v in vals.items() if not _relics_owns(sid, k)})
            s.report["bc_char_override"] += 1
    for it in ctx.all("CHARACTER"):
        upd = {}
        for fld in ("combat stats", "ranged stats"):
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and v > cap + 5:
                upd[fld] = F32(cap) if isinstance(v, float) else int(cap)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_char_clamped"] += 1

    # 2. Crossbow / firearm range, bleed, damage, and fast-reload sanity
    max_rng = int(BC.get("crossbow_max_range", 1800))
    max_bld = float(BC.get("crossbow_max_bleed", 4.0))
    max_dmg = float(BC.get("crossbow_max_dmg", 210))
    max_dmg_min = float(BC.get("crossbow_max_dmg_min", 165))
    rel_lo = float(BC.get("firearm_min_reload_lo", 3.2))
    rel_hi = float(BC.get("firearm_min_reload_hi", 4.2))
    gun_rx = _re.compile(r"(flintlock|tanegashima|line rifle|musket|pistol|revolver|shotgun|autogun|lasgun|bolter|plasma|melta|gauss|cannon|rifle|jezail)", _re.I)
    bow_rx = _re.compile(r"(bow|sling|harpoon|blowgun|toothpick|eagle|ranger|spring bat)", _re.I)
    for it in ctx.all("CROSSBOW"):
        upd = {}
        for fld in ("range", "range 1"):
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and v > max_rng:
                upd[fld] = int(max_rng)
        for fld in ("bleed mult", "bleed mult 1"):
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and v > max_bld:
                upd[fld] = F32(max_bld)
        for fld in ("pierce damage max 0", "pierce damage max 1"):
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and v > max_dmg:
                upd[fld] = F32(max_dmg)
        for fld in ("pierce damage min 0", "pierce damage min 1"):
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and v > max_dmg_min:
                upd[fld] = F32(max_dmg_min)
        nm = it.name or ""
        if gun_rx.search(nm) and not bow_rx.search(nm):
            for fld in ("reload time min", "reload time min 1"):
                if _relics_owns(it.sid, fld):
                    continue
                v = _vget(it, fld, None)
                if _is_num(v) and 0 < v < rel_lo:
                    upd[fld] = F32(rel_lo)
            for fld in ("reload time max", "reload time max 1"):
                if _relics_owns(it.sid, fld):
                    continue
                v = _vget(it, fld, None)
                if _is_num(v) and 0 < v < rel_hi:
                    upd[fld] = F32(rel_hi)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_gun_clamped"] += 1

    # 3. Melee weapon penetration & weight sanity
    max_pen = float(BC.get("weapon_max_pen", 0.55))
    for it in ctx.all("WEAPON"):
        upd = {}
        if not _relics_owns(it.sid, "armour penetration"):
            p = _vget(it, "armour penetration", None)
            if _is_num(p) and p > max_pen:
                upd["armour penetration"] = F32(max_pen)
        if ctx.origin.get(it.sid) == "wh40k_imperial_forces.mod" and not _relics_owns(it.sid, "weight kg"):
            wt = _vget(it, "weight kg", None)
            bl = _vget(it, "blunt damage multiplier", 0.0)
            if _is_num(wt) and wt <= 1.5 and _is_num(bl) and bl >= 0.8:
                upd["weight kg"] = F32(10.0)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_wpn_clamped"] += 1

    # 4. Armour multiplier clamps + zero relative price mult fix
    max_do = float(BC.get("armour_max_dmg_out", 1.25))
    max_cs = float(BC.get("armour_max_cspd", 1.15))
    max_ak = int(BC.get("armour_max_atk", 15))
    max_df = int(BC.get("armour_max_def", 15))
    for it in ctx.all("ARMOUR"):
        upd = {}
        if not _relics_owns(it.sid, "damage output mult"):
            v = _vget(it, "damage output mult", None)
            if _is_num(v) and v > max_do:
                upd["damage output mult"] = F32(max_do)
        if not _relics_owns(it.sid, "combat speed mult"):
            v = _vget(it, "combat speed mult", None)
            if _is_num(v) and v > max_cs:
                upd["combat speed mult"] = F32(max_cs)
        if not _relics_owns(it.sid, "attack mod"):
            v = _vget(it, "attack mod", None)
            if _is_num(v) and v > max_ak:
                upd["attack mod"] = max_ak
        if not _relics_owns(it.sid, "defence mod"):
            v = _vget(it, "defence mod", None)
            if _is_num(v) and v > max_df:
                upd["defence mod"] = max_df
        if not _relics_owns(it.sid, "relative price mult"):
            v = _vget(it, "relative price mult", None)
            if _is_num(v) and v == 0.0:
                upd["relative price mult"] = F32(1.0)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_arm_clamped"] += 1

    # 5. Extreme 40K race regen / blood clamps (float values in fcs.def)
    rcaps = BC.get("race_caps") or {}
    for it in ctx.all("RACE"):
        if it.name in rcaps:
            upd = {}
            for fld, capv in rcaps[it.name].items():
                if _relics_owns(it.sid, fld):
                    continue
                v = _vget(it, fld, None)
                if _is_num(v) and v > capv:
                    upd[fld] = F32(float(capv))
            if upd:
                s.change(it.sid, values=upd)
                s.report["bc_race_clamped"] += 1

    # 6. Restore Black Desert relic cache (712218-KMM_Fix.mod) items from source cache (799201-KMM_Fix.mod)
    if "799201-KMM_Fix.mod" in s.mb.items and "712218-KMM_Fix.mod" in s.mb.items:
        src_refs = s.mb.items["799201-KMM_Fix.mod"].refs.get("clothing", [])
        dst_it = s.mb.items["712218-KMM_Fix.mod"]
        if src_refs and not dst_it.refs.get("clothing"):
            dst_it.refs["clothing"] = [kmod.Ref(r.target, r.v0, r.v1, r.v2) for r in src_refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
            s.report["bc_black_desert_cache_restored"] = len(dst_it.refs["clothing"])

    # 7. Zero-price weapons/armour referenced by active VENDOR_LISTs
    sold = set()
    for vl in ctx.all("VENDOR_LIST"):
        for cat in ("weapons", "armour", "items", "crossbows", "gear", "clothing"):
            for r in _live_refs(vl, cat):
                sold.add(r.target)
    for tname, def_val, hi_val in (("WEAPON", 4500, 8000), ("ARMOUR", 3500, 7500)):
        for it in ctx.all(tname):
            if it.sid not in sold or _relics_owns(it.sid, "value"):
                continue
            v = _vget(it, "value", None)
            if not _is_num(v) or v <= 0:
                org = ctx.origin.get(it.sid, "")
                val = hi_val if (org in ("TEXT TEXTURE.mod", "40K Necrons.mod") or "Aspect of the Bull" in (it.name or "")) else def_val
                s.change(it.sid, values={"value": int(val)})
                s.report["bc_zero_price_fixed"] += 1

    # 7b. Phase 15: underpriced WH40K / Power Armour items (60-150c -> realistic military/relic floors)
    for tname, floor_tt, floor_imp in (("ARMOUR", 3500, 850), ("WEAPON", 4500, 1200), ("CROSSBOW", 5000, 1500)):
        for it in ctx.all(tname):
            if _relics_owns(it.sid, "value"):
                continue
            org = ctx.origin.get(it.sid, "")
            if org not in ("TEXT TEXTURE.mod", "wh40k_imperial_forces.mod"):
                continue
            v = _vget(it, "value", None)
            if _is_num(v) and 0 < v <= 250:
                new_v = floor_tt if org == "TEXT TEXTURE.mod" else floor_imp
                s.change(it.sid, values={"value": int(new_v)})
                s.report["bc_underpriced_40k_fixed"] += 1

    # 8. Early-zone spawn & nest balance
    glob_rm = set(BC.get("remove_global_spawns") or [])
    b_rm = {k: set(v) for k, v in (BC.get("biome_remove") or {}).items()}
    b_caps = BC.get("biome_caps") or {}
    for bg in ctx.all("BIOME_GROUP"):
        rm_set = glob_rm | b_rm.get(bg.name, set())
        caps_map = b_caps.get(bg.name) or {}
        if not rm_set and not caps_map:
            continue
        for cat in ("homeless spawns", "nests"):
            live = _live_refs(bg, cat)
            if not live:
                continue
            dele = [r.target for r in live if r.target in rm_set]
            if dele:
                s.change(bg.sid, del_refs={cat: dele})
                s.report["bc_spawn_removed"] += len(dele)
            for r in live:
                if r.target in rm_set or r.target not in caps_map:
                    continue
                lim = int(caps_map[r.target])
                if r.v0 > lim:
                    s.add_refs(bg.sid, cat, [kmod.Ref(r.target, lim, r.v1, r.v2)])
                    s.report["bc_spawn_capped"] += 1

    # 9. Broken vendor refs & crafting profit exploits
    for src_sid, dead_tgt in (BC.get("unlink_vendor_refs") or []):
        if src_sid in ctx.M:
            it = ctx.M[src_sid]
            for cat in list(it.refs.keys()):
                if any(r.target == dead_tgt for r in it.refs[cat]):
                    s.change(src_sid, del_refs={cat: [dead_tgt]})
                    s.report["bc_dead_vref_removed"] += 1
    for fsid, capv in (BC.get("craft_prod_caps") or {}).items():
        if fsid in ctx.M and not _relics_owns(fsid, "production mult"):
            v = _vget(ctx.M[fsid], "production mult", None)
            if _is_num(v) and v > capv:
                s.change(fsid, values={"production mult": F32(capv)})
                s.report["bc_craft_capped"] += 1

    # 11. Phase 23: negative CHARACTER stats, STATS template outliers, broken weights, Phoenix dangling ref, HN repair kits, early Musket spam
    for ch_sid in ("5025340-Rusty Raiders FACTION.mod",):
        if ch_sid in ctx.M and not _relics_owns(ch_sid, "stealth stats"):
            v = _vget(ctx.M[ch_sid], "stealth stats", None)
            if _is_num(v) and v < 0:
                s.change(ch_sid, values={"stealth stats": 0})
                s.report["bc_neg_stat_fixed"] += 1

    stats_skip = {"xp"}
    for st in ctx.all("STATS"):
        upd = {}
        for k, v in list(st.values.items()):
            if k in stats_skip or _relics_owns(st.sid, k):
                continue
            ov = _vget(st, k, v)
            if _is_num(ov) and isinstance(ov, float) and ov > 115.0:
                upd[k] = F32(110.0)
        if upd:
            s.change(st.sid, values=upd)
            s.report["bc_stats_template_clamped"] += 1

    weight_fixes = {
        "1531934-Prisoner_Food.mod": 0.5,
        "11-NewItemsGoR.mod": 50.0,
        "5008511-Backpack_CombatShell_B.mod": 30.0,
        "5009550-Fox_Town.mod": 30.0,
        "977-TEXT TEXTURE.mod": 50.0,
        "2010-TEXT TEXTURE.mod": 45.0,
        "4040-TEXT TEXTURE.mod": 40.0,
        "5007291-Japanese Swords.mod": 1.2,
        "74-NewItemsGoR.mod": 0.5,
        "69-NewItemsGoR.mod": 1.0,
        "2757820-GreatDirewolf.mod": 0.5,
        "1535155-Heroic Starts.mod": 5.0,
        "1535156-Heroic Starts.mod": 5.0,
        "1535158-Heroic Starts.mod": 5.0,
    }
    for wsid, new_w in weight_fixes.items():
        if wsid in ctx.M and not _relics_owns(wsid, "weight kg"):
            s.change(wsid, values={"weight kg": F32(new_w)})
            s.report["bc_weight_fixed"] += 1

    # Holy Lord Phoenix dead REMOVED item ref
    if "17225-Dialogue.mod" in ctx.M:
        s.change("17225-Dialogue.mod", del_refs={"inventory": ["590-Expanded Vanilla Armor.mod"]})
        s.report["bc_phoenix_dead_ref_removed"] += 1

    # Strip Skeleton Repair Kits from Holy Nation KMM_Fix guard clones
    sk_kits = {"97903-rebirth.mod", "18020-gamedata.base"}
    for hn_sid in ("832003-KMM_Fix.mod", "832005-KMM_Fix.mod", "832012-KMM_Fix.mod"):
        if hn_sid in s.mb.items:
            inv = s.mb.items[hn_sid].refs.get("inventory", [])
            kept = [r for r in inv if r.target not in sk_kits]
            if len(kept) != len(inv):
                s.mb.items[hn_sid].refs["inventory"] = kept
                s.report["bc_hn_kit_stripped"] += (len(inv) - len(kept))

    # Lower extreme Musket spawn weight (250 -> 15) in swamp/Hub blackmarket crossbow shop lists
    for vl_sid in ("95774-rebirth.mod", "700116-KMM_Fix.mod"):
        if vl_sid in s.mb.items:
            cbs = s.mb.items[vl_sid].refs.get("crossbows", [])
            for idx, r in enumerate(cbs):
                if r.target == "78-Endgame Building.mod" and r.v0 > 15:
                    cbs[idx] = kmod.Ref(r.target, 15, r.v1, r.v2)
                    s.report["bc_early_musket_weight_capped"] += 1
        elif vl_sid in ctx.M:
            cbs = ctx.M[vl_sid].refs.get("crossbows", [])
            for r in cbs:
                if r.target == "78-Endgame Building.mod" and r.v0 > 15:
                    s.change(vl_sid, set_refs={"crossbows": [kmod.Ref(r.target, 15, r.v1, r.v2)]})
                    s.report["bc_early_musket_weight_capped"] += 1
                    break

    # 12a. Regional Climate Wardrobe Adaptation (prevent weak faction extinction & make expedition gear vital)
    def _add_weather_prot(it, kinds, min_amt):
        if _relics_owns(it.sid, "weather protection amount"):
            return False
        cur_amt = _vget(it, "weather protection amount", 0.0)
        if not _is_num(cur_amt):
            cur_amt = 0.0
        slots_cur = []
        existing = set()
        for idx in range(4):
            fk = f"weather protection{idx}"
            val = _vget(it, fk, None)
            if val is not None and _is_num(val):
                iv = int(val)
                slots_cur.append(iv)
                if iv > 0:
                    existing.add(iv)
            else:
                break
        needed = [k for k in kinds if k not in existing]
        upd = {}
        if float(cur_amt) < float(min_amt) - 1e-4:
            upd["weather protection amount"] = F32(float(min_amt))
        if needed:
            # Fill any zero slots first, then append contiguously up to index 3 (ArmourData.NumberedKinds stops at first missing key)
            merged = list(slots_cur)
            for k in needed:
                placed = False
                for idx in range(len(merged)):
                    if merged[idx] == 0:
                        merged[idx] = int(k)
                        placed = True
                        break
                if not placed and len(merged) < 4:
                    merged.append(int(k))
            for idx, iv in enumerate(merged):
                fk = f"weather protection{idx}"
                if _relics_owns(it.sid, fk):
                    continue
                if idx >= len(slots_cur) or slots_cur[idx] != iv:
                    upd[fk] = int(iv)
        if not upd:
            return False
        s.change(it.sid, values=upd)
        s.report["bc_weather_prot_armour"] += 1
        return True

    _wp_exact = {
        # Core coats
        "3061-gamedata.base": ([1, 2, 3], 0.80),    # Dustcoat: add DustStorm alongside Acid+Burning
        "2165-gamedata.base": ([1, 2, 5], 0.70),    # Longcoat: add DustStorm+Rain alongside Acid
        # Desert bandanas (Starving Bandits, Dust Bandits, Red Sabres, Swampers, early players)
        "2222-chris_r.mod": ([1], 0.45),            # Bandana
        "98563-rebirth.mod": ([1], 0.45),           # Black Bandana
        "98562-rebirth.mod": ([1], 0.45),           # Red Bandana
        # Weak-faction wasteland rags & jackets
        "2309-clothes_v1.mod": ([1], 0.40),         # Rag Shirt
        "42060-rebirth.mod": ([1], 0.40),           # Black Rag Shirt
        "51642-rebirth.mod": ([1], 0.40),           # Dyed Rag Shirt
        "42021-rebirth.mod": ([1], 0.40),           # Holy Servant Rags
        "2307-clothes_v1.mod": ([1], 0.40),         # Armoured Rags
        "2304-clothes_v1.mod": ([1, 5], 0.45),      # Drifter's Leather Jacket
        "2163-gamedata.base": ([1, 5], 0.45),       # Trader's Leathers
        "2283-gamedata.base": ([1, 5], 0.45),       # Mercenary Leather Armour
        "2154-gamedata.base": ([1, 5], 0.45),       # Assassin's Rags
        "2151-gamedata.base": ([1, 5], 0.45),       # Ninja Rags
        # Swamp & rain headgear
        "575-gamedata.base": ([1, 2, 5], 0.45),     # Straw Hat
        "2185-gamedata.base": ([2, 5], 0.45),       # Rattan Hat
        "2227-chris_r.mod": ([2, 5], 0.45),         # Iron Hat
        "45556-changes_otto.mod": ([1, 2, 5], 0.75),# Basket Hat
        "1534055-Newwworld Plus.mod": ([1, 2, 5], 0.45),  # Sandogasa
        # Enclosed / visored regional helmets (Dust Bandits, Reavers, HN, Shek, Swampers)
        "2203-gamedata.base": ([1], 0.45),          # Spiked Helmet
        "2149-gamedata.base": ([1], 0.45),          # Tin Can
        "2198-gamedata.base": ([1], 0.45),          # Flared Helmet
        "2201-gamedata.base": ([1], 0.45),          # Masked Helmet
        "18962-gamedata.base": ([1], 0.45),         # Armoured Face Plates
        "2226-chris_r.mod": ([1], 0.45),            # Paladin's Heavy Hachigane
    }
    for wp_sid, (wp_kinds, wp_min) in _wp_exact.items():
        if wp_sid in ctx.M:
            _add_weather_prot(ctx.M[wp_sid], wp_kinds, wp_min)

    _rx_desert_head = _re.compile(r"\b(bandana|scarf|shemagh|shroud|veil|turban|tagelmust|wrap|goggles|dust\s*mask|sand\s*mask|desert\s*hood)\b", _re.I)
    _rx_desert_mask = _re.compile(r"\b(goggles|dust\s*mask|sand\s*mask|wrap|tagelmust|turban|shemagh)\b", _re.I)
    _rx_coat = _re.compile(r"\b(duster|dustcoat|trench|cloak|poncho|raincoat|mantle|cape|overcoat|greatcoat|nomad)\b", _re.I)
    _rx_swamp_hat = _re.compile(r"\b(straw|rattan|basket|sandogasa|conical|swamp|rain|wide\s*hat|kasa)\b", _re.I)
    for it in ctx.all("ARMOUR"):
        if it.sid in _wp_exact:
            continue
        nm = it.name or ""
        sl = _vget(it, "slot", None)
        cur_amt = _vget(it, "weather protection amount", 0.0)
        if not _is_num(cur_amt):
            cur_amt = 0.0
        if sl in (3, 4, 11) and _rx_desert_head.search(nm) and cur_amt < 0.45:
            _add_weather_prot(it, [1], 0.55 if _rx_desert_mask.search(nm) else 0.45)
        elif sl == 5 and _rx_coat.search(nm) and cur_amt < 0.45:
            _add_weather_prot(it, [1, 5], 0.50)
        elif sl == 3 and _rx_swamp_hat.search(nm):
            extra = [1, 2, 5] if any(w in nm.lower() for w in ("basket", "straw", "sandogasa")) else [2, 5]
            _add_weather_prot(it, extra, 0.45)

    # 12b. Deep 632-Mod Outlier Clamps (Balance Pass #4)
    _limb_fields = (
        "strength mult", "dexterity mult", "athletics mult", "ranged mult", "stealth mult", "thievery mult",
        "strength mult 1", "dexterity mult 1", "athletics mult 1", "ranged mult 1", "stealth mult 1", "thievery mult 1",
    )
    for it in ctx.all("LIMB_REPLACEMENT"):
        upd = {}
        for fld in _limb_fields:
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and float(v) > 1.35:
                upd[fld] = F32(1.35)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_p4_limb_clamped"] += 1

    _heavy_mech_stealth = {
        "18011-Ancient Empire Samurai.mod", "18012-Ancient Empire Samurai.mod", "18015-Ancient Empire Samurai.mod",
        "18928-Ancient Empire Samurai.mod", "18930-Ancient Empire Samurai.mod", "18931-Ancient Empire Samurai.mod",
    }
    _arm_p4_caps = (
        ("athletics mult", 1.25),
        ("dodge mult", 1.30),
        ("dexterity mult", 1.25),
        ("asassination mult", 1.40),
    )
    for it in ctx.all("ARMOUR"):
        upd = {}
        st_cap = 0.90 if it.sid in _heavy_mech_stealth else 1.45
        if not _relics_owns(it.sid, "stealth mult"):
            sv = _vget(it, "stealth mult", None)
            if _is_num(sv) and float(sv) > st_cap:
                upd["stealth mult"] = F32(st_cap)
        for fld, capv in _arm_p4_caps:
            if _relics_owns(it.sid, fld):
                continue
            v = _vget(it, fld, None)
            if _is_num(v) and float(v) > capv:
                upd[fld] = F32(capv)
        if upd:
            s.change(it.sid, values=upd)
            s.report["bc_p4_arm_clamped"] += 1

    for it in ctx.all("WEAPON"):
        nm = it.name or ""
        if nm.startswith("_") or it.sid == "1535105-Throes of Obedience.mod":
            continue
        if _relics_owns(it.sid, "bleed mult"):
            continue
        v = _vget(it, "bleed mult", None)
        if _is_num(v) and float(v) > 2.20:
            s.change(it.sid, values={"bleed mult": F32(2.20)})
            s.report["bc_p4_wpn_bleed_clamped"] += 1

    _rx_animal_bag = _re.compile(r"(garru|bull|pack\s*beast|animal|dog|bonedog|crab|goat)", _re.I)
    for it in ctx.all("CONTAINER"):
        if _rx_animal_bag.search(it.name or ""):
            continue
        if _relics_owns(it.sid, "stackable bonus mult"):
            continue
        v = _vget(it, "stackable bonus mult", None)
        if _is_num(v) and float(v) > 10.0:
            s.change(it.sid, values={"stackable bonus mult": F32(10.0)})
            s.report["bc_p4_bag_clamped"] += 1


def town_crowd_cap(ctx, s, CC):
    """v3.1 unified town squad consolidation (rules/streams/fix.json town_crowd_cap): trims excess filler bar/resident
    squads from crowd-stacking mods when a town exceeds max_bar_squads or max_hub_residents. Preserves vanilla, KMM_*,
    unique-character squads, traders, and gate guards. Pure del_refs (no new records, no sid shift)."""
    if not CC.get("enabled"):
        return
    filler_mods = set(CC.get("filler_mods", []))
    hub_sid = CC.get("hub_sid", "18919-Newwworld.mod")
    max_bar_hub = int(CC.get("max_bar_hub", 10))
    max_bar_town = int(CC.get("max_bar_town", 14))
    max_res_hub = int(CC.get("max_res_hub", 16))
    max_res_town = int(CC.get("max_res_town", 22))
    max_filler_v0 = int(CC.get("max_filler_v0", 2))
    max_any_v0 = int(CC.get("max_any_v0", 0))
    DEL = kmod.DELETED_REF

    def is_protected(sq_sid):
        org = ctx.origin.get(sq_sid, "")
        if org in ("gamedata.base", "rebirth.mod", "Newwworld.mod", "Dialogue.mod") or str(org).startswith("KMM_"):
            return True
        if org not in filler_mods:
            return True
        sq = ctx.M.get(sq_sid)
        if sq is None or sq.type_name != "SQUAD_TEMPLATE":
            return True
        if sq.values.get("is trader"):
            return True
        nm = (sq.name or "").lower()
        if "gate" in nm or "guard" in nm or "police" in nm or "shop" in nm or "barman" in nm or "merchant" in nm:
            return True
        for cat in ("leader", "squad", "squad2"):
            for r in sq.refs.get(cat, []):
                ch = ctx.M.get(r.target)
                if ch is not None and ch.values.get("unique"):
                    return True
        return False

    for tw in ctx.all("TOWN"):
        if tw.values.get("REMOVED") or not ctx.in_game(tw.sid):
            continue
        cur = s.mb.resolve(tw.sid)
        # 1. Bar squads cap across all towns + cap inflated v0 multipliers on filler squads (e.g. Towns Expansion v0=30)
        bars = [r for r in cur.refs.get("bar squads", []) if (r.v0, r.v1, r.v2) != DEL]
        dropped_b = set()
        cap_b = max_bar_hub if tw.sid == hub_sid else max_bar_town
        if len(bars) > cap_b:
            trim_cands = [r.target for r in bars if not is_protected(r.target)]
            need = min(len(trim_cands), len(bars) - cap_b)
            if need > 0:
                drop = sorted(trim_cands)[-need:]
                dropped_b = set(drop)
                s.change(tw.sid, del_refs={"bar squads": drop})
                for t in drop:
                    s.overrides.add((tw.sid, f"r:bar squads>{t}"))
                s.report["crowd_cap_bar_trimmed"] += len(drop)
                s.report["crowd_cap_towns"] += 1
        v0_bar = [Ref(r.target, max_filler_v0, r.v1, r.v2) for r in bars
                  if r.target not in dropped_b and r.v0 > max_filler_v0 and not is_protected(r.target)]
        if max_any_v0 > 0:
            done_b = {u.target for u in v0_bar}
            for r in bars:
                if r.target not in dropped_b and r.target not in done_b and r.v0 > max_any_v0:
                    sq = ctx.M.get(r.target)
                    if sq is not None and not sq.values.get("is trader"):
                        v0_bar.append(Ref(r.target, max_any_v0, r.v1, r.v2))
        if v0_bar:
            s.change(tw.sid, set_refs={"bar squads": v0_bar})
            for u in v0_bar:
                s.overrides.add((tw.sid, f"r:bar squads>{u.target}"))
            s.report["crowd_cap_v0_clamped"] += len(v0_bar)
        # 2. Resident overcrowding cap across The Hub & major towns + cap inflated v0 multipliers (e.g. Hub Civilian shack v0=15)
        res = [r for r in cur.refs.get("residents", []) if (r.v0, r.v1, r.v2) != DEL]
        dropped_r = set()
        cap_r = max_res_hub if tw.sid == hub_sid else max_res_town
        if len(res) > cap_r:
            trim_r = [r.target for r in res if not is_protected(r.target)]
            need_r = min(len(trim_r), len(res) - cap_r)
            if need_r > 0:
                drop_r = sorted(trim_r)[-need_r:]
                dropped_r = set(drop_r)
                s.change(tw.sid, del_refs={"residents": drop_r})
                for t in drop_r:
                    s.overrides.add((tw.sid, f"r:residents>{t}"))
                s.report["crowd_cap_res_trimmed"] += len(drop_r)
        v0_res = [Ref(r.target, max_filler_v0, r.v1, r.v2) for r in res
                  if r.target not in dropped_r and r.v0 > max_filler_v0 and not is_protected(r.target)]
        if max_any_v0 > 0:
            done_r = {u.target for u in v0_res}
            for r in res:
                if r.target not in dropped_r and r.target not in done_r and r.v0 > max_any_v0:
                    sq = ctx.M.get(r.target)
                    nm = (sq.name or "").lower() if sq is not None else ""
                    if sq is not None and not sq.values.get("is trader") and "gate" not in nm and "shop" not in nm and "barman" not in nm:
                        v0_res.append(Ref(r.target, max_any_v0, r.v1, r.v2))
        if v0_res:
            s.change(tw.sid, set_refs={"residents": v0_res})
            for u in v0_res:
                s.overrides.add((tw.sid, f"r:residents>{u.target}"))
            s.report["crowd_cap_v0_clamped"] += len(v0_res)


def stronghold_fortification(ctx, s, SF):
    """v7.8 purposeful fortification of iconic faction strongholds (Rebirth, Blister Hill, World's End):
    adds lore-accurate elite garrison/patrol refs to key fortresses without creating new records or shifting SIDs."""
    if not SF.get("enabled"):
        return
    for entry in SF.get("items", []):
        tw_sid, sq_sid, cat = entry["town"], entry["squad"], entry.get("list", "residents")
        tw, sq = ctx.M.get(tw_sid), ctx.M.get(sq_sid)
        if tw is None or sq is None or tw.type_name != "TOWN" or sq.type_name != "SQUAD_TEMPLATE":
            continue
        v0, v1, v2 = entry.get("ref", [1, 100, 0])
        s.add_refs(tw_sid, cat, [Ref(sq_sid, int(v0), int(v1), int(v2))])
        s.overrides.add((tw_sid, f"r:{cat}>{sq_sid}"))
        s.report["stronghold_fortified"] += 1


def roaming_spawn_unifier(ctx, s, RS):
    """v5.0 unified roaming ecosystem (rules/streams/fix.json roaming_spawn_unifier): normalizes homeless-spawn weights
    across overlapping third-party squad/animal/civilian mods so no single mod floods a biome or causes chaotic gate
    pileups. Pure ref-value edits on existing BIOME_GROUP homeless spawns (no new records, no sid shift)."""
    if not RS.get("enabled"):
        return
    target_mods = set(RS.get("target_mods", []))
    max_w = int(RS.get("max_weight", 25))
    min_w = int(RS.get("min_weight", 3))
    mult = float(RS.get("weight_mult", 0.65))
    DEL = kmod.DELETED_REF
    for bg in ctx.all("BIOME_GROUP"):
        if bg.values.get("REMOVED") or not ctx.in_game(bg.sid):
            continue
        cur = s.mb.resolve(bg.sid)
        updates = []
        for r in cur.refs.get("homeless spawns", []):
            if (r.v0, r.v1, r.v2) == DEL:
                continue
            org = ctx.origin.get(r.target, "")
            if org not in target_mods:
                continue
            if r.v0 <= min_w:
                continue
            nw = max(min_w, min(max_w, int(round(r.v0 * mult))))
            if nw < r.v0:
                updates.append(Ref(r.target, nw, r.v1, r.v2))
        if updates:
            s.add_refs(bg.sid, "homeless spawns", updates)
            for u in updates:
                s.overrides.add((bg.sid, f"r:homeless spawns>{u.target}"))
            s.report["roaming_unifier_scaled"] += len(updates)
            s.report["roaming_unifier_biomes"] += 1


def town_squads(ctx, s, TS):
    """TOWN_SQUADS (wave A02, rules fix.json town_squads): a written squad that no list of any mod places gets one town entry. A squad
    already listed by a town (a mod update) is left alone and counted."""
    if not TS.get("enabled"):
        return
    M = ctx.M
    for x in TS["items"]:
        town, sq, cat = M.get(x["town"]), M.get(x["squad"]), x["list"]
        if town is None or town.type_name != "TOWN" or sq is None or sq.type_name != "SQUAD_TEMPLATE":
            raise KeyError(f"town_squads: {x['town']} / {x['squad']} not found")
        if any(r.target == sq.sid and (r.v0, r.v1, r.v2) != kmod.DELETED_REF
               for t in M.values() if t.type_name == "TOWN" for rs in t.refs.values() for r in rs):
            s.report["town_squads_already_listed"] += 1
            continue
        s.add_refs(town.sid, cat, [Ref(sq.sid, *x["ref"])])
        s.report["town_squads_placed"] += 1


CAMPAIGN_CHAIN = ("victory trigger", "loss trigger", "trigger player ally")


def _live_refs(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def campaign_reach(items):
    """{campaign sid: how it can start, None when nothing starts it} over `items` (sid -> record of the final world). Starts, as
    fcs.def describes them: territorial (flag, or "unlock campaign" spoken; chance per day > 0; listed by a faction), a dialogue
    line "trigger campaign" whose dialogue something holds, a character death or imprisonment trigger, a chain from a started
    campaign. A start by the runtime scripts is not read."""
    items = {k: v for k, v in items.items() if v is not None and v.values.get("REMOVED") is not True}
    camps = {k: v for k, v in items.items() if v.type_name == "FACTION_CAMPAIGN"}
    listed, held, parent = set(), set(), collections.defaultdict(list)
    for sid, it in items.items():
        talk = it.type_name in ("DIALOGUE", "DIALOGUE_LINE")
        if it.type_name == "FACTION":
            listed.update(r.target for r in _live_refs(it, "campaigns"))
        for cat in it.refs:
            for r in _live_refs(it, cat):
                if talk and cat == "lines":
                    parent[r.target].append(sid)
                elif r.target in items and items[r.target].type_name == "DIALOGUE":
                    held.add(r.target)

    def spoken(sid):
        todo, seen = [sid], set()
        while todo:
            x = todo.pop()
            if x in held:
                return True
            if x not in seen:
                seen.add(x)
                todo += parent.get(x, ())
        return False

    out = dict.fromkeys(sorted(camps))

    def daily(t):
        return float(camps[t].values.get("chance per day") or 0) > 0 and t in listed

    def start(t, how):
        if t in out and out[t] is None:
            out[t] = how

    for sid in out:
        if camps[sid].values.get("territorial triggers") and daily(sid):
            start(sid, "territorial")
    for sid, it in sorted(items.items()):
        for r in _live_refs(it, "trigger campaign"):
            if r.target in camps and r.v2 > 0 and spoken(sid):
                start(r.target, "dialogue")
        for r in _live_refs(it, "unlock campaign"):
            if r.target in camps and daily(r.target) and spoken(sid):
                start(r.target, "unlocked")
        if it.type_name == "CHARACTER":
            for cat in ("death triggers", "imprisonment triggers"):
                for r in _live_refs(it, cat):
                    start(r.target, "character")
    todo = [k for k, v in out.items() if v]
    while todo:
        c = camps[todo.pop()]
        for cat in CAMPAIGN_CHAIN:
            for r in _live_refs(c, cat):
                if r.target in out and out[r.target] is None and (r.v2 > 0 or cat == "trigger player ally"):
                    out[r.target] = "chain"
                    todo.append(r.target)
    return out


def campaign_audit(items):
    """-> {"started": {how: n}, "templates": [sid], "dead_npc": [sid], "dead_player": [sid]}. A template is an unstarted campaign that
    others inherit from; dead_npc names a character it marches on, every other dead campaign concerns the player's base or squad."""
    reach = campaign_reach(items)
    inherited = {r.target for it in items.values() if it is not None and it.type_name == "FACTION_CAMPAIGN"
                 for r in _live_refs(it, "inherits from")}
    dead = [k for k, v in reach.items() if v is None]
    npc = [k for k in dead if k not in inherited and _live_refs(items[k], "specific target NPC")]
    return {"started": dict(collections.Counter(v for v in reach.values() if v)), "templates": [k for k in dead if k in inherited],
            "dead_npc": npc, "dead_player": [k for k in dead if k not in inherited and k not in npc]}


def relation_drift(items, RC):
    """[(a, b, table value, world value)] of the ordered pairs of RC["powers"] whose relation differs from RC["table"]; a pair without
    a relation entry reads the faction's default relation, a pair without a table row reads 0."""
    out = []
    for a, asid in RC["powers"].items():
        fa = items.get(asid)
        if fa is None:
            raise KeyError(f"relation_check: {a} {asid} is not in the world")
        have = {r.target: r.v0 for r in _live_refs(fa, "relations")}
        for b, bsid in RC["powers"].items():
            if a == b:
                continue
            v = have.get(bsid, fa.values.get("default relation", 0))
            want = RC["table"].get(a, {}).get(b, 0)
            if v != want:
                out.append((a, b, want, v))
    return out


def world_checks(ctx, s, rules):
    """WORLD_CHECKS (wave A18, rules fix.json campaign_audit and relation_check): writes nothing but the build report."""
    CA, RC = rules.get("campaign_audit") or {}, rules.get("relation_check") or {}
    if not (CA.get("enabled") or RC.get("enabled")):
        return
    import pa_zone
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    items = {sid: W.get(sid) for sid in sorted(set(W.F) | set(s.mb.items)) if ctx.in_game(sid) and sid not in ctx.ghost}
    if CA.get("enabled"):
        a = campaign_audit(items)
        for how, n in sorted(a["started"].items()):
            s.report["campaigns_started_" + how] = n
        for k in ("templates", "dead_npc", "dead_player"):
            s.report["campaigns_" + k] = len(a[k])
        for k in ("dead_npc", "dead_player"):
            for sid in a[k]:
                s.report["campaigns_%s:%s [%s]" % (k, items[sid].name, sid)] = 1
    if RC.get("enabled"):
        drift = relation_drift(items, RC)
        s.report["relation_table_drift"] = len(drift)
        for a, b, want, v in drift:
            s.report["relation_drift:%s to %s: table %s, world %s" % (a, b, want, v)] = 1


def vanilla_combat(ctx, s, VC):
    """VANILLA COMBAT (playtest 27.11): combat mechanics other mods moved go back, as change records of KMM_Fix over them; the
    mods are not touched. constants: CONSTANTS keys, each value must equal what the vanilla files give. hit_chances: for every
    race whose combat anatomy the layer `mod` edits, val0 (chance to be hit) returns to the value the race had right before
    that layer; val1 (part health) and val2 stay as they ended up. races: named values of the three Astartes races."""
    if not VC.get("enabled"):
        return
    C = VC.get("constants") or {}
    if C.get("enabled"):
        vanilla = {}
        for _, m, _ in ctx.van:
            kmod.apply(vanilla, kmod.ModFile(items=[i for i in m.items if i.type_name == "CONSTANTS"]), removed=False)
        found = ctx.all("CONSTANTS")
        if len(found) != 1 or found[0].sid not in vanilla:
            raise RuntimeError("vanilla_combat: need exactly one CONSTANTS record that the vanilla files define")
        base, out = vanilla[found[0].sid].values, {}
        for k, v in sorted(C["values"].items()):
            if k not in base or kb_f32(base[k]) != kb_f32(v):
                raise RuntimeError("vanilla_combat: %r = %r in rules, the vanilla files give %r" % (k, v, base.get(k)))
            cur = s.mb.resolve(found[0].sid).values[k]
            if kb_f32(cur) != kb_f32(v):
                out[k] = int(v) if isinstance(base[k], int) else F32(v)
                s.report["vanilla_combat:%s %g -> %g" % (k, cur, v)] = 1
        if out:
            s.change(found[0].sid, values=out)
    H = VC.get("hit_chances") or {}
    if H.get("enabled"):
        cat, old, touched, theirs = "combat anatomy", {}, None, {}
        for n, m, _ in ctx.layers:
            if m is None or n in ctx.ghost_mods:
                continue
            races_of = [i for i in m.items if i.type_name == "RACE"]
            if n == H["mod"]:
                touched = sorted(i.sid for i in races_of if cat in i.refs and i.sid in old)
                theirs = {i.sid: {r.target: r.v0 for r in i.refs.get(cat, [])} for i in races_of}
                break
            kmod.apply(old, kmod.ModFile(items=races_of), removed=False)
        if not touched:
            raise RuntimeError("vanilla_combat: layer %r is missing or edits no combat anatomy" % H["mod"])
        for sid in touched:
            now = s.mb.resolve(sid)
            if now is None:
                continue
            was = {r.target: r.v0 for r in old[sid].refs.get(cat, [])}
            back = [Ref(r.target, was[r.target], r.v1, r.v2) for r in now.refs.get(cat, [])
                    if r.target in was and r.v0 != was[r.target] and r.v0 == theirs[sid].get(r.target)]   # a later mod's own value stays
            if back and s.change(sid, set_refs={cat: back}) is not None:
                s.report["vanilla_combat_races"] += 1
                s.report["vanilla_combat_hit_chances"] += len(back)
    A = VC.get("astartes") or {}
    if A.get("enabled"):
        for sid, spec in sorted(A["races"].items()):
            now = s.mb.resolve(ctx.find("RACE", spec["name"], sid).sid)
            out = {}
            for k, v in sorted(spec["values"].items()):
                if k not in now.values:
                    raise RuntimeError("vanilla_combat: race %s has no field %r" % (spec["name"], k))
                if kb_f32(now.values[k]) != kb_f32(v):
                    out[k] = F32(v)
                    s.report["vanilla_combat:%s %s %g -> %g" % (spec["name"], k, now.values[k], v)] = 1
            if out:
                s.change(sid, values=out)


def race_part_health(ctx, s, PH):
    """Every body part of the listed races: health (RACE combat anatomy val1) x factor; hit chance (val0) and val2 stay."""
    if not PH.get("enabled"):
        return
    cat = "combat anatomy"
    for sid, spec in sorted(PH["races"].items()):
        now = s.mb.resolve(ctx.find("RACE", spec["name"], sid).sid)
        parts = [r for r in now.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
        if not parts:
            raise RuntimeError("race_part_health: race %s has no combat anatomy" % spec["name"])
        out = [Ref(r.target, r.v0, int(round(r.v1 * spec["factor"])), r.v2) for r in parts]
        if s.change(sid, set_refs={cat: out}) is not None:
            s.report["race_part_health_parts"] += len(out)


def race_editor(ctx, s, RE):
    """The races of `hide` lose `playable` (character creation); nothing else about them changes, so characters that have
    them keep them. A start shown in the menu (not REMOVED, not cut with its mod) must not force a hidden race."""
    if not RE.get("enabled"):
        return
    hide = {}
    for x in RE["hide"]:
        it = ctx.M.get(x["sid"])
        if it is None or it.type_name != "RACE" or it.name != x["name"] or not x.get("why"):
            raise RuntimeError("race_editor: %s %r is not that race or has no reason" % (x["sid"], x["name"]))
        hide[x["sid"]] = x["name"]
    starts = {i.sid for i in ctx.all("NEW_GAME_STARTOFF")} | {i.sid for i in s.mb.items.values() if i.type_name == "NEW_GAME_STARTOFF"}
    for sid in sorted(starts - ctx.ghost - ctx.removed):
        st = s.mb.resolve(sid)
        if st.values.get("REMOVED") is True:
            continue
        forced = sorted(hide[r.target] for r in st.refs.get("force race", [])
                        if r.target in hide and (r.v0, r.v1, r.v2) != kmod.DELETED_REF)
        if forced:
            raise RuntimeError("race_editor: start %r forces hidden races: %s" % (st.name, ", ".join(forced)))
    for sid in sorted(hide):
        if s.mb.resolve(sid).values.get("playable", True) and s.change(sid, values={"playable": False}) is not None:
            s.report["race_editor_hidden"] += 1


def forbidden_races(ctx, RU=None):
    """Race sid -> group of the forbidden races (rules/streams/fix.json race_unlink.groups); {} when the step is off."""
    import re
    if RU is None:
        RU = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules", "streams", "fix.json"), encoding="utf-8")).get("race_unlink") or {}
    if not RU.get("enabled"):
        return {}
    M = ctx.M
    group_of = {}
    for g, G in sorted(RU["groups"].items()):
        if not G.get("enabled", True):
            continue
        rx = re.compile(G["race_rx"], re.I) if G.get("race_rx") else None
        keep = set(G.get("race_keep") or [])
        for r in ctx.all("RACE"):
            hit = r.sid in set(G.get("races") or []) or (rx and rx.search(r.name or "")) or                 any(r.sid.endswith(x) for x in G.get("race_sid_suffix", []))
            if hit and r.sid not in keep:
                group_of.setdefault(r.sid, g)
        miss = [x for x in G.get("races") or [] if x not in M or M[x].type_name != "RACE"]
        if miss:
            raise RuntimeError("race_unlink: group %s names races that do not exist: %s" % (g, miss))
    return group_of


def playable_left(M, mine, bad):
    """Forbidden races (sids in `bad`) that are still playable once this stream's own changes are laid over the view M."""
    out = []
    for sid in sorted(bad):
        it = mine.get(sid)
        v = it.values.get("playable") if it is not None and "playable" in it.values else M[sid].values.get("playable")
        if v:
            out.append("%s %s" % (sid, M[sid].name))
    return out


def race_unlink(ctx, s, rules):
    """Playtest 19.11: forbidden races (rules race_unlink.groups: children; soul bodies of Soulbody and Crystal City) are
    not spawned any more. Their race records stay (characters already in the save load by them); every spawn path loses
    them: they leave the race lists that make characters (CHARACTER race, FACTION races, RACE_GROUP races, squad race
    override, start force race) and lose playable; characters of forbidden races only, and race groups of forbidden races
    only, leave squads, unique replacement spawns, campaigns, starts and every other non-condition list; squads left with
    no member leave towns, bars, biomes, housemates, prisoners and starts. Dialogue and world-state conditions that name
    them are kept (they test, not spawn). CK's init scripts go with the mod (21.11: CK out of mods.cfg, tools/streams/ck_off.py). Any spawn-path ref to a forbidden race, character or emptied squad
    left over fails the build."""
    import re
    import kmod
    RU = rules.get("race_unlink") or {}
    if not RU.get("enabled"):
        return
    M = ctx.M
    group_of = forbidden_races(ctx, RU)
    bad = set(group_of)
    race_cats = RU["race_cats"]
    cond_types = set(RU["condition_types"])
    members = RU["squad_members"]

    def eff(it):   # refs of a record with this stream's own earlier changes
        own = s.mb.items.get(it.sid)
        if own is None or own is it:
            return it.refs
        return own.refs if own.change == kmod.CHANGE_NEW else it.refs

    for sid in sorted(bad):
        s.report["race_unlink_races:" + group_of[sid]] += 1
        if M[sid].values.get("playable") and s.change(sid, values={"playable": False}) is not None:
            s.report["race_unlink_unplayable"] += 1
    items = list(M.values()) + [i for i in s.mb.items.values() if i.change == kmod.CHANGE_NEW and i.sid not in M]
    items.sort(key=lambda i: i.sid)
    items = [i for i in items if ctx.in_game(i.sid)]
    gone = {}   # sid -> {cat: [targets]} removed by this step

    def drop(it, cat, targets):
        targets = sorted(set(targets))
        if not targets:
            return
        if it.change == kmod.CHANGE_NEW and s.mb.items.get(it.sid) is it:
            it.refs[cat] = [r for r in it.refs.get(cat, []) if r.target not in targets]
        elif s.change(it.sid, del_refs={cat: targets}) is None:
            return
        else:
            s.overrides.update((it.sid, "r:%s>%s" % (cat, t)) for t in targets)   # removal wins over earlier reweighting
        gone.setdefault(it.sid, {}).setdefault(cat, set()).update(targets)

    pure = set()   # characters and race groups made of forbidden races only
    for it in items:
        for cat in race_cats.get(it.type_name, []):
            rs = [r.target for r in eff(it).get(cat, [])]
            hit = [t for t in rs if t in bad]
            if not hit:
                continue
            if len(hit) == len(rs) and it.type_name in ("CHARACTER", "RACE_GROUP"):
                pure.add(it.sid)
                if it.type_name == "CHARACTER":
                    s.report["race_unlink_characters:" + group_of[hit[0]]] += 1
                continue
            drop(it, cat, hit)
            s.report["race_unlink_race_refs"] += len(hit)
    for it in items:
        if it.type_name in cond_types or it.sid in pure:
            continue
        for cat, rs in eff(it).items():
            hit = [r.target for r in rs if r.target in pure]
            if hit:
                drop(it, cat, hit)
                s.report["race_unlink_char_refs"] += len(hit)
    empty = set()
    for it in items:
        if it.type_name != "SQUAD_TEMPLATE":
            continue
        mem = [r.target for c in members for r in eff(it).get(c, [])]
        if mem and all(t in pure for t in mem):
            empty.add(it.sid)
    for it in items:
        if it.type_name in cond_types:
            continue
        for cat, rs in eff(it).items():
            hit = [r.target for r in rs if r.target in empty]
            if hit:
                drop(it, cat, hit)
                s.report["race_unlink_squad_refs"] += len(hit)
                s.report["race_unlink_squad_refs:%s.%s" % (it.type_name, cat)] += len(hit)
    s.report["race_unlink_pure"] = len(pure)
    s.report["race_unlink_squads"] = len(empty)
    # a town whose every squad this step took away (Crystal City, Strange Crystal 02-05) is empty for good: it goes off the map by the
    # lever KMM_Cleanup already uses for its towns (REMOVED); no resident is invented. Towns that keep any squad stay.
    if RU.get("remove_emptied_towns", True):
        for it in items:
            if it.type_name != "TOWN" or it.sid not in gone or it.values.get("REMOVED") is True:
                continue
            if not any(t_ in empty for cs in gone[it.sid].values() for t_ in cs):
                continue
            left_sq = [r.target for rs in eff(it).values() for r in rs
                       if r.target in M and M[r.target].type_name in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")
                       and not any(r.target in cs for cs in gone[it.sid].values())]
            if not left_sq and s.change(it.sid, values={"REMOVED": True}) is not None:
                s.report["race_unlink_towns_removed"] += 1
                s.report["race_unlink_town_removed:" + str(it.name)] = 1
    # guard: no spawn path still names a forbidden race, a forbidden-only character/race group or an emptied squad
    left = []
    for it in items:
        if it.type_name in cond_types:
            continue
        for cat, rs in eff(it).items():
            dropped = gone.get(it.sid, {}).get(cat, set())
            for r in rs:
                t = r.target
                if t in dropped:
                    continue
                if (t in pure and it.sid not in pure) or t in empty or (t in bad and cat in race_cats.get(it.type_name, []) and it.sid not in pure):
                    left.append("%s %s %s -> %s" % (it.type_name, it.sid, cat, t))
    play = playable_left(M, s.mb.items, bad)
    if play:
        raise RuntimeError("race_unlink: %d forbidden races are still playable: %s" % (len(play), "; ".join(play[:8])))
    import icon_fix
    init = os.path.join(icon_fix.WORKSHOP, RU["ck_workshop_id"], "scripts", "init")
    back = [f for f in (os.listdir(init) if os.path.isdir(init) else []) if f.lower().endswith(".lua")]
    # KenshiLua loads init scripts of active mods only (19.11: Bloodlines out of mods.cfg, none of its 3 scripts loaded)
    s.report["ck_init_scripts_active" if RU["ck_workshop_id"] and "ChildrenOfKenshi.mod" not in getattr(ctx, "ghost_mods", []) else "ck_init_scripts_off_with_mod"] = len(back)
    if left:
        raise RuntimeError("race_unlink: %d spawn paths still lead to forbidden races: %s" % (len(left), "; ".join(left[:8])))


_ASSETS = None


def asset_exists(path):
    """The engine finds a mesh by its path from the game folder, else by file name in a resource folder
    (game data, Kenshi/mods, workshop). Empty path = nothing to load."""
    global _ASSETS
    p = (path or "").strip().replace(chr(92), "/")
    if not p:
        return True
    rel = p[2:] if p.startswith("./") else p
    import icon_fix
    if os.path.isfile(os.path.join(icon_fix.KENSHI, *rel.split("/"))):
        return True
    if _ASSETS is None:
        _ASSETS = set()
        for base in (os.path.join(icon_fix.KENSHI, "data"), os.path.join(icon_fix.KENSHI, "mods"), icon_fix.WORKSHOP):
            for r, _ds, fs in os.walk(base):
                for f in fs:
                    if f.lower().endswith((".mesh", ".phs", ".xml", ".skeleton")):
                        _ASSETS.add(f.lower())
    return os.path.basename(rel).lower() in _ASSETS


def mesh_swap(ctx, s, rules):
    """Playtest 30.11: a skinned mesh without the binormal the character shader reads is never drawn and throws a render
    exception every frame (the Beak Thing hair: 96% of kenshi.log). Records whose female mesh lacks it wear their own male
    mesh instead (rules mesh_swap.map: sid -> field -> path); a path that exists nowhere fails the build."""
    MS = rules.get("mesh_swap") or {}
    if not MS.get("enabled", True):
        return
    bad = []
    for sid, fields in sorted((MS.get("map") or {}).items()):
        if sid.startswith("_"):
            continue
        if sid not in ctx.M or not ctx.in_game(sid):
            s.report["mesh_swap_absent"] += 1
            continue
        new = {f: v for f, v in fields.items() if not f.startswith("_")}
        miss = [v for v in new.values() if not asset_exists(v)]
        if miss:
            bad.append("%s: %s" % (sid, ", ".join(miss)))
            continue
        if new and s.change(sid, values=new) is not None:
            s.report["mesh_swap"] += len(new)
    if bad:
        raise RuntimeError("mesh_swap: paths that exist nowhere: " + "; ".join(bad))


def tex_fix(ctx, s, rules):
    """Repair broken/misnamed texture paths on active armour/weapon material records (rules tex_fix.map)."""
    TF = rules.get("tex_fix") or {}
    if not TF.get("enabled", True):
        return
    import paths as _kp
    tex_files = set()
    roots = [os.path.join(_kp.GAME, "data"), os.path.join(_kp.GAME, "mods"), _kp.WORKSHOP]
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dp, _, fs in os.walk(root):
            for fn in fs:
                if fn.lower().endswith((".dds", ".png", ".tga", ".jpg")):
                    tex_files.add(fn.lower())
    bad = []
    for sid, fields in sorted((TF.get("map") or {}).items()):
        if sid.startswith("_"):
            continue
        if sid not in ctx.M or not ctx.in_game(sid):
            s.report["tex_fix_absent"] += 1
            continue
        new = {f: v for f, v in fields.items() if not f.startswith("_")}
        miss = [v for v in new.values() if v and os.path.basename(v.replace("/", "\\")).lower() not in tex_files]
        if miss:
            bad.append("%s: %s" % (sid, ", ".join(miss)))
            continue
        if new and s.change(sid, values=new) is not None:
            s.report["tex_fix"] += len(new)
    if bad:
        raise RuntimeError("tex_fix: paths that exist nowhere: " + "; ".join(bad))


def asset_fix(ctx, s, rules):
    """Crash 19.11 13:26: the engine loads world features and character bodies by the mesh path in the record;
    a path that exists nowhere logs 'Loaded mesh doesn't exist' and leaves a null mesh. Records of the checked
    types that reach the game get a mapped path (rules asset_fix.map); one left unmapped fails the build."""
    AF = rules.get("asset_fix") or {}
    if not AF.get("enabled", True):
        return
    fmap = AF.get("map") or {}
    bad = []
    for tname, fields in sorted((AF.get("types") or {}).items()):
        for it in ctx.all(tname):
            sid = it.sid
            if not ctx.in_game(sid):
                continue
            own = s.mb.items.get(sid)
            vals = dict(it.values)
            if own is not None:
                vals.update(own.values)
            if vals.get("REMOVED"):
                continue
            new = {}
            for f in fields:
                v = vals.get(f)
                if not isinstance(v, str) or asset_exists(v):
                    continue
                nv = (fmap.get(sid) or {}).get(f)
                if nv and asset_exists(nv):
                    new[f] = nv
                else:
                    bad.append("%s %s %s: %s" % (tname, sid, f, v))
            if new and s.change(sid, values=new) is not None:
                s.report["asset_fix"] += len(new)
    if bad:
        raise RuntimeError("asset_fix: missing mesh in %d fields (map them in rules/streams/fix.json asset_fix.map): %s" % (len(bad), "; ".join(bad[:8])))


def house_loot(ctx, s, HL):
    """HOUSE LOOT (playtest 02.12, rules fix.json house_loot): non-trader resident squad templates with a `vendors` list fill the
    containers of their buildings (docs/engine/world.md); `vendors fill total amount` x mult and the `items count` of vendor lists
    only they use x mult. Shops, traders, bar and roaming squads are skipped. Counters house_loot_*."""
    import math
    if not HL.get("enabled") or float(HL.get("mult", 1.0)) <= 1.0:
        return
    M, mult = ctx.M, float(HL["mult"])
    res, other = set(), set()
    for town in ctx.all("TOWN"):
        if town.values.get("REMOVED"):
            continue
        f = M.get(town.refs["faction"][0].target) if town.refs.get("faction") else None
        lst = list(town.refs.get("residents", []))
        if f is not None and not town.values.get("residents override"):
            lst += list(f.refs.get("residents", []))
        res.update(r.target for r in lst if r.target in M)
        other.update(r.target for c in ("roaming squads", "bar squads") for r in town.refs.get(c, []))
    tgt = []
    for sid in sorted(res - other):
        q = M[sid]
        if q.type_name != "SQUAD_TEMPLATE" or q.values.get("REMOVED") or q.values.get("is trader") or not q.refs.get("vendors"):
            continue
        tgt.append(q)
    tset = {q.sid for q in tgt}
    users = {}
    for it in M.values():
        for cat, rr in it.refs.items():
            for r in rr:
                if r.target in M and M[r.target].type_name == "VENDOR_LIST" and not (cat == "vendors" and it.sid in tset):
                    users[r.target] = 1
    cap, dflt = int(HL.get("cap", 400)), int(HL.get("default_fill", 15))
    lists = set()
    for q in tgt:
        cur = q.values.get("vendors fill total amount")
        cur = dflt if cur is None else int(cur)
        s.report["house_loot_squads"] += 1
        if cur <= 0:
            s.report["house_loot_fill_zero_kept"] += 1
            continue
        new = min(cap, int(math.ceil(cur * mult)))
        if new > cur and s.change(q.sid, values={"vendors fill total amount": new}) is not None:
            s.report["house_loot_fill_raised"] += 1
            s.report["house_loot_fill_before"] += cur
            s.report["house_loot_fill_after"] += new
        lists.update(r.target for r in q.refs["vendors"])
    if not HL.get("items_count"):
        return
    icap = int(HL.get("items_cap", 100))
    for lid in sorted(lists):
        vl = M.get(lid)
        if vl is None or vl.type_name != "VENDOR_LIST" or lid in users:
            s.report["house_loot_list_shared"] += 1
            continue
        cur = int(vl.values.get("items count", 40))
        new = min(icap, int(math.ceil(cur * mult)))
        if new > cur and s.change(lid, values={"items count": new}) is not None:
            s.report["house_loot_list_raised"] += 1


def ruins_fill(ctx, s, RU, lair_sids):
    """RUINS (L1 2026-11-15, rules fix.json treasure.ruins): ruins/camps/abandoned TOWN get a vanilla
    'loot spawn' from the lists "KMM Ruin <type>" + building materials; already looted ones - a modest top-up. See docs/core/world.md "Ruins"."""
    import math
    import re
    if not RU.get("enabled", True) or not RU.get("kinds"):
        return
    M = ctx.M

    def pick(tname, name):   # a vanilla record is preferable to a same-named mod one
        hits = [i for i in ctx.idx.get((tname, name), []) if ctx.in_game(i.sid) and not i.values.get("REMOVED")]
        hits.sort(key=lambda i: (ctx.origin.get(i.sid) != "gamedata.base", i.sid))
        return hits[0] if hits else None

    lists = {}
    for lid, spec in RU["lists"].items():
        refs = []
        for name, w in spec["items"]:
            it = pick("ITEM", name)
            v = it.values.get("value", 0) if it is not None else 0
            if it is None or not isinstance(v, int) or v <= 0:
                s.report["ruin_missing_item:" + name] = 1
                continue
            if v > RU["item_vmax"]:
                s.report["ruin_too_pricey:" + name] = v
                continue
            refs.append(Ref(it.sid, int(w), 0, 0))
        if not refs:
            continue
        m = spec.get("money") or [0, 0, 0]
        vl = s.new("VENDOR_LIST", "KMM Ruin " + lid, values={"items count": 40, "money item prob": F32(m[0]), "money item min": int(m[1]),
                   "money item max": int(m[2])}, refs={"items": refs})
        lists[lid] = vl.sid
        s.report["ruin_list_items:" + lid] = len(refs)
    kinds = [(k, re.compile(k["rx"], re.I) if k.get("rx") else None) for k in RU["kinds"]]
    fallback = next(k for k, rx in kinds if rx is None)
    extra = {}
    for k, _ in kinds:
        for name, lo, hi in k.get("extra", []):
            vl = pick("VENDOR_LIST", name)
            if vl is None:
                s.report["ruin_missing_list:" + name] = 1
                continue
            extra.setdefault(k["id"], []).append((vl.sid, lo, hi))
    ruin_rx, exc = re.compile(RU["ruin_rx"], re.I), re.compile(RU["exclude_rx"], re.I)
    an_rx, an_frx = re.compile(RU["animal_rx"], re.I), re.compile(RU["animal_faction_rx"], re.I)
    law = set(RU["lawful_factions"])
    skip_t, living_t, ruin_t, nest_t = (set(RU[k]) for k in ("skip_types", "living_types", "ruin_types", "nest_types"))
    mult = RU["addon_mult"]
    LT = RU.get("loot") or {}   # playtest 02.12: more loot in containers; one factor on the picks of the ruin lists (sids 829900-829999 unused: no new records)
    lt_on = bool(LT.get("enabled")) and LT.get("mult", 1.0) > 1.0
    lt_mult, lt_floor = float(LT.get("mult", 1.0)), int(LT.get("min_floor", 0))

    def scaled(a, f, main=False):
        lo, hi = int(a[0] * f), max(1 if a[1] else 0, int(math.ceil(a[1] * f)))
        if lt_on and hi > 0:   # more picks, and a higher floor of the main list so fewer containers stay empty
            lo = max(int(math.ceil(lo * lt_mult)), lt_floor if main else 0)
            hi = max(int(math.ceil(hi * lt_mult)), lo)
        return [lo, hi]

    for town in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
        nm, ty = town.name or "", town.values.get("type")
        f = M.get(town.refs["faction"][0].target) if town.refs.get("faction") else None
        fn = (f.name or "") if f is not None else ""
        sqs = [M[r.target] for c in ("residents", "roaming squads", "bar squads") for r in town.refs.get(c, []) if r.target in M]
        fres = [M[r.target] for r in (f.refs.get("residents", []) if f is not None and not town.values.get("residents override") else []) if r.target in M]
        ruin = bool(ruin_rx.search(nm))
        rich = sum(r.v1 for r in town.refs.get("loot spawn", []))
        if town.values.get("REMOVED"):
            why = "removed"
        elif town.sid in lair_sids:
            why = "lair_treasure"
        elif exc.search(nm):
            why = "name_excluded"
        elif ty in skip_t:
            why = "city_prison_marker"
        elif town.refs.get("bar squads") or any(q.values.get("is trader") for q in sqs + fres):
            why = "bar_or_traders"
        elif ty in nest_t and (an_rx.search(nm) or an_frx.search(fn)):
            why = "animal_nest"
        elif ty in living_t and not ruin:
            why = "living_settlement"
        elif fn in law and (town.refs.get("residents") or town.refs.get("roaming squads")) and not ruin:
            why = "lawful_inhabited"
        elif rich >= RU["rich_skip"]:
            why = "already_rich_loot"
        elif not (ty in ruin_t or ruin or any(rx and rx.search(nm) for _, rx in kinds)):
            why = "not_ruin_like"
        else:
            why = None
        if why:
            s.report["ruin_skip:" + why] += 1
            continue
        key = nm + " | " + fn
        k = next((k for k, rx in kinds if rx is not None and rx.search(key)), fallback)
        fx = mult if rich else 1.0
        refs = []
        for lid, sp in ((k["list"], k["spawn"]), ("Materials", k.get("materials", [0, 0]))):
            lo, hi = scaled(sp, fx, lid == k["list"])
            if lid in lists and hi > 0:
                refs.append(Ref(lists[lid], lo, hi, 0))
                if lt_on:
                    s.report["ruin_loot_picks_before"] += sp[1]
                    s.report["ruin_loot_picks_after"] += hi
        if not rich:   # gear - only where there was no loot
            refs += [Ref(sid, lo, hi, 0) for sid, lo, hi in extra.get(k["id"], [])]
        if refs:
            s.add_refs(town.sid, "loot spawn", refs)
            s.report["ruin_kind:" + k["id"] + (":addon" if rich else "")] += 1
            if lt_on:
                s.report["ruin_loot_raised"] += 1


def race_link(ctx, s, rules):
    """RACE_LINK (2026-11-14): mod races beside their vanilla base in the lists that hold the base (rules fix.json race_link);
    vanilla = loaded first by a vanilla file (T-012 step 2, tools/streams/races.py). Returns the state for the later race steps."""
    import races
    RL = rules.get("race_link") or {}
    if not RL.get("enabled"):
        return None
    st = races.begin(ctx, s, rules, set(forbidden_races(ctx, rules.get("race_unlink") or {})))
    races.link_lists(ctx, s, RL, st["base"])
    races.traits(ctx, s, rules.get("race_traits") or {}, st["base"], st["how"], st["forbidden"] | st["dupes"])
    return st


def faction_merge(ctx, s, rules):
    """FACTION_MERGE (2026-11-14, junk audit): twin factions with one name from different mods. A twin (1-5 members, its own empty
    relations) merges into the main one: all references to the twin in the game are redirected to the main one with the same values."""
    FM = rules.get("faction_merge") or {}
    if not FM.get("enabled"):
        return
    M = ctx.M
    van = {n for n, _, _ in ctx.van}
    creator = lambda sid: sid.split("-", 1)[1] if "-" in sid else sid  # noqa: E731
    skip = set(FM.get("skip_names", []))
    groups = {}
    for f in ctx.all("FACTION"):
        if ctx.in_game(f.sid) and not creator(f.sid).startswith("KMM_") and (f.name or "").strip() and f.name not in skip:
            groups.setdefault(f.name.strip(), []).append(f)
    # how many references to the faction in the game
    cnt = collections.Counter()
    for it in M.values():
        if not ctx.in_game(it.sid) or it.type_name == "FACTION":   # everyone has relations to everyone - count members, towns, dialogues
            continue
        for xs in it.refs.values():
            for x in xs:
                cnt[x.target] += 1
    remap = {}
    for name, fs in groups.items():
        if len(fs) < 2:
            continue
        canon = max(fs, key=lambda f: (creator(f.sid) in van, cnt[f.sid], not f.values.get("not real", False)))
        for f in fs:
            if f.sid != canon.sid:
                crel = {r.target: r.v0 for r in canon.refs.get("relations", []) if isinstance(r.v0, int)}
                cdef = canon.values.get("default relation", 0) or 0
                clash = [r.target for r in f.refs.get("relations", []) if isinstance(r.v0, int) and r.target not in (f.sid, canon.sid)
                         and abs(r.v0 - crel.get(r.target, cdef)) >= 40 and (r.v0 > 0) != (crel.get(r.target, cdef) > 0)]
                if clash or f.values.get("fundamental type") != canon.values.get("fundamental type"):
                    # 2026-11-14 Mongrel bug: Gunsmiths BlackPowder (traders, own relations) went into a copy of Cannibal Hunters from Shoddy Firearm -
                    # merge only an empty twin of the same type, otherwise it is another faction with the same name
                    # (2026-11-15: the twin's relation to the canon/itself does not count - behavior.align_twins sets +100 for them)
                    s.report["faction_merge_skip:" + name + " <- " + creator(f.sid)] = cnt[f.sid]
                    continue
                remap[f.sid] = canon.sid
                s.report["faction_merge:" + name + " <- " + creator(f.sid)] = cnt[f.sid]
    if not remap:
        return
    # camp squads moved by KMM_Cleanup (refaction to the host faction): their faction is untouched - otherwise the squad has two factions
    # (Mongrel bug 14.11: cleanup set Mongrel, the merge - a copy of Gunsmiths, the game took the second)
    import json as _json, os as _os
    cl_squads = set()
    try:
        cl = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "rules", "cleanup.json"), encoding="utf-8"))
        for c in cl.get("camps", []):
            camp = M.get(c.get("camp"))
            if camp is not None:
                for xs in camp.refs.values():
                    cl_squads.update(x.target for x in xs if x.target in M and M[x.target].type_name == "SQUAD_TEMPLATE")
    except (OSError, ValueError) as e:
        raise RuntimeError(f"faction_merge: rules/cleanup.json cannot be read: {e}")
    # bar crowd of a merged twin: its bar squads move to the main faction (repointed), only a row the main one already holds is dropped
    for tw_sid, cn_sid in sorted(remap.items()):
        tw, cn = M[tw_sid], M[cn_sid]
        rows = tw.refs.get("bar squads", [])
        if not rows:
            continue
        have = {x.target for x in cn.refs.get("bar squads", [])}
        add = []
        for x in rows:
            if x.target in have or x.target not in M:
                s.report["faction_merge_bar_dropped"] += 1
            else:
                add.append(Ref(x.target, x.v0, x.v1, x.v2))
                have.add(x.target)
                s.report["faction_merge_bar_repointed"] += 1
        if add:
            s.add_refs(cn_sid, "bar squads", add)
    for it in list(M.values()):
        if not ctx.in_game(it.sid) or it.sid in remap:
            continue
        if it.sid in cl_squads and any(x.target in remap for x in it.refs.get("faction", [])):
            s.report["faction_merge_cleanup_skip"] += 1
            continue
        for cat, xs in it.refs.items():
            if it.type_name == "FACTION" and cat == "relations":   # relations are written by the behavior stream; they affect an empty twin in no way
                continue
            hit = [x for x in xs if x.target in remap]
            if not hit:
                continue
            have = {x.target for x in xs}
            add = [Ref(remap[x.target], x.v0, x.v1, x.v2) for x in hit if remap[x.target] not in have and remap[x.target] != it.sid]
            s.change(it.sid, del_refs={cat: [x.target for x in hit]}, set_refs={cat: add} if add else None)
            s.report["faction_merge_refs"] += len(hit)


def junk_unlink(ctx, s, rules):
    """JUNK (2026-11-14, junk audit): mod debug records that the player reaches (a test cube on a vanilla bench, notes
    of a mod builder in the inventory, unfinished dialogues). References to them are removed from all parents (or only in the given categories);
    placeholder names of needed records are replaced with proper ones."""
    JU = rules.get("junk_unlink") or {}
    if not JU.get("enabled"):
        return
    M = ctx.M
    spec = {x["sid"]: (set(x.get("cats") or []), bool(x.get("positive_only"))) for x in JU.get("unlink", [])}
    for it in list(M.values()):
        if not ctx.in_game(it.sid):
            continue
        for cat, xs in it.refs.items():
            hit = [x.target for x in xs if x.target in spec and (not spec[x.target][0] or cat in spec[x.target][0]) and (not spec[x.target][1] or x.v0 > 0)]
            if hit:
                s.change(it.sid, del_refs={cat: hit})
                s.report["junk_unlinked_refs"] += len(hit)
    done = set()
    for x in JU.get("rename", []):
        if x["sid"] in M and s.change(x["sid"], rename=x["name"]) is not None:
            s.report["junk_renamed"] += 1
            done.add(x["sid"])
    rename_auto(ctx, s, JU.get("rename_auto") or {}, done)


_LATIN_OK = lambda ch: ch < "\x7f" or "À" <= ch <= "ÿ"  # noqa: E731  ASCII + ASCII + Latin-1 letters: what is certainly in the game font


def is_nonlatin(name):
    """Flag nonlatin (as in data/catalog.json): the name has a character outside ASCII/Latin-1 (hieroglyphs, kana, hangul, Cyrillic, typography)."""
    return any(not _LATIN_OK(ch) for ch in (name or ""))


def foreign_script(text):
    """The text has letters of a non-Latin script (hieroglyphs, kana, hangul, Cyrillic); typography does not count."""
    return any(ch.isalpha() and not _LATIN_OK(ch) for ch in (text or ""))


_HOMOGLYPH = {"а": "a", "с": "c", "е": "e", "о": "o", "р": "p", "х": "x", "у": "y", "к": "k", "м": "m", "т": "t", "н": "h", "в": "b",
              "А": "A", "С": "C", "Е": "E", "О": "O", "Р": "P", "Х": "X", "К": "K", "М": "M", "Т": "T", "Н": "H", "В": "B"}


def _homoglyphs(t):
    """A Cyrillic look-alike inside a Latin word ('sauсe', typed on the wrong layout) is that Latin letter; whole Cyrillic words stay."""
    out = []
    for i, ch in enumerate(t):
        near = (i and t[i - 1].isascii() and t[i - 1].isalpha()) or (i + 1 < len(t) and t[i + 1].isascii() and t[i + 1].isalpha())
        out.append(_HOMOGLYPH[ch] if ch in _HOMOGLYPH and near else ch)
    return "".join(out)


def latin_name(name, punct):
    """A name without non-Latin: typography by the punct dictionary, the rest is removed. None if no Latin meaning is left
    (fewer than 4 Latin letters) - such a name needs a dictionary entry."""
    import re
    t = "".join(punct.get(ch, ch) for ch in _homoglyphs(name))
    t = "".join(ch if _LATIN_OK(ch) else " " for ch in t)
    t = re.sub(r"\(\s*\)|\[\s*\]", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -_|,;:")
    return t if sum(ch.isalpha() for ch in t) >= 4 else None


class EnglishNames:
    """The one owner of English names for the player-visible types (rules fix.json junk_unlink.rename_auto): dict_sid, dict (exact
    name), the Latin name a lower layer gave before a foreign mod overwrote it, the Latin part of a mixed name. rename_auto applies
    it to the world at the end of the chain; Stream.new/change (kmm_build) apply it where a stream writes a record, so no KMM_* mod
    carries a name the player must not see. resolve() is the only place the order is written."""

    def __init__(self, ctx, RA):
        self.on = bool(RA.get("enabled"))
        self.types = set(RA.get("types", []))
        self.punct = RA.get("punct", {})
        self.by_name = RA.get("dict", {})
        self.by_sid = {k: v for k, v in RA.get("dict_sid", {}).items() if not k.startswith("_")}
        self.hist = self.history(ctx, {sid for sid, it in ctx.M.items() if is_nonlatin(it.name)}) if self.on else {}

    @staticmethod
    def history(ctx, sids):
        """sid -> the last Latin name in the layers below the one that set a foreign-script name."""
        hist = {}
        for _, m, _ in ctx.layers:
            for it in m.items:
                if it.sid in sids and it.name:
                    if is_nonlatin(it.name):
                        hist.setdefault(it.sid + "\0bad", True)
                    elif it.sid + "\0bad" not in hist:
                        hist[it.sid] = it.name
        return hist

    def wants(self, tn, sid, n, d=None):
        return (tn in self.types and (sid in self.by_sid or n in self.by_name or n.strip() in self.by_name or is_nonlatin(n)
                                      or (isinstance(d, str) and foreign_script(d))))

    def resolve(self, sid, n):
        """(English name or None when nothing English is left, how, description spec or None)."""
        spec = self.by_sid.get(sid)
        if isinstance(spec, dict):
            new, desc = spec.get("name"), spec.get("description")
        else:
            new, desc = (spec if isinstance(spec, str) else None), None
        how = "sid"
        if new is None and (n in self.by_name or n.strip() in self.by_name):
            new, how = self.by_name.get(n, self.by_name.get(n.strip())), "dict"
        if new is None and is_nonlatin(n) and sid in self.hist:
            new, how = self.hist[sid], "restore"
        if new is None and is_nonlatin(n):
            new, how = latin_name(n, self.punct), "strip"
        if new is None and not is_nonlatin(n):
            new, how = n, "keep"
        return new, how, desc

    def description(self, od, desc=None):
        """English text or empty for a description in another script; None when it needs no change."""
        if desc is None and isinstance(od, str) and foreign_script(od):
            ld = latin_name(od, self.punct) or ""
            letters = sum(ch.isalpha() for ch in od) or 1
            return ld if sum(ch.isalpha() for ch in ld) >= 0.6 * letters else ""
        return desc


def english_names(ctx):
    """The EnglishNames of this build (rules fix.json), made once from the world as the first stream sees it."""
    en = getattr(ctx, "_english_names", None)
    if en is None:
        RA = json.load(open(os.path.join(KMM_ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("junk_unlink", {}).get("rename_auto", {})
        en = ctx._english_names = EnglishNames(ctx, RA)
    return en


def rename_auto(ctx, s, RA, done=frozenset()):
    """RENAME_AUTO (B4 N1/N2, 2026-11-15): player-visible names without non-Latin script and without foreign franchises. Auto-collection over all records
    of visible types (types) in the game, including copies from own streams (Traces copies uniques with a name): 1) name in dict (exact name -> new; franchise Latin names too) or
    sid in dict_sid; 2) a non-Latin name that another mod rewrote over vanilla/the base (Metro renamed Tinfist HQ, the medchest) -
    the last Latin name from the lower layers is returned; 3) a mixed name ("机械师外骨骼MK1 Machinists exoskeleton MK1") -
    the Latin part; 4) otherwise - into the report nonlatin_left:<type>|<name> (the test fails). The dictionary key is the name, not the sid: after an update
    of the mod in the Workshop the rename does not break. The order is written in EnglishNames.resolve (Stream.new/change take it too)."""
    if not RA.get("enabled"):
        return
    M = ctx.M
    en = EnglishNames(ctx, RA)
    unflagged = set(getattr(ctx, "_unflagged_renames", ()))
    # Catch any record where an earlier load-order layer set CHANGE_RENAMED (0x2) / CHANGE_NEW with a
    # non-Latin name while a later layer changed the name to English without setting CHANGE_RENAMED (e.g.
    # Hives expanded new armor colormap, bull armor). Skip Animation - Collection Pack.mod (loads at pos 0
    # in the real game) and ghost_mods so their stub names never mask later foreign-script records.
    eff_nl = {}
    skip_nl = set(getattr(ctx, "ghost_mods", ())) | {"Animation - Collection Pack.mod"}
    for nm, lm, _ in getattr(ctx, "layers", ()):
        if lm is None or nm in skip_nl:
            continue
        for lit in lm.items:
            sd = getattr(lit, "save_data", 0)
            has_r = bool(sd & kmod.CHANGE_RENAMED) or ((sd & 0x3) == kmod.CHANGE_NEW)
            if lit.sid not in eff_nl or has_r:
                eff_nl[lit.sid] = lit.name or ""
    for sid, e_name in eff_nl.items():
        if e_name and is_nonlatin(e_name) and sid in M and not is_nonlatin(M[sid].name or ""):
            unflagged.add(sid)
    todo = {}
    for it in M.values():
        if it.type_name not in en.types or it.sid in done or not ctx.in_game(it.sid) or it.values.get("REMOVED"):
            continue
        n = it.name or ""
        if en.wants(it.type_name, it.sid, n, it.values.get("description")):
            todo[it.sid] = n
    for sid, n in sorted(todo.items()):
        it = M[sid]
        new, how, desc = en.resolve(sid, n)
        if new is None:
            s.report["nonlatin_left:" + it.type_name + "|" + n] += 1
            continue
        od = it.values.get("description")
        d2 = en.description(od, desc)
        if d2 is not desc:   # a description in another script: English text or empty
            s.report["rename_auto:description"] += 1
        desc = d2
        vals = {"description": desc} if desc is not None else None
        do_rename = new != n or sid in unflagged
        if (do_rename or vals) and s.change(sid, rename=new if do_rename else None, values=vals) is not None:
            s.report["rename_auto:" + how] += 1
    if unflagged:
        for sid in sorted(unflagged):
            if sid in todo or sid in done or sid not in M or not ctx.in_game(sid):
                continue
            it = M[sid]
            if it.type_name in en.types and it.name and not it.values.get("REMOVED"):
                if s.change(sid, rename=it.name) is not None:
                    s.report["rename_auto:flag_fix"] += 1


def _font_ok(ch):
    o = ord(ch)
    return 32 <= o <= 126 or 8127 <= o <= 8217 or ch in "\n\r\t"


def font_text(t, punct):
    """Text the game font can draw (data/gui/fonts/kenshi_fonts.xml: codes 32-126 and 8127-8217, else a square):
    punct map first (“” -> ", … -> ...), then the compatibility form without accents (é -> e, full-width -> ASCII);
    other symbols are dropped. -> (text, letters left outside the font)."""
    import unicodedata
    out, left = [], []
    for ch in t:
        if _font_ok(ch):
            out.append(ch)
            continue
        r = punct.get(ch)
        if r is None:
            n = "".join(c for c in unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", ch)) if not unicodedata.combining(c))
            r = n if n and all(_font_ok(c) for c in n) else None
        if r is None and not ch.isalpha():
            r = ""
        if r is None:
            left.append(ch)
            r = ch
        out.append(r)
    return "".join(out), left


def text_fields(rules):
    """Visible text fields besides name/description (fix.json font.field_text): {type: [field, ...]} (names are not the only text
    the player reads: the unexplored name of a town, the display name of a campaign) and the English text by the foreign one."""
    FT = (rules.get("font") or {}).get("field_text") or {}
    fields = {k: list(v) for k, v in (FT.get("fields") or {}).items()}
    words = {k: v for k, v in (FT.get("dict") or {}).items() if not k.startswith("_")}
    return fields, words


def field_fold(ctx, s, rules):
    """T-015 D1: a visible text field outside name/description (text_fields) written in another script takes its English text:
    the dictionary by the exact foreign text, else the Latin part of it (latin_name). What stays foreign fails the build in
    font_fold / names_audit. The value as the game gets it: this stream's own change first, then the world; records of other
    KMM streams (copies of a foreign town) are changed the way font_fold changes their names."""
    FF = rules.get("font") or {}
    fields, words = text_fields(rules)
    if not FF.get("enabled") or not fields:
        return
    punct = dict((rules.get("junk_unlink") or {}).get("rename_auto", {}).get("punct", {}))
    punct.update({k: v for k, v in FF.get("punct", {}).items() if not k.startswith("_")})
    for sid in sorted(set(ctx.M) | set(s.mb.items)):
        own = s.mb.items.get(sid)
        it = ctx.M.get(sid) or own
        if not ctx.in_game(sid) or it.type_name not in fields or (own is not None and own.values.get("DELETED")):
            continue
        vals = dict(it.values)
        if own is not None and own is not it:
            vals.update(own.values)
        if vals.get("REMOVED") is True:
            continue
        new_vals = {}
        for k in fields[it.type_name]:
            v = vals.get(k)
            if not isinstance(v, str) or all(_font_ok(ch) for ch in v) or not foreign_script(v):
                continue
            t = words.get(v) or words.get(v.strip()) or latin_name(v, punct)
            if t:
                new_vals[k] = t
                s.report["field_text:" + it.type_name + "|" + k] += 1
        if not new_vals:
            continue
        if own is not None and own.change == kmod_new():
            own.values.update(new_vals)
        else:
            s.change(sid, values=new_vals)


def _text_fields_of(tn, vals, name, fields, types):
    """{field: text} the player can read for a record: name and description of the visible types, the extra fields of text_fields."""
    out = {}
    if tn in types:
        out["name"] = name or ""
        if isinstance(vals.get("description"), str):
            out["description"] = vals["description"]
    elif tn == "DIALOGUE_LINE":
        out.update({k: v for k, v in vals.items() if k.startswith("text") and isinstance(v, str)})
    for k in fields.get(tn, ()):
        if isinstance(vals.get(k), str):
            out[k] = vals[k]
    return out


def font_fold(ctx, s, rules):
    """FONT (19.11): every visible text in the font's range. Fields: name and description of the visible types
    (fix.json font.types), text* of DIALOGUE_LINE. The value as the game gets it: this stream's own change first, then the
    world. A letter that stays outside the font (Cyrillic, kanji) fails the build: it needs rename_auto / text_en."""
    FF = rules.get("font") or {}
    if not FF.get("enabled"):
        return
    punct = dict((rules.get("junk_unlink") or {}).get("rename_auto", {}).get("punct", {}))
    punct.update({k: v for k, v in FF.get("punct", {}).items() if not k.startswith("_")})
    types = set(FF["types"])
    xfields, _ = text_fields(rules)
    left = []
    for sid in sorted(set(ctx.M) | set(s.mb.items)):
        own = s.mb.items.get(sid)
        it = ctx.M.get(sid) or own
        if not ctx.in_game(sid) or (own is not None and own.values.get("DELETED")):
            continue
        tn = it.type_name
        vals = dict(it.values)
        if own is not None and own is not it:
            vals.update(own.values)
        if vals.get("REMOVED") is True:
            continue
        name = own.name if own is not None and own.name else it.name
        fields = _text_fields_of(tn, vals, name, xfields, types)
        new_vals, rename = {}, None
        for k, v in fields.items():
            if all(_font_ok(ch) for ch in v):
                continue
            t, lf = font_text(v, punct)
            if lf:
                left.append(f"{tn} {sid} {k}: {v[:60]!r}")
            if t == v:
                continue
            if k == "name":
                rename = t
            else:
                new_vals[k] = t
            s.report["font:" + tn + "|" + ("text" if k.startswith("text") else k)] += 1
        if not (new_vals or rename):
            continue
        if own is not None and own.change == kmod_new():
            own.values.update(new_vals)
            if rename:
                own.name = rename
        else:
            s.change(sid, values=new_vals or None, rename=rename)
    if left:
        raise RuntimeError("font: %d visible texts with letters outside the game font (rename_auto dict / rules/lore/text_en.json): %s"
                           % (len(left), "; ".join(left[:5])))


def names_audit(ctx, s, rules):
    """NAMES AUDIT: the player-visible world has no name or text in another script. Looks at what the game gets: the world with the
    late world mods on top (Reactive World records the streams do not own) and this stream's own changes over it; visible types
    = font.types (names, descriptions), DIALOGUE_LINE text*. A record that stays foreign fails the build unless rules names_audit
    accept_sids lists it with the reason. Internal records (VENDOR_LIST, DIALOGUE, FACTION_CAMPAIGN, WORLD_EVENT_STATE, SQUAD_TEMPLATE
    names, materials) are not drawn in game and not audited."""
    NA = rules.get("names_audit") or {}
    if not NA.get("enabled"):
        return
    import rw_world
    F = rw_world.full_view(ctx)
    types = set((rules.get("font") or {}).get("types", []))
    xfields, _ = text_fields(rules)
    accept = {k for k in NA.get("accept_sids", {}) if not k.startswith("_")}
    left = []
    seen = 0
    for sid in sorted(set(F) | set(s.mb.items)):
        own = s.mb.items.get(sid)
        it = F.get(sid) or own
        if sid in accept or not ctx.in_game(sid) or (own is not None and own.values.get("DELETED")):
            continue
        vals = dict(it.values)
        if own is not None and own is not it:
            vals.update(own.values)
        if vals.get("REMOVED") is True:
            continue
        tn = it.type_name
        fields = _text_fields_of(tn, vals, (own.name if own is not None and own.name else it.name), xfields, types)
        if not fields:
            continue
        seen += 1
        for k, v in fields.items():
            if foreign_script(v):
                left.append(f"{tn} {sid} {k}: {v[:50]!r}")
    s.report["names_audit_checked"] = seen
    if left:
        by = collections.Counter(x.split(" ", 1)[0] for x in left)
        raise RuntimeError("names audit: %d visible texts in another script %s (rules fix.json junk_unlink.rename_auto.dict / dict_sid, "
                           "rules/lore/text_en.json, or names_audit.accept_sids with the reason): %s" % (len(left), dict(by), "; ".join(left[:6])))


def kmod_new():
    import kmod as _km
    return _km.CHANGE_NEW


def production_cap(ctx, s, rules):
    """PRODUCTION CAP (2026-11-17): mod drills and refineries (Soulbody SC, Copper drill) out-produce the vanilla top building
    of the same function 2-4 times, which makes riskless mining the fast road. Per production function (BUILDING
    "functionality" -> BUILDING_FUNCTIONALITY), output per day = "production mult" x "output rate". Mod buildings of a function
    are scaled down together so that their best one equals the best vanilla building of that function (the upgrade ladder
    keeps its proportions). Scaling is per source mod: a mod whose buildings stay within the vanilla best is not touched.
    A mod's own copy of a vanilla function is compared through "equivalent" (function sid -> vanilla function sid).
    Only existing records, only scaling down; vanilla buildings and KMM_* records are not touched."""
    PC = rules.get("production_cap") or {}
    if not PC.get("enabled"):
        return
    import kmod as _km
    M = ctx.M
    van_layers = set(PC["vanilla_mods"])
    V = {}
    for n, m, _ in ctx.layers:
        if n in van_layers:
            _km.apply(V, m)
    eq = PC.get("equivalent", {})
    groups = collections.defaultdict(list)
    for b in ctx.all("BUILDING"):
        rate = b.values.get("output rate")
        if not rate or "-KMM_" in b.sid:
            continue
        for r in b.refs.get("functionality", []):
            f = M.get(r.target)
            if f is not None and f.type_name == "BUILDING_FUNCTIONALITY" and any(k in (f.name or "").lower() for k in PC["function_words"]):
                groups[r.target].append(b)
    for fsid, bs in sorted(groups.items()):
        ref = eq.get(fsid, fsid)
        pm_own = float(M[fsid].values.get("production mult") or 0)
        pm_ref = float(M[ref].values.get("production mult") or 0) if ref in M else 0
        van = [float(b.values["output rate"]) for b in ctx.all("BUILDING") if b.sid in V
               and any(r.target == ref for r in b.refs.get("functionality", [])) and b.values.get("output rate")]
        if not van or pm_own <= 0 or pm_ref <= 0:
            continue
        cap = max(van) * pm_ref / pm_own          # best vanilla output per day, in this function's rate units
        by_mod = collections.defaultdict(list)
        for b in bs:
            if b.sid not in V:
                by_mod[b.sid.split("-", 1)[1]].append(b)
        for mod, mods in sorted(by_mod.items()):
            top = max(float(b.values["output rate"]) for b in mods)
            if top <= cap * 1.001:
                continue
            k = cap / top
            for b in sorted(mods, key=lambda x: x.sid):
                nv = F32(round(float(b.values["output rate"]) * k, 3))
                if s.change(b.sid, values={"output rate": nv}) is not None:
                    s.report["production_capped"] += 1
                    s.report[f"production:{b.name} {round(float(b.values['output rate']), 3)} -> {float(nv)} ({M[fsid].name})"] = 1


def owner_restore(ctx, s, rules):
    """OWNER_RESTORE (21.11, module layer, rules/modules_seed.json): MEGA - Item Integration Patch carries full copies of other
    mods' records and so sets their fields back to vanilla (Kaizo AI goals and residents, Better Storage categories and
    enable buildings, Machine Oil prices...). Each listed field gets its owner's own edit back from the owner's .mod: a value,
    a ref tuple or the ref's deletion. A field equal to neither the owner's edit nor the over mod's fails the build."""
    R = rules.get("owner_restore") or {}
    if not R.get("enabled"):
        return
    import kmod
    import mods_cfg
    paths, cache, errors = mods_cfg.mod_paths(), {}, []

    def edit(mod, sid):
        if mod not in cache:
            cache[mod] = {it.sid: it for it in kmod.read(paths[mod]).items}
        return cache[mod].get(sid)

    def ref_of(it, cat, t):
        r = next((x for x in it.refs.get(cat, []) if x.target == t), None) if it is not None else None
        return None if r is None else (r.v0, r.v1, r.v2)

    def bad(x, msg):   # a soft row (field between two third-party mods) is skipped and counted; the others fail the build
        if x.get("soft"):
            s.report["owner_restore_soft_skip"] += 1
        else:
            errors.append(msg)

    for x in R["items"]:
        sid, field = x["sid"], x["field"]
        cur, over = ctx.M.get(sid), edit(x["over"], sid)
        own = kmod.Item(0, 0, "vanilla", sid, 0, {field[2:]: x["value"]}, {}) if "value" in x else edit(x["owner"], sid)   # "value": a vanilla value from the rules (the base files are not mods)
        if cur is None or own is None or over is None:
            bad(x, f"{sid}: no record in the overview, at {x['owner']} or at {x['over']}")
            continue
        if field.startswith("v:"):
            k = field[2:]
            want, now = own.values.get(k), cur.values.get(k)
            if k not in own.values or now not in (want, over.values.get(k)):
                bad(x, f"{sid} {k}: now {now!r}, at {x['owner']} {want!r}, at {x['over']} {over.values.get(k)!r}")
                continue
            if now == want:
                s.report["owner_restore_already"] += 1
                continue
            s.change(sid, values={k: want})
        else:
            cat, t = field[2:].split(">", 1)
            want, now, theirs = ref_of(own, cat, t), ref_of(cur, cat, t), ref_of(over, cat, t)
            gone = want == kmod.DELETED_REF
            if want is None or (now != theirs and not (gone and now is None) and now != want):
                bad(x, f"{sid} {cat}>{t}: now {now}, at {x['owner']} {want}, at {x['over']} {theirs}")
                continue
            if (gone and now is None) or now == want:
                s.report["owner_restore_already"] += 1
                continue
            if gone:
                s.change(sid, del_refs={cat: [t]})
            else:
                s.change(sid, set_refs={cat: [Ref(t, *want)]})
        s.report["owner_restored"] += 1
        s.report[f"owner_restore:{x['owner']} {sid} {field}"] = 1
    if errors:
        raise RuntimeError("owner_restore: %d stale rules: %s" % (len(errors), "; ".join(errors[:6])))


def spawn_restore(ctx, s, rules):
    """SPAWN_RESTORE (world audit 29.11): a later third-party patch cut the biome spawns of squads whose mod exists for them (the More Dogs
    nomad merchants, cut by Symbiosis Master Patch). Each listed squad gets back the biome refs its own mod wrote, with the mod's values,
    where the biome list no longer holds it. Only refs of the listed squads; a missing biome or squad is counted, not an error."""
    SR = rules.get("spawn_restore") or {}
    if not SR.get("enabled"):
        return
    import kmod
    import mods_cfg
    paths = mods_cfg.mod_paths()
    for x in SR["items"]:
        if x["mod"] not in paths:
            s.report["spawn_restore_mod_missing"] += 1
            continue
        want = set(x["squads"])
        for it in kmod.read(paths[x["mod"]]).items:
            cur = ctx.M.get(it.sid)
            if it.type_name != "BIOME_GROUP" or cur is None or not ctx.in_game(it.sid):
                continue
            for cat, rs in it.refs.items():
                have = {r.target for r in cur.refs.get(cat, [])}
                add = [Ref(r.target, r.v0, r.v1, r.v2) for r in rs
                       if r.target in want and r.target in ctx.M and r.target not in have and (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
                if add:
                    s.add_refs(it.sid, cat, add)
                    s.report["spawn_restored"] += len(add)


def bounty_one_source(ctx, s, rules):
    """T-010 (12): two mods ("More Bountys", "Bounties") set the same bounty fields of the same characters and the load order mixes them
    (one takes amount, the other chance). The winner mod is the one source: where it sets a field its value stays, where only the loser
    sets it the value goes back to what the layers before the loser said. A value another mod changed later is not touched."""
    BS = rules.get("bounty_one_source") or {}
    if not BS.get("enabled"):
        return
    keys = tuple(BS["keys"])
    names = [n for n, _, _ in ctx.layers]
    if BS["winner"] not in names or BS["loser"] not in names:
        s.report["bounty_src_missing"] += 1
        return
    idx = {n: {it.sid: it for it in m.items} for n, m, _ in ctx.layers if n in (BS["winner"], BS["loser"])}
    win, lose = idx[BS["winner"]], idx[BS["loser"]]
    li = names.index(BS["loser"])
    for sid in sorted(set(win) & set(lose)):
        w, lo = win[sid].values, lose[sid].values
        if not (any(k in w for k in keys) and any(k in lo for k in keys)) or sid not in ctx.M:
            continue
        cur = ctx.M[sid].values
        out = {}
        for k in keys:
            if k in w:
                want = w[k]
            elif k in lo:
                want = None
                for _, m, _ in ctx.layers[:li]:
                    for it in m.items:
                        if it.sid == sid and k in it.values:
                            want = it.values[k]
                if want is None:
                    want = 0
            else:
                continue
            if cur.get(k) in (w.get(k), lo.get(k)) and cur.get(k) != want:
                out[k] = want
        if out and s.change(sid, values=out) is not None:
            s.report["bounty_one_source"] += 1


def tk_named(ctx, s, rules):
    """TK_NAMED (override audit 29.11): the clean-up mod ("TK Clean Fix") puts `named` back to False on generic characters; a later
    third-party mod (Kaizo, Relatable Bandits, Side Quest) sets it True again for 65 of them, so the clean-up held only for the rest.
    The clean-up wins where the character is not `unique` (a mod made a real unique with dialogue keeps True). A value one of our own
    streams (KMM_*) wrote is not touched."""
    TN = rules.get("tk_named") or {}
    if not TN.get("enabled"):
        return
    names = [n for n, _, _ in ctx.layers]
    if TN["fix"] not in names:
        s.report["tk_named_missing"] += 1
        return
    fi = names.index(TN["fix"])
    fixed = {it.sid for it in ctx.layers[fi][1].items if it.values.get("named") is False}
    last = {}
    for n, m, _ in ctx.layers[fi + 1:]:
        for it in m.items:
            if it.sid in fixed and "named" in it.values:
                last[it.sid] = n
    for sid, n in sorted(last.items()):
        it = ctx.M.get(sid)
        if it is None or it.type_name != "CHARACTER" or n.startswith("KMM_") or it.values.get("named") is not True:
            continue
        if it.values.get("unique") is True:
            s.report["tk_named_kept_unique"] += 1
            continue
        if s.change(sid, values={"named": False}) is not None:
            s.report["tk_named_restored"] += 1


def vendor_cash_cap(ctx, s, rules):
    """VENDOR CASH CAP (2026-11-17): a few mod traders carry millions of cats ("vendor money" up to 100 000 000), so any amount of
    loot can be sold in one visit. Every squad above "max" with a vendor list (a shop, "is trader" or not: the third-party
    Rusty Raiders stores are not flagged but trade) is set to "max". Vanilla fixed values are at most 1 000."""
    VC = rules.get("vendor_cash_cap") or {}
    if not VC.get("enabled"):
        return
    top = int(VC["max"])
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        shop = sq.values.get("is trader") or any((r.v0, r.v1, r.v2) != kmod.DELETED_REF for r in sq.refs.get("vendors", []))
        if shop and (sq.values.get("vendor money") or 0) > top:
            if s.change(sq.sid, values={"vendor money": top}) is not None:
                s.report["vendor_cash_capped"] += 1
                s.report[f"vendor_cash:{sq.name} {sq.values.get('vendor money')} -> {top}"] = 1
    if VC.get("fences"):   # fence cash and refresh by place: the same owner, after the cap (tools/streams/fence_cash.py)
        import fence_cash
        fence_cash.apply(ctx, s, VC["fences"])
    if VC.get("till"):   # finite till of ordinary shops by town class and owner (economy-map 4.1)
        import fence_cash
        fence_cash.till(ctx, s, VC["till"])
        fence_cash.roaming(ctx, s, VC["till"])
    if VC.get("legendary"):   # named legendary traders above the cap, with unique stock (economy-map "Legendary traders")
        import fence_cash
        fence_cash.legendary(ctx, s, VC["legendary"])


def text_en(ctx, s, rules):
    """TEXT_EN (2026-11-16): dialogue lines that mods ship in Cyrillic, kanji or kana get English text from rules/lore/text_en.json.
    Key: DIALOGUE_LINE sid -> text field. A line is replaced only while its current text is in a foreign script; lines that are
    still foreign and not in the file go to the report (text_en_left)."""
    TE = rules.get("text_en") or {}
    if not TE.get("enabled"):
        return
    import json as _json
    lines = _json.load(open(TE["file"], encoding="utf-8"))["lines"]
    M = ctx.M
    for sid, d in sorted(lines.items()):
        it = M.get(sid)
        if it is None or it.type_name != "DIALOGUE_LINE" or not ctx.in_game(sid):
            s.report["text_en_missing_record"] += 1
            continue
        vals = {k: v for k, v in d.items() if isinstance(it.values.get(k), str) and foreign_script(it.values[k])}
        if vals and s.change(sid, values=vals) is not None:
            s.report["text_en_lines"] += len(vals)
    for it in ctx.all("DIALOGUE_LINE"):
        for k, v in it.values.items():
            if k.startswith("text") and isinstance(v, str) and foreign_script(v) and k not in lines.get(it.sid, {}):
                s.report["text_en_left"] += 1


def homeless_faction(ctx, s, rules):
    """HOMELESS_FACTION (2026-11-15, BACKLOG B1): a squad from BIOME_GROUP "homeless spawns" without a faction is not spawned by the engine
    (kenshi_info.log "<name>: no faction for homeless squad"). The faction is taken: 1) from members (CHARACTER.faction of leader/squad/squad2),
    2) from other squads with the same animals (animals/animals2), 3) from the rules fallback (by sid, with a justification),
    otherwise the squad is removed from homeless spawns of all biomes."""
    HF = rules.get("homeless_faction") or {}
    if not HF.get("enabled"):
        return
    M = ctx.M
    live = lambda sid: sid in M and ctx.in_game(sid)  # noqa: E731
    has_fac = lambda it: any(live(f.target) and M[f.target].type_name == "FACTION" for f in it.refs.get("faction", []))  # noqa: E731
    users = collections.defaultdict(list)   # squad -> [biome]
    for bg in ctx.all("BIOME_GROUP"):
        for r in bg.refs.get("homeless spawns", []):
            users[r.target].append(bg.sid)
    by_animal = collections.defaultdict(collections.Counter)   # animal -> Counter(faction) over squads with a faction
    for sq in ctx.all("SQUAD_TEMPLATE"):
        if not has_fac(sq):
            continue
        fs = [f.target for f in sq.refs.get("faction", []) if live(f.target)]
        for a in {x.target for c in ("animals", "animals2") for x in sq.refs.get(c, [])}:
            by_animal[a][fs[0]] += 1
    fb = HF.get("fallback", {})
    drop = []
    for sid in sorted(users):
        sq = M.get(sid)
        if sq is None or not ctx.in_game(sid) or sq.type_name != "SQUAD_TEMPLATE" or has_fac(sq):
            continue
        fac, how = None, None
        c = collections.Counter()
        for cat in ("leader", "squad", "squad2"):
            for r in sq.refs.get(cat, []):
                ch = M.get(r.target)
                if ch is not None and ch.type_name == "CHARACTER":
                    for f in ch.refs.get("faction", []):
                        if live(f.target) and M[f.target].type_name == "FACTION":
                            c[f.target] += 1
        if c:
            fac, how = c.most_common(1)[0][0], "members"
        if fac is None:
            c = collections.Counter()
            for a in {x.target for k in ("animals", "animals2") for x in sq.refs.get(k, [])}:
                c.update(by_animal.get(a, {}))
            if c:
                fac, how = c.most_common(1)[0][0], "animals"
        if fac is None and sid in fb and live(fb[sid]["faction"]):
            fac, how = fb[sid]["faction"], "fallback"
        if fac is None:
            drop.append(sid)
            continue
        s.change(sid, set_refs={"faction": [Ref(fac, 0, 0, 0)]})
        s.report["homeless_faction_" + how] += 1
        s.report["homeless_faction:" + (sq.name or sid) + " -> " + (M[fac].name or fac) + " (" + how + ")"] = len(users[sid])
    if drop:
        dset = set(drop)
        for bg in ctx.all("BIOME_GROUP"):
            hit = [r.target for r in bg.refs.get("homeless spawns", []) if r.target in dset]
            if hit:
                s.change(bg.sid, del_refs={"homeless spawns": hit})
                s.report["homeless_faction_dropped_refs"] += len(hit)
        for sid in drop:
            s.report["homeless_faction_dropped:" + (M[sid].name or sid)] = len(users[sid])


def xp_curve(ctx, s, rules):
    """XP_CURVE (2026-11-15, BACKLOG P5): non-linear levelling through the vanilla skill-difference curve (CONSTANTS, fcs.def "xp").
    KMM_Fix is the only owner stream of the xp fields of CONSTANTS (Weaklings give XP removed 21.11, module layer)."""
    XC = rules.get("xp_curve") or {}
    if not XC.get("enabled"):
        return
    it = next((c for c in ctx.all("CONSTANTS")), None)
    if it is None:
        raise RuntimeError("xp_curve: no CONSTANTS record")
    out = {}
    for k, v in XC["values"].items():
        if k not in it.values:
            raise RuntimeError(f"xp_curve: field {k!r} is missing in CONSTANTS")
        if kb_f32(it.values[k]) != kb_f32(v):
            out[k] = F32(v)
            s.report[f"xp_curve:{k} {it.values[k]:g} -> {float(v):g}"] = 1
    if out:
        s.change(it.sid, values=out)


def rivals(ctx, s, rules):
    """RIVALS (2026-11-15, BACKLOG Q1): fortune-seeker rivals = already existing roaming squads (homeless spawns of vanilla and mods:
    Drifters / Tech Hunters / Scavengers / Bounty Hunters / Mercenary Guild). No new factions or spawns. Two steps:
    1) for "ruin" seekers the short-range patrol (unloaded PATROL_SHORTRANGE) is replaced by a clone of the same package, the clone has unloaded func
       PATROL_LONGRANGE (3). Off screen they walk all over the map, not around the spawn point (like the vanilla "Patrol map rebirth slavers": 6/3);
    2) all of them get the vanilla "hang out in a bar" (v0=0) for meetings in bars (the rhythm of the vanilla "Drifter solo": wander v0=1 + bar v0=0).
    Power tiers are taken by combat stats of the leader/members (weak / medium / strong) and go only into the report.
    Spawn weights by biome danger are NOT here: BIOME_GROUP.homeless spawns belongs to the relics stream (an edit from here = a field conflict)."""
    RV = rules.get("rivals") or {}
    if not RV.get("enabled"):
        return
    M = ctx.M
    clones = {}
    for src_sid, spec in RV["long_range_clones"].items():
        src = M.get(src_sid)
        if src is None or src.type_name != "AI_PACKAGE":
            raise KeyError(f"rivals: AI_PACKAGE {src_sid} not found")
        p = s.new("AI_PACKAGE", spec["name"], template=src_sid,
                  values={"unloaded func": int(spec["unloaded func"]), "signal func": int(spec["signal func"])})
        clones[src_sid] = p.sid
        s.report["rivals_packages_new"] += 1
    bar = RV["bar_package"]
    if bar not in M or M[bar].type_name != "AI_PACKAGE":
        raise KeyError(f"rivals: bar package {bar} not found")
    users = collections.Counter()
    looters = {}   # X4: seeker templates with a LOOTING package -> data/runtime/rivals.json (who plunders ruins)
    for bg in ctx.all("BIOME_GROUP"):
        for r in bg.refs.get("homeless spawns", []):
            if 0 < r.v0 < 2147483647:
                users[r.target] += r.v0
    import re
    no_bar_rx = re.compile(RV["no_bar"]["name_rx"], re.I) if RV.get("no_bar") else None
    for sid in list(RV["prospectors"]) + list(RV["wanderers"]) + list((RV.get("no_bar") or {}).get("squads", {})):
        sq = M.get(sid)
        if sq is None or sq.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid):
            raise KeyError(f"rivals: SQUAD_TEMPLATE {sid} not found")
        if not users[sid]:
            s.report["rivals_skip_not_spawned:" + (sq.name or sid)] = 1
            continue
        pk = sq.refs.get("AI packages", [])
        add, rm = [], []
        if sid in RV["prospectors"]:
            for r in pk:
                if r.target in clones:
                    add.append(Ref(clones[r.target], max(1, r.v0), r.v1, r.v2))
                    rm.append(r.target)
            if not rm:
                raise RuntimeError(f"rivals: {sq.name} has no package from long_range_clones")
        if RV.get("no_bar") and (sid in RV["no_bar"]["squads"] or no_bar_rx.search(sq.name or "")):
            # T-007 step 4: a strong solo or an aggressive template does not hang out in bars; it keeps its wandering packages
            if any(r.target == bar for r in pk) and bar not in rm:
                rm.append(bar)
                s.report["rivals_no_bar_removed"] += 1
        elif not any(r.target == bar for r in pk):
            add.append(Ref(bar, 0, 0, 0))
        if add or rm:
            s.change(sid, set_refs={"AI packages": add}, del_refs={"AI packages": rm} if rm else None)
        tier, pw = rival_tier(M, sq, RV["tiers"])
        s.report["rivals_tier_" + tier] += 1
        s.report["rivals_tier_" + tier + "_weight"] += users[sid]
        s.report[f"rivals:{sq.name} [{tier} {pw}] w{users[sid]}" + (" longrange" if rm else "") + (" +bar" if any(a.target == bar for a in add) else "")] = 1
        if sid in RV["prospectors"]:
            looters[sid] = {"name": sq.name or sid, "tier": tier, "pw": pw}
    peers(ctx, s, RV.get("peers") or {})
    dst = os.path.join(KMM_ROOT, "data", "runtime", "rivals.json")
    json.dump({"_doc": "RIVALS Q1 (fix.py rivals): seeker squad templates with a LOOTING package, by them KMM_RelicRace recognises ruin plunderers (X4)",
               "prospectors": looters}, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    s.report["rivals_looters_json"] = len(looters)


def beast_hunters(ctx, s, rules):
    """K4 (hunters only, docs/ideas/ecology-world.md 5): the hunter factions get a negative relation to the wild beast factions, so
    their ordinary attack-enemies fires on a beast they meet. A beast faction is data-picked: it owns animal squads, no squad of
    people (a '_test' squad aside), no robot or playable race, no grazer (a race with special food: herds, goats, bulls, crabs) among its
    animals; a squad of a person's faction (farm and caravan animals, pets, herders) is never in such a faction, so it stays safe.
    A pair the hunter already has a relation for is kept. rules fix.json beast_hunters: {enabled, hunters {name: sid}, value, skip names}.
    Counters: beast_hunt_pairs, beast_hunt_factions, beast_hunt_skip:<name>. Relations live in the save: only a new game reads them."""
    BH = rules.get("beast_hunters") or {}
    if not BH.get("enabled"):
        return
    M = ctx.M
    MAXI = 2147483647

    def live(rs):
        return [r for r in rs if r.v0 and 0 < r.v0 < MAXI]

    def race_of(c):
        return M.get(c.refs["race"][0].target) if c.refs.get("race") else None

    def has_people(q):
        return bool(live(q.refs.get("leader", []) + q.refs.get("squad", []) + q.refs.get("squad2", [])))

    info = {}
    for q in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda x: x.sid):
        an = live(q.refs.get("animals", []) + q.refs.get("animals2", []))
        for fr in q.refs.get("faction", []):
            if fr.target not in M or M[fr.target].type_name != "FACTION":
                continue
            d = info.setdefault(fr.target, {"animals": 0, "people": 0, "bad": 0})
            if has_people(q) and not (q.name or "").startswith("_test"):
                d["people"] += 1
            if an:
                d["animals"] += 1
                for a in an:
                    c = M.get(a.target)
                    r = race_of(c) if c is not None else None
                    if r is None or r.values.get("is robot") or r.values.get("playable") or r.refs.get("special food"):
                        d["bad"] += 1
    skip = {x.lower() for x in BH.get("skip", [])}
    value = int(BH["value"])
    targets = []
    for fsid, d in sorted(info.items()):
        f = M[fsid]
        if not ctx.in_game(fsid) or fsid in ctx.ghost or not d["animals"] or d["people"] or d["bad"]:
            continue
        if (f.name or "").lower() in skip:
            s.report["beast_hunt_skip:" + f.name] = 1
            continue
        targets.append(fsid)
    for hname, hsid in sorted(BH["hunters"].items()):
        h = M.get(hsid)
        if h is None or h.type_name != "FACTION" or h.name != hname:
            raise KeyError(f"beast_hunters: faction {hname} {hsid} not found")
        have = {r.target for r in h.refs.get("relations", [])}
        new = [Ref(t, value, 0, 0) for t in targets if t not in have and t != hsid]
        if new:
            s.add_refs(hsid, "relations", new)
            s.report["beast_hunt_pairs"] += len(new)
    s.report["beast_hunt_factions"] = len(targets)


def peers(ctx, s, P):
    """A06 (rules/streams/fix.json rivals.peers): other nobodies who start with nothing. Each band is a copy of a rival squad
    template (taken after the rivals pass above: its faction and AI packages, so it wanders and sits in bars as its source
    does) led and filled by a copy of a weak fighter in rags. Fixed biome weights, only in biomes where the source squad
    already spawns; nothing here is tied to the player. Fixed sids: sid_base + 10*n squad, +1 fighter."""
    if not P.get("enabled"):
        return
    base = int(P["sid_base"])
    for B in P["bands"]:
        src, who = ctx.M.get(B["squad"]), ctx.M.get(B["member"])
        if src is None or src.type_name != "SQUAD_TEMPLATE" or who is None or who.type_name != "CHARACTER":
            raise KeyError(f"peers: {B['key']}: source squad or fighter not found")
        n = base + 10 * int(B["n"])
        c = s.new("CHARACTER", who.name, template=who.sid, sid=f"{n + 1}-{s.mb.filename}", values=dict(P["fighter_values"]))
        for cat in ("clothing", "weapons", "weapon level", "inventory", "crossbows", "backpack", "blueprints"):
            c.refs.pop(cat, None)

        def item(tname, sid):
            return ctx.find(tname, None, sid).sid

        c.refs["clothing"] = [Ref(item("ARMOUR", sid), 1, int(w), 0) for sid, w in P["clothing"]]
        c.refs["weapons"] = [Ref(item("WEAPON", sid), 1, 0, int(w)) for sid, w in P["weapons"]]
        c.refs["weapon level"] = [Ref(item("WEAPON_MANUFACTURER", sid), int(w), 0, 0) for sid, w in P["weapon_level"]]
        c.refs["inventory"] = [Ref(item("ITEM", sid), int(q), 0, 0) for sid, q in P["inventory"]]
        q = s.new("SQUAD_TEMPLATE", B["name"], template=src.sid, sid=f"{n}-{s.mb.filename}", values={"is trader": False})
        for cat in ("leader", "squad", "squad2", "squad3", "choosefrom list", "animals", "vendors", "special", "world state",
                    "dialog leader", "dialog squad", "race override"):
            q.refs.pop(cat, None)
        q.refs["leader"] = [Ref(c.sid, 1, 0, 0)]
        q.refs["squad"] = [Ref(c.sid, int(B["followers"][0]), int(B["followers"][1]), 0)]
        for biome, w in B["biomes"]:
            bg = ctx.find("BIOME_GROUP", biome)
            if not any(r.target == src.sid and r.v0 > 0 for r in bg.refs.get("homeless spawns", [])):
                s.report[f"peers_biome_without_source:{B['key']}:{biome}"] += 1
                continue
            s.add_refs(bg.sid, "homeless spawns", [Ref(q.sid, int(w), 0, 0)])
            s.report["peers_biome_refs"] += 1
            s.report["peers_biome_weight"] += int(w)
        s.report["peers_bands"] += 1


def kb_f32(v):
    import struct
    return struct.unpack("<f", struct.pack("<f", float(v)))[0]
