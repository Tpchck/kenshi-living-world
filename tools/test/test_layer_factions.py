"""Gate: different KMM_* layers give no squad/character different factions (the Mongrel bug of 2026-11-14). python -I -X utf8 build/KMM_Conductor/_dev/test_layer_factions.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import subprocess, sys
r = subprocess.run([sys.executable, "-I", "-X", "utf8", (KMM_ROOT + r"\tools\check_layer_factions.py")], capture_output=True, text=True, encoding="utf-8")
print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-500:])
sys.exit(r.returncode)
