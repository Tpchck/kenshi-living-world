#!/usr/bin/env python
"""MODMAP: who owns a record, who changes it after, what each mod does to whom, which of our streams and modules touch it.
Read only over game data (the merged load order of tools/build/lo.py + our built KMM_* mods).

  python -I -X utf8 tools/modmap.py build            -> data/modmap.json, data/sid_owner.json (ignored), docs/generated/MODMAP.md
  python -I -X utf8 tools/modmap.py who <sid | record name | mod file or workshop id>
  grep -i "Mod Name" docs/generated/MODMAP.md       -> one line per mod: position, status, module, new/changed records, touches

Optional data/modmap_findings.json: {"Mod.mod": ["short tag", ...]} shows in the findings column.
A record chain = the mod that first has the sid, then every later mod that writes it, in load order, with the fields it sets
("@cat" = a reference category, "#inst" = instances). A change of a record that does not exist yet (not a core file) is
skipped by the game: counted as "skip" for that mod, not as a chain link.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT, write_json  # noqa: E402
import sys, os, re, json, time, glob, collections

ROOT = KMM_ROOT
DATA = os.path.join(ROOT, "data")
OUT_MAP = os.path.join(DATA, "modmap.json")
OUT_SID = os.path.join(DATA, "sid_owner.json")
OUT_MD = os.path.join(ROOT, "docs", "generated", "MODMAP.md")
FINDINGS = os.path.join(DATA, "modmap_findings.json")
CFG = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi\data\mods.cfg"
CORE = {"gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"}


def jload(p, default=None):
    try:
        with open(p, encoding="utf8") as f:
            return json.load(f)
    except Exception:
        return default


def fields_of(it):
    f = list(it.values)
    f += ["@" + c for c, r in it.refs.items() if r]
    if it.instances:
        f.append("#inst")
    return f


def analyze(layers):
    """layers: [(mod name, ModFile)] in load order. Returns (recs, stats).
    recs: sid -> [type, name, owner idx, [[mod idx, [fields]], ...]]; stats: per mod idx counters."""
    recs = {}
    st = [collections.Counter() for _ in layers]
    new_t = [collections.Counter() for _ in layers]
    chg = [collections.Counter() for _ in layers]   # mod idx -> owner idx -> n
    skip = [0] * len(layers)
    for i, (name, m) in enumerate(layers):
        if m is None:
            continue
        core = name in CORE
        for it in m.items:
            r = recs.get(it.sid)
            if r is None:
                if it.change & 1 and not core:
                    skip[i] += 1
                    continue
                recs[it.sid] = [it.type_name, it.name, i, []]
                new_t[i][it.type_name] += 1
                continue
            r[1] = it.name
            r[3].append([i, fields_of(it)])
    for sid, r in recs.items():
        for i, _ in r[3]:
            chg[i][r[2]] += 1
    return recs, {"new": new_t, "chg": chg, "skip": skip}


def scan_touches(root, names):
    """name -> Counter(tag): who of ours mentions a mod file name, by sid suffix ("123-Name.mod") or as a quoted string."""
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    rx = re.compile(r"(?:(?<=\d-)|(?<=[\"']))(" + alt + r")(?=[\"'\s,;)\]}\\]|$)")
    files = []
    for p in glob.glob(os.path.join(root, "rules", "**", "*.json"), recursive=True):
        files.append((p, "r:" + os.path.splitext(os.path.basename(p))[0]))
    for p in glob.glob(os.path.join(root, "tools", "streams", "*.py")):
        files.append((p, "s:" + os.path.splitext(os.path.basename(p))[0]))
    for p in glob.glob(os.path.join(root, "build", "KMM_*", "scripts", "**", "*.lua"), recursive=True):
        files.append((p, "l:" + os.path.splitext(os.path.basename(p))[0]))
    res = collections.defaultdict(collections.Counter)
    for p, tag in files:
        if os.path.basename(p) in ("modules.json", "modules_seed.json", "merged_manifest.json", "excluded_mods.json", "installed_manifest.json",
                                   "load_order.json", "local_mods.json"):
            continue   # per-mod bookkeeping lists, not behaviour
        try:
            with open(p, encoding="utf8", errors="replace") as f:
                t = f.read()
        except OSError:
            continue
        for mt in rx.finditer(t):
            res[mt.group(1)][tag] += 1
    return res


def top(c, n=5):
    return [[k, v] for k, v in c.most_common(n)]


def build():
    t0 = time.time()
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import ctx as _ctx
    import kmod
    lo, van, base, wh = _ctx.load()
    layers = [(n, m) for n, m, _ in van + base + wh]
    wid = {}
    for k in ("base", "wh", "extra"):
        for x in lo.get(k, []):
            wid[x["file"]] = x["id"]
    cfg = []
    try:
        with open(CFG, encoding="utf8") as f:
            cfg = [l.strip() for l in f if l.strip()]
    except OSError:
        print("warning: live mods.cfg not readable; statuses 'separate'/'new' unknown")
    for l in cfg:   # our built mods, in the live order
        p = os.path.join(ROOT, "build", l[:-4], l)
        if l.startswith("KMM_") and l != "KMM_Merged.mod" and os.path.isfile(p):
            try:
                layers.append((l, kmod.read(p)))
            except Exception:
                pass
    names = [n for n, _ in layers]
    recs, S = analyze(layers)
    mods_j = jload(os.path.join(ROOT, "rules", "modules.json"), {}).get("mods", {})
    merged = {s["name"] for s in (jload(os.path.join(ROOT, "rules", "merged_manifest.json"), {}).get("sources") or [])}
    excl = jload(os.path.join(ROOT, "rules", "excluded_mods.json"), {}).get("mods", {})
    findings = jload(FINDINGS, {})
    cfgset = set(cfg)
    touch = scan_touches(ROOT, set(names) | set(excl))
    later = [collections.Counter() for _ in layers]   # mod idx -> mods that change its records -> n
    for r in recs.values():
        seen = set()
        for i, _ in r[3]:
            if i != r[2] and i not in seen:
                seen.add(i)
                later[r[2]][names[i]] += 1
    out = []
    for i, (n, m) in enumerate(layers):
        if n in CORE:
            status = "vanilla"
        elif n.startswith("KMM_"):
            status = "ours"
        elif n in merged:
            status = "merged"
        elif not cfg:
            status = "?"
        elif n in cfgset:
            status = "separate"
        else:
            status = "new"
        md = mods_j.get(n, {})
        out.append({"pos": i + 1, "file": n, "id": wid.get(n, ""), "status": status, "module": md.get("module", ""),
                    "also": md.get("also", []), "purpose": md.get("purpose", ""), "records": len(m.items) if m else 0,
                    "new": dict(S["new"][i]), "changes": top(S["chg"][i]), "changes_n": sum(S["chg"][i].values()),
                    "skip": S["skip"][i], "changed_by": [[names[names.index(k)] if k in names else k, v] for k, v in later[i].most_common(5)],
                    "changed_by_n": sum(later[i].values()), "touch": dict(touch.get(n, {})), "findings": findings.get(n, [])})
        out[-1]["changes"] = [[names[k], v] for k, v in S["chg"][i].most_common(5)]
    for n, why in sorted(excl.items()):
        out.append({"pos": 0, "file": n, "id": wid.get(n, ""), "status": "excluded", "module": mods_j.get(n, {}).get("module", ""),
                    "also": [], "purpose": why, "records": 0, "new": {}, "changes": [], "changes_n": 0, "skip": 0, "changed_by": [],
                    "changed_by_n": 0, "touch": dict(touch.get(n, {})), "findings": findings.get(n, [])})
    os.makedirs(DATA, exist_ok=True)
    write_json(OUT_MAP, {"date": time.strftime("%Y-%m-%d %H:%M"), "mods": out}, ensure_ascii=False, separators=(",", ":"))
    write_json(OUT_SID, {"mods": names, "r": recs}, ensure_ascii=False, separators=(",", ":"))
    write_md(out, len(recs), S, t0)
    return out, len(recs)


def short(s, n):
    s = (s or "").replace("|", "/").replace("\n", " ")
    return s if len(s) <= n else s[:n - 1] + "~"


def fmt(pairs, n=5, cut=44):
    return ", ".join(f"{short(k, cut)} {v}" for k, v in list(pairs.items() if isinstance(pairs, dict) else pairs)[:n])


def write_md(out, nrec, S, t0):
    live = [x for x in out if x["status"] != "excluded"]
    cnt = collections.Counter(x["status"] for x in out)
    L = ["<!-- generated by tools/modmap.py, do not edit -->", "# MODMAP - who owns which records, who changes them, who of ours touches them", "",
         f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `python -I -X utf8 tools/modmap.py build`; read only. Query: `tools/modmap.py who <sid|name|mod>`,"
         " or grep a mod name here (one line per mod). Full chains: data/sid_owner.json (ignored).", "",
         f"Layers {len(live)} (load order, vanilla first, our built KMM_* last in mods.cfg order); records {nrec}; "
         + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())) + f". Changes skipped by the game (record missing): {sum(S['skip'])}.",
         "Columns: pos | file | workshop id | status | module (also) purpose | new records by type | changes (owner mod n; total) | "
         "changed later by (mod n; total) | ours touching (r: rules, s: stream, l: Lua; count) | findings.", "",
         "| pos | file | id | status | module / purpose | new | changes | changed by | ours | findings |", "|---|---|---|---|---|---|---|---|---|---|"]
    for x in out:
        mp = x["module"] + (" +" + ",".join(x["also"]) if x["also"] else "")
        mp = short(mp + ": " + x["purpose"] if x["purpose"] else mp, 90)
        new = fmt(sorted(x["new"].items(), key=lambda kv: -kv[1]), 4, 30) + (f" ({sum(x['new'].values())})" if x["new"] else "")
        ch = fmt(x["changes"], 5) + (f" ({x['changes_n']})" if x["changes_n"] else "") + (f" skip {x['skip']}" if x["skip"] else "")
        cb = fmt(x["changed_by"], 5) + (f" ({x['changed_by_n']})" if x["changed_by_n"] else "")
        tc = ", ".join(f"{k} {v}" for k, v in sorted(x["touch"].items(), key=lambda kv: -kv[1])[:8])
        L.append(f"| {x['pos'] or '-'} | {x['file']} | {x['id']} | {x['status']} | {mp} | {new} | {ch} | {cb} | {tc} | {short('; '.join(x['findings']), 80)} |")
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    with open(OUT_MD, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(L) + "\n")


# ---------------------------------------------------------------- who
def chain_text(sid, r, names, touch=None):
    lines = [f"{sid}  [{r[0]}]  {r[1]!r}", f"  owner  {names[r[2]]}"]
    for i, fl in r[3]:
        lines.append(f"  change {names[i]}: {', '.join(fl) if fl else '-'}")
    if len(r[3]) == 0:
        lines.append("  (no later change)")
    return lines


def who(q, sid_path=OUT_SID, map_path=OUT_MAP):
    so = jload(sid_path)
    mm = jload(map_path)
    if not so or not mm:
        return ["no data: run `python -I -X utf8 tools/modmap.py build` first"]
    names, recs = so["mods"], so["r"]
    mods = {x["file"]: x for x in mm["mods"]}
    res = []
    touch_sid = {}
    if q in recs:
        res += chain_text(q, recs[q], names)
        suf = q.split("-", 1)[1] if "-" in q else ""
        if suf in mods and mods[suf]["touch"]:
            res.append("  ours (mentions of the owner file): " + ", ".join(f"{k} {v}" for k, v in mods[suf]["touch"].items()))
        return res
    ql = q.lower()
    hit = [f for f, x in mods.items() if f.lower() == ql or x["id"] == q or f.lower() == ql + ".mod"]
    if not hit:
        hit = [f for f in mods if ql in f.lower()]
        if len(hit) > 1 and len(hit) <= 6:
            res.append("several mods match: " + "; ".join(hit))
        elif len(hit) > 6:
            res.append(f"{len(hit)} mods match, first 10: " + "; ".join(hit[:10]))
            hit = []
    if len(hit) >= 1 and (len(hit) == 1 or not any(ql == r[1].lower() for r in recs.values())):
        f = hit[0]
        x = mods[f]
        res.append(f"{x['pos'] or '-'} {f} id={x['id'] or '-'} status={x['status']} module={x['module']} {x['also']} - {x['purpose']}")
        res.append("  new: " + (fmt(sorted(x["new"].items(), key=lambda kv: -kv[1]), 12, 30) or "-"))
        res.append(f"  changes ({x['changes_n']}, skip {x['skip']}): " + (fmt(x["changes"]) or "-"))
        res.append(f"  changed later by ({x['changed_by_n']}): " + (fmt(x["changed_by"]) or "-"))
        res.append("  ours: " + (", ".join(f"{k} {v}" for k, v in sorted(x["touch"].items(), key=lambda kv: -kv[1])) or "-"))
        if x["findings"]:
            res.append("  findings: " + "; ".join(x["findings"]))
        if f in names:
            i = names.index(f)
            own = [(s, r) for s, r in recs.items() if r[2] == i]
            chg = [(s, r, fl) for s, r in recs.items() for j, fl in r[3] if j == i]
            res.append(f"  records: owns {len(own)}, changes {len(chg)}")
            for s, r in own[:15]:
                later = sorted({names[j] for j, _ in r[3]})
                res.append(f"    + {s} [{r[0]}] {r[1]!r}" + (f"  later: {', '.join(later[:3])}" if later else ""))
            for s, r, fl in chg[:15]:
                res.append(f"    ~ {s} [{r[0]}] {r[1]!r} of {names[r[2]]}: {', '.join(fl[:6])}")
            if len(own) > 15 or len(chg) > 15:
                res.append("    ... (more: grep data/sid_owner.json)")
        return res
    ex = [(s, r) for s, r in recs.items() if r[1].lower() == ql]
    sub = [] if ex else [(s, r) for s, r in recs.items() if ql in r[1].lower() or ql in s.lower()]
    for s, r in (ex or sub)[:12]:
        res += chain_text(s, r, names)
    if len(ex or sub) > 12:
        res.append(f"... {len(ex or sub)} records match; narrow the name")
    return res or [f"nothing found for {q!r}"]


def main(argv):
    if len(argv) >= 2 and argv[1] == "build":
        out, n = build()
        print(f"modmap: {len(out)} mods, {n} records; {OUT_MAP}, {OUT_SID}, {OUT_MD}")
    elif len(argv) >= 3 and argv[1] == "who":
        print("\n".join(who(" ".join(argv[2:]))))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
