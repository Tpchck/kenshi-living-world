"""Свои WORLD_EVENT_STATE для смены владельцев городов (LINKN) — вызывается из потока elite (записи живут в KMM_Elite.mod).

Зачем (docs/engine/world.md §3, §4 п.2): KMM_Native.ws_set подменяет ответ WorldEventStateQuery::isTrue по stringID.
Раньше дирижёр подменял 45 ОБЩИХ состояний («Tengu is alive», «Esata is alive»...), их читают ваниль и Kaizo (кампании,
реплики, шаблоны) -> побочки. Теперь на каждую пару «город модели -> новый владелец» свой WS и свой TOWN-вариант:
  WS  «KMM town <город> -> <владелец>»: запрос всегда ложен сам по себе (противоречие «NPC is X alive» И «NPC is NOT X alive»
      на ванильном уникале rules.false_npc), истинен только через ws_set;
  TOWN клон лучшего существующего варианта этой пары (ваниль/основа/Kaizo): тот же владелец, жители, бар, roaming;
      свой «world state» = [наш WS = 1], без вложенных «override town»;
  базовому городу добавляется ссылка «override town» -> клон (только добавление).
Ванильные и Kaizo-записи на наши WS не ссылаются, ws_set общие состояния больше не трогает (белый список в KMM_Native.lua).

sid стабильны между сборками: номера берутся из реестра rules/ws_own_ids.json (только дописывать, ничего не удалять и
не перенумеровывать: сейв хранит sid варианта в GAMESTATE_TOWN.replacementTown). Пара без номера в реестре пропускается
(отчёт ws_own_unregistered); дописать номера:  python -I -X utf8 tools/streams/ws_own.py --register
Таблица для дирижёра пишется здесь же: build/KMM_Conductor/scripts/modules/kmm_ws_lut.lua (формат v=1, c={W,1})."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import sys

ROOT = KMM_ROOT
REG = os.path.join(ROOT, "rules", "ws_own_ids.json")
LUT_OUT = os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "modules", "kmm_ws_lut.lua")
CONF = os.path.join(ROOT, "rules", "conductor.json")
MOD = "KMM_Elite.mod"
FIRST_ID = 900001
MAX_CHAIN = 8
POP = ("residents", "bar squads", "roaming squads")


def own_sid(n):
    return f"{int(n)}-{MOD}"


def is_own(sid):
    return isinstance(sid, str) and sid.endswith("-" + MOD) and sid.split("-", 1)[0].isdigit()


def false_refs(npc, extra_is=()):
    """Запрос, ложный при любом состоянии npc: «npc жив» И «npc НЕ жив». extra_is — доп. клаузы «NPC is» (замок Elite)."""
    from kmod import Ref
    return {"NPC is": [Ref(t, 1, 0, 0) for t in extra_is] + [Ref(npc, 1, 0, 0)], "NPC is NOT": [Ref(npc, 1, 0, 0)]}


def load_conf():
    cf = __import__("conductor_data").load()
    orig = {}
    for fid, f in cf["factions"].items():
        for t in f.get("towns", []):
            orig[t] = fid
    return cf["town_info"], cf["factions"], orig


def candidates(M, in_game, info, cfac, orig):
    """{"<город>|<владелец>": [sid варианта, ...]} лучшие первыми. Варианты — существующие TOWN под «override town»
    (в глубину), кроме наших собственных клонов; владелец — фракция модели дирижёра, не исходный владелец города."""
    out = collections.defaultdict(list)
    for bt in sorted(info):
        t = M.get(bt)
        if t is None or t.type_name != "TOWN":
            continue
        seen, found = {bt}, []

        def walk(node, depth):
            if depth >= MAX_CHAIN:
                return
            for r in node.refs.get("override town", []):
                o = M.get(r.target)
                if o is None or o.type_name != "TOWN" or o.sid in seen or is_own(o.sid):
                    continue
                seen.add(o.sid)
                found.append((o, depth))
                walk(o, depth + 1)
        walk(t, 0)
        for o, depth in found:
            fr = o.refs.get("faction")
            f = fr[0].target if fr else None
            if not f or f not in cfac or f == orig.get(bt) or not in_game(o.sid) or f not in M:
                continue
            pop = sum(len(o.refs.get(k, [])) for k in POP)
            key = (depth, 0 if pop else 1, len(o.refs.get("world state", [])), o.sid)
            out[f"{bt}|{f}"].append((key, o.sid))
    return {k: [sid for _, sid in sorted(v)] for k, v in out.items()}


def load_reg():
    if not os.path.isfile(REG):
        return {"pairs": {}, "next": FIRST_ID}
    return json.load(open(REG, encoding="utf-8"))


def lua_str(s):
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o < 32 or o == 127:
            out.append("\\%03d" % o)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def lut_text(rows, falls=None):
    """rows: {город: [(владелец, ws_sid), ...]} -> текст kmm_ws_lut.lua (v=1; дирижёр читает F/W/T, N пуст).
    falls: {npc_sid: ws_sid} -> L={["npc"]=<index in W>} (D2: own "fallen leader" states, opened by KC.WSL while the model holds the fall)."""
    fl, fi, wl, wi = [], {}, [], {}

    def idx(lst, d, v):
        if v not in d:
            lst.append(v)
            d[v] = len(lst)
        return d[v]
    body = []
    lrows = ["[%s]=%d," % (lua_str(n), idx(wl, wi, w)) for n, w in sorted((falls or {}).items())]
    for bt in sorted(rows):
        parts = ["{o=%d,c={%d,1}}" % (idx(fl, fi, f), idx(wl, wi, w)) for f, w in sorted(rows[bt])]
        body.append("[%s]={%s}," % (lua_str(bt), ",".join(parts)))
    head = ["-- KMM_Conductor LINKN: сгенерировано tools/streams/ws_own.py (поток elite) из rules/ws_own_ids.json + rules/conductor.json. Не править руками.",
            "-- Только СВОИ world state (WORLD_EVENT_STATE из KMM_Elite.mod): одна пара город->владелец = один WS = один TOWN-вариант. Общие ванильные/Kaizo WS здесь не бывают.",
            "-- Чистые данные (return {...}); дирижёр читает файл лениво при первой смене владельца города."]
    txt = ["return {", "v=1,", "own=1,",
           "F={" + ",".join(lua_str(s) for s in fl) + "},",
           "W={" + ",".join(lua_str(s) for s in wl) + "},",
           "N={},", "L={" + "".join(lrows) + "}," if lrows else "L={},", "T={"] + body + ["}", "}"]
    raw = ("\n".join(head + txt) + "\n").encode("utf-8")
    assert not any(b < 32 and b != 10 for b in raw), "control bytes in output"
    return raw


def build(ctx, s, R):
    """Записи в поток s (KMM_Elite). R = rules elite.json "own_ws"."""
    from kmod import Ref
    M = ctx.M
    if not R.get("enabled", True):
        return
    npc = R["false_npc"]
    if npc not in M or M[npc].type_name != "CHARACTER":
        raise KeyError(f"own_ws: false_npc {npc} не CHARACTER")
    info, cfac, orig = load_conf()
    cand = candidates(M, ctx.in_game, info, cfac, orig)
    reg = load_reg()
    pairs = reg.get("pairs", {})
    import rw_world
    rw_owned = rw_world.owned_towns(ctx)   # town overrides of Reactive World: our variant keeps its sid, the town does not link it
    rows = collections.defaultdict(list)
    max_id = 0
    for key in sorted(pairs):
        e = pairs[key]
        bt, f = key.split("|", 1)
        max_id = max(max_id, int(e["ws"]), int(e["town"]))
        lst = cand.get(key)
        if not lst:
            s.report["ws_own_no_variant"] += 1   # вариант пропал из данных (обновление чужого мода): пара спит, номера за ней
            continue
        src = e.get("src") if e.get("src") in lst else lst[0]
        if src != e.get("src"):
            s.report["ws_own_src_changed"] += 1
        ws_sid, town_sid = own_sid(e["ws"]), own_sid(e["town"])
        ws = s.new("WORLD_EVENT_STATE", f"KMM town {M[bt].name} -> {M[f].name}", sid=ws_sid,
                   values={"notes": "KMM LINKN: own town-owner flag, true only via KMM_Native.ws_set", "player involvement": False})
        ws.refs.update(false_refs(npc))
        t = s.new("TOWN", M[src].name, template=src, sid=town_sid)
        t.refs.pop("override town", None)
        t.refs["world state"] = [Ref(ws_sid, 1, 0, 0)]
        if bt in rw_owned:
            s.report["ws_own_unlinked_rw"] += 1
            continue
        s.add_refs(bt, "override town", [Ref(town_sid, 0, 0, 0)])
        rows[bt].append((f, ws_sid))
        s.report["ws_own_pairs"] += 1
    s.report["ws_own_unregistered"] += sum(1 for k in cand if k not in pairs)
    s.report["ws_own_towns"] = len(rows)
    if max_id:
        s.mb.last_id = max(s.mb.last_id, max_id)   # заголовок .mod: следующий номер выше занятых (последовательные sid потока уже выданы)
    falls = fall_twins(ctx, s, R.get("fall_twins") or {}, npc)
    raw = lut_text(rows, falls)
    os.makedirs(os.path.dirname(LUT_OUT), exist_ok=True)
    with open(LUT_OUT, "wb") as fh:
        fh.write(raw)


FALL_REG = os.path.join(ROOT, "rules", "ws_fall_ids.json")


def load_fall_reg():
    if not os.path.isfile(FALL_REG):
        return {}
    return json.load(open(FALL_REG, encoding="utf-8"))


def register_falls():
    """Append numbers for new fall-twin leaders and spawns (old ones never change). Read-only on the data."""
    for _p in ("build", ""):
        sys.path.insert(0, os.path.join(ROOT, "tools", _p))
    import kmm_build as kb
    from kmod import Ref  # noqa: F401
    ctx = kb.Ctx()
    M = ctx.M
    cf = __import__("conductor_data").load()
    tracked = {c["leader_sid"] for c in cf["towns"] if c.get("enabled", True) and c.get("leader_sid") in M}
    F = json.load(open(os.path.join(ROOT, "rules", "streams", "elite.json"), encoding="utf-8"))["own_ws"]["fall_twins"]
    ws_first, tw_first = int(F["ws_first"]), int(F["twin_first"])
    reg = load_fall_reg()
    lreg, treg = reg.setdefault("leaders", {}), reg.setdefault("twins", {})
    groups = set()
    for g in M.values():
        if g.type_name == "BIOME_GROUP":
            for cat in ("homeless spawns", "nests"):
                groups.update(r.target for r in g.refs.get(cat, []))
    def clause(wsid, v0):
        o = M.get(wsid)
        if o is None or o.type_name != "WORLD_EVENT_STATE" or not set(o.refs) <= {"NPC is", "NPC is NOT"}:
            return None
        cl = [(c, r.target) for c in ("NPC is", "NPC is NOT") for r in o.refs.get(c, [])]
        if len(cl) != 1:
            return None
        return cl[0][1], ((cl[0][0] == "NPC is") == bool(v0))
    added = 0
    for sid in sorted(groups):
        t = M.get(sid)
        if t is None or t.type_name != "SQUAD_TEMPLATE" or is_own(sid) or not ctx.in_game(sid) or t.values.get("REMOVED"):
            continue
        hits = []
        for r in t.refs.get("world state", []):
            cl = clause(r.target, r.v0)
            if cl and cl[0] in tracked and cl[1] is False:
                hits.append(cl[0])
        if not hits:
            continue
        for n in hits:
            if n not in lreg and len(lreg) < 99:
                lreg[n] = ws_first + len(lreg)
                added += 1
        if sid not in treg and len(treg) < 899:
            treg[sid] = tw_first + len(treg)
            added += 1
    reg["_doc"] = ("Append-only numbers of the fall twins (tools/streams/ws_own.py fall_twins): leader sid -> state number "
                   "(960001-960099), source spawn sid -> twin number (960101-960999). Never delete or renumber: a save holds the twin sids.")
    with open(FALL_REG, "w", encoding="utf-8", newline=chr(10)) as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({"leaders": len(lreg), "twins": len(treg), "added": added}))


def fall_twins(ctx, s, F, npc):
    """D2 (rules elite.json own_ws.fall_twins; docs/modules/runtime/conductor.md "D merge"): a homeless or nest spawn that the mods gate on
    "leader X is dead" (a WORLD_EVENT_STATE with one NPC clause, effective value dead) is cloned: the twin has the same squad and weight in
    the same biome groups, and its dead-gate on X is replaced by an own WS "KMM fall <X>" that KC.WSL opens while the model holds X as fallen
    (killed or captured far away, the engine NPC still alive). Only leaders of conductor towns (leader_sid). Mixed or multi-NPC states and
    late Reactive World spawns are left alone. Fixed sids of KMM_Elite.mod: F.ws_first.. (one per leader), F.twin_first.. (one per spawn).
    Returns {npc_sid: ws_sid} for the table of the conductor. Counters fall_twin_*."""
    from kmod import Ref
    if not F.get("enabled"):
        return {}
    M = ctx.M
    cf = __import__("conductor_data").load()
    tracked = {c["leader_sid"] for c in cf["towns"] if c.get("enabled", True) and c.get("leader_sid") in M}
    ws_first, tw_first, cap = int(F["ws_first"]), int(F["twin_first"]), int(F.get("max", 400))
    groups = collections.defaultdict(list)   # spawn sid -> [(biome group sid, category, ref)]
    for g in M.values():
        if g.type_name == "BIOME_GROUP":
            for cat in ("homeless spawns", "nests"):
                for r in g.refs.get(cat, []):
                    groups[r.target].append((g.sid, cat, r))
    def clause(wsid, v0):
        o = M.get(wsid)
        if o is None or o.type_name != "WORLD_EVENT_STATE" or not set(o.refs) <= {"NPC is", "NPC is NOT"}:
            return None
        cl = [(c, r.target) for c in ("NPC is", "NPC is NOT") for r in o.refs.get(c, [])]
        if len(cl) != 1:
            return None
        c, n = cl[0]
        return n, ((c == "NPC is") == bool(v0))   # (npc, required alive)
    freg = load_fall_reg()
    lreg, treg = freg.get("leaders", {}), freg.get("twins", {})
    wsmap, out, made = {}, {}, 0
    for sid in sorted(groups):
        t = M.get(sid)
        if t is None or t.type_name != "SQUAD_TEMPLATE" or is_own(sid) or not ctx.in_game(sid) or t.values.get("REMOVED"):
            continue
        refs = list(t.refs.get("world state", []))
        hits = []
        for r in refs:
            cl = clause(r.target, r.v0)
            if cl and cl[0] in tracked and cl[1] is False:
                hits.append(cl[0])
        if not hits:
            continue
        # sids come from the registry rules/ws_fall_ids.json (append-only; python tools/streams/ws_own.py --register-falls)
        if made >= min(cap, 899) or sid not in treg or any(n not in lreg and n not in wsmap for n in hits):
            s.report["fall_twin_over_cap" if made >= min(cap, 899) else "fall_twin_unregistered"] += 1
            continue
        if any(n not in wsmap and (len(wsmap) >= 99 or int(lreg[n]) < ws_first or int(lreg[n]) >= tw_first) for n in hits):
            s.report["fall_twin_over_cap"] += 1
            continue
        new = []
        for r in refs:
            cl = clause(r.target, r.v0)
            if cl and cl[0] in tracked and cl[1] is False:
                wsmap.setdefault(cl[0], int(lreg[cl[0]]))
                new.append(Ref(own_sid(wsmap[cl[0]]), 1, 0, 0))
            else:
                new.append(r)
        tsid = own_sid(int(treg[sid]))
        made += 1
        tw = s.new("SQUAD_TEMPLATE", M[sid].name, template=sid, sid=tsid)
        tw.refs["world state"] = new
        # the folded factions of the lorefit stream (Bandit Variety ronin clans -> Empire Ronin) reach every squad in the later
        # Fix layer; the twin takes the folded faction now, so the two layers give it one faction (tools/check_layer_factions.py)
        import lorefit
        fold = {x["from"]: x["to"] for x in lorefit.rules().get("retarget_factions", {}).get("items", []) if x.get("to")} if lorefit.rules().get("enabled") else {}
        fr_ = tw.refs.get("faction") or M[sid].refs.get("faction", [])
        if any(r.target in fold for r in fr_):
            tw.refs["faction"] = [Ref(fold.get(r.target, r.target), r.v0, r.v1, r.v2) for r in fr_]
            s.report["fall_twin_faction_folded"] += 1
        for gsid, cat, r in groups[sid]:
            s.add_refs(gsid, cat, [Ref(tsid, r.v0, r.v1, r.v2)])
        s.report["fall_twin_spawns"] += 1
        s.report["fall_twin_links"] += len(groups[sid])
    for n, w in sorted(wsmap.items(), key=lambda kv: kv[1]):
        ws = s.new("WORLD_EVENT_STATE", f"KMM fall {M[n].name}", sid=own_sid(w),
                   values={"notes": "KMM D2: a leader the model holds as fallen; true only via KMM_Native.ws_set", "player involvement": False})
        ws.refs.update(false_refs(npc))
        out[n] = own_sid(w)
    s.report["fall_twin_leaders"] = len(out)
    if made or out:
        s.mb.last_id = max([s.mb.last_id] + [int(v) for v in treg.values()] + [int(v) for v in lreg.values()])
    return out



def _patrol_templates(ctx, factions, P, cache):
    """Sids of the in-game, non-own SQUAD_TEMPLATE records of the given factions whose name matches P["name_rx"] and not
    P["skip_rx"], at most P["max"] (sorted by sid). Cache key: faction + rules object."""
    import re
    key = (tuple(sorted(factions)), id(P))
    if key in cache:
        return cache[key]
    ok, bad = re.compile(P["name_rx"], re.I), (re.compile(P["skip_rx"], re.I) if P.get("skip_rx") else None)
    out = []
    for q in sorted(ctx.M.values(), key=lambda x: x.sid):
        if q.type_name != "SQUAD_TEMPLATE" or is_own(q.sid) or not ctx.in_game(q.sid) or q.values.get("REMOVED"):
            continue
        if not any(r.target in factions for r in q.refs.get("faction", [])):
            continue
        n = q.name or ""
        if ok.search(n) and not (bad and bad.search(n)):
            out.append(q.sid)
    cache[key] = out[:P.get("max", 2)]
    return cache[key]


def fill_variants(ctx, s, R):
    """W3/L9 (rules elite.json "town_variants"): links to existing squad templates on town variants that the game flips by its own
    world states (a sacked place, a slaver camp whose master fell, a taken town). Only links: no new record, no new character.
    Counters: town_variants_<class> (variants changed), town_variants_links, town_variants_skip_have / _skip_origin."""
    import re
    from kmod import Ref
    M = ctx.M
    if not R.get("enabled"):
        return
    skip_o = re.compile(R["skip_origin_rx"]) if R.get("skip_origin_rx") else None
    variants = set()
    for t in M.values():
        if t.type_name == "TOWN":
            variants.update(r.target for r in t.refs.get("override town", []))
    cache = {}
    for c in R["classes"]:
        for sq, _ in (x for lst in c.get("add", {}).values() for x in lst):
            if sq not in M or M[sq].type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sq):
                raise KeyError(f"town_variants {c['key']}: {sq} is not a squad in the game")
        name_rx = re.compile(c["name_rx"])
        skip_name = re.compile(c["skip_name_rx"]) if c.get("skip_name_rx") else None
        skip_fac = re.compile(c["skip_faction_rx"]) if c.get("skip_faction_rx") else None
        for sid in sorted(variants):
            t = M.get(sid)
            if t is None or t.type_name != "TOWN" or is_own(sid) or not ctx.in_game(sid) or t.values.get("REMOVED"):
                continue
            if not name_rx.search(t.name or "") or (skip_name and skip_name.search(t.name or "")):
                continue
            fr = [r.target for r in t.refs.get("faction", [])]
            if c.get("faction") and c["faction"] not in fr:
                continue
            if skip_fac and any(skip_fac.search(M[f].name or "") for f in fr if f in M):
                continue
            if skip_o and skip_o.search(ctx.origin.get(sid, "")):
                s.report["town_variants_skip_origin"] += 1
                continue
            if c.get("need_empty") and t.refs.get(c["need_empty"]):
                s.report["town_variants_skip_have"] += 1
                continue
            hit = 0
            add = {k: list(v) for k, v in c.get("add", {}).items()}
            P = c.get("patrol")
            if P:   # road patrols of the conqueror: its own roaming or patrol templates (all of its SQUAD_TEMPLATE records searched)
                found = _patrol_templates(ctx, fr, P, cache)
                if found:
                    add.setdefault("roaming squads", []).extend((q, P.get("count", 1)) for q in found)
                else:
                    s.report["town_variants_patrol_skip_none"] += 1
            for cat, lst in add.items():
                have = {r.target for r in t.refs.get(cat, [])}
                new = [Ref(sq, v0, 0, 0) for sq, v0 in lst if sq not in have]
                if new:
                    s.add_refs(sid, cat, new)
                    hit += len(new)
            if hit:
                s.report["town_variants_" + c["key"]] += 1
                s.report["town_variants_links"] += hit


def register():
    """Дописать в реестр номера для новых пар (старые не трогаются). Читает данные только для чтения."""
    for _p in ("build", ""):
        sys.path.insert(0, os.path.join(ROOT, "tools", _p))
    import kmm_build as kb
    ctx = kb.Ctx()
    info, cfac, orig = load_conf()
    cand = candidates(ctx.M, ctx.in_game, info, cfac, orig)
    reg = load_reg()
    reg.setdefault("pairs", {})
    nxt = int(reg.get("next", FIRST_ID))
    added = 0
    for key in sorted(cand):
        if key in reg["pairs"]:
            continue
        reg["pairs"][key] = {"ws": nxt, "town": nxt + 1, "src": cand[key][0]}
        nxt += 2
        added += 1
    reg["next"] = nxt
    reg["_doc"] = ("Реестр номеров своих WORLD_EVENT_STATE/TOWN для LINKN (tools/streams/ws_own.py). sid = <номер>-KMM_Elite.mod. "
                   "ТОЛЬКО ДОПИСЫВАТЬ: не удалять и не перенумеровывать (сейв хранит sid варианта в GAMESTATE_TOWN.replacementTown). "
                   "src — вариант-образец на момент регистрации (при пропаже берётся следующий лучший, номера остаются).")
    with open(REG, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({"pairs_total": len(reg["pairs"]), "added": added, "next": nxt, "candidates": len(cand)}, ensure_ascii=False))


if __name__ == "__main__":
    if "--register-falls" in sys.argv:
        register_falls()
    elif "--register" in sys.argv:
        register()
    else:
        print(__doc__)
