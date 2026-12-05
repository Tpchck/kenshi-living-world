"""GAME LAUNCH REVOKED by the owner 2026-11-12 23:40 - the launch functions were removed (W1, 2026-11-15); only the log parser is left.

python tools\\smoke.py [--report]   - parse the logs of the last game session (RE_Kenshi, KenshiLua) -> logs\\smoke_last.txt
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
GAME = _kp.GAME
RELOG = os.path.join(GAME, "RE_Kenshi_log.txt")
LUALOG = (_kp.KENSHILUA + r"\logs\KenshiLua.log")
KMM_SCRIPTS = ("KMM_Conductor", "KMM_Traces", "KMM_Stock", "KMM_Native", "KMM_Diplo", "KMM_Rumors", "kmm_town", "kmm_elite")


def read(p):
    try:
        return open(p, "rb").read().decode("utf-8", "replace")
    except OSError:
        return ""


def report(extra=None, state=None):
    re_log, lua = read(RELOG), read(LUALOG)
    lines = []
    ok = state in (None, "menu")   # closed by itself / never reached the menu = failure
    if "Crash detected" in re_log or "Assertion failed" in re_log:
        ok = False
    if extra:
        lines += extra
    # RE_Kenshi plugins
    native = [l for l in re_log.splitlines() if "KMM_Native" in l]
    lines.append("KMM_Native: " + (" | ".join(x.split(":", 1)[-1].strip() for x in native[-4:]) if native else "no lines in the RE_Kenshi log"))
    fails = [l for l in re_log.splitlines() if re.search(r"(?i)fail|error|exception", l) and "crash reporting ready" not in l]
    lines.append(f"RE_Kenshi: lines with fail/error {len(fails)}")
    lines += ["  " + l[:200] for l in fails[:12]]
    # Lua
    loaded = [s for s in KMM_SCRIPTS if re.search(r"ScriptLoader: loaded @[^\n]*" + re.escape(s), lua, re.I)]
    lines.append("KenshiLua: loaded " + ", ".join(loaded) if loaded else "KenshiLua: KMM scripts not loaded")
    errs = [l for l in lua.splitlines() if re.search(r"(?i)disabled until restart|error|attempt to|bad argument|stack traceback", l)]
    if errs:
        ok = False
    lines.append(f"KenshiLua: errors/disables {len(errs)}")
    lines += ["  " + l[:220] for l in errs[:25]]
    if not loaded:
        ok = False
    txt = ("SMOKE OK" if ok else "SMOKE FAIL") + "\n" + "\n".join(lines)
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    open(os.path.join(ROOT, "logs", "smoke_last.txt"), "w", encoding="utf-8").write(txt)
    print(txt)
    return ok


FLAG = os.path.join(ROOT, "logs", "smoke_load.txt")   # flag of the KMM_Native.lua smoke hook (formerly --world): the leftover is deleted


if __name__ == "__main__":
    if os.path.exists(FLAG):
        os.remove(FLAG)   # leftover of an aborted smoke run: the owner's game must not load a save by itself
    sys.exit(0 if report() else 1)
