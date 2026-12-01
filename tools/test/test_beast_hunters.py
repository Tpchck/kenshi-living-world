"""K4 hunters only (fix.beast_hunters): hunters get a negative relation to wild beast factions; grazers, crabs and every faction of a
person (farm and caravan animals, pets, herders) stay untouched. python -I -X utf8 tools/test/test_beast_hunters.py -> OK."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import fix  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    fx = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    ctx = TS.build_ctx()
    s, _ = TG.base_stream(ctx, tempfile.mkdtemp(prefix="kmm_k4_"))
    fix.beast_hunters(ctx, s, fx)
    M = ctx.M
    rep = {k: v for k, v in s.report.items() if k.startswith("beast_hunt")}
    print(rep)
    check(rep.get("beast_hunt_factions", 0) >= 20, "beast factions found")
    check(rep.get("beast_hunt_pairs", 0) >= 20, "pairs written")
    names = {}
    for h, hsid in fx["beast_hunters"]["hunters"].items():
        it = s.mb.items.get(hsid)
        rs = [r for r in it.refs.get("relations", [])] if it is not None else []
        check(rs and all(r.v0 == -60 for r in rs), f"{h}: all new relations are -60")
        for r in rs:
            names[M[r.target].name] = 1
    for bad in ("Herbivore", "Goats", "Wild Bulls", "Crabs", "Nomads", "Free Traders", "Crab Raiders", "Old Machines", "Domesticated Crabs"):
        check(bad not in names, f"{bad} not a beast target")
    for good in ("Wolves", "Raptors", "Skimmers", "Gorillos"):
        check(good in names, f"{good} is a beast target")
    print("targets:", sorted(names))
    print("FAIL" if FAILS else "OK")
    sys.exit(1 if FAILS else 0)


main()
