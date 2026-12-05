"""Offline test of rules/living.json wardens (Shek patrols free prisoners, cannibal keepers eat captives).
Records pass the schema, fixed sids
in 819000-819099, only the named squads and packages change, the switches work.
python -I -X utf8 tools/test/test_wardens.py  -> OK, exit code 1 on failure (temp output only)."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams"),
                os.path.join(ROOT, "tools", "test")]
import kmm_build  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402
import synergy as SY  # noqa: E402
import living  # noqa: E402
import test_synergy as TS  # noqa: E402


def run(ctx, R, rows):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    L = living._Ctx(ctx, s, None)
    for row, fn in rows:
        if R[row].get("enabled"):
            fn(L, R[row])
    return s, s.mb.build()


def main():
    R = json.load(open(living.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    M = ctx.M
    rows = (("wardens", living._wardens),)
    s, m = run(ctx, R, rows)
    assert kmod.write(m) == kmod.write(run(ctx, R, rows)[1]), "two runs differ"
    assert not s.report["liv_wardens_task_missing"]
    items = {i.sid: i for i in m.items}
    mine = {x: i for x, i in items.items() if i.change == kmod.CHANGE_NEW and 819000 <= int(x.split("-")[0]) <= 819199}
    assert len(mine) == s.report["liv_wardens_free_packages"] == 2, len(mine)
    sch = fcsdef.load(kmm_build.KENSHI)
    for i in mine.values():
        bad = fcsdef.validate(i, sch, resolve=lambda t: items.get(t) or M.get(t))[0]
        assert not bad, bad
    W = R["wardens"]
    free = [i for x, i in mine.items() if x.startswith("8190")]
    assert len(free) == 2 and all(W["free"]["task"] in {r.target for r in i.refs["Leader AI Goals"]} for i in free)
    assert s.report["liv_wardens_patrols_swapped"] >= 1, s.report["liv_wardens_patrols_swapped"]
    # only the keeper package without the vanilla kill task carries the eating task; the three with it stay as they were
    assert s.report["liv_wardens_eat_packages"] == 1 and s.report["liv_wardens_eat_skipped_kill"] == 3
    assert not s.report["liv_wardens_eat_missing"]
    for sid in W["eat"]["packages"]:
        added = [r for c in ("Leader AI Goals", "Squad AI Goals") for r in items[sid].refs.get(c, []) if r.target == W["eat"]["task"]]
        if sid == "1531903-rebirth.mod":
            assert added and all((r.v0, r.v1, r.v2) == (0, 24, 100) for r in added), sid
        else:
            assert not added, sid
    # no other squad lost a package: swapped squads are Shek only
    facs = {f.sid for f in ctx.all("FACTION") if f.name in W["free"]["factions"]}
    for sid, i in items.items():
        if i.type_name == "SQUAD_TEMPLATE" and i.change == kmod.CHANGE_CHANGED:
            assert any(r.target in facs for r in SY._live(M[sid].refs.get("faction", []))), sid
    for k in ("wardens",):
        om = run(ctx, dict(R, **{k: dict(R[k], enabled=False)}), rows)[1]
        assert not [i for i in om.items if i.sid.startswith("819")]
    # K6(b): the wolf package gets the KO-body task in place (leader weight 60 under corpses 80 and attack 90), no new record
    s2, m2 = run(ctx, R, (("ko_eat", living._ko_eat),))
    K = R["ko_eat"]
    assert s2.report["liv_ko_eat_packages"] == 1 and s2.report["liv_ko_eat_squads"] == 3 and not s2.report["liv_ko_eat_missing"], dict(s2.report)
    pk = {i.sid: i for i in m2.items}[K["package"]]
    got = [(r.v0, r.v1, r.v2) for r in pk.refs["Leader AI Goals"] if r.target == K["task"]]
    assert got == [(0, 24, 60)] and not [i for i in m2.items if i.change == kmod.CHANGE_NEW], got
    print("OK", dict((k, v) for k, v in s.report.items() if k.startswith("liv_wardens")))


if __name__ == "__main__":
    main()
