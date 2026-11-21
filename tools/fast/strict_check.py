"""Check of kmod.apply(strict=True) against the game: predicted «Item X modified by M does not exist» vs kenshi_info.log.

    python -I -X utf8 tools/fast/strict_check.py [release snapshot dir] [kenshi_info.log]
Snapshot: backup/releases/<stamp>_pre_install holds the mods.cfg and KMM_* the session ran with (the one taken before
the next install); default: the live mods.cfg and Kenshi/mods. Log default: Kenshi/kenshi_info.log (the last session).
19.11 session with backup/releases/20261119_200712_pre_install: 54 of 54 log warnings predicted."""
import collections
import os
import re
import sys

sys.path[:0] = [r"C:\KenshiModMap\tools", r"C:\KenshiModMap\tools\build"]
import kmod  # noqa: E402
import mods_cfg  # noqa: E402

G = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi"
CORE = ["gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"]


def main():
    snap = sys.argv[1] if len(sys.argv) > 1 else None
    logp = sys.argv[2] if len(sys.argv) > 2 else os.path.join(G, "kenshi_info.log")
    cfg = os.path.join(snap, "mods.cfg") if snap else os.path.join(G, "data", "mods.cfg")
    kmm = os.path.join(snap, "mods") if snap else os.path.join(G, "mods")
    paths = mods_cfg.mod_paths()
    lines = [x.strip() for x in open(cfg, encoding="utf-8") if x.strip()]
    M, pred = {}, collections.Counter()
    for n in CORE:
        kmod.apply(M, kmod.read(os.path.join(G, "data", n)))
    for n in lines:
        p = os.path.join(kmm, n[:-4], n) if n.startswith("KMM_") else paths.get(n)
        if not p or not os.path.exists(p):
            print("no file:", n)
            continue
        for sid in kmod.apply(M, kmod.read(p), strict=True):
            pred[(sid, n[:-4])] += 1
    log = open(logp, encoding="utf-8", errors="replace").read()
    real = collections.Counter((s, m) for _, s, m in re.findall(r"Item (.*) \(([^()]*)\) modified by (.+?) does not exist", log))
    both = set(pred) & set(real)
    print(f"predicted {sum(pred.values())}, log {sum(real.values())}, both {len(both)}")
    print("log only:", sorted(set(real) - set(pred))[:10])
    print("predicted only:", sorted(set(pred) - set(real))[:10])
    return 0 if not set(real) - set(pred) else 1


if __name__ == "__main__":
    sys.exit(main())
