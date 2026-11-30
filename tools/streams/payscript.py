"""Dialogue scripts of the paying lines (docs/ideas/economy-map.md 3): a script cannot take arguments, so each (kind, key, cats) has its own
tiny file scripts/dialogue/kmm_pay_<kind>_<slug>_<cats>.lua that calls KMM_Conductor.pay_script(kind, key, cats): the Conductor signs the pact
(kind "pact") or credits the faction sid in key (kind "faction") with cats / pay_wealth_div. The files are written at build time, and committed
so a dry tree has them."""
import os
import re

import kmod
from kmod import FilePath

import synergy as SY

LUA_SCRIPT_TYPE = 322   # itemType.LUA_SCRIPT (KenshiLua fcs.def)
SCRIPT_DIR = "./mods/KMM_Conductor/scripts/dialogue/"
DESC = "KMM_Conductor: a paying line was said (KMM_Conductor.pay_script)"

DIR = os.path.join(SY.ROOT, "build", "KMM_Conductor", "scripts", "dialogue")
HEAD = "-- KMM_Conductor: a paying line was said (tools/streams/payscript.py). KenshiLua runs this file in its own sandbox: the module is reached through _G.\n"


def name(kind, key, cats):
    return "kmm_pay_%s_%s_%d.lua" % (kind, re.sub(r"[^A-Za-z0-9]+", "_", str(key)).strip("_"), int(cats))


def write(kind, key, cats, out_dir=None):
    """Write the script file (only when it differs) and return its file name."""
    fn = name(kind, key, cats)
    d = out_dir or DIR
    body = (HEAD + 'local C = _G and _G.KMM_Conductor\nif C and C.pay_script then\n  pcall(C.pay_script, "%s", "%s", %d)\nend\n'
            % (kind, key, int(cats)))
    p = os.path.join(d, fn)
    os.makedirs(d, exist_ok=True)
    if not (os.path.exists(p) and open(p, encoding="utf-8", newline="").read() == body):
        open(p, "w", encoding="utf-8", newline="\n").write(body)
    return fn


def item(s, sid, kind, key, cats):
    """Write the script file and register its LUA_SCRIPT record under the fixed sid (a "run lua script" ref of the paying line points at it)."""
    fn = write(kind, key, cats)
    s.mb.items[sid] = kmod.Item(LUA_SCRIPT_TYPE, 0, f"KMM pay script ({kind} {key} {int(cats)})", sid, kmod.CHANGE_NEW | (1 << 4),
                                {"file": FilePath(SCRIPT_DIR + fn), "description": DESC})
    return sid
