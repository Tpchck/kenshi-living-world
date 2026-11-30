"""Offline test of the economy-map data pieces (docs/ideas/economy-map.md 4.1, 4.4, 4.7, 4.8): finite town till, vendor cap 25 000,
income caps (escort, dice, bank notes, the 8 888 888 bounty), one house price scale, wallet floors by place, food-only fast restock.
python -I -X utf8 tools/test/test_economy_caps.py -> OK, exit code 1 on failure."""
import collections
import copy
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "build"), os.path.join(ROOT, "tools", "streams")]
sys.path.append(HERE)
import fence_cash  # noqa: E402
import fix  # noqa: E402
import fix_income  # noqa: E402
import economy  # noqa: E402
import kmm_build  # noqa: E402
import test_synergy as TS  # noqa: E402
import test_gang_fates as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def rep(s, *pre):
    return {k: v for k, v in sorted(s.report.items()) if k.startswith(pre)}


def main():
    fx = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    ctx = TS.build_ctx()
    tmp = tempfile.mkdtemp(prefix="kmm_eco_")
    s, _ = TG.base_stream(ctx, tmp)
    before = {q.sid: (q.values.get("vendor money") or 0) for q in ctx.all("SQUAD_TEMPLATE") if q.values.get("is trader")}
    fix.vendor_cash_cap(ctx, s, fx)
    fix_income.income_caps(ctx, s, fx)
    fix_income.house_price_scale(ctx, s, fx)
    print("till:", json.dumps(rep(s, "till", "vendor_cash_capped")))
    T = fx["vendor_cash_cap"]["till"]["classes"]
    check(fx["vendor_cash_cap"]["max"] == 25000, "vendor cap 25 000")
    check(s.report["till_total"] >= 100, f"till set on shops: {s.report['till_total']}")
    # every shop ends with a bounded fixed till
    over, zero = 0, 0
    legend = fence_cash.legendary_sids()   # playtest 30.11: legendary traders keep a till above the cap on purpose
    for sid, was in before.items():
        if sid in legend:
            continue
        q = s.mb.items.get(sid)
        now = q.values["vendor money"] if q is not None and "vendor money" in q.values else was
        if now > 25000:
            over += 1
        if now == 0 and fence_cash.is_shop(ctx.M[sid]) and not fence_cash.is_fence(ctx.M[sid]):
            zero += 1
    check(over == 0, f"{over} shops above the cap")
    check(zero == 0, f"{zero} ordinary shops still on the engine roll")
    check(T["village"] < T["town"] < T["capital"], "till classes ordered")
    check(s.report["till_roaming"] >= 300 and s.report["till_roaming_wild"] and s.report["till_roaming_town"], f"roaming purses set: {s.report['till_roaming']}")
    print("roaming:", {k: v for k, v in s.report.items() if k.startswith("till_roaming")})
    check(s.report["till_capital"] and s.report["till_village"] and s.report["till_town"], "every till class used")

    ic = rep(s, "income_cap", "bounty")
    print("income:", json.dumps(ic))
    check(s.report["income_cap:escort"] >= 20 and s.report["income_cap:dice_win"] >= 2 and s.report["income_cap:dice_stake"] >= 2, "caps hit escort and dice")
    check(s.report["bounty_capped"] == 1, "one bounty capped")
    M = ctx.M
    top = {"escort": 0, "dice_win": 0, "dice_stake": 0}
    for sid, l in s.mb.items.items():
        if "Escort Mission" in sid or "Gambling" in sid:
            for r in getattr(l, "refs", {}).get("effects", []):
                a = M.get(r.target)
                if a is None or a.type_name != "DIALOG_ACTION":
                    continue
                k = "escort" if "Escort" in sid else ("dice_win" if a.values.get("action name") == 9 else "dice_stake")
                if (k == "escort" and a.values.get("action name") != 9) or (k != "escort" and a.values.get("action name") not in (8, 9)):
                    continue
                top[k] = max(top[k], r.v0)
    print("max after:", top)
    check(0 < top["escort"] <= 6000 and 0 < top["dice_win"] <= 6400 and 0 < top["dice_stake"] <= 3200, f"caps hold {top}")
    l = s.mb.items.get("37-Gambling - Dice Odds and Evens.mod")
    check(l is not None and "3,200c" in l.values.get("text0", ""), "stake text follows the cap")
    check(not any(c.values.get("bounty amount", 0) > 100000 for c in s.mb.items.values() if c.type_name == "CHARACTER"), "no bounty above 100 000")
    check(not any("KMM_" in sid for sid in s.mb.items if "Escort" in sid or "Gambling" in sid), "own lines untouched")

    hp = rep(s, "house_price")
    print("house:", json.dumps(hp))
    check(sum(v for k, v in hp.items() if ":" in k and not k.startswith("house_price_default")) >= 8, "house scale rewrote mod-city factions")
    vals = {f.name: (s.mb.items[f.sid].values.get("building cost mult") if f.sid in s.mb.items and "building cost mult" in s.mb.items[f.sid].values else f.values.get("building cost mult"))
            for f in ctx.all("FACTION") if f.name in ("United Cities", "Oni", "Rusty Raiders", "Holy Nation Outlaws")}
    print("house values:", vals)
    check(vals.get("Oni") == 5.0 and vals.get("United Cities") == 20.0, "Oni 5, United Cities 20")

    # food-only restock
    food = re.compile(json.load(open(os.path.join(ROOT, "rules", "streams", "economy.json"), encoding="utf-8"))["vendor_turnover"]["food_rx"])
    check(all(food.search(n) for n in ("Bakery", "Guild Bar", "Fish shop UC", "Meat Merchant (Empire)", "Free Brewery")), "food shops match")
    check(not any(food.search(n) for n in ("Shop armor UC", "Adventure shop", "Merchant Nomads", "Shop Robotics", "Flesh Shop")), "other shops keep 24 h")

    # wallets by place on the pre-stream data
    pre = kmm_build.Ctx()
    R = json.load(open(os.path.join(ROOT, "rules", "streams", "economy.json"), encoding="utf-8"))
    R0 = copy.deepcopy(R)
    R0["money_by_role"]["place"]["enabled"] = False
    out = {}
    for name, rules in (("place", R), ("flat", R0)):
        st = kmm_build.Stream("economy", "KMM_Economy", pre)
        economy._money(pre, st, rules)
        tot = collections.Counter()
        for sid, it in st.mb.items.items():
            if it.type_name == "CHARACTER":
                tot["n"] += 1
                tot["max"] += it.values.get("money max", 0)
        out[name] = (dict(tot), rep(st, "money_place"))
    print("wallets:", json.dumps(out))
    check(out["place"][1].get("money_place:town") and out["place"][1].get("money_place:rich") is not None, "place tiers counted")
    check(out["place"][0]["max"] < out["flat"][0]["max"], "place floors lower than flat")
    print("OK" if not FAILS else f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
