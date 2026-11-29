"""Offline test for lorefit absent_subjects (A01), fix town_squads (A02) and the campaign / relation checks of fix (A18).

Builds the in-memory context and checks on a KMM_Fix stream: the three states of the unplaced inquisitors ask about the seated ones
and keep their sids, no town variant waiting for them holds from the first day, only Okran's Fist 1532952 stays contradictory;
"Ilya and Kimura" gets one bar entry and the bar caps cut nothing of the two (a copy would break "is character" lines); a second
run gives the same bytes. campaign_reach and relation_drift run on small hand-made records.
python -I -X utf8 tools/test/test_wave_a_world.py  -> OK, exit code 1 on failure."""
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, p) for p in ("tools", os.path.join("tools", "build"), os.path.join("tools", "streams"))]
import bar_caps  # noqa: E402
import fix  # noqa: E402
import kmm_build  # noqa: E402
import kmod  # noqa: E402
import lorefit  # noqa: E402
import pa_zone  # noqa: E402
from kmod import Ref  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def rec(sid, tname, values=None, **refs):
    it = kmod.Item(kmod.type_code(tname), 0, sid, sid, kmod.CHANGE_NEW)
    it.values = dict(values or {})
    it.refs = {k.replace("_", " "): [Ref(t, *v) for t, *v in xs] for k, xs in refs.items()}
    return it


def run(ctx):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    lorefit.absent_subjects(ctx, s, lorefit.rules()["absent_subjects"])
    import json
    R = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    fix.town_squads(ctx, s, R["town_squads"])
    return s, R


def main():
    ctx = kmm_build.Ctx()
    s, R = run(ctx)
    s2, _ = run(ctx)
    check(kmod.write(s.mb.build()) == kmod.write(s2.mb.build()), "two runs give different output")
    rep = s.report
    check(rep["lorefit_absent_states"] == 3 and rep["lorefit_absent_dropped"] == 1, "state counters %s" % dict(rep))
    never = sorted(k for k in rep if k.startswith("lorefit_absent_never:"))
    check(len(never) == 1 and "1532952-__world reactions.mod" in never[0], "contradictory variants: %s" % never)
    check(rep["lorefit_absent_variants"] >= 15, "variants checked: %d" % rep["lorefit_absent_variants"])
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    for x in lorefit.rules()["absent_subjects"]["items"]:
        refs = [r.target for c in ("NPC is", "NPC is NOT") for r in lorefit._live(W.get(x["state"]).refs.get(c, []))]
        check(x["to"] in refs and x["from"] not in refs, "state %s asks %s" % (x["state"], refs))
    check(rep["town_squads_placed"] == 1, "town squad counters %s" % dict(rep))
    item = R["town_squads"]["items"][0]
    check(item["squad"] in {r.target for r in W.get(item["town"]).refs.get("bar squads", [])}, "no bar entry")
    cap = bar_caps.rules()["bar"]
    over = bar_caps.over_items(ctx, cap, W.get) | bar_caps.maker_over(cap)
    for cat in ("leader", "squad"):
        for r in W.get(item["squad"]).refs.get(cat, []):
            bad = [x.target for c in bar_caps.GEAR + ("weapon level",) for x in W.get(r.target).refs.get(c, []) if x.target in over]
            check(not bad, "the bar caps would cut %s: %s" % (r.target, bad))

    items = {i.sid: i for i in (
        rec("f", "FACTION", campaigns=[("road", 0, 0, 0)], relations=[("g", -100, 0, 0)]),
        rec("g", "FACTION", {"default relation": -10}),
        rec("base", "FACTION_CAMPAIGN"),
        rec("road", "FACTION_CAMPAIGN", {"territorial triggers": True, "chance per day": 0.5}, inherits_from=[("base", 0, 0, 0)],
            loss_trigger=[("next", 1, 2, 100)]),
        rec("next", "FACTION_CAMPAIGN"),
        rec("hunt", "FACTION_CAMPAIGN", specific_target_NPC=[("x", 0, 0, 0)]),
        rec("mute", "FACTION_CAMPAIGN"),
        rec("line", "DIALOGUE_LINE", trigger_campaign=[("mute", 0, 0, 100)]))}
    a = fix.campaign_audit(items)
    check(a == {"started": {"territorial": 1, "chain": 1}, "templates": ["base"], "dead_npc": ["hunt"], "dead_player": ["mute"]},
          "campaign audit %s" % a)
    drift = fix.relation_drift(items, {"powers": {"F": "f", "G": "g"}, "table": {"F": {"G": -100}}})
    check(drift == [("G", "F", 0, -10)], "relation drift %s" % drift)
    s3 = kmm_build.Stream("fix", "KMM_Fix", ctx)
    fix.world_checks(ctx, s3, R)
    check(not s3.mb.items and s3.report["campaigns_started_territorial"] > 50 and "relation_table_drift" in s3.report,
          "world checks on the context")
    print("report:", {k: v for k, v in sorted(rep.items()) if ":" not in k})
    print("OK" if not FAILS else "%d failures" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
