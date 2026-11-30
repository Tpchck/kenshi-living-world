"""Income caps and one house price scale of KMM_Fix (docs/ideas/economy-map.md 4.7, 4.8; playtest 30.11 "no inflation for the
player"). Called from fix.build; the third-party files stay as they are, only our layer changes the values."""
import os
import re
import sys

from kmod import Ref, F32
from paths import ROOT as KMM_ROOT


def income_caps(ctx, s, rules):
    """Third-party paid lines that end the money loop at once are trimmed: Escort Mission pays up to 45 000 a success, the dice dealer up
    to 25 600 a line, the bank notes of social lives (UC) up to 10 000 a week, one character carries a bounty of 8 888 888.
    rules income_caps.lines: {name, mod_rx (on the line sid; our KMM_ lines are never touched), side give|take, cap, only_numbers}.
    Caps the DIALOG_ACTION amount (effect ref v0) and the same number written in the line text (1,600 or 1600 form).
    income_caps.bounty_max caps "bounty amount" of characters. Switch income_caps.enabled.
    Counters: income_cap:<name>, income_cap_text:<name>, bounty_capped, bounty_cap:<who>."""
    IC = rules.get("income_caps") or {}
    if not IC.get("enabled"):
        return
    M = ctx.M
    for spec in IC.get("lines", []):
        rx = re.compile(spec["mod_rx"])
        act = {"give": 9, "take": 8}[spec["side"]]
        cap = int(spec["cap"])
        only = {int(x) for x in spec.get("only_numbers", [])}
        for l in sorted(ctx.all("DIALOGUE_LINE"), key=lambda q: q.sid):
            if "-KMM_" in l.sid or not rx.search(l.sid) or (only and int(l.sid.split("-", 1)[0]) not in only):
                continue
            refs, hit = [], []
            for r in l.refs.get("effects", []):
                a = M.get(r.target)
                if a is not None and a.type_name == "DIALOG_ACTION" and a.values.get("action name") == act and r.v0 > cap:
                    hit.append(int(r.v0))
                    refs.append(Ref(r.target, cap, r.v1, r.v2))
                else:
                    refs.append(Ref(r.target, r.v0, r.v1, r.v2))
            if not hit:
                continue
            vals = {}
            for k in ("text0", "text1", "text2"):
                t = l.values.get(k)
                if not isinstance(t, str):
                    continue
                for old in hit:
                    for fm in (f"{old:,}", str(old)):
                        if fm in t:
                            t = t.replace(fm, f"{cap:,}" if "," in fm else str(cap))
                if t != l.values.get(k):
                    vals[k] = t
            kw = {"set_refs": {"effects": refs}}
            if vals:
                kw["values"] = vals
            if s.change(l.sid, **kw) is not None:
                s.report[f"income_cap:{spec['name']}"] += 1
                if vals:
                    s.report[f"income_cap_text:{spec['name']}"] += 1
    top = IC.get("bounty_max")
    if top:
        for c in sorted(ctx.all("CHARACTER"), key=lambda q: q.sid):
            was = c.values.get("bounty amount") or 0
            if was > int(top) and "-KMM_" not in c.sid:
                if s.change(c.sid, values={"bounty amount": int(top)}) is not None:
                    s.report["bounty_capped"] += 1
                    s.report[f"bounty_cap:{c.name} {was} -> {int(top)}"] = 1


def house_price_scale(ctx, s, rules):
    """One house price scale (check/open-problems-data.md 3). The price mod set 5-20 on vanilla factions and left mod factions at their
    defaults (1-2): a house cost 20 times less in a mod city. Every faction that holds a placed city gets the building cost mult of its
    class (rules house_price: classes, factions name -> class, default class); factions at 0 (free by design) stay. A city faction
    without a class takes `default` and is listed. Switch house_price.enabled.
    Counters: house_price:<class>, house_price_default:<name>."""
    HP = rules.get("house_price") or {}
    if not HP.get("enabled"):
        return
    for d in (os.path.join(KMM_ROOT, "tools", "conductor"),):
        if d not in sys.path:
            sys.path.insert(0, d)
    import gear_reach
    import conductor_data
    import synergy as SY
    ti = conductor_data.load().get("town_info", {})
    placed = gear_reach.placed_towns(ctx)
    facs = {}
    for t in sorted(ctx.all("TOWN"), key=SY._key):
        if t.sid in placed and (ti.get(t.sid) or {}).get("kind") == "city":
            for r in SY._live(t.refs.get("faction", [])):
                if r.target in ctx.M:
                    facs.setdefault(r.target, ctx.M[r.target])
    for sid, f in sorted(facs.items()):
        cur = f.values.get("building cost mult")
        if cur is None or float(cur) == 0.0:
            continue
        cls = HP["factions"].get(f.name)
        if cls is None:
            cls = HP["default"]
            s.report[f"house_price_default:{f.name}"] = 1
        want = float(HP["classes"][cls])
        if abs(float(cur) - want) > 1e-6 and s.change(sid, values={"building cost mult": F32(want)}) is not None:
            s.report[f"house_price:{cls}"] += 1
