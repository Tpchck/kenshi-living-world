"""Check of the DIPLO stream without editing tools/build/kmm_build.py: puts ("diplo", "KMM_Diplo") into DATA_STREAMS before KMM_Fix,
runs the common build() (field conflicts, fcsdef, broken references, budget) and writes only build/KMM_Diplo/KMM_Diplo.mod.
The integrator build/kmm_build_report.json is restored as it was.  python -I -X utf8 tools/streams/_diplo_check.py"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import os
import re
import sys
import time

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fcsdef  # noqa: E402
import kmm_build  # noqa: E402

REPORT = os.path.join(ROOT, "build", "kmm_build_report.json")
t0 = time.time()
if not any(x[0] == "diplo" for x in kmm_build.DATA_STREAMS):   # diplo is already in the regular order (before elite) - do not reorder: otherwise a dependency on KMM_Elite
    ds = list(kmm_build.DATA_STREAMS)
    fix_at = next((i for i, x in enumerate(ds) if x[0] == "fix"), len(ds))
    kmm_build.DATA_STREAMS = ds[:fix_at] + [("diplo", "KMM_Diplo")] + ds[fix_at:]
import mods_cfg  # noqa: E402
_check = mods_cfg.check


def check(lines):   # its own mod on disk may be stale (it is rebuilt): its ordering errors are no reason not to write
    e, w, u = _check(lines)
    return [x for x in e if not x.startswith("KMM_Diplo.mod:")], w, u


mods_cfg.check = check

warns = collections.Counter()
_validate = fcsdef.validate


def validate(item, sch, resolve=None):
    e, w = _validate(item, sch, resolve)
    if item.sid.endswith("KMM_Diplo.mod"):
        for x in w:
            warns[re.sub(r"^[^:]*: ", "", x)] += 1
    return e, w


fcsdef.validate = validate
kmm_build.fcsdef.validate = validate
mine = {}
_write = kmm_build.kmod.write


def write(m, path=None):   # intercept the bytes of its own mod: errors of others (other streams) do not prevent writing KMM_Diplo
    data = _write(m, path)
    if getattr(m.header, "description", "") == "KMM stream: diplo":
        mine["data"] = data
    return data


kmm_build.kmod.write = write
saved = open(REPORT, "rb").read() if os.path.exists(REPORT) else None
code = 0
try:
    rep = kmm_build.run(write=["diplo"])
except SystemExit:
    import json
    rep = json.load(open(REPORT, encoding="utf-8"))
finally:
    if saved is not None:
        open(REPORT, "wb").write(saved)
errs = rep["errors"]
my_errs = [e for e in errs if e.startswith("KMM_Diplo:") or ("CONFLICT" in e and "'diplo'" in e)]
other = len(errs) - len(my_errs)
if my_errs:
    code = 1
elif mine.get("data"):
    open(os.path.join(ROOT, "build", "KMM_Diplo", "KMM_Diplo.mod"), "wb").write(mine["data"])
print("\n=== DIPLO CHECK ===")
print("warnings on KMM_Diplo records (only LUA_SCRIPT/'run lua script' and DIALOG_ACTION outside the game fcs.def are expected):")
for k, n in warns.most_common():
    print(f"  {n:5d}  {k}")
me = next((x for x in rep["streams"] if x["stream"] == "diplo"), None)
print("diplo:", me)
print(f"errors: KMM_Diplo {len(my_errs)}, other streams {other} (not ours, they do not affect writing KMM_Diplo)")
for e in my_errs[:20]:
    print("  ", e)
print("KMM_Diplo.mod written:", bool(mine.get("data")) and not my_errs)
print(f"done in {time.time() - t0:.1f}s, exit={code}")
sys.exit(code)
