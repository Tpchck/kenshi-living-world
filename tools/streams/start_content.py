"""Start-only squads of mods go into the world through their own start town (docs/ideas/start-content.md, playtest 04.12).

A mod that made a start squad and named a town of its own for it (Hive Cybernetics: The Eternal Laboratory, Radiant Ancient Hive:
Black Scratch) gets that squad listed in the town's `residents`: the engine's own list, read by the recruits stream afterwards
(reachable characters). Rules rules/start_content.json. No new record, no sid range. Counters startc_added, startc_dropped,
startc_skip, startc_off. Called by fix.build before recruits (so its coverage and ladder see the new residents).
Members named in `drop` stand elsewhere (a unique cannot stand in two squads): they are removed from the start squad only,
which is hidden with its start."""
import json
import os

import kmod
from kmod import DELETED_REF, Ref

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def load_rules():
    return json.load(open(os.path.join(ROOT, "rules", "start_content.json"), encoding="utf-8"))


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != DELETED_REF]


def apply(ctx, s, R):
    if not R.get("enabled"):
        s.report["startc_off"] += 1
        return
    import recruits
    for row in R["rows"]:
        town, squad = ctx.M.get(row["town"]), ctx.M.get(row["squad"])
        if town is None or squad is None or town.type_name != "TOWN" or squad.type_name != "SQUAD_TEMPLATE":
            s.report["startc_skip"] += 1
            continue
        if any(r.target == squad.sid for r in _live(town, "residents")):
            continue
        drop = [r.target for cat in ("leader", "squad", "squad2") for r in _live(squad, cat)
                if (ctx.M.get(r.target) is not None and ctx.M[r.target].name in row.get("drop", []))]
        if drop:
            for cat in ("leader", "squad", "squad2"):
                gone = [t for t in drop if any(r.target == t for r in _live(squad, cat))]
                if gone and recruits.edit_refs(ctx, s, squad.sid, cat, drop=gone):
                    s.report["startc_dropped"] += len(gone)
        if recruits.edit_refs(ctx, s, town.sid, "residents", add=[Ref(squad.sid, 1, 1, 0)]):
            s.report["startc_added"] += 1
        else:
            s.report["startc_skip"] += 1
