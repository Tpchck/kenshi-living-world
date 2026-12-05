"""Module layer of the build (rules/modules_seed.json): every mod belongs to a module, one owner per record field.

rules/modules.json
  mods         mod -> {module, also, purpose}: every mod of mods.cfg and every KMM_Merged source; a mod without one fails
               the build (mods_cfg.check);
  dup_ok       winner -> {loser: why}: a resource file name (Ogre finds files by name, the last location in mods.cfg wins)
               shipped with other content by an earlier mod; any other pair fails the build (mods_cfg.check);
  rollback_ok  late -> {earlier: why}: a third-party mod setting a field of another third-party mod back to vanilla
               (intentional fixes and patches); any other rollback fails verify_all, unless KMM_Fix gives the field back
               to its owner (rules/streams/fix.json owner_restore);
  removed      mods removed as having no contribution, with their old place: put back, the final record chain must not
               change (verify_all).

python -I -X utf8 tools/build/modules.py init    # rules/modules.json from rules/modules_seed.json + the current state;
                                                 # keeps every entry already in rules (hand edits win)
python -I -X utf8 tools/build/modules.py check   # all three invariants (verify_all)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import hashlib
import json
import os
import sys

ROOT = KMM_ROOT
GAME = _kp.GAME
RULES = os.path.join(ROOT, "rules", "modules.json")
DOCS = os.path.join(ROOT, "rules", "modules_seed.json")
CORE = ["gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"]
EXT = (".dds", ".png", ".jpg", ".jpeg", ".tga", ".bmp", ".mesh", ".skeleton", ".material", ".program", ".hlsl", ".cg",
       ".glsl", ".layout", ".xml", ".ttf", ".fontdef", ".particle", ".compositor", ".overlay")
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "build")]
import kmod  # noqa: E402


def load():
    try:
        return json.load(open(RULES, encoding="utf-8"))
    except FileNotFoundError:
        return {"mods": {}, "dup_ok": {}, "rollback_ok": {}}


def cover(lines, merged_src, M=None):
    """Errors: mods of mods.cfg and KMM_Merged sources without a module."""
    M = M or load()
    return [f"{n}: no module in rules/modules.json (module layer, rules/modules_seed.json)"
            for n in list(lines) + sorted(merged_src) if n not in M["mods"]]


def _md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def dup_pairs(lines, paths):
    """{(winner, loser): first file name}: a resource name shipped with other content by an earlier mod in mods.cfg."""
    by = collections.defaultdict(list)
    for n in lines:
        if n not in paths:
            continue
        for dp, _, fs in os.walk(os.path.dirname(paths[n])):
            for f in fs:
                if f.lower().endswith(EXT):
                    by[f.lower()].append((n, os.path.join(dp, f)))
    out = {}
    for k, v in sorted(by.items()):
        mods = list(dict.fromkeys(m for m, _ in v))
        if len(mods) < 2:
            continue
        win = mods[-1]
        wp = [p for m, p in v if m == win]
        ws, wh = {os.path.getsize(p) for p in wp}, None
        for m in mods[:-1]:
            mp = [p for mm, p in v if mm == m]
            if {os.path.getsize(p) for p in mp} == ws:
                wh = wh or {_md5(p) for p in wp}
                if {_md5(p) for p in mp} == wh:
                    continue
            out.setdefault((win, m), k)
    return out


def dups(lines, paths, M=None):
    M = M or load()
    ok = M.get("dup_ok", {})
    return [f"{w} overrides resource {f} of mod {l} (Ogre: the last by name wins); not in rules/modules.json dup_ok"
            for (w, l), f in sorted(dup_pairs(lines, paths).items()) if l not in ok.get(w, {})]


def rollbacks(lines, paths):
    """Third-party mods (game rule: REMOVED/DELETED deletes, an edit of a missing record with change & 1 is skipped)
    setting a field another third-party mod changed back to its vanilla value, and still the last to set it.
    -> [(late, earlier, sid, field, earlier value, late value)]; field = 'v:<value>' or 'r:<category>><target>'."""
    M, setter, ev, V = {}, {}, [], None
    for n in CORE + lines:
        p = os.path.join(GAME, "data", n) if n in CORE else paths.get(n)
        if not p or not os.path.exists(p):
            continue
        core = n in CORE
        for it in kmod.read(p).items:
            s, cur = it.sid, M.get(it.sid)
            if it.values.get("REMOVED") is True or it.values.get("DELETED") is True:
                M.pop(s, None)
                continue
            if cur is None:
                if not core and it.change & kmod.CHANGE_CHANGED:
                    continue
                M[s] = kmod._copy(it)
                for k in it.values:
                    setter[(s, "v:" + k)] = n
                for c, rs in it.refs.items():
                    for r in rs:
                        setter[(s, "r:" + c + ">" + r.target)] = n
                continue
            vs = V.get(s) if V is not None else None
            for k, v in it.values.items():
                key, old = (s, "v:" + k), cur.values.get(k)
                if old != v:
                    w = setter.get(key)
                    if vs is not None and k in vs.values and vs.values[k] == v and w and w not in CORE:
                        ev.append((n, w, s, "v:" + k, old, v))
                    cur.values[k] = v
                    setter[key] = n
            for c, rs in it.refs.items():
                lst = {r.target: r for r in cur.refs.get(c, [])}
                vref = {r.target: r for r in vs.refs.get(c, [])} if vs is not None else {}
                for r in rs:
                    key, t = (s, "r:" + c + ">" + r.target), (r.v0, r.v1, r.v2)
                    if t == kmod.DELETED_REF:
                        lst.pop(r.target, None)
                        setter[key] = n
                        continue
                    o = lst.get(r.target)
                    if o is None or (o.v0, o.v1, o.v2) != t:
                        vr, w = vref.get(r.target), setter.get(key)
                        if vr is not None and (vr.v0, vr.v1, vr.v2) == t and w and w not in CORE:
                            ev.append((n, w, s, key[1], None if o is None else (o.v0, o.v1, o.v2), t))
                        lst[r.target] = kmod.Ref(r.target, *t)
                        setter[key] = n
                cur.refs[c] = list(lst.values())
        if n == "rebirth.mod":
            V = {s: kmod._copy(i) for s, i in M.items()}
    return [e for e in ev if setter.get((e[2], e[3])) == e[0] and e[2] in M]   # still in effect after every third-party mod


def restored(soft=True):
    """(sid, field, owner, over) given back to their owner by KMM_Fix (rules/streams/fix.json owner_restore). soft=False leaves out the
    soft rows (a field between two third-party mods, not always a rollback to vanilla): those are no stale rule when no rollback exists."""
    R = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("owner_restore") or {}
    return {(x["sid"], x["field"], x["owner"], x["over"]) for x in R.get("items", []) if soft or not x.get("soft")} if R.get("enabled") else set()


def check_rollbacks(lines, paths, M=None):
    M = M or load()
    ok, back = M.get("rollback_ok", {}), restored()
    ev = rollbacks(lines, paths)
    bad = [e for e in ev if e[1] not in ok.get(e[0], {}) and (e[2], e[3], e[1], e[0]) not in back]
    seen = {(e[2], e[3], e[1], e[0]) for e in ev}
    stale = sorted(restored(False) - seen)
    return ([f"{e[0]} rolls back to vanilla {e[2]} {e[3]} of mod {e[1]} ({e[4]!r} -> {e[5]!r}); not in rollback_ok and owner_restore"
             for e in bad] + [f"owner_restore: rollback {x[1]} {x[0]} by {x[3]} is gone" for x in stale]), len(ev)


def _world(lines, paths, cache):
    W = {}
    for n in CORE + lines:
        if n not in cache:
            cache[n] = kmod.read(os.path.join(GAME, "data", n) if n in CORE else paths[n])
        kmod.apply(W, cache[n])
    return W


def _same(a, b):
    refs = lambda it: {k: sorted((r.target, r.v0, r.v1, r.v2) for r in v) for k, v in it.refs.items() if v}
    inst = lambda it: sorted((i.id, i.target) for i in it.instances)
    return a.name == b.name and a.values == b.values and refs(a) == refs(b) and inst(a) == inst(b)


def check_removed(lines, paths, M=None):
    """Mods removed as having no contribution (rules/modules.json removed): back at their old place, the final record chain
    (game rule, with the built KMM layers) must equal the current one; this catches create + delete pairs. A record only
    with them is allowed only as a NEW_GAME_STARTOFF (KMM_Fix hides every start but its own)."""
    M = M or load()
    R = M.get("removed", {})
    if not R:
        return [], 0
    back = list(lines)
    for m, x in R.items():
        if m not in paths:
            continue
        i = back.index(x["after"]) + 1 if x["after"] in back else len(back)
        while i < len(back) and back[i] in R:
            i += 1
        back.insert(i, m)
    cache = {}
    A, B = _world(lines, paths, cache), _world(back, paths, cache)
    errs = []
    for sid in sorted(set(A) | set(B)):
        a, b = A.get(sid), B.get(sid)
        if a is None and b.type_name == "NEW_GAME_STARTOFF":
            continue
        if a is None or b is None:
            errs.append(f"removed mods: {sid} {(a or b).type_name} «{(a or b).name}» exists only {'without them' if b is None else 'with them'}")
        elif not _same(a, b):
            errs.append(f"removed mods: {sid} {a.type_name} «{a.name}» differs without them")
    return errs, len(R)


def _third(mods_cfg):
    return [n for n in mods_cfg.generate(merge=False) if not n.startswith("KMM_")]


def _cfg():
    import mods_cfg
    lines = mods_cfg.generate()
    ms = mods_cfg.merge_state(lines)
    return mods_cfg, lines, set(ms["ok"]) if ms["active"] else set()


def init():
    """rules/modules.json: mods from rules/modules_seed.json (KMM layers: module kmm), dup_ok and rollback_ok from the
    current state; entries already in rules are kept."""
    mods_cfg, lines, merged = _cfg()
    paths = mods_cfg.mod_paths()
    ex = json.load(open(os.path.join(ROOT, "rules", "excluded_mods.json"), encoding="utf-8"))["mods"]
    M = load()
    M.setdefault("_doc", __doc__.split("\n\n")[1].strip())
    docs = {x["file"]: x for x in json.load(open(DOCS, encoding="utf-8"))}
    for f, x in sorted(docs.items()):
        if f not in ex and f not in M["mods"]:
            M["mods"][f] = {"module": x["module"], "also": x.get("also") or [], "purpose": x.get("purpose") or ""}
    for n in lines:
        if n.startswith("KMM_") and n not in M["mods"]:
            M["mods"][n] = {"module": "kmm", "also": [], "purpose": "build layer (tools/build, rules/streams)"}
    for (w, l), f in dup_pairs(lines, paths).items():
        M.setdefault("dup_ok", {}).setdefault(w, {}).setdefault(l, f"accepted 21.11 ({f}); {M['mods'].get(w, {}).get('module', '?')}")
    back = restored()
    for e in rollbacks(_third(mods_cfg), paths):
        if (e[2], e[3], e[1], e[0]) not in back:
            M.setdefault("rollback_ok", {}).setdefault(e[0], {}).setdefault(e[1], "accepted 21.11")
    M["mods"] = dict(sorted(M["mods"].items()))
    with open(RULES, "w", encoding="utf-8", newline="\n") as f:
        json.dump(M, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("rules/modules.json:", len(M["mods"]), "mods,", sum(map(len, M["dup_ok"].values())), "dup pairs,",
          sum(map(len, M["rollback_ok"].values())), "rollback pairs")


def check():
    mods_cfg, lines, merged = _cfg()
    paths = mods_cfg.mod_paths()
    M = load()
    errs = cover(lines, merged, M) + dups(lines, paths, M)
    rb, n = check_rollbacks(_third(mods_cfg), paths, M)
    rm, nr = check_removed(lines, paths, M)
    errs += rb + rm
    for e in errs:
        print("ERROR:", e)
    print(f"modules: {len(lines)} mods in mods.cfg, {len(merged)} in KMM_Merged, rollbacks to vanilla {n}, removed without contribution {nr}, errors {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(init() or 0 if sys.argv[1:] == ["init"] else check())
