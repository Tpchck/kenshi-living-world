"""Самопроверка: искусственный поток, меняющий запись из ECONOMY, должен остановить сборку."""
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
json.dump({}, open(p, "w"))
kmm_build.DATA_STREAMS.append(("zz_fake", "KMM_ZZFake"))
try:
    kmm_build.run()
except SystemExit as e:
    print("EXIT", e.code)
finally:
    os.remove(p)
