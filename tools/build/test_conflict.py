"""Self-check: an artificial stream that changes a record from ECONOMY must stop the build."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import sys, types, json, os
sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
import kmm_build
fake = types.ModuleType("zz_fake")
def build(ctx, s, rules):
    sid = next(i.sid for i in ctx.all("CHARACTER") if i.name == "Dust Bandit")
    s.change(sid, values={"money max": 999})
fake.build = build
sys.modules["zz_fake"] = fake
p = (KMM_ROOT + r"\rules\streams\zz_fake.json")
report = (KMM_ROOT + r"\build\kmm_build_report.json")
report_exists = os.path.exists(report)
report_data = open(report, "rb").read() if report_exists else None
created = False
try:
    with open(p, "x", encoding="utf-8") as f:
        created = True
        json.dump({}, f)
    kmm_build.DATA_STREAMS.append(("zz_fake", "KMM_ZZFake"))
    kmm_build.run()
except SystemExit as e:
    print("EXIT", e.code)
finally:
    if created and os.path.exists(p):
        os.remove(p)
    if report_exists:
        with open(report, "wb") as f:
            f.write(report_data)
    elif os.path.exists(report):
        os.remove(report)
