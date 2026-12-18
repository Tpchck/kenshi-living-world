"""Switches: rules/features.json -> existing places (Lua code is not changed).

native.enabled/ws_hook/faction_force/tooltip_compact/ko_hook/drive_log/drive_bias/routine_log/routine_bias/trace_ko/trace_persist/trace_sense/trace_money -> build/KMM_Native/kmm_native.json
links2 (conductor part, not a module) -> rules/conductor_params.json params.links2.enabled
runtime_off (list of module names)     -> rules/conductor_params.json params.runtime_off {name: true}: KMM_Gov does not call the tick of these modules
   (names as in KMM_Gov.run/off; an empty list - everything on; module code and their state in the save are untouched).
   T-002: the only module switch. params.traces.enabled / params.self.enabled are derived from it (module not in runtime_off),
   they are not written by hand; traces/self keys in features.json are a contradiction (check).
   (T-002: data/runtime/conductor.json, which Lua reads, is a build output: conductor_params + conductor_world, tools/build/conductor_data.py)
slots_ext / dedup_pools               -> rules/streams/wardrobe.json (key enabled in the section)
merge                                 -> rules/merge.json enabled

apply() is idempotent: writes a file only if the value changed, keeping the file format (indent, line endings).
check() -> list of contradictions (verify_all): a module both on and off; unknown name in runtime_off; a place written by
apply() edited by hand; a mod with a Lua runtime in load_order.disabled (disabled is only for data mods).
python tools\build\features.py          - show/apply;  python tools\build\features.py check  - check only.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import glob
import json
import os
import re
import sys

ROOT = KMM_ROOT
FEATURES = os.path.join(ROOT, "rules", "features.json")


def _load_exact(path):
    """-> (data, writer) where writer(data) saves in the same format the file had."""
    raw = open(path, "rb").read().decode("utf-8")
    data = json.loads(raw)
    style = None
    for ind in (None, 1, 2, 4, "\t"):
        for nl in ("\n", "\r\n"):
            for tail in ("", "\n", "\r\n"):
                s = json.dumps(data, ensure_ascii=False, indent=ind)
                if ind is not None:
                    s = s.replace("\n", nl)
                if s + tail == raw:
                    style = (ind, nl, tail)
                    break
            if style:
                break
        if style:
            break
    if style is None:
        style = (1, "\r\n", "")
    ind, nl, tail = style

    def writer(d):
        s = json.dumps(d, ensure_ascii=False, indent=ind)
        if ind is not None:
            s = s.replace("\n", nl)
        open(path, "wb").write((s + tail).encode("utf-8"))
    return data, writer


def load():
    return json.load(open(FEATURES, encoding="utf-8"))


# modules whose params.<k>.enabled is derived from runtime_off (one value - one source)
DERIVED = ("traces", "self")


def _set(path, setter, write=True):
    """setter(data) -> list of changes (strings); empty = write nothing; write=False - only count."""
    if not os.path.exists(path):
        return []
    data, w = _load_exact(path)
    ch = setter(data)
    if ch and write:
        w(data)
    return [f"{os.path.relpath(path, ROOT)}: {c}" for c in ch]


def _key(d, key, val, label):
    if d.get(key) != val:
        old = d.get(key)
        d[key] = val
        return [f"{label} {old} -> {val}"]
    return []


def apply(write=True):
    """-> list of changed places (empty if everything already matches); write=False - only count."""
    f = load()
    out = []
    n = f.get("native", {})
    out += _set(os.path.join(ROOT, "build", "KMM_Native", "kmm_native.json"),
                lambda d: sum((_key(d, k, bool(n[k]), k) for k in ("enabled", "ws_hook", "faction_force", "tooltip_compact", "ko_hook", "drive_log", "drive_bias", "routine_log", "routine_bias", "trace_ko", "trace_persist", "trace_sense", "trace_money") if k in n), []), write)
    off = {str(x) for x in f.get("runtime_off") or []}

    def cond(d):
        p = d["params"]
        ch = []
        if "links2" in f and "links2" in p:
            ch += _key(p["links2"], "enabled", bool(f["links2"]), "links2")
        for k in DERIVED:
            if k in p:
                ch += _key(p[k], "enabled", k not in off, k + " (from runtime_off)")
        if "runtime_off" in f:
            want = {str(n): True for n in f["runtime_off"]}
            if p.get("runtime_off") != want:
                ch.append(f"runtime_off {sorted(p.get('runtime_off') or {})} -> {sorted(want)}")
                p["runtime_off"] = want
        return ch
    out += _set(os.path.join(ROOT, "rules", "conductor_params.json"), cond, write)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import conductor_data   # the copy that Lua reads: params + world (17.11: params edits did not reach the game)
    if conductor_data.write_build(dry=not write):
        out.append("data\\runtime\\conductor.json: <- rules/conductor_params.json + rules/conductor_world.json")
    out += _set(os.path.join(ROOT, "rules", "streams", "wardrobe.json"),
                lambda d: sum((_key(d[k], "enabled", bool(f[k]), k) for k in ("slots_ext", "dedup_pools") if k in f and k in d), []), write)
    if "merge" in f:
        out += _set(os.path.join(ROOT, "rules", "merge.json"), lambda d: _key(d, "enabled", bool(f["merge"]), "merge"), write)
    return out


def modules():
    """Names of runtime modules as KMM_Gov knows them: run("x") / off("x") in the build's Lua."""
    names = set()
    for p in glob.glob(os.path.join(ROOT, "build", "KMM_*", "scripts", "**", "*.lua"), recursive=True):
        names |= set(re.findall(r'\b(?:run|off)\("([a-z_0-9]+)"', open(p, encoding="utf-8", errors="replace").read()))
    return names


def check():
    """-> list of switch contradictions (empty - all consistent)."""
    f = load()
    bad = []
    known = modules()
    for x in [str(x) for x in f.get("runtime_off") or []]:
        if x not in known:
            bad.append(f"runtime_off: «{x}» is not a KMM_Gov module (known: {', '.join(sorted(known))})")
    for k in DERIVED:
        if k in f:
            bad.append(f"features.json: key «{k}» duplicates runtime_off (a module is switched off only by the runtime_off list)")
    for c in apply(write=False):
        if "data/runtime" in c.replace("\\", "/"):   # a build output: kmm_build rewrites it, it is not edited by hand
            continue
        bad.append("place does not match features.json (edited by hand or the build was not run; kmm_build will rewrite it): " + c)
    lo = json.load(open(os.path.join(ROOT, "rules", "load_order.json"), encoding="utf-8"))
    for mod in sorted(lo.get("disabled") or {}):
        if glob.glob(os.path.join(ROOT, "build", mod, "scripts", "**", "*.lua"), recursive=True):
            bad.append(f"load_order.disabled: {mod} carries a Lua runtime; a module is switched off by runtime_off, disabled is only for data mods")
    return bad


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if sys.argv[1:2] == ["check"]:
        bad = check()
        print("\n".join("CONTRADICTION: " + b for b in bad) if bad else "features check: OK, switches are consistent")
        sys.exit(1 if bad else 0)
    ch = apply()
    print("\n".join("changed: " + c for c in ch) if ch else "switches already match rules/features.json")
