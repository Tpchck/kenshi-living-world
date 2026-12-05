"""Offline test of raids on a base and hunger (docs/ideas/criminal-paths.md 4 items 8-10; tools/streams/base_raids.py, fence_cash.py).
Dead campaign links are mended (every relinked campaign was unstarted and is started afterwards), the pact states are inert
(false in vanilla) and gate only territorial hostile campaigns, hunger squads carry their reserved state and stay under the biome
cap, fixed sids stay in 810000-811999 (pact offers from 811000), the fence flags only grow, two runs agree, the switch works.
python -I -X utf8 tools/test/test_base_raids.py -> OK, exit code 1 on failure."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import kmod  # noqa: E402
import base_raids  # noqa: E402
import payscript  # noqa: E402
import fix  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def main():
    R = json.load(open(base_raids.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    tmp = tempfile.mkdtemp(prefix="kmm_raids_")
    before_reach = fix.campaign_reach(base_raids.world_items(ctx))

    def run(rules):
        s, syn = TG.base_stream(ctx, tmp)
        n = set(s.mb.items)
        d = base_raids.apply(ctx, s, syn, R=rules, out=os.path.join(tmp, "b.json"))
        return s, d, {k: s.mb.items[k] for k in set(s.mb.items) - n}

    s, d, new = run(R)
    s2, d2, new2 = run(R)
    check(d == d2 and sorted(new) == sorted(new2), "two runs differ")
    rep = {k: v for k, v in sorted(s.report.items()) if k.startswith("base_raids_") and not k.startswith("base_raids_reach")}
    print("report:", json.dumps(rep))
    check(rep.get("base_raids_relinked") == len(R["relink"]["links"]), f"relinked {rep.get('base_raids_relinked')}")
    check(not [k for k in rep if k.endswith(("missing", "skipped", "already_started"))], "a link, power or region was left out")
    for x in R["relink"]["links"]:
        check(before_reach.get(x["campaign"]) is None, f"{x['campaign']} was already started")
        refs = s.mb.items.get(x["faction"])
        check(refs is not None and any(r.target == x["campaign"] for rs in refs.refs.values() for r in rs), f"{x['faction']} lists {x['campaign']}")
    made = [k for k, v in new.items() if v.change == kmod.CHANGE_NEW]
    check(made and all(810000 <= int(k.split("-")[0]) <= 811999 or 828200 <= int(k.split("-")[0]) <= 828299 or 828800 <= int(k.split("-")[0]) <= 828899 for k in made), "fixed sids outside 810000-811999 , 828200-828299 and 828800-828899")
    touched = {ctx.M[k].type_name for k in new if k not in made and k in ctx.M}
    check(touched <= {"FACTION", "FACTION_CAMPAIGN", "BIOME_GROUP", "CHARACTER", "DIALOGUE_LINE"}, f"changed record kinds {touched}")
    # the offer: one conversation per power, said by its named leaders, paid in cats, with the power's own script
    check(rep.get("base_raids_offers_enemy") == len(R["pact"]["factions"]), f"enemy offers {rep.get('base_raids_offers_enemy')}")
    O = R["pact"]["offer"]
    check(rep.get("base_raids_offers") == len(R["pact"]["factions"]) and not rep.get("base_raids_offer_no_leader"), f"offers {rep.get('base_raids_offers')}")
    for p in d["pact"]:
        check(p["price"] == O["terms"][p["key"]]["price"] and p["days"] == O["terms"][p["key"]]["days"] and p["script_file"] == payscript.name("pact", p["key"], p["price"]), f"pact row {p['key']}")
        check(p["tiers"][0] == [p["price"], p["price"]] and all(b[1] == round(b[0] * O["band_share"]) for b in p["tiers"][1:]) and len(p["tiers"]) > 1, f"pact bands {p['key']}")
        check(all(os.path.exists(os.path.join(payscript.DIR, payscript.name("pact", p["key"], c))) for _, c in p["tiers"]), f"band scripts {p['key']}")
        dlg = new[p["dialogue"]]
        check(dlg.type_name == "DIALOGUE" and 811000 <= int(p["dialogue"].split("-")[0]) <= 811999, "offer sid range")
        greet = new[dlg.refs["lines"][0].target]
        pay = new[greet.refs["lines"][0].target]
        check(any(r.target == p["script"] for r in pay.refs.get("run lua script", [])), "the paying line runs the script")
        check(pay.refs.get("effects", [{}])[0].v0 == p["price"] and len(pay.refs.get("effects", [])) == 1, "the paying line takes the price")
        check(p["leaders"] and all(any(r.target == p["dialogue"] for r in s.mb.items[x].refs.get("dialogue", [])) for x in p["leaders"]), "leaders carry the offer")
        check(os.path.exists(os.path.join(ROOT, "build", "KMM_Conductor", "scripts", "dialogue", p["script_file"])), "script file " + p["script_file"])
    check(len(d["pact"]) == len(R["pact"]["factions"]) and sum(p["campaigns"] for p in d["pact"]) <= R["pact"]["max_campaigns"], "pact")
    check(all(p["campaigns"] > 0 for p in d["pact"]), "a pact gates no campaign")
    import re as _re
    vis = _re.compile(R["pact"]["vanilla_visit_names"], _re.I)
    gated = {r.target for p in d["pact"] for k2, it in s.mb.items.items() if it.type_name == "FACTION_CAMPAIGN"
             for r in it.refs.get("world state", []) if r.target == p["state"] for _ in [k2]}
    check(not [k2 for k2, it in s.mb.items.items() if it.type_name == "FACTION_CAMPAIGN" and vis.search(it.name or "")
               and any(r.target in gated for r in it.refs.get("world state", []))], "the pact gates a vanilla tax/tribute/prayer visit")
    for p in d["pact"]:
        st = new[p["state"]]
        check(any(r.target == p["faction"] for r in st.refs.get("player ally", [])) and any(r.target == p["faction"] for r in st.refs.get("player enemy", [])), "pact state is not inert")
    # land audit: nothing wider than max_far starts a raid without an event state; our gates leave the outcome fields (chains, squads) alone
    check(rep.get("base_raids_land_raids", 0) > 0 and not rep.get("base_raids_land_wide_ungated"), "land audit")
    for k2, it in s.mb.items.items():
        if it.type_name == "FACTION_CAMPAIGN" and k2 in ctx.M:
            for cat in ("victory trigger", "loss trigger", "squads to use", "trigger player ally"):
                check(not it.refs.get(cat), f"{k2} outcome field {cat} written")
    check(not d["hunger"] and not R["hunger"].get("enabled"), "hunger robbers have one owner (living.json frontline.hunger)")
    # item 20: the shared pause reaches the runtime file and the report; switched off it is left out (the pact alone holds)
    LD = R["ladder"]
    check(d.get("ladder") == {"enabled": True, "pause_days": LD["pause_days"], "pause_min_cats": LD["pause_min_cats"]} and rep.get("base_raids_ladder_pause_days") == LD["pause_days"], "ladder pause")
    nol = json.loads(json.dumps(R))
    nol["ladder"]["enabled"] = False
    check("ladder" not in run(nol)[1], "ladder switch off")
    # item 20: vanilla paying lines of collectors run a faction pay script with the sum of their own take-money effect
    VP = R["vanilla_pay"]
    nvp = rep.get("base_raids_vanpay_lines", 0)
    check(nvp >= 20 and rep.get("base_raids_vanpay_scripts", 0) >= 5 and not rep.get("base_raids_vanpay_missing"), f"vanilla pay lines {nvp}")
    lo_, hi_ = VP["sid_base"], VP["sid_base"] + VP["max_scripts"]
    scr = {k: v for k, v in new.items() if lo_ <= int(k.split("-")[0]) < hi_}
    check(len(scr) == rep.get("base_raids_vanpay_scripts") and all(v.type == base_raids.LUA_SCRIPT_TYPE for v in scr.values()), "vanilla pay scripts")
    hit = 0
    for k, it in s.mb.items.items():
        if it.type_name != "DIALOGUE_LINE" or k not in ctx.M:
            continue
        for r in it.refs.get("run lua script", []):
            if r.target in scr:
                hit += 1
                tk = [e for e in ctx.M[k].refs.get("effects", []) if ctx.M[e.target].values.get("action name") == base_raids.DA_TAKE_MONEY]
                check(tk and str(scr[r.target].values["file"]).endswith("_%d.lua" % tk[0].v0), f"script sum of {k}")
    check(hit == nvp, f"pay script refs {hit} vs lines {nvp}")
    novp = json.loads(json.dumps(R))
    novp["vanilla_pay"]["enabled"] = False
    check(not run(novp)[0].report.get("base_raids_vanpay_lines"), "vanilla_pay switch off")
    off = json.loads(json.dumps(R))
    off["enabled"] = False
    check(run(off)[1] is None, "switch off")
    print("reach lines:", len([k for k in s.report if k.startswith("base_raids_reach")]))
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
