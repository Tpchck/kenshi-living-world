"""TOWN stream (DESIGN "Town at work"; rules/streams/town.json).

Data (KMM_Town.mod):
- a new AI_TASK "KMM go to the bar and drink" (GO_TO_THE_BAR_AND_DRINK - vanilla has no task record for it);
- new AI_PACKAGE variants: a clone of the resident source package (all goals and addon inheritances are kept) + schedule goals
  from vanilla AI_TASK (work at machines / apprentice at a bench, storage, patrol, shopping, bar, sleep, "wake up on alarm");
- existing SQUAD_TEMPLATE residents (TOWN/FACTION residents and bar squads, their housemates): ONLY the reference category
  "AI packages" - the source package is replaced by a variant with the same priority. The variant - by crc32(sid) among [vanilla, A, B];
  trading/caravan squads (is trader, roaming squads - ECONOMY) and KMM_* records are untouched;
- PCR (CitizensRedux.mod): 4 squads, explicit variants (rules.pcr).
Vanilla buildings, furniture, BUILDING_FUNCTIONALITY, TOWN and foreign town overrides are unchanged.
For Lua writes build/KMM_Town/scripts/kmm_town_data.lua: work taskType numbers, machine -> storage category/product, towns
(T-003: kmm_town.lua is back, the porter goes to the shop)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import os
import re
import zlib

import kmod
from kmod import Ref

ROOT = KMM_ROOT
OUT_DIR = os.path.join(ROOT, "build", "KMM_Town", "scripts")
ENUMS = (_kp.GAME + r"\fcs_enums.def")
GOAL_CATS = ("Leader AI Goals", "Squad AI Goals", "Squad2 AI Goals")
WORK_TASKS = ("AUTO_LABOURING_MINES", "AUTO_LABOURING_MINES_PRETEND", "OPERATE_MACHINERY", "PRETEND_TO_OPERATE_MACHINERY",
              "OPERATE_AUTOMATIC_MACHINERY")


def task_enum():
    """taskType from fcs_enums.def with comments stripped (fcsdef._parse_enums does not strip comments)."""
    t = re.sub(r"//[^\n]*", "", open(ENUMS, encoding="utf-8", errors="replace").read())
    m = re.search(r"enum\s+taskType\s*\{([^}]*)\}", t)
    vals, n = {}, 0
    for tok in re.split(r"[,\s]+", m.group(1)):
        if not tok:
            continue
        if "=" in tok:
            a, b = tok.split("=", 1)
            n, tok = int(b), a
        vals[tok] = n
        n += 1
    return vals


def _lua(v, ind=""):
    if isinstance(v, dict):
        inner = ",\n".join(f"{ind}  [{_lua(k)}] = {_lua(x, ind + '  ')}" for k, x in sorted(v.items(), key=lambda kv: str(kv[0])))
        return "{\n" + inner + "\n" + ind + "}" if v else "{}"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(_lua(x, ind) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def regen_residents(ctx, s, cfg, roaming, extra=()):
    """World cycle L1 (docs/ideas/world-cycle.md): every resident template of a living town gets `regenerates` true, so the
    engine refills lost residents slowly. Skipped: uniques (a unique CHARACTER leads or is a member), KMM_* records, roaming
    squads, and templates used only by towns of `skip_town_types` (vanilla flags none of the ruin/lab types 4 and 9, nor
    camps; those towns are meant to stay emptied). Switch: rules/streams/town.json regen.enabled."""
    if not cfg.get("enabled"):
        return
    skip_types = set(cfg.get("skip_town_types", []))
    use = collections.defaultdict(lambda: [0, 0])   # template sid -> [uses in kept towns, uses in skipped towns]
    for it in ctx.all("TOWN") + ctx.all("FACTION"):
        if it.values.get("REMOVED") or not ctx.in_game(it.sid):
            continue
        ruin = it.type_name == "TOWN" and it.values.get("type") in skip_types
        for c in ("residents", "default resident", "bar squads"):
            for r in it.refs.get(c, []):
                use[r.target][1 if ruin else 0] += 1
    for sid in extra:                          # templates the townsfolk pass linked into thin towns
        use[sid][0] += 1
    for sid in list(use):                      # housemates live with their resident squad
        q = ctx.M.get(sid)
        if q is not None:
            for r in q.refs.get("housemates", []):
                use[r.target][0] += use[sid][0]
                use[r.target][1] += use[sid][1]
    skip_kmm = re.compile(r"-KMM_\w+\.mod$")
    rep = s.report
    for sid, (kept, ruined) in sorted(use.items()):
        q = ctx.M.get(sid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or q.values.get("REMOVED") or not ctx.in_game(sid):
            continue
        van = ctx.origin.get(sid) in ("gamedata.base", "rebirth.mod")
        rep["regen_templates"] += 1
        rep["regen_templates_vanilla" if van else "regen_templates_mod"] += 1
        if q.values.get("regenerates"):
            rep["regen_had_vanilla" if van else "regen_had_mod"] += 1
            continue
        if skip_kmm.search(sid):
            rep["regen_skip_kmm"] += 1
        elif sid in roaming:
            rep["regen_skip_roaming"] += 1
        elif not kept:
            rep["regen_skip_ruin_only"] += 1
        elif any((c := ctx.M.get(r.target)) is not None and c.type_name == "CHARACTER" and c.values.get("unique")
                 for r in q.refs.get("leader", []) + q.refs.get("squad", [])):
            rep["regen_skip_unique"] += 1
        else:
            s.change(sid, values={"regenerates": True})
            rep["regen_set_vanilla" if van else "regen_set_mod"] += 1


def night_addon(ctx, s, cfg, TE, residents, roaming, skip_sids):
    """N1: the vanilla addon "night shifts" (GO_HOME_AND_GO_TO_BED 23-8 plus wake at alarm) added by `inherits from` to the
    resident packages that have no sleep routine at all. Never: guards, patrols, gate keepers, shopkeepers, followers
    (regexes `skip_tasks` over taskType names and `skip_names` over task names, non-fluff goals only), uniques, slaves, traders, roaming squads, KMM_* records,
    squads already given a schedule variant. Switch: rules/streams/town.json night_addon.enabled."""
    if not cfg.get("enabled"):
        return
    addon = cfg["addon"]
    if addon not in ctx.M:
        raise KeyError(f"town: night addon {addon} not found")
    inv = {v: k for k, v in TE.items()}
    skip_re = re.compile(cfg["skip_tasks"])
    skip_nm = re.compile(cfg["skip_names"], re.I)
    bed_enums = {TE[k] for k in cfg["sleep_tasks"]}
    skip_kmm = re.compile(r"-KMM_\w+\.mod$")
    rep = s.report
    verdict, made = {}, {}
    # a template that also spawns on the open map (BIOME_GROUP homeless spawns) is a wanderer that visits towns, not a resident:
    # its packages belong to the rivals pass of stream fix (bar visits), the night addon leaves it alone
    homeless = {r.target for bg in ctx.all("BIOME_GROUP") for r in bg.refs.get("homeless spawns", []) if 0 < r.v0 < 2147483647}

    def effective(sid, seen):
        p = ctx.M.get(sid)
        if p is None or sid in seen:
            return []
        seen.add(sid)
        out = []
        for c in GOAL_CATS:
            out += [r.target for r in p.refs.get(c, [])]
        for r in p.refs.get("inherits from", []):
            out += effective(r.target, seen)
        return out

    def judge(pkg):
        if pkg not in verdict:
            v = "ok"
            for t in effective(pkg, set()):
                tk = ctx.M.get(t)
                if tk is None or tk.type_name != "AI_TASK":
                    continue
                e = tk.values.get("enum")
                if e in bed_enums:
                    v = "has_sleep"
                    break
                if tk.values.get("classification") != 1 and (skip_re.search(inv.get(e, "")) or skip_nm.search(tk.name)):
                    v = "guard"
            verdict[pkg] = v
        return verdict[pkg]

    for sid in sorted(residents):
        q = ctx.M.get(sid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid) or sid in skip_sids:
            continue
        if skip_kmm.search(sid) or q.values.get("is trader") or sid in roaming:
            continue
        if sid in homeless:
            rep["night_skip_wanderer"] += 1
            continue
        pk = [r for r in q.refs.get("AI packages", []) if r.target in ctx.M and r.target != addon]
        if not pk:
            continue
        chars = [ctx.M.get(r.target) for r in q.refs.get("leader", []) + q.refs.get("squad", [])]
        if any(c is not None and c.type_name == "CHARACTER" and (c.values.get("unique") or c.values.get("slave")) for c in chars):
            rep["night_skip_unique_slave"] += 1
            continue
        new_refs, old = [], []
        for r in pk:
            v = judge(r.target)
            rep[f"night_pkg_{v}"] += 1
            if v != "ok":
                continue
            if r.target not in made:
                src = ctx.M[r.target]
                p = s.new("AI_PACKAGE", f"KMM {src.name} [night]", template=r.target)
                p.refs.setdefault("inherits from", []).append(Ref(addon, 0, 0, 0))
                made[r.target] = p.sid
                rep["night_packages_new"] += 1
            new_refs.append(Ref(made[r.target], r.v0, r.v1, r.v2))
            old.append(r.target)
        if new_refs:
            s.change(sid, set_refs={"AI packages": new_refs}, del_refs={"AI packages": old})
            rep["night_squads"] += 1
            rep["squads_changed"] += 1


def townsfolk(ctx, s, cfg):
    """Townsfolk stratum (docs/ideas/townsfolk.md): a thin town of a listed owner faction gets `residents` links to that owner's
    vanilla civilian template until its merged civilian count (vanilla and every mod: `residents` v0 copies, `default resident`
    one each, `bar squads` v0 * chance, civilian CHARACTERs only; a leader counts 1, a squad ref the average of its range (expected people)) reaches the floor.
    +cap people per town, a total cap. No new character or template. Never: other town types than `types`, towns with no own
    resident lists or fewer than `min_members` people, names matching `skip_names`, an owner without an entry, a template whose
    own faction is not the owner. Returns the template sids used (they join the role, night and regen passes).
    Switch: rules/streams/town.json townsfolk.enabled; counters town_folk_*."""
    if not cfg.get("enabled"):
        return set()
    rep = s.report
    civ = set(cfg["civ_chars"])
    skip_nm = re.compile(cfg["skip_names"], re.I)
    owners = cfg["owners"]

    rand = set(cfg.get("random_civ", []))

    def people(q, names):
        n = (q.values.get("num random chars", 0) + q.values.get("num random chars max", 0)) / 2.0 if q.sid in rand else 0   # random residents of a civilian template
        for c in ("leader", "squad", "squad2"):
            for r in q.refs.get(c, []):
                ch = ctx.M.get(r.target)
                if ch is not None and ch.type_name == "CHARACTER" and ch.name in names:
                    n += 1 if c == "leader" else (r.v0 + r.v1) / 2.0
        return n

    def everyone(q):
        n = 0
        for c in ("leader", "squad", "squad2"):
            for r in q.refs.get(c, []):
                n += 1 if c == "leader" else (r.v0 + r.v1) / 2.0
        return n

    used, total = set(), 0
    for t in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
        if t.values.get("REMOVED"):
            continue
        fac = [r.target for r in t.refs.get("faction", [])]
        ow = owners.get(fac[0]) if fac else None
        if ow is None:
            continue
        rep["town_folk_seen"] += 1
        if t.values.get("type") not in cfg["types"] or skip_nm.search(t.name):
            rep["town_folk_skip_kind"] += 1
            continue
        names = civ | set(ow.get("extra_chars", []))
        est, members, own = 0.0, 0.0, 0
        for c in ("residents", "default resident", "bar squads"):
            for r in t.refs.get(c, []):
                q = ctx.M.get(r.target)
                if q is None or q.type_name != "SQUAD_TEMPLATE" or q.values.get("REMOVED"):
                    continue
                own += 1
                k = r.v0 if c == "residents" else (1 if c == "default resident" else r.v0 * r.v1 / 100.0)
                est += people(q, names) * k
                members += everyone(q) * k
        if not own or members < cfg["min_members"]:
            rep["town_folk_skip_empty"] += 1
            continue
        if est >= cfg["floor"]:
            rep["town_folk_full"] += 1
            continue
        have = {r.target: r for r in t.refs.get("residents", [])}
        pool = []
        for sid in ow["templates"]:
            q = ctx.M.get(sid)
            if q is None or q.type_name != "SQUAD_TEMPLATE" or q.values.get("REMOVED") or not ctx.in_game(sid):
                rep["town_folk_tpl_missing"] += 1
                continue
            tf = [r.target for r in q.refs.get("faction", [])]
            if tf and tf[0] != fac[0]:
                rep["town_folk_tpl_other_faction"] += 1
                continue
            y = people(q, names)
            if y:
                pool.append((sid, y))
        if not pool:
            continue
        off = zlib.crc32(t.sid.encode("utf-8")) % len(pool)
        pool = pool[off:] + pool[:off]
        add, got, i = collections.Counter(), 0.0, 0
        while est + got < cfg["floor"] and i < 4 * cfg["cap"]:
            sid, y = pool[i % len(pool)]
            i += 1
            if got and got + y > cfg["cap"]:
                continue
            if sum(add.values()) >= cfg["cap"]:
                break
            add[sid] += 1
            got += y
        if not add or total + got > cfg["total_cap"]:
            rep["town_folk_skip_total_cap" if add else "town_folk_skip_none"] += 1
            continue
        for sid, n in sorted(add.items()):
            if sid in have:
                o = have[sid]
                s.change(t.sid, set_refs={"residents": [Ref(sid, o.v0 + n, o.v1, o.v2)]}, del_refs={"residents": [sid]})
            else:
                s.add_refs(t.sid, "residents", [Ref(sid, n, 0, 0)])
            used.add(sid)
            rep["town_folk_links"] += 1
        total += got
        rep["town_folk_towns"] += 1
        rep["town_folk_people"] += int(got)
        rep["town_folk_faction:" + ow["name"]] += 1
        rep["town_folk_people:" + ow["name"]] += int(got)
    return used


def build(ctx, s, rules):
    TE = task_enum()
    if TE.get("OPERATE_MACHINERY") != 87:
        raise ValueError("town: taskType shifted - check the fcs_enums.def parsing")
    # --- tasks ---------------------------------------------------------------------------------------------------
    bt = rules["bar_task"]
    if TE.get("GO_TO_THE_BAR_AND_DRINK") != bt["enum"]:
        raise ValueError("town: number of GO_TO_THE_BAR_AND_DRINK does not match the rules")
    bar = s.new("AI_TASK", bt["name"], values={"classification": bt["classification"], "ending": bt["ending"],
                                                "enum": bt["enum"], "targeting": bt["targeting"]})
    tasks = {}
    for k, sid in rules["tasks"].items():
        if k.startswith("_"):
            continue
        if sid == "@bar":
            tasks[k] = bar.sid
            continue
        it = ctx.M.get(sid)
        if it is None or it.type_name != "AI_TASK" or it.values.get("REMOVED"):
            raise KeyError(f"town: AI_TASK {k}={sid} not found")
        tasks[k] = sid

    folk = townsfolk(ctx, s, rules.get("townsfolk") or {})   # before the role passes: its templates join them
    # --- residents ---------------------------------------------------------------------------------------------------
    residents, roaming = set(folk), set()
    for it in ctx.all("TOWN") + ctx.all("FACTION"):
        for c in ("residents", "bar squads"):
            residents.update(r.target for r in it.refs.get(c, []))
        roaming.update(r.target for r in it.refs.get("roaming squads", []))
    for sid in list(residents):
        q = ctx.M.get(sid)
        if q is not None:
            residents.update(r.target for r in q.refs.get("housemates", []))

    made = {}  # (src_pkg, variant) -> sid of the new package

    def variant_pkg(src_sid, vname, spec):
        key = (src_sid, vname)
        if key in made:
            return made[key]
        src = ctx.M.get(src_sid)
        if src is None or src.type_name != "AI_PACKAGE":
            raise KeyError(f"town: AI_PACKAGE {src_sid} not found")
        p = s.new("AI_PACKAGE", f"KMM {src.name} [{vname}]", template=src_sid)
        for cat, task, a, b in spec.get("drop", []):
            before = len(p.refs.get(cat, []))
            p.refs[cat] = [r for r in p.refs.get(cat, []) if not (r.target == tasks[task] and r.v0 == a and r.v1 == b)]
            if len(p.refs[cat]) == before:
                raise KeyError(f"town: drop {cat}/{task}({a},{b}) not found in {src.name}")
        for cat, task, a, b, w in spec["add"]:
            if cat not in GOAL_CATS:
                raise KeyError(f"town: category {cat}")
            p.refs.setdefault(cat, []).append(Ref(tasks[task], a, b, w))
        made[key] = p.sid
        s.report["packages_new"] += 1
        return p.sid

    def swap(q, src_sid, new_sid, role):
        old = [r for r in q.refs.get("AI packages", []) if r.target == src_sid]
        s.change(q.sid, set_refs={"AI packages": [Ref(new_sid, old[0].v0, old[0].v1, old[0].v2)]}, del_refs={"AI packages": [src_sid]})
        s.report[f"squads:{role}"] += 1
        s.report["squads_changed"] += 1
        swapped.add(q.sid)

    skip_kmm = re.compile(r"-KMM_\w+\.mod$")
    swapped = set()
    pkg_role = {}
    for role, spec in rules["roles"].items():
        for p in spec["packages"]:
            pkg_role[p] = role
    pcr = rules["pcr"]["squads"]
    for sid in sorted(residents):
        q = ctx.M.get(sid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid) or sid in pcr:
            continue
        if skip_kmm.search(sid) or q.values.get("is trader") or sid in roaming:
            s.report["skip_trade_or_kmm"] += 1 if any(r.target in pkg_role for r in q.refs.get("AI packages", [])) else 0
            continue
        hit = [r.target for r in q.refs.get("AI packages", []) if r.target in pkg_role]
        if not hit:
            continue
        src = hit[0]
        role = pkg_role[src]
        names = sorted(rules["roles"][role]["variants"])
        opts = ([None] if rules.get("vanilla_share", True) else []) + names
        pick = opts[zlib.crc32(sid.encode("utf-8")) % len(opts)]
        if pick is None:
            s.report[f"vanilla:{role}"] += 1
            continue
        swap(q, src, variant_pkg(src, f"{role}:{pick}", rules["roles"][role]["variants"][pick]), role)
    for sid, (src, vname) in sorted(pcr.items()):
        q = ctx.M.get(sid)
        if q is None:
            s.report["pcr_missing"] += 1   # PCR is not in the build - skip silently
            continue
        if all(r.target != src for r in q.refs.get("AI packages", [])):
            raise KeyError(f"town: PCR squad {sid} has no package {src}")
        swap(q, src, variant_pkg(src, f"pcr:{vname}", rules["pcr"]["variants"][vname]), "pcr")

    night_addon(ctx, s, rules.get("night_addon") or {}, TE, residents, roaming, swapped | set(pcr))
    regen_residents(ctx, s, rules.get("regen") or {}, roaming, folk)

    # --- data for Lua -------------------------------------------------------------------------------------------
    ch = rules["chain"]
    item_by_name = collections.defaultdict(list)
    for it in ctx.all("ITEM"):
        item_by_name[it.name].append(it)
    prio, cat_items = {}, {}
    for cat, names in ch["items"].items():
        cat_items[cat] = []
        for i, nm in enumerate(names):
            vs = sorted(item_by_name.get(nm, []), key=lambda x: (ctx.origin.get(x.sid) not in ("gamedata.base", "rebirth.mod"), x.sid))
            if vs:
                prio[vs[0].sid] = (cat, i)
                cat_items[cat].append(vs[0].sid)
    machines = {}
    for b in ctx.all("BUILDING"):
        for fr in b.refs.get("functionality", []):
            f = ctx.M.get(fr.target)
            if f is None:
                continue
            best = None
            for c in ("produces", "item crafts"):
                for r in f.refs.get(c, []):
                    if r.target in prio and (best is None or prio[r.target][1] < prio[best][1]):
                        best = r.target
            if best:
                machines[b.sid] = {"cat": prio[best][0], "item": best}
            else:
                for c, cat in ch["bench_categories"].items():
                    if f.refs.get(c):
                        machines[b.sid] = {"cat": cat}
                        break
    towns = {t.sid: t.name for t in ctx.all("TOWN") if t.refs.get("residents") or t.refs.get("bar squads")}
    data = {"version": 1, "work_tasks": {k: TE[k] for k in WORK_TASKS}, "machines": machines, "cat_items": cat_items, "towns": towns}
    s.report["lua_machines"] = len(machines)
    s.report["lua_towns"] = len(towns)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "kmm_town_data.lua"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- KMM_Town data (generated by tools/streams/town.py - do not edit by hand)\nreturn " + _lua(data) + "\n")
