"""Offline test: our own world states (town owners, elite locks, veterans) touch only our own records.

Builds all data streams in memory (like kmm_build, without features/mods_cfg; file writes under the repo and Steam
go to a temp folder, delete/rename/copy outside it is forbidden) and checks:
  1. every state of the town-owner registry (rules/ws_own_ids.json) and every elite lock is a new WORLD_EVENT_STATE of KMM_Elite,
     false by its data ("X alive" AND "X NOT alive"), without player conditions: only the code mod turns it on;
  2. no non-KMM record (vanilla, base, Kaizo, WH) refers to them; an elite lock is referenced only by its unique squad;
  3. our TOWN variants refer only to their own state (one state = one variant), without nested override town, owner = the registry pair;
     the base town refers to the variant, except for dormant pairs (a Reactive World town, ws_own_unlinked_rw);
  4. KMM_Traces templates carry a "world state" only of their own false veteran state, and only squad templates; new records have no
     schema errors beyond the errors of the sample.
python -I -X utf8 tools/streams/test_ws_scope.py  -> OK, exit code 1 on failure."""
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
def _copy_redir(fn):   # a stream may copy a file into the build (icon_fix): read from the real source, write only into TMP
    def f(src, dst, *a, **k):
        d = _redir(dst)
        _mk(os.path.dirname(d) or TMP, exist_ok=True)
        return fn(src, d, *a, **k)
    return f


for _n in ("copy", "copy2", "copyfile", "copytree"):
    setattr(shutil, _n, _copy_redir(getattr(shutil, _n)))
shutil.move = _blocked("shutil.move")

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
elite = {it.sid: it for it in mods["elite"].items}
rules_e = _kp.expand_root(json.load(_open(os.path.join(ROOT, "rules", "streams", "elite.json"), encoding="utf-8")))
npc = rules_e["own_ws"]["false_npc"]
check(npc in M and M[npc].type_name == "CHARACTER", "false_npc — CHARACTER")

# --- 1. the states of the registry and the elite locks
reg = json.load(_open(ws_own.REG, encoding="utf-8"))["pairs"]
by_ws = {ws_own.own_sid(e["ws"]): (k, ws_own.own_sid(e["town"])) for k, e in reg.items()}
live = lambda it, cat: [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]  # noqa: E731
linked = {w for w, (k, tsid) in by_ws.items() if w in elite and tsid in {r.target for r in live(M[k.split("|", 1)[0]], "override town")}}
check(len(linked) > 0, "the registry has linked town owners")


def is_false(ws):
    is_ = {(r.target, r.v0) for r in ws.refs.get("NPC is", [])}
    not_ = {(r.target, r.v0) for r in ws.refs.get("NPC is NOT", [])}
    return bool(is_ & not_)


wes = sorted(w for w, it in elite.items() if it.type_name == "WORLD_EVENT_STATE" and str(it.values.get("notes") or "").startswith("KMM_Elite lock"))
check(len(wes) >= 1, "Elite has wes locks")
for sid in sorted(linked) + wes:
    it = elite.get(sid)
    check(it is not None and it.type_name == "WORLD_EVENT_STATE" and it.change == kmod.CHANGE_NEW, f"{sid}: new WORLD_EVENT_STATE record in KMM_Elite")
    if it is not None:   # T-003: the elite lock is also false by data - the module decides wealth and enmity (one lock)
        check(is_false(it), f"{sid}: query is false without ws_set (X alive AND X NOT alive)")
        check(not it.values.get("player involvement") and not it.refs.get("player ally") and not it.refs.get("player enemy"),
              f"{sid}: without player conditions")
own = linked | set(wes)

# --- 2. who refers to our WS
refs_to = collections.defaultdict(list)
for it in M.values():
    for cat, rs in it.refs.items():
        for r in rs:
            if r.target in own and (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                refs_to[r.target].append((it.sid, it.type_name, cat, r.v0))
foreign = [(w, x) for w, lst in refs_to.items() for x in lst if not origin.get(x[0], "").startswith("KMM_")]
check(not foreign, f"foreign records refer to our WS: {foreign[:5]}")
for w in wes:
    lst = refs_to.get(w, [])
    check(len(lst) == 1 and lst[0][1] == "UNIQUE_SQUAD_TEMPLATE" and lst[0][0] in elite, f"Elite lock {w}: exactly one own unique squad")

# --- 3. our TOWN variants
dormant = {w: kt for w, kt in by_ws.items() if w in elite and w not in linked}   # dormant pairs (a Reactive World town)
d_refs = collections.defaultdict(list)
for it in M.values():
    for cat, rs in it.refs.items():
        for r in rs:
            if r.target in dormant and (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                d_refs[r.target].append(it.sid)
for w, (key, tsid) in sorted(dormant.items()):
    check(is_false(elite[w]), f"{w}: dormant WS is false without ws_set")
    check(d_refs.get(w, []) == [tsid], f"{w}: only its variant refers to the dormant WS ({d_refs.get(w, [])[:3]})")
own_all = own | set(dormant)
seen_ws = set()
for w in sorted(linked):
    key, tsid = by_ws[w]
    owner = key.split("|", 1)[1]
    t = M.get(tsid)
    check(t is not None and t.type_name == "TOWN" and tsid in elite, f"{tsid}: own TOWN variant")
    if t is None:
        continue
    check([(r.target, r.v0) for r in t.refs.get("world state", [])] == [(w, 1)], f"{tsid}: world state only its own state = 1")
    check(not t.refs.get("override town"), f"{tsid}: without nested override town")
    check(bool(t.refs.get("faction")) and t.refs["faction"][0].target == owner, f"{tsid}: owner = the registry pair")
    check([x[0] for x in refs_to.get(w, [])] == [tsid], f"{w}: only its variant refers to the state ({[x[0] for x in refs_to.get(w, [])][:3]})")
our_towns = [it for it in elite.values() if it.type_name == "TOWN" and it.change == kmod.CHANGE_NEW]
for t in our_towns:
    check(all(r.target in own_all for r in t.refs.get("world state", [])), f"{t.sid}: our variant refers only to its own WS")

# --- 4. Traces: world state only its own false veteran WS (T-003 KMM_Veterans); schema of new records
traces = {it.sid: it for it in mods["traces"].items}
tr_bad = []
src_ws = {}   # T-013 step 1: a capped town variant is a copy of its source template (same name) and keeps the source's
for it in M.values():   # world state conditions; only those inherited refs are allowed besides the own veterans WS
    if it.type_name == "SQUAD_TEMPLATE" and it.sid not in traces:
        src_ws.setdefault(it.name, set()).update((r.target, r.v0, r.v1, r.v2) for r in it.refs.get("world state", []))
for it0 in traces.values():
    it = M.get(it0.sid, it0) if it0.change == kmod.CHANGE_NEW else it0   # our copy: the final record (lorefit retarget_states in KMM_Fix overrides it)
    for r in [x for x in it.refs.get("world state", []) if (x.v0, x.v1, x.v2) != kmod.DELETED_REF]:
        w = traces.get(r.target)
        if not (it.type_name == "SQUAD_TEMPLATE" and w is not None and w.type_name == "WORLD_EVENT_STATE"
                and w.change == kmod.CHANGE_NEW and is_false(w) and (w.name or "").startswith("KMM veterans in ")):
            inherited = (it.type_name == "SQUAD_TEMPLATE" and it.change == kmod.CHANGE_NEW and r.target not in own_all
                         and (r.target, r.v0, r.v1, r.v2) in src_ws.get(it.name, ()))
            fw = M.get(r.target)   # gang fate (KMM_Fix): veterans of a gang that is gone do not spawn
            fate = (it.type_name == "SQUAD_TEMPLATE" and fw is not None and fw.type_name == "WORLD_EVENT_STATE"
                    and fw.change == kmod.CHANGE_NEW and (fw.name or "").startswith("KMM gang fate: "))
            if not inherited and not fate:
                tr_bad.append((it.name, r.target))
check(not tr_bad, f"KMM_Traces: world state is not its own false veteran WS: {tr_bad[:5]}")
sch = fcsdef.load(kmm_build.KENSHI)
src_of = {ws_own.own_sid(e["town"]): e.get("src") for e in reg.values()}
bad = []
for it in elite.values():
    if it.type_name not in ("WORLD_EVENT_STATE", "TOWN"):
        continue
    e, _w = fcsdef.validate(M[it.sid], sch, resolve=M.get)
    base = set()
    if it.type_name == "TOWN" and src_of.get(it.sid) in M:
        base = set(fcsdef.validate(M[src_of[it.sid]], sch, resolve=M.get)[0])
    bad += [(it.sid, x) for x in e if x not in base]
check(not bad, f"schema errors in own WS/TOWN: {bad[:5]}")

print(json.dumps({"linked": len(linked), "dormant": len(dormant), "elite_wes": len(wes), "own_town_variants": len(our_towns),
                  "checks": N[0], "fails": len(FAILS), "tmp": TMP}, ensure_ascii=False))
print("OK" if not FAILS else "FAILED")
sys.exit(1 if FAILS else 0)
