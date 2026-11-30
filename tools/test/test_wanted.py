"""Offline test for tools/streams/wanted.py (rules/wanted.json): both steps over the current build (every build/KMM_*.mod
applied, so the copies of the later steps are in the view). Writes nothing.
python -I -X utf8 tools/test/test_wanted.py  -> OK, exit code 1 on failure."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "build"), os.path.join(HERE, "..", "streams")]
from paths import ROOT  # noqa: E402
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import synergy  # noqa: E402
import wanted  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    ctx = kmm_build.Ctx()
    built_fix = False
    for _, mod in kmm_build.DATA_STREAMS:
        q = os.path.join(ROOT, "build", mod, mod + ".mod")
        if os.path.exists(q):
            mf = kmod.read(q)
            built_fix = built_fix or mod == "KMM_Fix"   # a built fix stream already holds the follow edits of the twin step
            if mod == "KMM_Fix":   # this test runs the wanted step itself: the built copy's records of that step (sid range) and the refs to them are left out
                w = wanted.load()
                lo, hi = w["sid_base"], w["sid_base"] + w["sid_span"]
                mine = lambda sid: sid.endswith("-KMM_Fix.mod") and lo <= int(sid.split("-")[0]) < hi   # noqa: E731
                mf.items = [it for it in mf.items if not mine(it.sid)]
                for it in mf.items:
                    for cat in list(it.refs):
                        it.refs[cat] = [r for r in it.refs[cat] if not mine(r.target)]
                        if not it.refs[cat]:
                            del it.refs[cat]
            kmod.apply(ctx.M, mf)
    ctx._reindex()
    R = wanted.load()
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    s.mb.last_id = 800000   # nothing here may draw a sequential sid
    wanted.apply(ctx, s)
    syn = {"reg": synergy._Reg(s.mb.filename)}
    known = dict(syn["reg"].sids)
    wanted.follow(ctx, s, syn)
    rep = s.report
    base, span = R["sid_base"], R["sid_span"]
    new = [it for it in s.mb.items.values() if it.change == kmod.CHANGE_NEW]
    check(new and all(base <= int(it.sid.split("-")[0]) < base + span for it in new), "a new record outside the fixed sid range")
    check(syn["reg"].sids == known, "the synergy registry was extended")
    for row in R["targets"]["bounties"] + R["captains"]["slavers"]:
        c = s.mb.resolve(row["sid"])
        check(c.values["bounty amount"] > 0 and wanted._live(c.refs["bounty factions"]) and c.values.get("unique") is not True,
              f"no reward on {row['name']}")
    cap = f"{base + R['captains']['liberators']['n']}-KMM_Fix.mod"
    led = [it.sid for it in s.mb.items.values() if any(r.target == cap for r in it.refs.get("leader", []))]
    check(cap in s.mb.items and len(led) == rep["wnt_captains_patrols_led"] >= 4, f"captain leads {len(led)} patrols")
    titles = [(i.name or "").lower() for i in ctx.all("ITEM") if (i.name or "").upper().startswith("WANTED")]
    for p in R["targets"]["posters"]:
        it = s.mb.items.get(f"{base + p['n']}-KMM_Fix.mod")
        check((it is None and p["name"].lower() in titles) or (it is not None and it.values["description"] == p["text"]),
              f"poster {p['name']}")
        check(titles.count(p["name"].lower()) <= 1, f"two posters {p['name']}")
    check(rep["wnt_heads_death_items"] + rep["wnt_heads_kept"] == len(R["twins"]["heads"]), "a head has no owner")
    # after the follow step nothing outside squad lists names an original whose only body is a copy
    V = wanted.World(ctx, s, R["level_squads"])
    twins, _ = wanted.twin_map(V, syn["reg"], set(R["twins"]["prefixes"]))
    left = [(it.sid, o) for t in R["twins"]["holders"] for it in V.all(t) for rs in it.refs.values() for r in wanted._live(rs)
            for o in (r.target,) if o in twins]
    check((rep["wnt_twins_followed"] > 0 or built_fix) and not left, f"references still keyed to unplaced twins: {left[:5]}")
    items, blue = wanted.audit(V)
    check(not items, f"research cost items nobody carries: {sorted(items)}")
    check(rep["wnt_carriers_dead"] == 0, f"dead research links: {sorted(k for k in rep if k.startswith('wnt_carriers_dead:'))}")
    m = s.mb.build()
    check(kmod.read(kmod.write(m)).items.__len__() == len(m.items), "the records do not survive a write and read")
    off = dict(R, enabled=False)
    real, wanted.load = wanted.load, lambda: off
    try:
        s2 = kmm_build.Stream("fix", "KMM_Fix", ctx)
        wanted.apply(ctx, s2)
        wanted.follow(ctx, s2, syn)
        check(not s2.mb.items, "switched off, still writes records")
    finally:
        wanted.load = real
    print(dict(sorted(rep.items())))
    if FAILS:
        print(f"test_wanted: {len(FAILS)} failures")
        return 1
    print(f"test_wanted: OK ({len(new)} new records, {len(s.mb.items) - len(new)} changed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
