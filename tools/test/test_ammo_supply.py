"""B9 ammo supply (playtest 04.12): the gun-geo pass keeps the ammo of a gun that stays; ammo_supply gives a list that sells a gun its ammo
(weight >= ratio x the summed weight of its guns); the culture shop lists carry the ammo of their crossbows.
python -I -X utf8 tools/test/test_ammo_supply.py -> OK, exit code 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import economy  # noqa: E402
import kmm_build  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    cfg = json.load(open(os.path.join(ROOT, "rules", "streams", "ammo_supply.json"), encoding="utf-8"))
    ctx = TS.build_ctx()
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    economy._gun_geo(ctx, s, None)
    ammo_of = {i.sid: {a.target for a in i.refs.get("ammo", [])} for i in ctx.M.values() if i.type_name == "CROSSBOW"}
    bad = 0   # geo: no list ends with a gun and without its ammo that the list held before
    for v in ctx.all("VENDOR_LIST"):
        if "-KMM_" in v.sid:
            continue
        was = {r.target for r in v.refs.get("items", [])}
        now = {r.target for r in economy._cur(ctx, s, v.sid, "items")}
        guns = {r.target for r in economy._cur(ctx, s, v.sid, "crossbows")}
        for a in was - now:
            if any(a in ammo_of.get(g, ()) for g in guns):
                bad += 1
    check(bad == 0, f"geo dropped ammo of a gun that stays: {bad}")
    economy.ammo_supply(ctx, s)
    r = s.report
    print({k: v for k, v in sorted(r.items()) if k.startswith(("ammo_supply", "geo_ammo"))})
    check(r["ammo_supply:lists_fixed"] > 0 and r["ammo_supply:refs_added"] > 0, "lists fixed and ammo added")
    check(r["ammo_supply:squads_gun_no_ammo_after"] < r["ammo_supply:squads_gun_no_ammo_before"], "squads with a gun and no ammo drop")
    shells = "38-Metro.mod"
    for lst in ("52319-rebirth.mod", "45-Metro.mod"):
        guns = [x for x in economy._cur(ctx, s, lst, "crossbows") if shells in ammo_of.get(x.target, ())]
        w = {x.target: x for x in economy._cur(ctx, s, lst, "items")}.get(shells)
        check(bool(guns) and w is not None, lst + ": guns and shells present")
        if guns and w is not None:
            check(w.v0 >= 100 and w.v0 > 100, f"{lst}: shells weight raised, now {w.v0}")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
