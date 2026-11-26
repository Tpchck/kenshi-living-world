"""Repo paths for every tool: ROOT is the folder of this repository (found from this file), never a literal.

from paths import ROOT            # e.g. C:\\KenshiModMap, or the folder of a second worktree
ROOT_FWD                           # the same with forward slashes (Lua side, kmm_paths.lua)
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


def write_json(path, obj, newline="\n", **dump_kw):
    """Write JSON whole or not at all: a temp file next to `path`, flushed and closed, then os.replace. A reader (a test or the
    game loading build/KMM_*) never sees a half-written file while a build rewrites it."""
    import json
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline=newline) as f:
        json.dump(obj, f, **dump_kw)
    os.replace(tmp, path)
