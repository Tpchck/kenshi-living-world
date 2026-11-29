"""Offline test of the successor coverage in the living rows "medicine" and "bars" (tools/streams/living.py): every listed
successor faction gets "heals strangers" and its two healing lines on fixed sids 803000-803999 (nothing from the sequential
registry), and a bar variant of Reactive World takes the survivor squads of the town it replaces, never a hostile owner.
python -I -X utf8 tools/test/test_successors.py  -> OK, exit code 1 on failure."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import living  # noqa: E402
import rw_world  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    R = json.load(open(living.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    L = living._Ctx(ctx, s, None)
    X = R["medicine"]["successors"]
    Y = R["medicine"]["modded"]
    both = X["factions"] + Y["factions"]
    check(len({e["name"] for e in both}) == len(both), "a faction in both blocks or twice")
    for n in R["medicine"]["dialog_factions"] + R["medicine"]["heal_factions"]:   # one writer: no faction listed twice
        check(n not in [e["name"] for e in both], "listed twice: " + n)
    before = set(L.reg.sids)
    living._medicine(L, dict(R["medicine"], heal_factions=[], dialog_factions=[]))
    talk = [it.sid for it in s.mb.items.values() if it.change == kmod.CHANGE_NEW and it.type_name in ("DIALOGUE", "DIALOGUE_LINE")]
    check(len(talk) == 4 * len(both), "4 records per listed faction")
    for blk, lo in ((X, 803000), (Y, 805000)):
        want = {f"{lo + 10 * e['n'] + i}-KMM_Fix.mod" for e in blk["factions"] for i in range(4)}
        check(want <= set(talk), "fixed sids of the block at %d" % lo)
    check(s.report["liv_medicine_modded"] == len(Y["factions"]) and not s.report["liv_medicine_modded_missing"]
          and not s.report["liv_medicine_modded_no_heals"], "a modded faction is missing or does not heal by its own record")
    check(all(k.startswith(("liv:cond", "cond", "liv:eff")) or "cond" in k for k in set(L.reg.sids) - before),
          "new registry keys: %s" % sorted(set(L.reg.sids) - before)[:6])
    check(s.report["liv_medicine_successors"] == len(X["factions"]) and not s.report["liv_medicine_successor_missing"],
          "a successor faction is missing")
    used = {r.target for it in s.mb.items.values() for r in it.refs.get("dialogs", [])}
    check(len(used & set(talk)) == 2 * len(both), "a healing dialogue sits in no package")

    S = R["bars"]["survivors"]
    drifters = R["bars"]["remnant_faction"]
    F = rw_world.full_view(ctx)
    hits = {}
    for t in ctx.all("TOWN"):
        found = living._successor_bars(L, S, t.sid, (drifters,))
        if found:
            hits[t.sid] = found
    names = sorted({vt.name for v in hits.values() for _, vt in v})
    print("bar variants open to drifters:", len(names), names)
    check("33-gamedata.quack" in hits, "Catun has no successor bar")
    check(all("annibal" not in F[vt.refs["faction"][0].target].name for v in hits.values() for _, vt in v), "a cannibal owner")
    if "33-gamedata.quack" in hits:
        vsid, vt = hits["33-gamedata.quack"][0]
        ref = kmod.Ref("1-KMM_Fix.mod", 1, 5, 0)
        living._late_bar(L, vsid, vt, ref)
        living._late_bar(L, vsid, vt, ref)
        it = s.mb.items[vsid]
        check(it.change != kmod.CHANGE_NEW and list(it.refs) == ["bar squads"] and len(it.refs["bar squads"]) == 1
              and not it.values and vsid in s.late_sids and vsid not in ctx.M, "the variant change is not a bare bar ref")
    print("OK" if not FAILS else "FAILED %d" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
