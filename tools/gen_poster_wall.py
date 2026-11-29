r"""Extend the frozen poster wall (rules/synergy_poster_wall.json), append only; see tools/streams/poster_wall.py.
    python -I -X utf8 tools\gen_poster_wall.py
Reads the current build/KMM_*.mod (as tools/streams/test_synergy.py does); never touches the registry or the installed game."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "build"), os.path.join(HERE, "streams")]
from paths import write_json  # noqa: E402
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import poster_wall  # noqa: E402
import synergy  # noqa: E402


def main():
    ctx = kmm_build.Ctx()
    for _, mod in kmm_build.DATA_STREAMS:
        q = os.path.join(os.path.dirname(HERE), "build", mod, mod + ".mod")
        if mod != "KMM_Fix" and os.path.exists(q):
            kmod.apply(ctx.M, kmod.read(q))
    ctx._reindex()
    R = json.load(open(synergy.RULES, encoding="utf-8"))
    wall = poster_wall.generate(ctx, R["posters"], R["poster_wall"], synergy)
    write_json(poster_wall.WALL, wall, ensure_ascii=False, indent=0)
    rows = wall["posters"]
    import collections
    print(len(rows), dict(collections.Counter(p["cls"] for p in rows)))


if __name__ == "__main__":
    main()
