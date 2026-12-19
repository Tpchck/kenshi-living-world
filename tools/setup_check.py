"""Read-only setup report: what a fresh clone has and what it still needs.

python -I -X utf8 tools/setup_check.py

Checks Python, Pillow/numpy, git, the resolved game/Workshop/save paths (tools/paths.py: env KMM_GAME / KMM_WORKSHOP /
KMM_SAVES, then kmm.local.json, then the Steam defaults), the game data, the pinned engine,
the tracked Load Order inputs, the data/ inputs a build reads (with the tool that makes each), KMM_Vram,
and the Workshop ids of the mod list that are not on disk. Writes nothing. Exit code 0 when nothing is missing
(notes and warnings do not fail), 1 otherwise.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

fails, warns = [], []


def line(tag, text):
    print(f"[{tag}] {text}")


def ok(text):
    line(" ok ", text)


def miss(text, hint=""):
    fails.append(text)
    line("MISS", text + (f"  -> {hint}" if hint else ""))


def warn(text):
    warns.append(text)
    line("warn", text)


def note(text):
    line("note", text)


def exists(p):
    return os.path.exists(p)


def section(title):
    print(f"\n== {title}")


def main():
    section("Python and tools")
    if sys.version_info >= (3, 12):
        ok(f"Python {sys.version.split()[0]}")
    else:
        miss(f"Python {sys.version.split()[0]} is older than 3.12", "install Python 3.12 or newer")
    for mod, pkg in (("PIL", "Pillow"), ("numpy", "numpy")):
        try:
            __import__(mod)
            ok(f"{pkg} importable")
        except Exception:
            miss(f"{pkg} is not importable", "python -m pip install -r requirements.txt")
    if shutil.which("git"):
        ok("git on PATH")
    else:
        miss("git is not on PATH", "install Git for Windows")

    section("Paths (tools/paths.py)")
    src = "kmm.local.json" if P.LOCAL else "defaults"
    note(f"repo root: {P.ROOT}")
    note(f"options source: {src}" + (f" (keys: {', '.join(sorted(P.LOCAL))})" if P.LOCAL else " (no kmm.local.json: env vars and Steam defaults only)"))
    for name, val, hint in (("GAME", P.GAME, "set KMM_GAME or \"game\" in kmm.local.json"),
                            ("WORKSHOP", P.WORKSHOP, "set KMM_WORKSHOP or \"workshop\" in kmm.local.json"),
                            ("SAVES", P.SAVES, "set KMM_SAVES or \"saves\" in kmm.local.json")):
        if os.path.isdir(val):
            ok(f"{name} = {val}")
        elif name == "SAVES":
            warn(f"{name} = {val} does not exist yet (the game creates it on the first save)")
        else:
            miss(f"{name} = {val} does not exist", hint)

    section("Game files")
    for rel, need in ((os.path.join("data", "gamedata.base"), True), ("fcs.def", False)):
        p = os.path.join(P.GAME, rel)
        if exists(p):
            ok(rel)
        elif need:
            miss(f"{rel} not found in GAME", "install Kenshi (Steam)")
        else:
            warn(f"{rel} not found in GAME (a few tests read it)")

    section("Engine")
    import glob
    eng = sorted(glob.glob(os.path.join(P.ROOT, "state", "meitou_bin", "v*", "Meitou-*-win-x64", "MeitouClient.exe")))
    if eng:
        ok("Meitou: " + os.path.relpath(eng[-1], P.ROOT))
    else:
        miss("no Meitou in state/meitou_bin", "unpack its release to state/meitou_bin/v<version>/")

    section("Tracked inputs")
    for rel in ("rules/lo/coll_2839009285.json", "rules/lo/lo_official.json", "rules/load_order.json", "rules/excluded_mods.json",
                "rules/installed_manifest.json"):
        (ok if exists(os.path.join(P.ROOT, rel)) else lambda t: miss(t, "restore it from git"))(rel)

    section("data/ inputs (ignored by git, made by tools)")
    for rel, tool in (("catalog.json", "tools/build/lo.py, then tools/catalog.py"), ("catalog_excluded.json", "tools/build/lo.py, then tools/catalog.py"),
                      ("items_audit.json", "tools/build/lo.py, then tools/items_audit.py"), ("palette_audit.json", "a build, then tools/palette_audit.py")):
        if exists(os.path.join(P.ROOT, "data", rel)):
            ok("data/" + rel)
        else:
            miss("data/" + rel + " is missing", f"python -I -X utf8 {tool}")

    section("Built outputs")
    if exists(os.path.join(P.ROOT, "build", "KMM_Vram", "KMM_Vram.mod")):
        ok("KMM_Vram built")
    elif P.LOCAL.get("require_vram"):
        miss("KMM_Vram is not built (kmm.local.json require_vram)", "python -I -X utf8 tools/vram/shrink.py")
    else:
        note("KMM_Vram not built (optional: texture shrink; set \"require_vram\": true in kmm.local.json to demand it)")
    if P.LOCAL.get("dust_preset"):
        note(f"Dust preset check on: {P.LOCAL['dust_preset']}")
    else:
        note("Dust preset check off (set \"dust_preset\" in kmm.local.json to turn it on)")

    section("Workshop mods of the installed list not on disk")
    try:
        man = json.load(open(os.path.join(P.ROOT, "rules", "installed_manifest.json"), encoding="utf-8"))["mods"]
        ids = sorted({v["src"].split(":", 1)[1] for v in man.values() if str(v.get("src", "")).startswith("workshop:")})
        absent = [i for i in ids if not os.path.isdir(os.path.join(P.WORKSHOP, i))]
        if absent:
            warn(f"{len(absent)} of {len(ids)} Workshop ids are not on disk (subscribe in Steam): " + ", ".join(absent[:40]) + (" ..." if len(absent) > 40 else ""))
        else:
            ok(f"all {len(ids)} Workshop ids are on disk")
    except (OSError, ValueError, KeyError) as e:
        warn(f"installed manifest not read: {e}")

    print(f"\nResult: {len(fails)} missing, {len(warns)} warnings")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
