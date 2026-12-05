"""C ECONOMY stream (rules/streams/economy.json):
- money_by_role - NPC money by role (money min/max fields of existing CHARACTER); trophies - in WARDROBE;
- thieves - thieves travel between towns (second AI package), smugglers buy up stolen goods;
- caravans - guild/hive caravans leave trading towns (TOWN roaming squads);
- vendor_turnover - traders refresh their assortment more often.
- farm_pace - farms untouched by the MEGA Item Integration Patch grow x5 and are harvested x2 slower (like the MEGA counterparts).
- items - ITEMS block: item prices (except armour/weapons/ammo), note/book prices, dead items into vendor lists by theme, duplicates in pools (tools/streams/_items.py, rules items).
Ownership: CHARACTER, trading/thieving/caravan SQUAD_TEMPLATE, TOWN, VENDOR_LIST, ITEMS_CULTURE (docs/decisions/)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import json
import re
import struct
import zlib

import kmod
from kmod import F32, Ref
from _shared import money_norm, role_of, GunGeo
import _shared
import _items

f32 = lambda v: struct.unpack("<f", struct.pack("<f", v))[0]  # noqa: E731


def _money_places(ctx, P):
    """Character sid -> place tier for the wallet floor (money_by_role.place; docs/ideas/economy-map.md 4.4): rich = in a caravan or
    slaver squad with guards (risk equals reward), town = only in residents / bar squads of a live town, wild = any other squad
    (roaming, camps, ruins). Rich beats wild beats town. Tier -> mult of the role floor."""
    M = ctx.M
    rich_rx = re.compile(P["rich_squad_rx"])
    town_sq = set()
    for t in ctx.all("TOWN"):
        if t.values.get("REMOVED"):
            continue
        for c in ("residents", "bar squads", "default resident"):
            town_sq |= {r.target for r in t.refs.get(c, [])}
    rank = {"town": 0, "wild": 1, "rich": 2}
    out = {}
    for q in ctx.all("SQUAD_TEMPLATE"):
        members = [r.target for c in ("leader", "squad", "squad2", "squad3") for r in q.refs.get(c, [])
                   if r.target in M and M[r.target].type_name == "CHARACTER"]
        if rich_rx.search(q.name or "") and len(set(members)) >= int(P["rich_min_members"]):
            tier = "rich"
        else:
            tier = "town" if q.sid in town_sq else "wild"
        for m in members:
            if m not in out or rank[tier] > rank[out[m]]:
                out[m] = tier
    return out


def _money(ctx, s, rules):
    """Money by role (money min/max fields). Bandit trophies (clothing field) - in WARDROBE (DECISIONS 2026-11-11).
    money_by_role.place (switch enabled): the floor scales by place (rich 1.0, wild, town) so respawned residents and poor roaming
    squads stop printing cats; counters money_place:<tier>."""
    P = (rules.get("money_by_role") or {}).get("place") or {}
    places = _money_places(ctx, P) if P.get("enabled") else {}
    for it in ctx.all("CHARACTER"):
        if re.search(r"-KMM_\w+\.mod$", it.sid):  # new records of other streams - not ours
            continue
        tier = places.get(it.sid)
        vals = money_norm(it, float(P["mult"][tier]) if tier else 1.0)  # norms - tools/streams/_shared.py
        if vals:
            s.change(it.sid, values=vals)
            s.report[f"money:{role_of(it)}"] += 1
            if tier:
                s.report[f"money_place:{tier}"] += 1


def _items_block(ctx, s, rules):
    import collections
    import json
    import os
    R = rules["items"]
    rows = [r for r in _items.build_rows(ctx) if not r["sid"].endswith(".mod") or "-KMM_" not in r["sid"]]
    byid = {r["sid"]: r for r in rows}
    bad_assets = {}
    ap = (KMM_ROOT + r"\data\items_audit.json")
    if os.path.exists(ap):
        for x in json.load(open(ap, encoding="utf-8"))["items"]:
            bad_assets[x["sid"]] = bool(x.get("missing_assets"))
    wh = set(json.load(open((KMM_ROOT + r"\rules\budget.json"), encoding="utf-8"))["wh_mods"])
    skip_g, skip_n = set(R["skip_groups"]), re.compile(R["skip_name_rx"], re.I)
    O, B = R["outlier"], R["books"]
    rare = re.compile(O["rare_rx"], re.I)
    lo_skip = re.compile(O["lo_skip_rx"], re.I)
    sc = _items.vanilla_scales(rows)
    newval = {}

    def txt(r):
        return r["text"]

    # 1) empty prices of books/notes
    tiers = [(t["id"], re.compile(t["rx"], re.I), t["value"]) for t in B["tiers"]]
    keep0 = re.compile(B["keep_zero_rx"], re.I)
    for r in rows:
        if r["group"] != "book" or r["value"] > 0 or r["quest"] or keep0.search(r["name"]) or skip_n.search(r["name"]):
            continue
        if r["vanilla"] and not any(x in B["vanilla_value0_refs"] for x in (k.split("=")[0] for k in r["refs"])):
            continue
        for tid, rx, val in tiers:
            if rx.search(r["name"] + " " + r["text"][len(r["name"]):160]):
                newval[r["sid"]] = val
                s.report["price_book_new:" + ("vanilla_" if r["vanilla"] else "") + tid] += 1
                break
    # 2) mod outliers relative to the vanilla scale of the group
    for r in rows:
        g, sv = r["group"], sc.get(r["group"])
        if r["vanilla"] or r["quest"] or g in skip_g or r["value"] <= 0 or not sv or sv["n"] < O["min_vanilla_n"] or skip_n.search(r["name"]):
            continue
        ratio = r["vw"] / sv["med_vw"] if sv["med_vw"] else None
        if ratio is None:
            continue
        if r["value"] > sv["p90"] * O["hi_trigger_p90"] and ratio > O["hi_trigger_ratio"]:
            k = O["hi_factor_rare"] if (r["mod"] in wh or rare.search(r["name"])) else O["hi_factor"]
            nv = int(round(sv["p90"] * k, -1))
            if nv < r["value"]:
                newval[r["sid"]] = nv
                s.report["price_outlier_hi:" + g] += 1
        elif g in O["lo_groups"] and not lo_skip.search(r["name"]) and r["value"] < sv["p10"] * O["lo_trigger_p10"] and ratio < O["lo_trigger_ratio"]:
            newval[r["sid"]] = int(sv["p10"])
            s.report["price_outlier_lo:" + g] += 1
    examples = []
    for sid, nv in newval.items():
        s.change(sid, values={"value": nv})
        if len(examples) < 14:
            examples.append(f"{byid[sid]['name'][:28]} [{byid[sid]['mod'][:16]}]: {byid[sid]['value']} -> {nv}")
    s.report["price_changed_total"] = len(newval)
    s.report["price_examples"] = examples

    # 3) dead items -> vendor lists by theme
    I = R["intro"]
    dref = tuple(I["default_ref"])
    themes = [(t, re.compile(t["rx"], re.I)) for t in I["themes"]]
    cat_of = {"container": "containers", "map": "maps"}
    fill = collections.Counter()
    vl_fams = collections.defaultdict(set)
    vlcache = {}
    from dedup_canonical import split_name
    dp = os.path.join(KMM_ROOT, "rules", "dedup_canonical.json")
    fam_of = {}
    if os.path.exists(dp):
        for fam in json.load(open(dp, encoding="utf-8")).get("families", []):
            for m in fam.get("members", []):
                fam_of[m["sid"]] = fam["key"]

    def vl_by_name(n):
        if n not in vlcache:
            hits = [v for v in ctx.all("VENDOR_LIST") if v.name == n]
            vlcache[n] = sorted(hits, key=lambda v: v.sid)[0] if hits else None
            if not hits:
                s.report["intro_missing_list:" + n] += 1
        return vlcache[n]

    EXCLUDED_ITEMS = set(excluded_items())
    placed = {}
    cands = sorted((r for r in rows if r["dead"] and not r["quest"]), key=lambda r: r["sid"])
    seen = set()
    for r in cands:
        if r["sid"] in seen:
            continue
        seen.add(r["sid"])
        val = newval.get(r["sid"], r["value"])
        if r["sid"] in EXCLUDED_ITEMS or r["vanilla"] or val <= 0 or val > I.get("max_value", 10**9) or not r["icon"] or bad_assets.get(r["sid"]) or skip_n.search(r["name"]) or keep0.search(r["name"]):
            continue
        for t, rx in themes:
            if r["group"] in t["groups"] and rx.search(r["text"]):
                lists = t["lists"]
                vl = vl_by_name(lists[sum(map(ord, r["sid"])) % len(lists)])
                fam_key = fam_of.get(r["sid"])
                if not fam_key:
                    base, tag = split_name(r["name"])
                    if tag:
                        fam_key = (r["group"], base)
                is_extra = fam_key is not None and vl is not None and fam_key in vl_fams[vl.sid]
                if vl is None or (fill[vl.sid] >= t["cap"] and not is_extra):
                    break
                cat = cat_of.get(r["group"], "items")
                s.add_refs(vl.sid, cat, [Ref(r["sid"], *dref)])
                if not is_extra:
                    fill[vl.sid] += 1
                    if fam_key is not None:
                        vl_fams[vl.sid].add(fam_key)
                s.report["intro:" + t["id"]] += 1
                placed[r["sid"]] = vl.name
                break
    s.report["intro_total"] = len(placed)
    s.report["intro_examples"] = [f"{byid[k]['name'][:30]} [{byid[k]['mod'][:14]}] -> {v}" for k, v in list(placed.items())[:14]]

    # 4) duplicates: the worst is replaced by the best in trader/loot pools
    D = R["dups"]
    by = collections.defaultdict(list)
    for r in rows:
        n = _items.norm_name(r["name"])
        if r["group"] in D["groups"] and len(n) >= D["min_name_len"]:
            by[(r["group"], n)].append(r)
    nref = lambda r: len(r["refs"])  # noqa: E731
    swap = {}
    for k, v in by.items():
        if len(v) < 2 or any(x["quest"] for x in v):
            continue
        best = min(v, key=lambda x: (not x["vanilla"], bool(bad_assets.get(x["sid"])), not x["icon"], -nref(x), x["sid"]))
        for x in v:
            if x["sid"] != best["sid"] and not x["vanilla"] and (bad_assets.get(x["sid"]) or not x["icon"] or best["vanilla"]):
                swap[x["sid"]] = best["sid"]
    done = collections.Counter()
    for vl in ctx.all("VENDOR_LIST"):
        for cat in ("items", "containers"):
            have = {x.target for x in vl.refs.get(cat, [])}
            for x in vl.refs.get(cat, []):
                b = swap.get(x.target)
                if b is None or "-KMM_" in vl.sid:
                    continue
                s.change(vl.sid, del_refs={cat: [x.target]})
                if b not in have:
                    s.add_refs(vl.sid, cat, [Ref(b, x.v0, x.v1, x.v2)])
                    have.add(b)
                done[cat] += 1
    s.report["dup_pool_swaps"] = sum(done.values())
    s.report["dup_pairs"] = len(swap)


def _gun_geo(ctx, s, rules):
    """Firearm geography in shops (B4 N9/I8; knobs: rules/streams/wardrobe.json context.firearms.geo): a powder gun and ammo
    in a shop list stay with probability mult(distance from the shop town to the nearest workshop), otherwise the reference is removed (records stay intact)."""
    wr = _kp.expand_root(json.load(open((KMM_ROOT + r"/rules/streams/wardrobe.json"), encoding="utf-8")))
    geo = wr["context"]["firearms"].get("geo") or {}
    if not geo.get("enabled") or not geo.get("vendor_prune"):
        return
    cat = json.load(open(wr["catalog"], encoding="utf-8"))["items"]
    fire = {x["sid"] for x in cat if x["type"] == "CROSSBOW" and x.get("firearm") and x.get("ranged") == "allow"
            and x["origin"] not in ("imperial", "chaos", "xenos")}
    GG = GunGeo(ctx, geo, fire)
    _, lpos = GG.maps()
    ammo = re.compile(geo["ammo_rx"], re.I)
    M = ctx.M
    for h in GG.hubs.values():
        s.report["geo_hub:" + h[0] + " (" + h[2] + ")"] = 1
    for vl in sorted(ctx.all("VENDOR_LIST"), key=lambda v: v.sid):
        if "-KMM_" in vl.sid or vl.sid in GG.gun_lists:
            continue
        ps = lpos.get(vl.sid)
        m = sum(GG.mult(p) for p in ps) / len(ps) if ps else geo["unknown_mult"]
        s.report["geo_lists_located" if ps else "geo_lists_unlocated"] += 1
        left = set()   # ammo of the guns the list still sells after this pass (a gun and its ammo stay or go together)
        for c in ("crossbows", "crossbow blueprints", "items"):
            drop = []
            for r in vl.refs.get(c, []):
                it = M.get(r.target)
                if it is None or not (r.target in fire if c != "items" else (it.type_name == "ITEM" and ammo.search(it.name or ""))):
                    if c == "crossbows" and it is not None and it.type_name == "CROSSBOW":
                        left |= {a.target for a in it.refs.get("ammo", [])}   # a gun the pass does not touch stays
                    continue
                s.report["geo_refs_seen:" + ("ammo" if c == "items" else "gun")] += 1
                if c == "items" and r.target in left:
                    s.report["geo_ammo_kept_for_gun"] += 1
                    continue
                if (zlib.crc32((vl.sid + "|" + r.target).encode()) ^ geo["seed"]) % 10000 >= min(1.0, m) * 10000:
                    drop.append(r.target)
                elif c == "crossbows":
                    left |= {a.target for a in it.refs.get("ammo", [])}
            if drop:
                s.change(vl.sid, del_refs={c: drop})
                s.report["geo_refs_dropped:" + ("ammo" if c == "items" else "gun")] += len(drop)


_AMMO_CATS = ("items", "containers", "clothing", "weapons", "crossbows", "robotics")


def _cur(ctx, s, sid, cat):
    """Refs of a record as they will be after the running stream (context plus its delta; a record the stream made is read whole)."""
    d = s.mb.items.get(sid)
    base = ctx.M[sid].refs.get(cat, []) if sid in ctx.M else []
    if d is not None and d.change == kmod.CHANGE_NEW:
        return list(d.refs.get(cat, []))
    out = {r.target: r for r in base}
    if d is not None:
        for r in d.refs.get(cat, []):
            if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                out.pop(r.target, None)
            else:
                out[r.target] = r
    return list(out.values())


def ammo_supply(ctx, s):
    """B9: a vendor list that sells a gun sells its ammo; ammo weight >= ratio x the summed weight of the guns that use it in that list
    (rules/streams/ammo_supply.json). A list is only given an ammo row when a squad that uses it has that ammo in none of its lists
    (the sibling-list design of vanilla stays); an ammo already in the list is raised, never lowered. Counters ammo_supply:*."""
    cfg = json.load(open(KMM_ROOT + r"/rules/streams/ammo_supply.json", encoding="utf-8"))
    if not cfg.get("enabled"):
        return
    M = ctx.M
    ratio, floor, cap = cfg["ratio"], cfg["min_weight"], cfg["max_ammo_share"]
    ammo_of = {}
    for it in M.values():
        if it.type_name == "CROSSBOW":
            ammo_of[it.sid] = [a.target for a in it.refs.get("ammo", []) if a.target in M]
    all_ammo = {a for v in ammo_of.values() for a in v}
    lists = {v.sid for v in ctx.all("VENDOR_LIST")} | {sid for sid, d in s.mb.items.items() if d.type_name == "VENDOR_LIST" and d.change == kmod.CHANGE_NEW}
    squads = {q.sid for q in ctx.all("SQUAD_TEMPLATE")} | {sid for sid, d in s.mb.items.items() if d.type_name == "SQUAD_TEMPLATE" and d.change == kmod.CHANGE_NEW}
    users = {}   # list sid -> squads
    sq_lists = {}
    for q in sorted(squads):
        ls = [r.target for r in _cur(ctx, s, q, "vendors") if r.target in lists]
        sq_lists[q] = ls
        for v in ls:
            users.setdefault(v, []).append(q)
    has = {}
    for v in lists:
        has[v] = {r.target: r for r in _cur(ctx, s, v, "items")}

    def squads_gun_no_ammo():
        n = 0
        for q, ls in sq_lists.items():
            need, got = set(), set()
            for v in ls:
                need |= {a for r in _cur(ctx, s, v, "crossbows") for a in ammo_of.get(r.target, ())}
                got |= {r.target for r in _cur(ctx, s, v, "items")}
            if need - got:
                n += 1
        return n
    s.report["ammo_supply:squads_gun_no_ammo_before"] = squads_gun_no_ammo()
    for v in sorted(lists):
        if v not in users:
            continue
        gw = {}   # ammo -> summed weight of its guns in this list
        for r in _cur(ctx, s, v, "crossbows"):
            for a in ammo_of.get(r.target, ()):
                gw[a] = gw.get(a, 0) + max(1, r.v0)
        if not gw:
            continue
        need = {}
        for a, w in gw.items():
            cur = has[v].get(a)
            if cur is None:
                if any(a not in {r.target for l2 in sq_lists[q] for r in _cur(ctx, s, l2, "items")} for q in users[v]):
                    need[a] = max(floor, ratio * w)
            elif cur.v0 < ratio * w:
                need[a] = ratio * w
        if not need:
            continue
        total = sum(r.v0 for c in _AMMO_CATS for r in _cur(ctx, s, v, c))
        other_ammo = sum(r.v0 for a, r in has[v].items() if a in all_ammo and a not in need)
        rest = total - other_ammo - sum(has[v][a].v0 for a in need if a in has[v])   # list weight that is not ammo
        room = cap / (1 - cap) * rest - other_ammo
        want = sum(need.values())
        k = min(1.0, max(room, 0) / want) if want else 1.0
        d = s.mb.items.get(v)
        made = d is not None and d.change == kmod.CHANGE_NEW
        add, fixed = [], 0
        for a, w in sorted(need.items()):
            w = int(w * k)
            cur = has[v].get(a)
            if cur is None:
                if w < 1:
                    continue
                add.append(Ref(a, w, 0, 0))
                s.report["ammo_supply:refs_added"] += 1
            elif w > cur.v0:
                if made:
                    cur.v0 = w
                else:
                    s.change(v, set_refs={"items": [Ref(a, w, cur.v1, cur.v2)]})
                    s.overrides.add((v, "r:items>" + a))
                s.report["ammo_supply:weights_raised"] += 1
                fixed = 1
        if add:
            s.add_refs(v, "items", add)
            for r in add:
                s.overrides.add((v, "r:items>" + r.target))
            fixed = 1
        s.report["ammo_supply:lists_fixed"] += fixed
    s.report["ammo_supply:squads_gun_no_ammo_after"] = squads_gun_no_ammo()


def excluded_items():
    """{item sid: stays_in_own_mod_lists} from rules/excluded_mods.json "items". A reason that says the item stays in its mod
    ("stays in the mod") keeps it in the vendor lists of that mod only; every other excluded item leaves every vendor list."""
    ex = json.load(open(_kp_os.path.join(KMM_ROOT, "rules", "excluded_mods.json"), encoding="utf-8"))["items"]
    return {sid: ("stays in the mod" in str(why)) for sid, why in ex.items()}


def _list_mod(sid):
    return sid.split("-", 1)[1] if "-" in sid else sid


def _excluded_shops(ctx, s, rules):
    """Items of rules/excluded_mods.json keep off NPC gear (catalog); here they also leave every VENDOR_LIST (shop and loot
    lists, the source lists and the KMM copies). TEXT TEXTURE put the unfinished Alpha Power Backpack into the vanilla
    'adventure shop' list. Items that stay in their own mod's shops are removed from the lists of other mods only."""
    ex = excluded_items()
    n = 0
    seen = set()
    for vl in sorted(ctx.all("VENDOR_LIST"), key=lambda v: v.sid):
        drop = {}
        for cat, refs in vl.refs.items():
            hit = [r.target for r in refs if r.target in ex and (r.v0, r.v1, r.v2) != kmod_deleted()
                   and not (ex[r.target] and _list_mod(r.target) == _list_mod(vl.sid))]
            if hit:
                drop[cat] = sorted(set(hit))
        if drop:
            s.change(vl.sid, del_refs=drop)
            for hs in drop.values():
                n += len(hs)
                seen.update(hs)
    # an excluded item that still sits in a character's pockets (rules items.intro.inventory_drop) leaves them too
    gone_inv = set(((rules.get("items") or {}).get("intro") or {}).get("inventory_drop", []))
    for ch in sorted(ctx.all("CHARACTER"), key=lambda c: c.sid):
        hit = sorted({r.target for r in ch.refs.get("inventory", []) if r.target in gone_inv and (r.v0, r.v1, r.v2) != kmod_deleted()})
        if hit:
            s.change(ch.sid, del_refs={"inventory": hit})
            n += len(hit)
            seen.update(hit)
    s.report["excluded_shop_refs_removed"] = n
    s.report["excluded_shop_items"] = len(seen)


def _ancient_stock(ctx, s, rules):
    """Item 8 (docs/decisions/0016, synthesis 4.8): AI Core, Engineering Research and Ancient Science Book leave the ordinary town
    shops (rules ancient_stock.town_squads); ruins, bosses and the lawless or tech dealers keep their lists. A town shop gets a
    copy of each of its lists without these items (fixed sids from sid_base, list copies keep every other good); the squad swaps
    the list. Counters ancient_stock:*."""
    A = rules.get("ancient_stock") or {}
    if not A.get("enabled"):
        return
    M = ctx.M
    ids = set(A["items"])
    gone = kmod_deleted()
    clones = {}
    base = int(A["sid_base"])
    for qsid in A["town_squads"]:
        q = M.get(qsid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(qsid):
            s.report["ancient_stock:missing_squad"] += 1
            continue
        for r in q.refs.get("vendors", []):
            vl = M.get(r.target)
            if vl is None or (r.v0, r.v1, r.v2) == gone:
                continue
            if not any(x.target in ids and (x.v0, x.v1, x.v2) != gone for c in vl.refs.values() for x in c):
                continue
            if vl.sid not in clones:
                sid = f"{base + len(clones)}-{s.mb.filename}"
                if sid in M or sid in s.mb.items:
                    raise RuntimeError(f"ancient_stock: sid {sid} is taken")
                c = s.new("VENDOR_LIST", vl.name + " (town)", template=vl.sid, sid=sid)
                for cat in list(c.refs):
                    c.refs[cat] = [x for x in c.refs[cat] if x.target not in ids]
                clones[vl.sid] = c.sid
                s.report["ancient_stock:lists_copied"] += 1
            s.change(q.sid, del_refs={"vendors": [vl.sid]})
            s.overrides.add((q.sid, "r:vendors>" + vl.sid))
            s.add_refs(q.sid, "vendors", [Ref(clones[vl.sid], r.v0, r.v1, r.v2)])
            s.report["ancient_stock:squads_swapped"] += 1


def _guard_hire(ctx, s, rules):
    """Item 14 (ADR 0016, bases-progression 18): the hire lines of Social Lives (both nations) and Bandit Variety stack one
    TAKE_MONEY effect each on the same line (6000 + 6000, 12000 + 12000 + 4000, 48000 + 48000 + 8000), and the 3-day line asks 8000
    a day against a text of 6000. Each listed line keeps its first money effect at the amount its own text names (days x the
    price per day of the offer line); the surplus money effects leave (del_refs). Conditions are not touched (they only ask for
    cash). Rows: rules economy.json guard_hire.lines; counters guard_hire:*."""
    G = rules.get("guard_hire") or {}
    if not G.get("enabled"):
        return
    M = ctx.M
    gone = kmod_deleted()
    for row in G["lines"]:
        ln = M.get(row["line"])
        if ln is None or ln.type_name != "DIALOGUE_LINE":
            s.report["guard_hire:missing_line"] += 1
            continue
        money = [r for r in ln.refs.get("effects", []) if (r.v0, r.v1, r.v2) != gone
                 and M.get(r.target) is not None and M[r.target].values.get("action name") == G["money_action"]]
        if not money:
            continue
        keep, rest = money[0], money[1:]
        if rest:
            s.change(ln.sid, del_refs={"effects": [r.target for r in rest]})
            s.overrides.add((ln.sid, "r:effects>" + keep.target))
            s.report["guard_hire:stacked_effects_removed"] += len(rest)
        if keep.v0 != row["amount"]:
            s.change(ln.sid, set_refs={"effects": [Ref(keep.target, row["amount"], keep.v1, keep.v2)]})
            s.report["guard_hire:amount_set"] += 1


def _bank_closed(ctx, s, rules):
    """Item 19 (ADR 0016, mod-adaptation T10): the bank counters of Social Lives (United Cities), the entry of the deposit and
    withdraw lines of The Central Imperial Bank, refuse a customer whose bounty (as the bank's faction sees it,
    DC_BOUNTY_AMOUNT_ACTUAL of the target) reaches `bounty_from`. They already refuse an enemy (DC_IS_ENEMY == 0 in the same dialogues), so
    those at odds with the United Cities were shut out before. One condition record (fixed sid), a ref on each listed dialogue."""
    B = rules.get("bank_closed") or {}
    if not B.get("enabled"):
        return
    M = ctx.M
    sid = f"{int(B['sid_base'])}-{s.mb.filename}"
    if sid in M or sid in s.mb.items:
        raise RuntimeError(f"bank_closed: sid {sid} is taken")
    c = s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=sid,
              values={"compare by": 1, "condition name": 47, "tag": 0, "who": 1})   # LESS_THAN, DC_BOUNTY_AMOUNT_ACTUAL, of the target
    for d in B["dialogues"]:
        if d not in M or M[d].type_name != "DIALOGUE":
            s.report["bank_closed:missing"] += 1
            continue
        s.add_refs(d, "conditions", [Ref(c.sid, int(B["bounty_from"]), 0, 0)])
        s.report["bank_closed:dialogues"] += 1


def kmod_deleted():
    import kmod
    return kmod.DELETED_REF


def _blueprints(ctx, s, rules):
    """Blueprint-only researches no trader or character carries (audit 29.11: furniture, thrones, mercenary plate, hive and ronin kits)
    hang on one fitting vendor list each, by the vanilla pattern (construction goods sells building blueprints, armour and weapon
    traders sell theirs). Entries: rules/streams/economy.json blueprints."""
    B = rules.get("blueprints") or {}
    if not B.get("enabled"):
        return
    M = ctx.M
    for row in B["rows"]:
        vl = M.get(row["list"])
        if vl is None or vl.type_name != "VENDOR_LIST":
            raise KeyError("ECONOMY blueprints: vendor list %s missing" % row["list"])
        have = {r.target for r in vl.refs.get("blueprints", [])}
        add = []
        for rid in row["research"]:
            r = M.get(rid)
            if r is None or r.type_name != "RESEARCH" or not ctx.in_game(rid):
                s.report["blueprints_missing"] += 1
                continue
            if rid not in have:
                add.append(Ref(rid, int(B.get("count", 25)), 0, 0))
        if add:
            s.add_refs(vl.sid, "blueprints", add)
            s.report["blueprints_placed"] += len(add)


def _relic_buyers(ctx, s, rules):
    B = rules.get("relic_buyers") or {}
    if not B.get("enabled"):
        return
    catalog = json.load(open(_kp_os.path.join(KMM_ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
    relic_all = sorted(x["sid"] for x in catalog if x.get("arms") == "RELIC")
    if not relic_all:
        raise ValueError("ECONOMY: no RELIC-tier items in data/catalog.json")
    # fcs.def ITEMS_CULTURE "trade prices" takes ITEM records only (no ARMOUR/WEAPON targets): the premium is
    # limited to RELIC records of type ITEM; armour and weapon relics have no per-record buyer price lever.
    relic_sids = [sid for sid in relic_all if sid in ctx.M and ctx.M[sid].type_name == "ITEM"]
    s.report["relic_buyers:items_no_lever"] = len(relic_all) - len(relic_sids)
    # rare tech goods are not catalog records (the catalog holds gear): rules relic_buyers.rare_items names them by sid
    rare = B.get("rare_items") or {}
    bad = sorted(sid for sid in rare if sid not in ctx.M or ctx.M[sid].type_name != "ITEM")
    if bad:
        raise KeyError("ECONOMY: relic buyer rare item is missing or not an ITEM: " + ", ".join(bad))
    relic_sids = sorted(set(relic_sids) | set(rare))
    if not relic_sids:
        return

    world = json.load(open(_kp_os.path.join(KMM_ROOT, "rules", "conductor_world.json"), encoding="utf-8"))
    tags = set(B["conductor_relic_tags"])
    world_factions = list(world.get("factions", {}).values())
    buyer_names = {f["name"] for f in world_factions if f.get("relic") in tags}
    buyer_names.discard(B["hq_faction"])
    cultures = set()
    hq_world = [f for f in world_factions if f["name"] == B["hq_faction"]]
    if not hq_world or not hq_world[0].get("capital"):
        raise KeyError("ECONOMY: relic buyer HQ capital missing: " + B["hq_faction"])
    hq_town = ctx.M.get(hq_world[0]["capital"])
    if hq_town is None or hq_town.type_name != "TOWN" or not ctx.in_game(hq_town.sid):
        raise KeyError("ECONOMY: relic buyer HQ town missing: " + hq_world[0]["capital"])
    factions = ctx.all("FACTION")
    hq_factions = [f for f in factions if f.name == B["hq_faction"]]
    if not hq_factions:
        raise KeyError("ECONOMY: relic buyer HQ faction missing: " + B["hq_faction"])
    for faction in factions:
        if faction.name in buyer_names:
            cultures.update(r.target for r in faction.refs.get("trade culture", []))
    hq_cultures = {r.target for r in hq_town.refs.get("trade culture", [])
                   if r.target in ctx.M and ctx.M[r.target].type_name == "ITEMS_CULTURE"}
    if not hq_cultures:
        hq_cultures = {r.target for faction in hq_factions for r in faction.refs.get("trade culture", [])
                       if r.target in ctx.M and ctx.M[r.target].type_name == "ITEMS_CULTURE"}
    if not hq_cultures:
        raise KeyError("ECONOMY: relic buyer HQ has no trade culture: " + B["hq_faction"])
    cultures.update(hq_cultures)
    for name in B.get("extra_cultures", []):
        named = {c.sid for c in ctx.all("ITEMS_CULTURE") if c.name == name and ctx.in_game(c.sid)}
        if not named:
            raise KeyError("ECONOMY: relic buyer culture missing: " + name)
        cultures.update(named)
    cultures = {sid for sid in cultures if sid in ctx.M and ctx.M[sid].type_name == "ITEMS_CULTURE"}
    if not cultures:
        raise KeyError("ECONOMY: WH and Tech Hunters relic buyers have no trade culture")

    premium = int(B["premium_pct"])
    for sid in sorted(cultures):
        refs = ctx.M[sid].refs.get("trade prices", [])
        by_item = {}
        for r in refs:
            if r.target in relic_sids:
                by_item.setdefault(r.target, []).append(r)
        remove, add = [], []
        for item_sid in relic_sids:
            old = by_item.get(item_sid, [])
            if old and max(r.v0 for r in old) >= premium:
                continue
            remove.extend(r.target for r in old)
            add.append(Ref(item_sid, premium, 0, 0))
        if remove or add:
            s.change(sid, del_refs={"trade prices": sorted(set(remove))} if remove else None,
                     set_refs={"trade prices": add} if add else None)
        if add:
            s.report["relic_buyers:price_refs"] += len(add)
    s.report["relic_buyers:cultures"] = len(cultures)
    s.report["relic_buyers:items"] = len(relic_sids)


def _farm_pace(ctx, s, rules):
    """Farm pace: MEGA Item Integration Patch slowed FARM_DATA 'growth time' x5 and 'harvest time' about x2; farms of other mods
    it never touched stayed fast, so a player-built farm out-earned any town. Untouched farms get the same factors
    (rules farm_pace; skip_rx names the exceptions). Records created by KMM streams are not ours to scale."""
    R = rules.get("farm_pace") or {}
    if not R.get("enabled"):
        return
    mega = re.compile(R["touched_by_rx"])
    skip = re.compile(R["skip_name_rx"])
    touched = set()
    for lname, m, _ in ctx.layers:
        if m is not None and mega.search(lname):
            touched.update(it.sid for it in m.items if it.type_name == "FARM_DATA")
    for it in sorted(ctx.all("FARM_DATA"), key=lambda x: x.sid):
        if re.search(r"-KMM_\w+\.mod$", it.sid):
            continue
        if it.sid in touched:
            s.report["farm_pace:mega_kept"] += 1
            continue
        if skip.search(it.name or ""):
            s.report["farm_pace:skipped"] += 1
            continue
        vals = {}
        for key, mult in (("growth time", R["growth_mult"]), ("harvest time", R["harvest_mult"])):
            cur = it.values.get(key)
            if cur:
                vals[key] = F32(float(cur) * mult)
        if vals:
            s.change(it.sid, values=vals)
            s.report["farm_pace:slowed"] += 1


def build(ctx, s, rules):
    _money(ctx, s, rules)
    _farm_pace(ctx, s, rules)
    _gun_geo(ctx, s, rules)
    _items_block(ctx, s, rules)
    _blueprints(ctx, s, rules)
    _relic_buyers(ctx, s, rules)
    _excluded_shops(ctx, s, rules)
    _ancient_stock(ctx, s, rules)
    _guard_hire(ctx, s, rules)
    _bank_closed(ctx, s, rules)
    changed_squads = {}  # sid -> (values, refs): one delta per squad

    def squad_delta(sid):
        return changed_squads.setdefault(sid, ({}, {}))

    # thieves: second AI package "between towns"
    th = rules["thieves"]
    pkg = ctx.find(*th["travel_package"])
    for spec in th["travel_squads"]:
        q = ctx.find(*spec)
        if all(r.target != pkg.sid for r in q.refs.get("AI packages", [])):
            squad_delta(q.sid)[1].setdefault("AI packages", []).append(Ref(pkg.sid, th["travel_priority"], 0, 0))
            s.report["thieves_travel"] += 1
    for spec in th["fences"]["squads"]:
        q = ctx.find(*spec)
        vals = {k: v for k, v in th["fences"]["values"].items() if q.values.get(k) != v}
        if vals:
            squad_delta(q.sid)[0].update(vals)
            s.report["fences"] += 1
    for spec in (th["fences"].get("illegal_only") or {}).get("squads", []):   # black tier: the flag alone (tools/streams/medical.py holds the list)
        q = ctx.find(*spec)
        if not q.values.get("buys illegal"):
            squad_delta(q.sid)[0]["buys illegal"] = True
            s.report["fences_illegal_only"] += 1

    # item 22 (ADR 0016, ET19): `buys illegal` leaves the ordinary legal shops of third-party towns (Resort Island, Shem, the Hope
    # medic, nomad, Guild and hive traders); lawless fences, outlaw bars and the thieves' guilds keep it. `buys stolen` is
    # fence_cash.stolen (stream fix), not touched here.
    for sid in (rules.get("fence_narrow") or {}).get("clear_illegal", []):
        q = ctx.M.get(sid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid):
            s.report["fence_narrow:missing"] += 1
            continue
        if q.values.get("buys illegal"):
            squad_delta(sid)[0]["buys illegal"] = False
            s.report["fence_narrow:illegal_cleared"] += 1

    # trader turnover
    vt = rules["vendor_turnover"]
    food_rx = re.compile(vt["food_rx"]) if vt.get("food_rx") else None   # only food and drink shops restock faster; the rest keep 24 h
    import fence_cash   # fences and legendary tills: refresh time written in fix.vendor_cash_cap only
    legend = fence_cash.legendary_sids()
    for q in ctx.all("SQUAD_TEMPLATE"):
        if q.sid in legend:
            continue
        if food_rx and not food_rx.search(q.name or ""):
            if q.values.get("is trader"):
                s.report["vendor_refresh_kept_24h"] += 1
            continue
        if q.values.get("is trader") and not fence_cash.is_fence(q) and f32(float(q.values.get("vendors refresh time", 24.0))) >= f32(vt["from_hours"]):
            squad_delta(q.sid)[0]["vendors refresh time"] = F32(vt["to_hours"])
            s.report["vendor_refresh_faster"] += 1

    for sid, (vals, refs) in changed_squads.items():
        s.change(sid, values=vals, set_refs=refs)

    # caravans from trading towns
    for spec in rules["caravans"]["roaming"]:
        q = ctx.find(*spec["squad"])
        for town in spec["towns"]:
            t = ctx.find("TOWN", town)
            if all(r.target != q.sid for r in t.refs.get("roaming squads", [])):
                s.add_refs(t.sid, "roaming squads", [Ref(q.sid, spec["weight"], 0, 0)])
                s.report["caravan_town_entries"] += 1


def seed_towns(ctx, s):
    """Rebuild seed (rules/world_seed.json): garrison variants - number of town resident squads ±jitter for a share of squads."""
    import random
    from kmod import Ref
    ws = ctx.world_seed_rules["towns"]
    rng = random.Random(ctx.world_seed * 7 + 1)
    variant = {r.target for t in ctx.all("TOWN") for r in t.refs.get("override town", [])}
    for t in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
        if t.sid in variant or not t.refs.get("residents"):
            continue
        new = []
        for r in t.refs["residents"]:
            if isinstance(r.v0, int) and r.v0 >= ws["min_residents"] and r.target in ctx.M and rng.random() < ws["share"]:
                nv = max(1, r.v0 + rng.randint(-ws["residents_jitter"], ws["residents_jitter"]))
                if nv < r.v0 and _shared.is_guard(ctx, ctx.M[r.target]):   # T-007 step 6: a guard entry is not lowered (after both draws: the sequence stays)
                    s.report["seed_guard_kept"] += 1
                    continue
                if nv != r.v0:
                    new.append(Ref(r.target, nv, r.v1, r.v2))
        if new:
            s.change(t.sid, set_refs={"residents": new})
            s.report["seed_town_residents_changed"] += len(new)


_build_core = build


def build(ctx, s, rules):   # noqa: F811 — main stream build + rebuild seed for garrisons
    _build_core(ctx, s, rules)
    seed_towns(ctx, s)
