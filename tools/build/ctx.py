"""Merged context: vanilla -> base (713) -> WH."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json, os, pickle, sys, time
sys.path.insert(0, (KMM_ROOT + r"\tools"))
import kmod
OUT = os.path.join(os.path.dirname(__file__), "out")
import paths as _kp  # noqa: E402
DATA = _kp.GAME.replace("\\", "/") + "/data/"
VANILLA = ["gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"]


def mods(path_list):
    """[(name, ModFile|None, error)] with a cache keyed by (path, mtime, size)."""
    # the on-disk cache is off: 727 files give ~1.9 GB of pickle, while parsing without a cache takes ~11 s
    res = []
    for name, p in path_list:
        try:
            res.append((name, kmod.read(p), None))
        except Exception as e:
            res.append((name, None, f"{type(e).__name__}: {e}"[:200]))
    return res


def load(with_wh=True):
    lo = json.load(open(os.path.join(OUT, "final_lo.json"), encoding="utf-8"))
    van = mods([(v, DATA + v) for v in VANILLA])
    base = mods([(b["file"], b["path"]) for b in lo["base"]])
    wh = mods([(w["file"], w["path"]) for w in lo["wh"] + lo.get("extra", [])]) if with_wh else []   # WH layer + extra mods (EXTRA in lo.py)
    return lo, van, base, wh


if __name__ == "__main__":
    t = time.time(); lo, van, base, wh = load()
    bad = [(n, e) for n, m, e in base + wh if m is None]
    print(f"read {len(van)+len(base)+len(wh)} files in {time.time()-t:.1f}s; failures {len(bad)}")
    for b in bad[:20]: print("  ", b)
    import collections
    print("file types:", collections.Counter(m.ftype for n, m, e in base if m))
