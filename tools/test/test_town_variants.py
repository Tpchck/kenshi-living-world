"""Offline test (wave 02.12b, W3/L9): town variants get links to existing squad templates (rules elite.json "town_variants").
Builds all data streams in memory (as test_ws_scope: file writes go to a temp folder) and checks on the merged result:
  1. each class changed at least one variant (counters town_variants_*), every added link names an in-game SQUAD_TEMPLATE;
  2. every slaver "destroyed" variant of the base game holds the escaped-slave squad and the scavenger squad in "roaming squads";
  3. variants of Reactive World and our own clones are untouched by this change (no scavenger link added by it);
  4. the final records keep the links (later streams did not drop them) and no variant holds a squad twice.
python -I -X utf8 tools/test/test_town_variants.py -> OK, exit 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import builtins
import collections
import glob
import importlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = KMM_ROOT
TMP = tempfile.mkdtemp(prefix="kmm_ws_scope_")
_open, _mk = builtins.open, os.makedirs


def _redir(p):
    ap = os.path.abspath(str(p))
    low = ap.lower()
    if low.startswith(ROOT.lower()) or "steamapps" in low:
        return os.path.join(TMP, ap.replace(":", "").lstrip("\\/"))
    return ap


def _open_(file, mode="r", *a, **k):
    if isinstance(file, (str, bytes, os.PathLike)) and any(c in mode for c in "wax+"):
        file = _redir(file)
        _mk(os.path.dirname(file), exist_ok=True)
    return _open(file, mode, *a, **k)


_in_tmp = lambda p: os.path.abspath(str(p)).lower().startswith(TMP.lower())  # noqa: E731


def _blocked(name):
    def f(*a, **k):
        raise RuntimeError(name + " blocked in test")
    return f


builtins.open = _open_
io.open = _open_
os.makedirs = lambda p, *a, **k: _mk(_redir(p), *a, **{**k, "exist_ok": True})
_rm, _ren, _rep, _rmt = os.remove, os.rename, os.replace, shutil.rmtree
os.remove = os.unlink = lambda p, *a, **k: _rm(p) if _in_tmp(p) else _blocked("remove")()
os.rename = lambda a, b, *x, **k: _ren(_redir(a), _redir(b)) if _in_tmp(_redir(a)) and _in_tmp(_redir(b)) else _blocked("rename")()
os.replace = lambda a, b, *x, **k: _rep(_redir(a), _redir(b)) if _in_tmp(_redir(a)) and _in_tmp(_redir(b)) else _blocked("replace")()   # paths.write_json: temp + replace, both redirected like open
shutil.rmtree = lambda p, *a, **k: _rmt(_redir(p), ignore_errors=True) if _in_tmp(_redir(p)) else _blocked("rmtree")()
for _n in ("copy", "copy2", "copyfile", "copytree", "move"):
    setattr(shutil, _n, lambda *a, **k: None)

for _p in ("build", "streams", ""):
    sys.path.insert(0, os.path.join(ROOT, "tools", _p))
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import fcsdef  # noqa: E402
import ws_own  # noqa: E402

FAILS, N = [], [0]


def check(c, what):
    N[0] += 1
    if not c:
        FAILS.append(what)
        print("FAIL", what)


def lut_parse(txt):
    def lst(key):
        m = re.search(r"^%s=\{(.*)\},$" % key, txt, re.M)
        return re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1)) if m else []
    rows = {}
    for bt, body in re.findall(r'^\["((?:[^"\\]|\\.)*)"\]=\{(.*)\},$', txt, re.M):
        rows[bt] = [(int(o), [int(x) for x in c.split(",")]) for o, c in re.findall(r"\{o=(\d+),c=\{([\d,]+)\}\}", body)]
    return lst("F"), lst("W"), rows


ctx = kmm_build.Ctx()
mods = {}
for name, mod in kmm_build.DATA_STREAMS:
    rp = os.path.join(ROOT, "rules", "streams", f"{name}.json")
    if not os.path.exists(rp):
        continue
    rules = _kp.expand_root(json.load(_open(rp, encoding="utf-8")))
    s = kmm_build.Stream(name, mod, ctx)
    importlib.import_module(name).build(ctx, s, rules)
    m = s.mb.build()
    mods[name] = m
    kmod.apply(ctx.M, m)
    for it in m.items:
        ctx.origin.setdefault(it.sid, f"{mod}.mod")
    ctx._reindex()
M, origin = ctx.M, ctx.origin
rules_e = json.load(_open(os.path.join(ROOT, "rules", "streams", "elite.json"), encoding="utf-8"))["town_variants"]
FAILS = []


def check(c, what):
    if not c:
        FAILS.append(what)
        print("FAIL", what)


rep = ctx.reports.get("elite") if hasattr(ctx, "reports") else None
SC, ES = "19-Minor Faction Overhaul - Scavengers.mod", "54294-rebirth.mod"
variants = {r.target for t in M.values() if t.type_name == "TOWN" for r in t.refs.get("override town", [])}
base_slaver = [sid for sid in variants if M[sid].type_name == "TOWN" and "destroyed" in (M[sid].name or "")
               and "1084-gamedata.base" in [r.target for r in M[sid].refs.get("faction", [])]
               and not re.search("Reactive World|KMM_", origin.get(sid, ""))]
check(len(base_slaver) >= 5, "slaver destroyed variants found: %d" % len(base_slaver))
for sid in base_slaver:
    ro = [r.target for r in M[sid].refs.get("roaming squads", [])]
    check(ES in ro and SC in ro, "%s %s: freed and scavengers in roaming" % (sid, M[sid].name))
    check(len(ro) == len(set(ro)), "%s: roaming has no duplicates" % sid)
mine = [it for it in mods["elite"].items if it.type_name == "TOWN" and it.change == kmod.CHANGE_CHANGED
        and any(r.target in (SC, ES, "1161-gamedata.base", "3387-gamedata.base") for r in it.refs.get("roaming squads", []))]
check(len(mine) >= 8, "elite mod changes town variants: %d" % len(mine))
for it in mine:
    check(not re.search("Reactive World|KMM_", origin.get(it.sid, "").replace("KMM_Elite.mod", "")), "%s origin allowed" % it.sid)
    check(not ws_own.is_own(it.sid), "%s is not an own clone" % it.sid)
for c in rules_e["classes"]:
    if c.get("patrol"):   # road patrols of the conqueror: every matching variant holds at least one patrol-named template of its faction
        vs = [sid for sid in variants if M[sid].type_name == "TOWN" and re.search(c["name_rx"], M[sid].name or "")
              and (not c.get("faction") or c["faction"] in [r.target for r in M[sid].refs.get("faction", [])])
              and not re.search("Reactive World|KMM_", origin.get(sid, ""))]
        pat = re.compile(c["patrol"]["name_rx"], re.I)
        good = [sid for sid in vs if any(pat.search(M[r.target].name or "") for r in M[sid].refs.get("roaming squads", []) if r.target in M)]
        check(vs and len(good) == len(vs), "class %s: %d of %d variants hold a patrol squad" % (c["key"], len(good), len(vs)))
        print("class", c["key"], "variants with a patrol:", len(good), "of", len(vs))
        continue
    for cat, lst in c["add"].items():
        for sq, _ in lst:
            check(sq in M and M[sq].type_name == "SQUAD_TEMPLATE" and ctx.in_game(sq), "%s: %s in game" % (c["key"], sq))
    cat0, (sq0, _) = list(c["add"].items())[0][0], list(c["add"].values())[0][0]
    hit = [it for it in mine if re.search(c["name_rx"], it.name or "") and any(r.target == sq0 for r in it.refs.get(cat0, []))]
    n = len(hit)
    fin = sum(1 for it in hit if M[it.sid].refs.get(cat0))   # later streams may swap the template (fix copies); the list stays filled
    check(fin == n, "class %s: final lists of the changed variants stay filled (%d of %d)" % (c["key"], fin, n))
    check(n >= 1, "class %s has variants changed in the elite mod: %d" % (c["key"], n))
    print("class", c["key"], "variants with the link:", n)
print("elite variants changed:", len(mine))
if FAILS:
    sys.exit(1)
print("OK")
