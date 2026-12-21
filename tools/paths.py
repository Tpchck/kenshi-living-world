"""Repo paths for every tool: ROOT is the folder of this repository (found from this file), never a literal.

from paths import ROOT            # e.g. C:\\KenshiModMap, or the folder of a second worktree
ROOT_FWD                           # the same with forward slashes
GAME, WORKSHOP, SAVES              # Kenshi dir, steamapps/workshop/content/233860, %LOCALAPPDATA%/kenshi/save
LOCAL                              # dict of kmm.local.json (owner options)
Order: env KMM_GAME / KMM_WORKSHOP / KMM_SAVES, then kmm.local.json at the repo root (keys "game", "workshop",
"saves"; other keys are free options such as "dust_preset"), then the current Steam defaults.
A tool outside tools/ adds tools/ to sys.path from its own __file__ before the import.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_FWD = ROOT.replace("\\", "/")
TOOLS = os.path.join(ROOT, "tools")
BUILD = os.path.join(ROOT, "build")
RULES = os.path.join(ROOT, "rules")
DATA = os.path.join(ROOT, "data")
LOGS = os.path.join(ROOT, "logs")


def _load_local():
    import json
    try:
        with open(os.path.join(ROOT, "kmm.local.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


LOCAL = _load_local()


def _pick(env, key, default):
    v = os.environ.get(env) or LOCAL.get(key) or default
    return os.path.normpath(v)


_ENV_SA = os.environ.get("KMM_STEAMAPPS")
_DEF_GAME = os.path.join(_ENV_SA, "common", "Kenshi") if _ENV_SA else r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi"
_DEF_WS = os.path.join(_ENV_SA, "workshop", "content", "233860") if _ENV_SA else r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860"
GAME = _pick("KMM_GAME", "game", _DEF_GAME)
WORKSHOP = _pick("KMM_WORKSHOP", "workshop", _DEF_WS)
SAVES = _pick("KMM_SAVES", "saves", os.path.join(os.environ.get("LOCALAPPDATA", ""), "kenshi", "save"))


def expand_root(obj):
    """Stream rules hold repo paths as "$ROOT/rel/path"; this returns the same structure with "$ROOT" = ROOT_FWD (forward slashes)."""
    if isinstance(obj, str):
        return ROOT_FWD + obj[5:] if obj.startswith("$ROOT/") else obj
    if isinstance(obj, list):
        return [expand_root(x) for x in obj]
    if isinstance(obj, dict):
        return {k: expand_root(v) for k, v in obj.items()}
    return obj


def write_json(path, obj, newline="\n", **dump_kw):
    """Write JSON whole or not at all: a temp file next to `path`, flushed and closed, then os.replace. A reader (a test or the
    game loading build/KMM_*) never sees a half-written file while a build rewrites it."""
    import json
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline=newline) as f:
        json.dump(obj, f, **dump_kw)
    os.replace(tmp, path)
