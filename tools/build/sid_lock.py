r"""Save guard: a rebuild must not change what an installed record id means.

The campaign save refers to records of the KMM_* mods by sid. For every record a KMM mod creates (change = new) in the
installed copy (Kenshi\mods\KMM_X\KMM_X.mod), the new build must still create a record with the same sid, type and name.
New records may be added; existing ones may not disappear, move to another sid or change type or name.
Called from tools/build/kmm_build.py before writing; also standalone (compares build/ with the installed mods):
    python -I -X utf8 tools\build\sid_lock.py
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import glob
import os
import sys

ROOT = KMM_ROOT
KENSHI = _kp.GAME
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402


def created(m, fname):
    """{sid: (type, name)} of the records a mod creates itself."""
    return {it.sid: (it.type_name, it.name or "") for it in m.items
            if it.change == kmod.CHANGE_NEW and it.sid.endswith("-" + fname)}


ACCEPT = os.path.join(ROOT, "rules", "sid_lock_accept.json")


def accepted(mod, p):
    """A shift accepted on purpose (docs/decisions/0005): rules/sid_lock_accept.json names the mod with the sha1 of the
    installed copy it replaces. The entry holds only against that copy: after the next install the lock is whole again."""
    import hashlib
    import json
    try:
        e = json.load(open(ACCEPT, encoding="utf-8")).get("accept", {}).get(mod)
    except (OSError, ValueError):
        return None
    if not e:
        return None
    return e if hashlib.sha1(open(p, "rb").read()).hexdigest() == e.get("installed_sha1") else None


def renames_only(mod):
    """rules/sid_lock_accept.json entry with "renames_only": true: record names may change, the sid set and the types stay."""
    import json
    try:
        e = json.load(open(ACCEPT, encoding="utf-8")).get("accept", {}).get(mod)
    except (OSError, ValueError):
        return None
    return e if e and e.get("renames_only") else None


def check(mod, m):
    """Errors for one built mod (ModFile in memory) against its installed copy; no installed copy -> no errors."""
    fname = mod + ".mod"
    p = os.path.join(KENSHI, "mods", mod, fname)
    if not os.path.exists(p):
        return []
    acc = accepted(mod, p)
    if acc:
        print(f"sid_lock: {mod} shift accepted against the installed copy ({acc.get('why', '?')})")
        return []
    old, new = created(kmod.read(p), fname), created(m, fname)
    ro = renames_only(mod)
    errs = []
    if ro:   # names may change; every installed sid stays with its type (new records at the end are not a shift, as without the mode)
        for sid, (t, n) in sorted(old.items()):
            if sid not in new:
                errs.append(f"SAVE: {sid} «{n}» ({t}) is in the installed {fname}, but the build no longer creates it")
            elif new[sid][0] != t:
                errs.append(f"SAVE: {sid} was {t} «{n}», now {new[sid][0]} «{new[sid][1]}» - the record type changed")
        if not errs:
            print(f"sid_lock: {mod} names changed only ({ro.get('why', '?')})")
        return errs
    for sid, (t, n) in sorted(old.items()):
        if sid not in new:
            errs.append(f"SAVE: {sid} «{n}» ({t}) is in the installed {fname}, but the build no longer creates it")
        elif new[sid] != (t, n):
            errs.append(f"SAVE: {sid} was {t} «{n}», now {new[sid][0]} «{new[sid][1]}» - the record meaning changed")
    return errs


def main():
    errs = []
    for p in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "KMM_*.mod"))):
        mod = os.path.splitext(os.path.basename(p))[0]
        errs += check(mod, kmod.read(p))
    for e in errs[:40]:
        print(e)
    print(f"sid_lock: {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
