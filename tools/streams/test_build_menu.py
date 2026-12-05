"""Test of the BUILD stream (tools/streams/build.py, rules/streams/build.json, docs/BUILD_TREE.md).

Checks the result (not the sort order, everything on sets):
  1. 0 duplicates in the player menu: at most one exact clone (clone_sig) is visible; near-duplicates (fold_key) are folded
     into one item, except pairs pinned by the layout of the Buildings Category Tweaks mods (counted separately);
  2. 0 buildings before their prerequisites: research level ≥ prerequisite level; an energy consumer not before the generator;
     relic mod technologies behind Relic Studies; is level upgrade only vanilla;
     manual/primitive smelting not later than automation (the ore boundary);
  3. 0 dead ends: an available but unreachable research; reachable without content and not a prerequisite;
  4. towns, camps, NPC templates: no building disappeared, its fields (except building category/group) and incoming
     references not from RESEARCH did not change.
Modes:
  python -I -X utf8 tools/streams/test_build_menu.py          # stubs (fast, no data)
  python -I -X utf8 tools/streams/test_build_menu.py --full   # merged context + the tech and build streams in memory (~1 min),
      any file write is forbidden; plus a build run on a shuffled record order - the result is the same.
check_all() can be called from the offline harness after a full run of the streams."""
import collections
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build as B_  # noqa: E402
from kmod import Item, Ref, type_code  # noqa: E402

RULES = json.load(open(os.path.join(ROOT, "rules", "streams", "build.json"), encoding="utf-8"))
UI = set(B_.UI_FIELDS)


# --------------------------------------------------------------------------------------------- result checks
def snapshot(M):
    """Snapshot of buildings and incoming references (before the build stream) for check 4."""
    bl = {sid: (it.name, {k: str(v) for k, v in it.values.items() if k not in UI},
                {k: sorted((r.target, r.v0, r.v1, r.v2) for r in v) for k, v in it.refs.items()})
          for sid, it in M.items() if it.type_name == "BUILDING"}
    inb = collections.Counter()
    for sid, it in M.items():
        if it.type_name == "RESEARCH":
            continue
        for cat, rs in it.refs.items():
            for r in rs:
                if r.target in bl:
                    inb[(sid, cat, r.target)] += 1
        for ins in it.instances:
            if ins.target in bl:
                inb[(sid, "instance", ins.target)] += 1
    return bl, inb


def check_all(M, origin, layers, rules=RULES, in_game=lambda s: True, base=None):
    out = collections.defaultdict(list)
    R, start, bp = B_.research_state(M, rules, in_game)
    req = {r: [x.target for x in it.refs.get("requirements", []) if x.target in R] for r, it in R.items()}
    bpo = {r: it.values.get("blueprint only") is True for r, it in R.items()}
    reach = B_.reachable(R, start, bp, lambda k: bpo[k], lambda k: req[k])
    Bs = {sid: it for sid, it in M.items() if it.type_name == "BUILDING" and in_game(sid)}
    menu = collections.defaultdict(set)
    for r in reach:
        for x in R[r].refs.get("enable buildings", []):
            if x.target in Bs:
                menu[x.target].add(r)
    lvl = {r: int(R[r].values.get("level", 1)) for r in R}

    def avail(b):
        return min((0 if r in start else lvl[r]) for r in menu[b])

    # 1. duplicates
    up = {u.target for b in menu for u in Bs[b].refs.get("upgrades to", [])}
    cl = collections.defaultdict(list)
    for b in menu:
        cl[B_.clone_sig(M, Bs[b], rules)].append(b)
    for k, bs in cl.items():
        if len([b for b in bs if b not in up]) > 1:
            out["dup_clone"].append(sorted(bs))
    locked = B_.layout_writers(layers, rules["layout_mods_rx"])
    lc = lambda b: locked.get(b, {}).get("building category", False)   # noqa: E731
    lg = lambda b: locked.get(b, {}).get("building group", False)      # noqa: E731
    cat = lambda b: Bs[b].values.get("building category", "misc")       # noqa: E731
    grp = lambda b: Bs[b].values.get("building group") or ""            # noqa: E731
    ent = lambda b: (cat(b), grp(b) or "#" + b)                          # noqa: E731
    skip = set(rules["fold"]["skip_categories"])
    fc = collections.defaultdict(list)
    for b in menu:
        if cat(b) not in skip:
            k = B_.fold_key(M, Bs[b], rules)
            if k is not None:
                fc[k].append(b)
    lo_index = {n: i for i, (n, _, _) in enumerate(layers)}
    for k, bs in fc.items():
        if len({ent(b) for b in bs}) < 2:
            continue
        bs.sort(key=lambda b: B_.canon_key(Bs[b], origin, rules, locked, lo_index))
        lcs = {cat(b) for b in bs if lc(b)}
        if len(lcs) > 1:
            out["layout_exception"].append(sorted(bs)[:3])
        allowed = {cat(bs[0])} if B_.is_vanilla(origin.get(bs[0], ""), rules) else lcs
        for b in bs:                                   # V2: free category - among the pinned or a common one
            if not lc(b) and ((allowed and cat(b) not in allowed) or (not allowed and len({cat(x) for x in bs}) > 1)):
                out["dup_fold_category"].append(b)
        for c in {cat(b) for b in bs}:                 # V1/V3: inside a category the free groups - one (or a pinned one)
            mem = [b for b in bs if cat(b) == c]
            lgs = {grp(b) for b in mem if lg(b) and grp(b)}
            free = {ent(b) for b in mem if not lg(b)}
            if len(free) > 1 or (lgs and any(e[1] not in lgs for e in free)):
                out["dup_fold_group"].append(sorted(mem)[:4])

    # 2. prerequisites
    for r in reach:
        for q in req[r]:
            if lvl[r] < lvl[q]:
                out["level_below_requirement"].append((r, q))
    van = set(rules["vanilla_files"])
    for r, it in R.items():
        if it.values.get("is level upgrade") is True and origin.get(r) not in van:
            out["mod_level_upgrade"].append(r)
    if rules["prereq"].get("power"):
        gens = [avail(b) for b in menu if (Bs[b].values.get("power output") or 0) > 0]
        gl = min(gens) if gens else 99
        for b in menu:
            if (Bs[b].values.get("power output") or 0) < 0 and avail(b) < gl:
                out["power_before_generator"].append(b)
    RL = rules["relic"]
    anchor = next((r for r, it in R.items() if it.name == RL["anchor"][1] and origin.get(r) == RL["anchor"][2]), None)
    if anchor is None:
        out["relic_anchor_missing"].append(RL["anchor"][1])
    else:
        rx = re.compile(RL["category_rx"])

        def needs(r, seen=()):
            return r == anchor or any(needs(q, seen + (r,)) for q in req[r] if q not in seen)
        for r, it in R.items():
            if origin.get(r) != RL["anchor"][2] and (origin.get(r) in set(RL["mods"]) or rx.search(str(it.values.get("category", "")))):
                if lvl[r] < RL["level"] or not needs(r):
                    out["relic_not_behind_studies"].append(r)
    OB = rules["ore_boundary"]
    man = [avail(b) for b in OB["manual_smelt"] if b in menu]
    auto = [avail(b) for b in OB["powered_smelt"] + OB["drills"] if b in menu]
    if not man:
        out["ore_no_manual_smelt"].append("manual")
    elif auto and min(man) > min(auto):
        out["ore_manual_after_auto"].append((min(man), min(auto)))

    # 3. dead ends
    required = {q for r in reach for q in req[r]}
    for r, it in R.items():
        if r not in reach and not bpo[r] and r not in start:
            out["dead_unreachable"].append(r)
        if r in reach and r not in start and r not in required and it.values.get("is level upgrade") is not True:
            if not B_.has_content(it, {x.target for x in it.refs.get("enable buildings", []) if x.target in Bs}) and r not in bp:
                out["dead_empty"].append(r)

    # 4. towns and NPC templates
    if base is not None:
        bl, inb = base
        now_bl, now_inb = snapshot(M)
        for sid, v in bl.items():
            if sid not in now_bl:
                out["building_lost"].append(sid)
            elif now_bl[sid] != v:
                out["building_changed"].append(sid)
        if now_inb != inb:
            out["inbound_changed"].append(len(set(inb.items()) ^ set(now_inb.items())))

    # 5. T-010 step 3: one research per discovery (relic double, redux duplicate, samename, bad category)
    OWN = rules.get("research_owner", {})
    if OWN.get("enabled"):
        kmm = {r for r in reach if origin.get(r) == RL["anchor"][2]}
        kmm_unlocks = set()
        for r in kmm:
            for c, rs in R[r].refs.items():
                if c.startswith("enable"):
                    kmm_unlocks.update((c, x.target) for x in rs)
        for r in reach:
            if r in kmm or origin.get(r) in van:
                continue
            for c, rs in R[r].refs.items():
                if c.startswith("enable"):
                    for x in rs:
                        if (c, x.target) in kmm_unlocks:
                            out["relic_double_unlock"].append((r, c, x.target))
        rx_redux = re.compile(OWN.get("redux_origin_rx", "^2PN8"))
        van_unlocks = set()
        for r in reach:
            if origin.get(r) in van:
                for c, rs in R[r].refs.items():
                    if c.startswith("enable"):
                        van_unlocks.update((c, x.target) for x in rs)
        kmm_anchors = {q for r in kmm for q in req[r] if q in R}
        vis_reqs = {q for r in reach if not bpo[r] for q in req[r]}
        for r in reach:
            if rx_redux.search(origin.get(r, "")) and r not in kmm_anchors and r not in start and r not in vis_reqs:
                u = {(c, x.target) for c, rs in R[r].refs.items() if c.startswith("enable") for x in rs}
                if u and u <= van_unlocks and not bpo[r]:
                    out["redux_vanilla_duplicate"].append(r)
        byn = collections.defaultdict(list)
        for r in reach:
            if r not in start and not bpo[r]:
                byn[re.sub(r"\s+", " ", R[r].name.strip().lower())].append(r)
        for nm, rs in byn.items():
            if len(rs) > 1:
                out["samename_research"].append(rs)
        rx_cjk = re.compile(r"[\u4e00-\u9fff]")
        rcm = OWN.get("category_map", {})
        for r in reach:
            c = str(R[r].values.get("category", ""))
            if rx_cjk.search(c) or (c in rcm and rcm[c] != c):
                out["research_bad_category"].append((r, c))

    # 6. T-010 step 4: tiers of working buildings folded into one group (Research Bench)
    WF = rules.get("working_folds", {})
    if WF.get("enabled"):
        benches = [b for b in menu if B_.functions(M, Bs[b]) == {3}]
        bench_fams = collections.defaultdict(list)
        for b in benches:
            nm = Bs[b].name
            if "sc research bench" in nm.lower():
                bench_fams["SC Research Bench"].append(b)
            elif "racking" in nm.lower():
                bench_fams["Racking Researcher"].append(b)
            elif "research bench" in nm.lower() and "camp" not in nm.lower():
                bench_fams["Research Bench"].append(b)
        for fam_name, bs in bench_fams.items():
            grps = {grp(b) for b in bs}
            if len(grps) > 1 or "" in grps:
                out["benches_unfolded"].append(fam_name)

    stats = {"menu_buildings": len(menu), "menu_entries": len({ent(b) for b in menu}),
             "reachable_research": len(reach)}
    return out, stats


FAIL_KEYS = ("dup_clone", "dup_fold_category", "dup_fold_group", "level_below_requirement", "mod_level_upgrade",
             "power_before_generator", "relic_anchor_missing", "relic_not_behind_studies",
             "ore_no_manual_smelt", "ore_manual_after_auto", "dead_unreachable", "dead_empty",
             "building_lost", "building_changed", "inbound_changed",
             "relic_double_unlock", "redux_vanilla_duplicate", "samename_research", "research_bad_category",
             "benches_unfolded")


# --------------------------------------------------------------------------------------------- stubs
class Ctx:
    def __init__(self, items, origin, layers):
        self.M = {it.sid: it for it in items}
        self.origin = origin
        self.layers = layers

    def in_game(self, sid):
        return True


class Stream:
    def __init__(self, ctx):
        import kmod
        self.mb = kmod.ModBuilder("KMM_Build.mod", ctx.M)
        self.report = collections.Counter()
        self.ctx = ctx

    def change(self, sid, **k):
        return self.mb.change(sid, **k)

    def add_refs(self, sid, cat, refs):
        self.change(sid, set_refs={cat: refs})


def _it(t, sid, name, values=None, refs=None):
    it = Item(type_code(t), 0, name, sid, 0, dict(values or {}), {k: [Ref(*x) if isinstance(x, tuple) else Ref(x) for x in v] for k, v in (refs or {}).items()})
    return it


class _Mod:
    def __init__(self, items):
        self.items = items


def _world():
    bv = lambda cat, grp="", **kw: dict({"building category": cat, "building group": grp, "level": 1}, **kw)   # noqa: E731
    items = [
        _it("BUILDING_FUNCTIONALITY", "1-gamedata.base", "bed fn", {"function": 6}),
        _it("BUILDING_FUNCTIONALITY", "2-a.mod", "bed fn copy", {"function": 6, "string": "x"}),
        _it("BUILDING_FUNCTIONALITY", "3-gamedata.base", "bench fn", {"function": 3}),
        _it("BUILDING", "10-gamedata.base", "Bed", bv("INTERIOR"), {"functionality": ["1-gamedata.base"], "parts": ["p1"]}),
        _it("BUILDING", "11-a.mod", "Bed", bv("Furniture"), {"functionality": ["1-gamedata.base"], "parts": ["p1"]}),       # exact clone
        _it("BUILDING", "12-a.mod", "Fancy Bed", bv("SC INTERIOR"), {"functionality": ["2-a.mod"], "parts": ["p2"]}),      # near-duplicate
        _it("BUILDING", "13-gamedata.base", "Wind Generator", bv("POWER", **{"power output": 20}), {"parts": ["g"]}),
        _it("BUILDING", "14-gamedata.base", "Lamp", bv("LIGHTS", **{"power output": -5}), {"parts": ["l"]}),
        _it("BUILDING", "15-gamedata.base", "Primitive Smelter", bv("INDUSTRY"), {"parts": ["s"]}),
        _it("BUILDING", "16-gamedata.base", "Research Bench II", bv("TECH"), {"functionality": ["3-gamedata.base"], "parts": ["bench2"]}),
        _it("BUILDING", "17-gamedata.base", "Small Research Bench", bv("TECH"), {"functionality": ["3-gamedata.base"], "parts": ["bench1"]}),
        _it("RESEARCH", "5359-gamedata.base", "_Default Start", {"level": 0, "blueprint only": True}, {"enable buildings": ["10-gamedata.base", "15-gamedata.base", "17-gamedata.base"]}),
        _it("RESEARCH", "20-gamedata.base", "Wind", {"level": 2}, {"enable buildings": ["13-gamedata.base", "16-gamedata.base"]}),
        _it("RESEARCH", "21-gamedata.base", "Lights", {"level": 1}, {"enable buildings": ["14-gamedata.base"]}),
        _it("RESEARCH", "22-a.mod", "Comfy", {"level": 1}, {"enable buildings": ["11-a.mod", "12-a.mod"]}),
        _it("RESEARCH", "23-a.mod", "Dodge III", {"level": 4, "is level upgrade": True}, {"enable item": ["x"]}),
        _it("RESEARCH", "24-a.mod", "Empty", {"level": 1}, {}),
        _it("RESEARCH", "14-KMM_Tech.mod", "Relic Studies", {"level": 6}, {"enable item": ["y"]}),
        _it("RESEARCH", "30-TEXT TEXTURE.mod", "Bolter", {"level": 1, "category": "40K Related Research"}, {"enable item": ["z"]}),
        _it("RESEARCH", "31-a.mod", "Extra Relic", {"level": 6}, {"enable item": ["y"]}),
        _it("RESEARCH", "40-2PN8.mod", "Redux Duplicate", {"level": 1}, {"enable buildings": ["10-gamedata.base"]}),
        _it("RESEARCH", "50-a.mod", "Lights", {"level": 2}, {"enable buildings": ["14-gamedata.base"]}),
        _it("RESEARCH", "60-a.mod", "Forging", {"level": 1, "category": "锻造"}, {"enable item": ["w"]}),
    ]
    origin = {it.sid: it.sid.split("-", 1)[1] for it in items}
    layers = [("gamedata.base", _Mod([]), None), ("a.mod", _Mod([]), None)]
    return items, origin, layers


def _rules():
    r = json.loads(json.dumps(RULES))
    r["ore_boundary"] = dict(r["ore_boundary"], manual_smelt=["15-gamedata.base"], powered_smelt=[], drills=[])
    return r


def test_stub_build_then_check():
    import kmod
    items, origin, layers = _world()
    ctx = Ctx(items, origin, layers)
    rules = _rules()
    before, _ = check_all(ctx.M, origin, layers, rules)
    assert before["dup_clone"] and before["power_before_generator"] and before["mod_level_upgrade"]
    assert before["relic_not_behind_studies"] and before["dead_empty"]
    assert before["relic_double_unlock"] and before["redux_vanilla_duplicate"]
    assert before["samename_research"] and before["research_bad_category"]
    assert before["benches_unfolded"]
    base = snapshot(ctx.M)
    s = Stream(ctx)
    B_.build(ctx, s, rules)
    kmod.apply(ctx.M, s.mb.build())
    after, stats = check_all(ctx.M, origin, layers, rules, base=base)
    bad = {k: after[k] for k in FAIL_KEYS if after.get(k)}
    assert not bad, bad
    assert ctx.M["12-a.mod"].values["building category"] == "INTERIOR"          # SC INTERIOR → INTERIOR, to the vanilla bed
    assert ctx.M["12-a.mod"].values["building group"] == ctx.M["10-gamedata.base"].values["building group"] == "Bed"
    assert ctx.M["16-gamedata.base"].values["building group"] == "Research Bench"
    assert ctx.M["17-gamedata.base"].values["building group"] == "Research Bench"
    assert ctx.M["21-gamedata.base"].values["level"] == 2                         # the lamp is not before the windmill
    assert ctx.M["30-TEXT TEXTURE.mod"].values["level"] == 6
    assert ctx.M["60-a.mod"].values["category"] == "Smithing"
    assert "11-a.mod" in ctx.M                                                    # records are not deleted


def test_stub_order_independent():
    import kmod
    res = []
    for seed in (1, 2, 3):
        items, origin, layers = _world()
        random.Random(seed).shuffle(items)
        ctx = Ctx(items, origin, layers)
        s = Stream(ctx)
        B_.build(ctx, s, _rules())
        m = s.mb.build()
        res.append(sorted((it.sid, sorted((k, str(v)) for k, v in it.values.items()),
                           sorted((k, sorted((r.target, r.v0, r.v1, r.v2) for r in v)) for k, v in it.refs.items())) for it in m.items))
        assert kmod.write(m)
    assert res[0] == res[1] == res[2]


# --------------------------------------------------------------------------------------------- full mode
def _guard_writes():
    """Full mode writes nothing: any file write/delete/move is an exception."""
    import builtins
    import io
    import shutil
    _open = builtins.open

    def ro_open(f, mode="r", *a, **k):
        if any(c in mode for c in "wax+"):
            raise RuntimeError(f"test_build_menu: write forbidden ({f})")
        return _open(f, mode, *a, **k)
    builtins.open = io.open = ro_open

    def deny(*a, **k):
        raise RuntimeError("test_build_menu: file operation forbidden")
    for n in ("remove", "unlink", "rename", "replace", "rmdir", "makedirs", "mkdir"):
        setattr(os, n, deny)
    for n in ("rmtree", "copy", "copy2", "copyfile", "copytree", "move"):
        setattr(shutil, n, deny)


def full():
    _guard_writes()
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmm_build
    import kmod
    ctx = kmm_build.Ctx()
    rp = lambda n: json.load(open(os.path.join(ROOT, "rules", "streams", n + ".json"), encoding="utf-8"))   # noqa: E731
    import tech
    st = kmm_build.Stream("tech", "KMM_Tech", ctx)
    tech.build(ctx, st, rp("tech"))
    m = st.mb.build()
    kmod.apply(ctx.M, m)
    for it in m.items:
        ctx.origin.setdefault(it.sid, "KMM_Tech.mod")
    ctx._reindex()
    before, st0 = check_all(ctx.M, ctx.origin, ctx.layers, RULES, ctx.in_game)
    base = snapshot(ctx.M)
    outs = []
    for seed in (None, 7):
        M0 = ctx.M
        if seed is not None:
            ks = list(M0)
            random.Random(seed).shuffle(ks)
            ctx.M = {k: M0[k] for k in ks}
        s = kmm_build.Stream("build", "KMM_Build", ctx)
        B_.build(ctx, s, RULES)
        mm = s.mb.build()
        outs.append(sorted((it.sid, sorted((k, str(v)) for k, v in it.values.items()),
                            sorted((k, sorted((r.target, r.v0, r.v1, r.v2) for r in v)) for k, v in it.refs.items())) for it in mm.items))
        ctx.M = M0
        if seed is None:
            mod = mm
            rep = dict(s.report)
    assert outs[0] == outs[1], "the result depends on the record order"
    kmod.apply(ctx.M, mod)
    after, st1 = check_all(ctx.M, ctx.origin, ctx.layers, RULES, ctx.in_game, base=base)
    print("BEFORE:", st0, {k: len(v) for k, v in before.items()})
    print("AFTER :", st1, {k: len(v) for k, v in after.items()})
    print("stream report:", rep)
    bad = {k: after[k][:5] for k in FAIL_KEYS if after.get(k)}
    print("FAIL" if bad else "OK", bad if bad else "")
    return not bad


if __name__ == "__main__":
    test_stub_build_then_check()
    test_stub_order_independent()
    print("stubs: OK")
    if "--full" in sys.argv:
        sys.exit(0 if full() else 1)
