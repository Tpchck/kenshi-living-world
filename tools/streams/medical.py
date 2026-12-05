"""Medical underworld, data side (docs/ideas/substances.md sections 5-6; rules/medical.json). Run by fix.build after base_raids.
Fixed sids from `sid_base` of KMM_Fix.mod; two parts:
  apothecary  the Guild town The Apothecary gets its own trader (copy of the shared Medical Goods Trader) with a list of the kits plus
              Hashish, Hemp, Cactus Tobacco and Cactus Tea, and a town culture that holds prices only (grey tier: legal in its own walls,
              the road law of other cultures is untouched)
  flesh_shop  the Twinblades Flesh Shop gets its own list: the shared one plus the four organs and Lurker Venom (black tier)
`buys illegal` of the Flesh Shop is written by economy (thieves.fences.illegal_only), the one owner of that flag.
Blocks: +0 apothecary list, +1 apothecary trader, +2 apothecary culture, +3 flesh shop list."""
import json
import os
import re

from kmod import Ref

import synergy as SY

RULES = os.path.join(SY.ROOT, "rules", "medical.json")


def apply(ctx, s, R=None):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        return
    M = ctx.M
    base = int(R["sid_base"])

    def need(sid, tname):
        q = M.get(sid)
        if q is None or q.type_name != tname:
            raise KeyError(f"medical: {sid} is not a {tname}")
        return q

    def new(tname, name, at, **kw):
        k = f"{base + at}-{s.mb.filename}"
        if k in M or k in s.mb.items:
            raise RuntimeError(f"medical: sid {k} is taken")
        return s.new(tname, name, sid=k, **kw)

    A = R["apothecary"]
    town, old = need(A["town"], "TOWN"), need(A["old_trader"], "SQUAD_TEMPLATE")
    for g in A["goods"]:
        need(g["item"], "ITEM")
    vl = new("VENDOR_LIST", A["list_name"], 0, template=need(A["list_from"], "VENDOR_LIST").sid)
    have = {r.target for r in vl.refs.get("items", [])}
    vl.refs.setdefault("items", []).extend(Ref(g["item"], g["count"], 0, 0) for g in A["goods"] if g["item"] not in have)
    tr = new("SQUAD_TEMPLATE", A["name"], 1, template=old.sid, refs={"vendors": [Ref(vl.sid, 100, 0, 0)]})
    cul = new("ITEMS_CULTURE", A["culture_name"], 2, refs={"trade prices": [Ref(g["item"], g["price"], 0, 0) for g in A["goods"]]})
    if any(r.target == old.sid for r in SY._live(town.refs.get("residents", []))):
        s.change(town.sid, del_refs={"residents": [old.sid]},
                 set_refs={"residents": [Ref(tr.sid, *A["resident_ref"])]})
        s.report["medical_apothecary_trader"] += 1
    if not SY._live(town.refs.get("trade culture", [])):
        s.add_refs(town.sid, "trade culture", [Ref(cul.sid, 0, 0, 0)])
        s.report["medical_apothecary_culture"] += 1
    s.report["medical_apothecary_goods"] += len(A["goods"])

    F = R["flesh_shop"]
    sq = need(F["squad"], "SQUAD_TEMPLATE")
    for g in F["goods"]:
        need(g["item"], "ITEM")
    fl = new("VENDOR_LIST", F["list_name"], 3, template=need(F["list_from"], "VENDOR_LIST").sid)
    have = {r.target for r in fl.refs.get("items", [])}
    goods = list(F["goods"])
    LM = F.get("limbs")   # severed limbs and flesh of mods, read from the catalog by item function: a buyer needs a base value to pay anything
    if LM:
        rx = re.compile(LM["name_rx"], re.I)
        cat = json.load(open(os.path.join(SY.ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
        picked = sorted(x["sid"] for x in cat if x["group"] in LM["groups"] and rx.search(x["name"]) and (x.get("value") or 0) >= LM["min_value"]
                        and x["sid"] in M and M[x["sid"]].type_name == "ITEM" and not any(g["item"] == x["sid"] for g in goods))
        goods += [{"item": sid, "count": LM["count"]} for sid in picked]
        s.report["medical_flesh_shop_limbs"] += len(picked)
    fl.refs.setdefault("items", []).extend(Ref(g["item"], g["count"], 0, 0) for g in goods if g["item"] not in have)
    old_lists = [r.target for r in SY._live(sq.refs.get("vendors", []))]
    s.change(sq.sid, del_refs={"vendors": old_lists}, set_refs={"vendors": [Ref(fl.sid, 100, 0, 0)]})
    s.report["medical_flesh_shop_goods"] += len(goods)
