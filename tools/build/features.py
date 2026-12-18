"""Switches: rules/features.json -> existing places.

slots_ext / dedup_pools -> rules/streams/wardrobe.json (key enabled in the section)
merge                   -> rules/merge.json enabled

apply() is idempotent: writes a file only if the value changed, keeping the file format (indent, line endings).
check() -> list of contradictions (verify_all): a place written by apply() edited by hand.
python tools\\build\\features.py          - show/apply;  python tools\\build\\features.py check  - check only.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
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
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import conductor_data   # the copy the code mod reads: params + world (17.11: params edits did not reach the game)
    if conductor_data.write_build(dry=not write):
        out.append("data\\runtime\\conductor.json: <- rules/conductor_params.json + rules/conductor_world.json")
    out += _set(os.path.join(ROOT, "rules", "streams", "wardrobe.json"),
                lambda d: sum((_key(d[k], "enabled", bool(f[k]), k) for k in ("slots_ext", "dedup_pools") if k in f and k in d), []), write)
    if "merge" in f:
        out += _set(os.path.join(ROOT, "rules", "merge.json"), lambda d: _key(d, "enabled", bool(f["merge"]), "merge"), write)
    return out


def check():
    """-> list of switch contradictions (empty - all consistent)."""
    bad = []
    for c in apply(write=False):
        if "data/runtime" in c.replace("\\", "/"):   # a build output: kmm_build rewrites it, it is not edited by hand
            continue
        bad.append("place does not match features.json (edited by hand or the build was not run; kmm_build will rewrite it): " + c)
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
