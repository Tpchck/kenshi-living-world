"""Offline test of rules/living.json frontline.liberate (tools/streams/frontline.py): fixed sids in 809000-809999, the carrier
condition on the target, one rule for the player and NPCs, no allies and no towns, only the Anti-Slaver package changes,
records pass the schema, the switch works, and every Anti-Slaver road patrol (copies included) speaks from that package.
python -I -X utf8 tools/test/test_liberate.py  -> OK, exit code 1 on failure."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402
import synergy as SY  # noqa: E402
import living  # noqa: E402
import frontline  # noqa: E402
import test_synergy as TS  # noqa: E402

ROAD = "1534423-rebirth.mod"   # Patrol map (short range) antislave


def run(ctx, R):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    frontline.apply(living._Ctx(ctx, s, None), R)
    return s, s.mb.build()


def main():
    R = json.load(open(living.RULES, encoding="utf-8"))["frontline"]
    ctx = TS.build_ctx()
    M = ctx.M
    s, m = run(ctx, R)
    assert kmod.write(m) == kmod.write(run(ctx, R)[1]), "two runs differ"
    C, pk = R["liberate"], R["liberate"]["package"]
    assert s.report["liv_frontline_liberate_dialogues"] == 1 and not s.report["liv_frontline_liberate_missing"]
    items = {i.sid: i for i in m.items}
    mine = {x: i for x, i in items.items() if i.change == kmod.CHANGE_NEW and 809000 <= int(x.split("-")[0]) <= 809999}
    assert len(mine) == s.report["liv_frontline_liberate_records"] == 15, len(mine)
    sch = fcsdef.load(kmm_build.KENSHI)
    for i in mine.values():
        bad = fcsdef.validate(i, sch, resolve=lambda t: items.get(t) or M.get(t))[0]
        assert not bad, bad
    d = next(i for i in mine.values() if i.type_name == "DIALOGUE")
    conds = {(mine[r.target].values["condition name"], mine[r.target].values["who"], r.v0) for r in d.refs["conditions"]}
    assert (46, 1, 1) in conds and {(24, 1, 0), (25, 1, 0), (31, 0, 0), (75, 0, 0)} <= conds
    assert not [c for c in conds if c[0] == 36], "one rule for the player and NPCs"
    assert d.refs["my faction"] and all(t.isascii() for t in C["texts"])
    p = items[pk]
    assert set(p.refs) == {"dialogs"} and [(r.target, r.v0) for r in p.refs["dialogs"]] == [(d.sid, 3)] and not p.values
    om = run(ctx, dict(R, liberate=dict(C, enabled=False)))[1]
    assert not [i for i in om.items if i.sid == pk or i.sid.startswith("809")]
    fac = d.refs["my faction"][0].target
    squads = [q for q in ctx.all("SQUAD_TEMPLATE") if ctx.in_game(q.sid) and q.sid not in items]
    squads += [i for i in m.items if i.type_name == "SQUAD_TEMPLATE"]
    patrols = [q for q in squads if any(r.target == fac for r in SY._live(q.refs.get("faction", [])))
               and any(r.target == ROAD for r in SY._live(q.refs.get("AI packages", [])))]
    deaf = [q.name for q in patrols for cat in ("leader", "squad") for r in SY._live(q.refs.get(cat, []))
            if pk not in {x.target for x in SY._live(M[r.target].refs.get("dialogue package", []))}]
    assert patrols and not deaf, deaf
    assert not [q.name for q in patrols if SY._live(q.refs.get("dialog leader", []))], "an override would hide the dialogue"
    print("patrol squads:", len(patrols), "of them new copies:", sum(q.sid in items for q in patrols), "records:", len(mine))
    print("OK")


if __name__ == "__main__":
    main()
