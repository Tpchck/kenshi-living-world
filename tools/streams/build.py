"""BUILD stream: order in the player build menu and one research tree (docs/BUILD_TREE.md, rules/streams/build.json).

Player menu (data ok, engine mechanic by the code of BuildModeWindow/Research::isBuildingResearched): a building is visible if a
reachable research opens it (RESEARCH.enable buildings); menu item = (building category, building group).
Records are not deleted. Only vanilla levers:
  - a duplicate is hidden by removing the link from enable buildings (towns, camps, saves refer to the building sid - it stays intact);
  - near-duplicates are folded into one item by a native building group (variants are paged with arrows);
  - a dummy research is hidden with the blueprint only flag;
  - research levels only go up (steps), relic mod technologies stand behind Relic Studies (KMM_Tech).
Analysis (World) is shared by the generator and the test tools/streams/test_build_menu.py."""
import collections
import re

from kmod import Ref

UI_FIELDS = ("building category", "building group")


# --------------------------------------------------------------------------------------------- analysis on top of M
def is_vanilla(origin, rules):
    return origin in set(rules["vanilla_files"])


def family(sid, origin, rules):
    o = origin.get(sid, "")
    return "vanilla" if is_vanilla(o, rules) else o


def layout_writers(layers, rx):
    """building sid -> {field: True}, if the last writer of the building category/group field is the layout mod (BCT)."""
    rxc = re.compile(rx)
    last = {}
    for n, m, _ in layers:
        if m is None:
            continue
        for it in m.items:
            if it.type_name == "BUILDING":
                for k in UI_FIELDS:
                    if k in it.values:
                        last.setdefault(it.sid, {})[k] = n
    return {sid: {k: bool(rxc.search(n)) for k, n in d.items()} for sid, d in last.items()}


def research_state(M, rules, in_game):
    """(R, start, bp, reach): researches in game without REMOVED, starting, with a blueprint source, reachable."""
    R = {sid: it for sid, it in M.items() if it.type_name == "RESEARCH" and in_game(sid) and it.values.get("REMOVED") is not True}
    start = {x for x in rules["start_research"] if x in R}
    src = {tuple(x) for x in rules["blueprint_sources"]}
    bp = set()
    for it in M.values():
        for (t, cat) in src:
            if it.type_name == t:
                bp.update(r.target for r in it.refs.get(cat, []) if r.target in R)
    return R, start, bp


def reachable(R, start, bp, bp_only, reqs):
    """bp_only(sid)->bool, reqs(sid)->[sid]. Reachable: available by itself (not blueprint only / has a blueprint / start) and all prerequisites are reachable."""
    memo = {}

    def go(k, stack):
        if k in memo:
            return memo[k]
        if k not in R or k in stack:
            return False
        ok = (k in start or k in bp or not bp_only(k)) and all(go(q, stack | {k}) for q in reqs(k))
        memo[k] = ok
        return ok
    return {k for k in R if go(k, frozenset())}


def fsig(M, fsid, ignore=()):
    f = M.get(fsid)
    if f is None:
        return ("?", fsid)
    vals = tuple(sorted((k, str(v)) for k, v in f.values.items() if k not in ignore))
    refs = tuple(sorted((k, tuple(sorted((r.target, r.v0, r.v1, r.v2) for r in v))) for k, v in f.refs.items() if v))
    return (vals, refs)


def _t(it, cat):
    return tuple(sorted(r.target for r in it.refs.get(cat, [])))


def clone_sig(M, it, rules):
    """Exact clone: everything matches except name, description, menu layout and building price (clone.ignore_*);
    the function is compared by the content of BUILDING_FUNCTIONALITY."""
    c = rules["clone"]
    iv, ir = set(c["ignore_values"]), set(c["ignore_refs"])
    vals = tuple(sorted((k, str(v)) for k, v in it.values.items() if k not in iv))
    refs = tuple(sorted((k, tuple(sorted((r.target, r.v0, r.v1, r.v2) for r in v))) for k, v in it.refs.items()
                        if v and k not in ir and k != "functionality"))
    inst = tuple(sorted((i.target, tuple(round(x, 2) for x in i.pos), tuple(round(x, 3) for x in i.rot)) for i in it.instances))
    return (tuple(sorted(fsig(M, r.target) for r in it.refs.get("functionality", []))), vals, refs, inst)


def functions(M, it):
    return {M[r.target].values.get("function") for r in it.refs.get("functionality", []) if r.target in M}


def fold_key(M, it, rules):
    """Near-duplicate key. Working building (function from fold.functions, farm, turret, generator/battery):
    function without mesh; storage with a limit - only "what it stores" (size and capacity are variants); the rest (decor,
    light, seats, tables, shared chests) - the set of meshes."""
    f = rules["fold"]
    v = it.values
    fn = functions(M, it)
    lim = _t(it, "limit inventory")
    if lim and fn <= {2}:
        return ("S", lim, str(v.get("itemtype limit")))
    if (fn & set(f["functions"])) or it.refs.get("farm data") or it.refs.get("gun turret")             or (v.get("power output") or 0) > 0 or (v.get("power capacity") or 0) > 0:
        ign = set(f["function_ignore_values"])
        return ("F", tuple(sorted(fsig(M, r.target, ign) for r in it.refs.get("functionality", []))),
                tuple(_t(it, k) for k in f["functional_refs"]), tuple(str(v.get(k)) for k in f["functional_values"]))
    parts = _t(it, "parts")
    return ("M", parts) if parts else None


def common_name(names):
    """Common beginning of variant names: "Staff (Mk I)", "Staff (Edge Type 2)" -> "Staff"."""
    p = names[0]
    for n in names[1:]:
        while not n.startswith(p):
            p = p[:-1]
    p = p.rstrip(" ([:-_").strip()
    return p if len(p) >= 3 else ""


def entry(it):
    g = it.values.get("building group") or ""
    return (it.values.get("building category", "misc"), g if g else "#" + it.sid)


def canon_key(it, origin, rules, locked, lo_index):
    o = origin.get(it.sid, "")
    lk = locked.get(it.sid, {})
    return (0 if is_vanilla(o, rules) else 1, 0 if any(lk.values()) else 1, lo_index.get(o, 10 ** 6), it.sid)


def has_content(it, enables):
    if enables:
        return True
    return any(v for k, v in it.refs.items() if (k.startswith("enable") and k != "enable buildings") or k == "improve buildings")


# --------------------------------------------------------------------------------------------- generator
def build(ctx, s, rules):
    M, origin = ctx.M, ctx.origin
    van = set(rules["vanilla_files"])
    lo_index = {n: i for i, (n, _, _) in enumerate(ctx.layers)}
    locked = layout_writers(ctx.layers, rules["layout_mods_rx"])
    R, start, bp = research_state(M, rules, ctx.in_game)
    B = {sid: it for sid, it in M.items() if it.type_name == "BUILDING" and ctx.in_game(sid)}
    rep = s.report

    # working state
    en = {r: {x.target for x in it.refs.get("enable buildings", []) if x.target in B} for r, it in R.items()}
    lvl = {r: int(it.values.get("level", 1)) for r, it in R.items()}
    req = {r: [x.target for x in it.refs.get("requirements", []) if x.target in R] for r, it in R.items()}
    bp_only = {r: it.values.get("blueprint only") is True for r, it in R.items()}
    vals = collections.defaultdict(dict)     # r -> new values
    add_req = collections.defaultdict(list)

    # --- R3: is level upgrade only for vanilla Tech Levels
    for r, it in sorted(R.items()):
        if it.values.get("is level upgrade") is True and origin.get(r) not in van:
            vals[r]["is level upgrade"] = False
            rep["levelup_flag_removed"] += 1

    # --- R4: relic mod technologies
    RL = rules["relic"]
    anchor = None
    for sid, it in R.items():
        if it.name == RL["anchor"][1] and origin.get(sid) == RL["anchor"][2]:
            anchor = sid
    if anchor is None:
        raise KeyError("BUILD: relic anchor Relic Studies (KMM_Tech) not found - the tech stream must run earlier")
    rx = re.compile(RL["category_rx"])
    relic = {r for r, it in R.items() if origin.get(r) != RL["anchor"][2]
             and (origin.get(r) in set(RL["mods"]) or rx.search(str(it.values.get("category", ""))))}
    for r in sorted(relic):
        it = R[r]
        if lvl[r] < RL["level"]:
            lvl[r] = RL["level"]
        if it.values.get("category") != RL["category"]:
            vals[r]["category"] = RL["category"]
        if not any(q in relic or q == anchor for q in req[r]):
            add_req[r].append(anchor)
            req[r].append(anchor)
            rep["relic_rooted"] += 1
        if not it.refs.get("cost") and not it.values.get("money"):
            vals[r]["money"] = RL["free_money"]
            s.add_refs(r, "cost", [Ref(sid, n, 0, 0) for sid, n in RL["free_cost"]])
            rep["relic_priced"] += 1
        rep["relic_research"] += 1

    # --- R5: foreign technologies
    AL = rules["alien"]
    for r in sorted(R):
        if origin.get(r) in set(AL["mods"]) and lvl[r] < AL["min_level"]:
            lvl[r] = AL["min_level"]
            rep["alien_raised"] += 1

    reach = reachable(R, start, bp, lambda k: bp_only[k], lambda k: req[k])

    # --- T-010: one research per discovery (owner, duplicates, Redux, same-named, categories) -----------------
    OWN = rules.get("research_owner", {})
    ucats = tuple(OWN.get("unlock_cats", ()))
    eadd = collections.defaultdict(lambda: collections.defaultdict(set))   # r -> category -> targets (not buildings)
    edel = collections.defaultdict(lambda: collections.defaultdict(set))
    del_req = collections.defaultdict(set)
    hidden_r = set()

    def eff(r, cat):
        cur = {x.target for x in R[r].refs.get(cat, [])}
        return (cur - edel[r][cat]) | eadd[r][cat]

    def unlocks(r):
        u = {("enable buildings", b) for b in en[r]}
        for c in ucats:
            u |= {(c, t) for t in eff(r, c)}
        return u

    def hide(r, why):
        if r not in hidden_r:
            hidden_r.add(r)
            bp_only[r] = True
            vals[r]["blueprint only"] = True
            rep[why] += 1

    if OWN.get("enabled"):
        kmm = {r for r in reach if origin.get(r) == RL["anchor"][2]}
        # R7. one relic path: KMM_Tech discoveries stay, identical links of mod technologies are removed
        owned = set()
        for r in kmm:
            owned |= unlocks(r)
        for r in sorted(reach):
            if r in kmm or is_vanilla(origin.get(r, ""), rules):
                continue
            for cat, t in sorted(unlocks(r) & owned):
                if cat == "enable buildings":
                    en[r].discard(t)
                else:
                    edel[r][cat].add(t)
                    eadd[r][cat].discard(t)
                rep["relic_double_removed"] += 1
        rx_redux = re.compile(OWN["redux_origin_rx"])
        # R8. Crafting Redux: a technology whose whole discovery is already opened by a vanilla one - only a blueprint; KMM_Tech anchors
        # and prerequisites of visible technologies stay
        van_unl = set()
        for r in reach:
            if is_vanilla(origin.get(r, ""), rules):
                van_unl |= unlocks(r)
        anchors_ = {q for r in kmm for q in req[r] if q in R}
        cand = {r for r in reach if rx_redux.search(origin.get(r, "")) and r not in anchors_ and r not in start
                and unlocks(r) and unlocks(r) <= van_unl}
        while True:
            keep = {q for r in reach if r not in cand for q in req[r] if q in cand}
            if not keep:
                break
            cand -= keep
        for r in sorted(cand):
            hide(r, "redux_hidden")
        # R9. same-named technologies (Gunsmithing, Tachi, Outpost Type V): one canon, discoveries and prerequisites merged
        byn = collections.defaultdict(list)
        for r in reach:
            if r not in hidden_r and r not in start:
                byn[re.sub(r"\s+", " ", R[r].name.strip().lower())].append(r)
        for nm, rs in sorted(byn.items()):
            if len(rs) < 2:
                continue
            rs.sort(key=lambda r: (lvl[r], lo_index.get(origin.get(r, ""), 10 ** 6), r))
            canon, dups = rs[0], rs[1:]
            for d_ in dups:
                for cat, t in sorted(unlocks(d_)):
                    if cat == "enable buildings":
                        en[canon].add(t)
                        en[d_].discard(t)
                    else:
                        if t not in {x.target for x in R[canon].refs.get(cat, [])} - edel[canon][cat]:
                            eadd[canon][cat].add(t)
                        edel[d_][cat].add(t)
                        eadd[d_][cat].discard(t)
                for q in req[d_]:
                    if q != canon and q not in req[canon]:
                        req[canon].append(q)
                        add_req[canon].append(q)
                for r in R:
                    if d_ in req[r]:
                        req[r] = [canon if x == d_ else x for x in req[r]]
                        if canon not in [x.target for x in R[r].refs.get("requirements", [])]:
                            add_req[r].append(canon)
                        del_req[r].add(d_)
                hide(d_, "samename_merged")
        reach = reachable(R, start, bp, lambda k: bp_only[k], lambda k: req[k])
        # R10. research category map (as for buildings): without CJK and lowercase
        rcm = OWN.get("category_map", {})
        for r, it in sorted(R.items()):
            c0 = vals[r].get("category", it.values.get("category"))
            if c0 in rcm and rcm[c0] != c0:
                vals[r]["category"] = rcm[c0]
                rep["research_category_mapped"] += 1

    def menu():
        m = collections.defaultdict(set)
        for r in reach:
            for b in en[r]:
                m[b].add(r)
        return m

    # --- D1: exact clones
    vis = menu()
    up_targets = {u.target for b in vis for u in B[b].refs.get("upgrades to", [])}
    groups = collections.defaultdict(list)
    for b in vis:
        groups[clone_sig(M, B[b], rules)].append(b)
    hidden = set()
    for sig_, bs in sorted(groups.items(), key=lambda kv: min(kv[1])):
        if len(bs) < 2:
            continue
        bs.sort(key=lambda b: canon_key(B[b], origin, rules, locked, lo_index))
        c = bs[0]
        for h in bs[1:]:
            if h in up_targets:
                rep["clone_kept_upgrade_target"] += 1
                continue
            for r in vis[h]:
                en[r].discard(h)
                en[r].add(c)
            hidden.add(h)
            rep["clone_hidden"] += 1

    # --- R1: one building - one research (between families)
    def avail_key(r, b):
        return (0 if r in start else 1, 0 if r in start else lvl[r],
                0 if family(r, origin, rules) == family(b, origin, rules) else 1,
                0 if family(r, origin, rules) == "vanilla" else 1, r)
    vis = menu()
    for b in sorted(vis):
        rs = vis[b]
        if len({family(r, origin, rules) for r in rs}) < 2:
            continue
        keep = min(rs, key=lambda r: avail_key(r, b))
        fk = family(keep, origin, rules)
        for r in rs:
            if family(r, origin, rules) != fk:
                en[r].discard(b)
                rep["dedupe_research_ref"] += 1

    # --- R6: prerequisites (levels only up)
    PR = rules["prereq"]
    for _ in range(20):
        changed = 0
        vis = menu()

        def avail(b):
            return min((0 if r in start else lvl[r]) for r in vis[b])
        if PR.get("power"):
            gens = [avail(b) for b in vis if (B[b].values.get("power output") or 0) > 0]
            gl = min(gens) if gens else 99
            for b in sorted(vis):
                if (B[b].values.get("power output") or 0) < 0:
                    for r in sorted(vis[b]):
                        if r not in start and lvl[r] < gl:
                            lvl[r] = gl
                            changed += 1
                            rep["power_raised"] += 1
        for r in sorted(R):
            m = max([lvl[q] for q in req[r]] or [0])
            if lvl[r] < m:
                lvl[r] = m
                changed += 1
                rep["mono_raised"] += 1
        if not changed:
            break

    # --- R2: dead ends
    required = {q for r in reach for q in req[r]}
    for r in sorted(reach):
        it = R[r]
        if r in start or vals[r].get("is level upgrade", it.values.get("is level upgrade")) is True or r in required:
            continue
        if has_content(it, en[r]) and (en[r] or any(eff(r, k) for k in set(it.refs) | set(eadd[r]) if k.startswith("enable"))
                                       or it.refs.get("improve buildings")):
            continue
        if r in bp:
            rep["dead_research_blueprint_sold"] += 1
            continue
        vals[r]["blueprint only"] = True
        rep["dead_research_hidden"] += 1

    # --- categories and groups (only fields not pinned by the layout)
    bcat = {b: it.values.get("building category", "misc") for b, it in B.items()}
    bgrp = {b: it.values.get("building group") or "" for b, it in B.items()}
    cmap = rules["categories"]["map"]
    vis = menu()
    for b in sorted(vis):
        if not locked.get(b, {}).get("building category") and bcat[b] in cmap:
            bcat[b] = cmap[bcat[b]]
            rep["category_mapped"] += 1

    lc = lambda b: locked.get(b, {}).get("building category", False)   # noqa: E731
    lg = lambda b: locked.get(b, {}).get("building group", False)      # noqa: E731

    # T-010 step 4: folding of working-building tiers, (old) twins and food storages (>= 80% match)
    WF = rules.get("working_folds", {})
    if WF.get("enabled"):
        # 1. (old) twins fold into their canon without (old)
        by_clean = collections.defaultdict(list)
        for b in sorted(vis):
            cl = re.sub(r"\s+\([oO]ld\)", "", B[b].name).strip()
            by_clean[cl].append(b)
        for cl, bs in sorted(by_clean.items()):
            if len(bs) > 1 and any("(old)" in B[b].name.lower() for b in bs):
                canon = next((b for b in bs if "(old)" not in B[b].name.lower()), bs[0])
                tg = bgrp[canon] or B[canon].name
                tc = bcat[canon]
                for b in bs:
                    if b != canon:
                        if bcat[b] != tc:
                            bcat[b] = tc
                            rep["fold_moved_category"] += 1
                        if bgrp[b] != tg:
                            bgrp[b] = tg
                            rep["fold_moved_group"] += 1
                        rep["working_old_folded"] += 1

        # 2. working-building tiers by family
        for fam in WF.get("families", []):
            rx = re.compile(fam["name_rx"], re.I)
            matching = [b for b in sorted(vis) if rx.search(B[b].name)]
            if matching:
                tg = fam["group"]
                tc = fam.get("category")
                for b in matching:
                    if tc and not lc(b) and bcat[b] != tc:
                        bcat[b] = tc
                        rep["fold_moved_category"] += 1
                    if not lg(b) and bgrp[b] != tg:
                        bgrp[b] = tg
                        rep["fold_moved_group"] += 1
                        rep["working_tier_folded"] += 1

        # 3. food storages with >= 80% overlap
        min_ov = WF.get("food_storage_min_overlap", 0.8)
        food_storages = [b for b in sorted(vis) if functions(M, B[b]) <= {2} and B[b].refs.get("limit inventory")]
        food_sets = {b: {r.target for r in B[b].refs["limit inventory"]} for b in food_storages}
        visited_f = set()
        for b1 in food_storages:
            if b1 in visited_f or len(food_sets[b1]) < 2:
                continue
            cluster = [b1]
            for b2 in food_storages:
                if b2 == b1:
                    continue
                s1, s2 = food_sets[b1], food_sets[b2]
                if len(s1 & s2) / max(len(s1), len(s2)) >= min_ov:
                    cluster.append(b2)
            if len(cluster) > 1:
                visited_f.update(cluster)
                canon = cluster[0]
                tg = bgrp[canon] or "Food Store"
                tc = bcat[canon]
                for b in cluster:
                    if not lc(b) and bcat[b] != tc:
                        bcat[b] = tc
                        rep["fold_moved_category"] += 1
                    if not lg(b) and bgrp[b] != tg:
                        bgrp[b] = tg
                        rep["fold_moved_group"] += 1
                        rep["working_food_folded"] += 1

    skip = set(rules["fold"]["skip_categories"])
    classes = collections.defaultdict(list)
    for b in vis:
        if bcat[b] in skip:
            continue
        k = fold_key(M, B[b], rules)
        if k is not None:
            classes[k].append(b)
    for k, bs in sorted(classes.items(), key=lambda kv: min(kv[1])):
        if len({(bcat[b], bgrp[b] or "#" + b) for b in bs}) < 2:
            continue
        rep["fold_classes"] += 1
        bs.sort(key=lambda b: canon_key(B[b], origin, rules, locked, lo_index))
        # item category: pinned by the layout (canon among the pinned), otherwise the canon category
        cl = [b for b in bs if lc(b)]
        tc = bcat[cl[0]] if cl else bcat[bs[0]]
        # 2026-11-16 (playtest: plain raw-meat Campfire vanished from CAMPING): a vanilla canon keeps its own category;
        # a furniture layout mod (Cattrina's "Cozy Campfire") must not drag the vanilla building away
        if is_vanilla(origin.get(bs[0], ""), rules):
            tc = bcat[bs[0]]
        if len({bcat[b] for b in cl}) > 1:
            rep["fold_layout_exception"] += 1        # the BCT layout keeps the duplicate in two categories
        for b in bs:
            if not lc(b) and bcat[b] != tc:
                bcat[b] = tc
                rep["fold_moved_category"] += 1
        # group inside each category: pinned non-empty group, otherwise the group/name of the category canon
        for c in sorted({bcat[b] for b in bs}):
            mem = [b for b in bs if bcat[b] == c]
            gl = [b for b in mem if lg(b) and bgrp[b]]
            if gl:
                tg = bgrp[gl[0]]
            else:
                head = next((b for b in mem if not lg(b)), None)
                if head is None:
                    continue
                tg = bgrp[head]
                ms = set(mem)
                taken = lambda g: any(x not in ms and bcat[x] == c and bgrp[x] == g for x in vis)   # noqa: E731
                cn = common_name(sorted(B[x].name for x in mem))
                if not tg or taken(tg) or (cn and cn.lower() not in tg.lower()):   # the canon group is foreign - item by the common name
                    tg = cn or B[head].name
                    if taken(tg):
                        tg = B[head].name
            for b in mem:
                if not lg(b) and bgrp[b] != tg:
                    bgrp[b] = tg
                    rep["fold_moved_group"] += 1

    # --- writing deltas -----------------------------------------------------------------------------------------
    for r, it in sorted(R.items()):
        old = {x.target for x in it.refs.get("enable buildings", []) if x.target in B}
        added, removed = sorted(en[r] - old), sorted(old - en[r])
        v = dict(vals.get(r, {}))
        if lvl[r] != int(it.values.get("level", 1)):
            v["level"] = lvl[r]
            rep["research_level_changed"] += 1
        sr = {}
        dr = {"enable buildings": removed} if removed else {}
        if added:
            sr["enable buildings"] = [Ref(b, 0, 0, 0) for b in added]
        if add_req.get(r):
            have = {x.target for x in it.refs.get("requirements", [])}
            ar = [q for q in dict.fromkeys(add_req[r]) if q not in have]
            if ar:
                sr["requirements"] = [Ref(q, 0, 0, 0) for q in ar]
        if del_req.get(r):
            dr["requirements"] = sorted(del_req[r])
        for cat in sorted(set(eadd[r]) | set(edel[r])):
            if eadd[r][cat]:
                sr[cat] = [Ref(t, 0, 0, 0) for t in sorted(eadd[r][cat])]
            if edel[r][cat]:
                dr[cat] = sorted(edel[r][cat])
        if v or sr or dr:
            s.change(r, values=v or None, set_refs=sr or None, del_refs=dr or None)
    for b, it in sorted(B.items()):
        v = {}
        if bcat[b] != it.values.get("building category", "misc"):
            v["building category"] = bcat[b]
        if bgrp[b] != (it.values.get("building group") or ""):
            v["building group"] = bgrp[b]
        if v:
            s.change(b, values=v)
            rep["building_ui_changed"] += 1
    rep["menu_buildings_before"] = len({b for r in reach for x in R[r].refs.get("enable buildings", []) for b in [x.target] if b in B})
    rep["menu_buildings_after"] = len(menu())

    # item 9 (ADR 0016, BP11): one scale for the soul crystal (1200 cats a piece) in research costs: the units a project asks stay
    # at or under the ceiling of its level; costs only go down, nothing is removed. Soulbody and Crystal City asked 6..50 at level 5
    # and 8..25 at level 4.
    SC = rules.get("soul_scale") or {}
    if SC.get("enabled"):
        ceil = {int(k): int(v) for k, v in SC["ceiling_by_level"].items()}
        top = max(ceil)
        for r, it in R.items():
            cost = it.refs.get("cost", [])
            hit = [x for x in cost if x.target == SC["item"] and x.v0 > ceil.get(min(max(lvl.get(r, 1), 1), top), x.v0)]
            if hit:
                cap = ceil[min(max(lvl.get(r, 1), 1), top)]
                s.change(r, set_refs={"cost": [Ref(x.target, cap, x.v1, x.v2) for x in hit]})
                rep["soul_scale_lowered"] += len(hit)
