"""Offline test of debt data (docs/ideas/debt.md; tools/streams/debt.py, rules/debt.json): the bank's refusals carry a bounty and
start the recovery campaign (hostile, aimed at characters, run by the Guild), the -15 band is repaired, the Blackshifter table lends
and takes back more than it lends, the ledger moves both ways by the same amount, every new line needs the lender alive, the
collectors hang on the gang package, fixed sids stay in 813000-813999, two runs agree, the switch works.
python -I -X utf8 tools/test/test_debt.py -> OK, exit code 1 on failure."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
import kmod  # noqa: E402
import kmm_build  # noqa: E402
import debt  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def run(ctx, R):
    import tempfile
    sys.path.insert(0, HERE)
    import test_gang_fates as TG
    import gang_fates
    with tempfile.TemporaryDirectory() as tmp:
        s, syn = TG.base_stream(ctx, tmp)
        gang_fates.apply(ctx, s, syn, write=False)   # the build order: the successor state "led" exists before debt
        import turf
        turf.apply(ctx, s, syn, out=None)   # the build order: the turf pause states exist before debt (item 20)
        return s, debt.apply(ctx, s, R=R)


def main():
    R = json.load(open(debt.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    s, d = run(ctx, R)
    s2, d2 = run(ctx, R)
    items = s.mb.items
    check(d == d2 and sorted(items) == sorted(s2.mb.items), "two runs differ")
    print("report:", json.dumps({k: v for k, v in sorted(s.report.items()) if k.startswith("debt_")}))
    check(not [k for k in s.report if k.startswith("debt_") and k.endswith("missing")], "a record of the rules is missing")
    check(s.report.get("debt_loanshark_house") == 1, "the successor copy of the Blackshifter lines is not built")
    made = {k: v for k, v in items.items() if v.change == kmod.CHANGE_NEW and k.split("-")[0].isdigit() and 813000 <= int(k.split("-")[0]) <= 813999}   # gang_fates records are in the stream too: debt's own range
    check(not [k for k, v in made.items() if v.type_name == "DIALOGUE_LINE" and any("Darkbrow" in str(x) for x in v.values.values())
               and any(r.target.startswith("%d-" % (806000 + 2)) for r in v.refs.get("world state", []))], "a successor line names Darkbrow")
    check(made and all(813000 <= int(k.split("-")[0]) <= 813999 for k in made), "fixed sids outside 813000-813999")
    B, L = R["bank"], R["loanshark"]
    camp = made.get(d["bank"]["campaign"])
    check(camp is not None and camp.values.get("is hostile") and camp.values.get("target characters"), "recovery campaign not hostile or not aimed at characters")
    check(camp is not None and [r.target for r in camp.refs.get("faction override", [])] == [B["recovery_faction"]], "recovery campaign has no runner")
    sq = made.get(d["bank"]["squad"])
    check(sq is not None and not sq.refs.get("dialog leader") and [r.target for r in sq.refs.get("faction", [])] == [B["recovery_faction"]], "recovery squad")
    bounty = {k for k, v in made.items() if v.values.get("action name") == debt.DA_ASSIGN_BOUNTY}
    for r in B["refusals"]:
        it = items.get(r["line"])
        check(it is not None and any(x.target in bounty and x.v0 == r["bounty"] for x in it.refs.get("effects", [])), f"{r['line']} assigns no bounty")
        check(it is not None and any(x.target == camp.sid for x in it.refs.get("trigger campaign", [])), f"{r['line']} starts no recovery")
    fx = items.get(B["band_fix"]["line"])
    check(fx is not None and any(x.v0 == B["band_fix"]["to"] for x in fx.refs.get("conditions", [])), "the -15 band is not repaired")
    gives = {k: v for k, v in made.items() if v.values.get("action name") in (debt.DA_GIVE_MONEY, debt.DA_TAKE_MONEY)}
    ledger = {"give": [], "take": []}
    for k, v in made.items():
        if v.type_name != "DIALOGUE_LINE":
            continue
        check(all(str(v.values[t]).isascii() for t in v.values if t.startswith("text")), f"{k} text is not plain English")
        ch = sum(x.v0 for x in v.refs.get("change relations", []))
        if ch < 0 and v.refs.get("lines"):
            nxt = made[v.refs["lines"][0].target]
            got = [x.v0 for x in nxt.refs.get("effects", []) if gives.get(x.target) and gives[x.target].values["action name"] == debt.DA_GIVE_MONEY]
            if got:
                ledger["give"].append((got[0], -ch))
        took = [x.v0 for x in v.refs.get("effects", []) if gives.get(x.target) and gives[x.target].values["action name"] == debt.DA_TAKE_MONEY]
        if took:
            ledger["take"].append((took[0], ch))
    loans = {x["ledger"]: x for x in L["loans"]}
    check(sorted(g for g, _ in ledger["give"]) == sorted([x["give"] for x in L["loans"]] * 2), f"loans given {ledger['give']}")
    check(all(loans[n]["give"] == g for g, n in ledger["give"]), "a loan moves the ledger by the wrong step")
    check(all(n in loans and loans[n]["repay"] <= t and t > loans[n]["give"] for t, n in ledger["take"]) and len(ledger["take"]) == 20
          and all(sum(1 for t, n in ledger["take"] if n == x["ledger"] and t == x["repay"]) == 4 for x in L["loans"]),
          f"payments {ledger['take']}")
    opening = items.get(L["dealer_opening"])
    for key in ("ask", "bring"):
        ln = made[d["loanshark"][key]]
        check(opening is not None and any(x.target == ln.sid for x in opening.refs.get("lines", [])), f"dealer offers no {key}")
        check([x.target for x in ln.refs.get("world state", [])] == [L["alive"]], f"{key} needs no living lender")
    pk = items.get(L["gang_package"])
    ev = {x.target: x.v0 for x in (pk.refs.get("dialogs", []) if pk else [])}
    check(ev.get(d["loanshark"]["see"]) == debt.EV_SEE_NEUTRAL and ev.get(d["loanshark"]["talk"]) == debt.EV_PLAYER_TALK, "collectors not on the gang package")
    for key in ("see", "talk"):
        check([x.target for x in made[d["loanshark"][key]].refs.get("my faction", [])] == [L["faction"]], f"{key} not limited to the gang")
        # item 20: the collectors wait on the house's turf pause state (at 0); the bank's lines are not gated
        import turf
        pz = turf.pause_sid(L["faction"])
        check(L.get("pause_gate") and pz and [(x.target, x.v0) for x in made[d["loanshark"][key]].refs.get("world state", [])] == [(pz, 0)],
              f"{key} does not wait on the pause {pz}")
    # end-of-term messengers: triggered from every loan line after the term, locked by payments, spoken only while the debt stands
    msgs = [c for c in made.values() if c.type_name == "FACTION_CAMPAIGN" and c.refs.get("dialog announcement")]
    check(len(msgs) == 2, f"messenger campaigns {len(msgs)}")
    for c in msgs:
        check(c.values.get("is hostile") and c.values.get("target characters"), f"{c.name} not a target campaign")
        ann = made[c.refs["dialog announcement"][0].target]
        first = made[ann.refs["lines"][0].target]
        check(first.refs.get("conditions"), f"{c.name} speaks without a debt")
    bm = B["messenger"]
    for ln in bm["loans"]:
        check(any(x.target in {c.sid for c in msgs} and x.v0 >= 168 for x in items[ln].refs.get("trigger campaign", [])), f"{ln} starts no term")
    for ln in bm["payments"]:
        check(any(x.target in {c.sid for c in msgs} for x in items[ln].refs.get("lock campaign", [])), f"{ln} does not lock the messenger")
    check(sum(1 for v in made.values() if any(x.target in {c.sid for c in msgs} for x in v.refs.get("trigger campaign", []))) == 2 * len(L["loans"]),   # the lender alive and the successor copy
          "Blackshifter loans start no term")
    off = json.loads(json.dumps(R))
    off["enabled"] = False
    s3, d3 = run(ctx, off)
    check(d3 is None and not [k for k in s3.mb.items if k.split("-")[0].isdigit() and 813000 <= int(k.split("-")[0]) <= 813999], "switch off")
    print("records:", len(made), "changed:", len(items) - len(made))
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
