"""Offline test for the living rows "aftermath" (E3) and "arrival" (E8) of tools/streams/living.py (rules/living.json).

Builds the in-memory context as test_synergy does, runs synergy.apply and then living.apply with a scratch copy of
rules/synergy_sids.json and a scratch copy of rules/living.json in which only these two rows are on (the other rows write
files under build/; this test writes nothing outside the temp folder). Checks:
  E3  every remnant squad ("Remnants of X (marauders|drifters)") is a copy of an own roaming squad of the boss's faction
      (the weakest one for marauders, the next for drifters, the same when there is one), never of the old faceless
      templates 1307/3950; it keeps no unique member, the faction of the boss and the boss's world state; every biome
      spawn of it is a vanilla-style homeless spawn; a faction without such a squad makes none.
  E8  every arrival dialogue is linked from the biomes of the boss's region through "arrival dialog", is a monologue with a
      line carrying the Player packages and the boss's world state, the text holds the boss's name from the data, no
      placeholder is left, a biome gets at most max_per_biome of them, and the records validate against fcs.def.
  Both: two runs give the same bytes; the arrival row has its own switch.
python -I -X utf8 tools/streams/test_living.py  -> OK, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import copy
import json
import os
import shutil
import sys
import tempfile

sys.path[:0] = [(KMM_ROOT + r"\tools"), (KMM_ROOT + r"\tools\build"), (KMM_ROOT + r"\tools\streams")]
import kmm_build  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402
import synergy  # noqa: E402
import fix  # noqa: E402
import living  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []
OLD_SRC = {"1307-gamedata.base", "3950-gamedata.base"}


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def run(ctx, rules_path):
    s = kmm_build.Stream("fix", "KMM_Fix", ctx)
    ids = [int(sid.split("-", 1)[0]) for sid in ctx.M if sid.endswith("-KMM_Fix.mod") and sid.split("-", 1)[0].isdigit()]
    s.mb.last_id = max(ids, default=0)
    fx = json.load(open(os.path.join(KMM_ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    s0 = kmm_build.Stream("fix", "KMM_Fix", ctx)
    fix.rename_auto(ctx, s0, fx["junk_unlink"].get("rename_auto") or {})
    for sid, it in s0.mb.items.items():
        if sid in ctx.M and it.name and it.name != ctx.M[sid].name:
            ctx.M[sid] = copy.copy(ctx.M[sid])
            ctx.M[sid].name = it.name
    syn = synergy.apply(ctx, s)
    saved = living.RULES
    living.RULES = rules_path
    try:
        living.apply(ctx, s, syn)
    finally:
        living.RULES = saved
    return s, s.mb.build(), syn


def main():
    reg_real = synergy.REG
    tmp = tempfile.mkdtemp(prefix="kmm_living_")
    synergy.REG = os.path.join(tmp, "synergy_sids.json")
    if os.path.exists(reg_real):
        shutil.copyfile(reg_real, synergy.REG)
    try:
        return checks(tmp, reg_real)
    finally:
        synergy.REG = reg_real
        shutil.rmtree(tmp, ignore_errors=True)


def checks(tmp, reg_real):
    R = json.load(open(living.RULES, encoding="utf-8"))
    for row in ("medicine", "rumors", "bars", "law", "road_hunters", "prices", "slavery", "bribe", "races_add", "frontline", "roads", "bridge"):
        R[row]["enabled"] = False
    check(R["aftermath"]["enabled"] and R["arrival"]["enabled"], "aftermath and arrival are on in rules/living.json")
    rp = os.path.join(tmp, "living.json")
    json.dump(R, open(rp, "w", encoding="utf-8"))

    ctx = TS.build_ctx()
    s1, m1, syn = run(ctx, rp)
    s2, m2, _ = run(ctx, rp)
    check(kmod.write(m1) == kmod.write(m2), "two runs give different output")
    print("report:", json.dumps({k: v for k, v in sorted(s1.report.items()) if k.startswith("liv_")}))
    sch = fcsdef.load(kmm_build.KENSHI)
    items = {it.sid: it for it in m1.items}
    res = lambda sid: items.get(sid) or ctx.M.get(sid)   # noqa: E731
    new = [it for it in m1.items if it.change == kmod.CHANGE_NEW]
    for it in new:
        if it.name.startswith(("Remnants of ", "KMM arrival")) or it.type_name == "DIALOGUE_LINE":
            e, _ = fcsdef.validate(it, sch, resolve=res)
            for x in e:
                check(False, "schema: " + x)
    for it in m1.items:
        for cat, refs in it.refs.items():
            for r in refs:
                if (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                    check(res(r.target) is not None, f"{it.sid} {cat} -> {r.target} missing")

    # ---- E3 ----
    wes_of, fac_of = syn["wes_of"], syn["fac_of"]
    M = ctx.M
    hb = living._homeless_biomes(living._Ctx(ctx, kmm_build.Stream("fix", "KMM_Fix", ctx), syn))
    rem = [it for it in new if it.type_name == "SQUAD_TEMPLATE" and it.name.startswith("Remnants of ")]
    check(rem, "no remnant squads")
    L = living._Ctx(ctx, kmm_build.Stream("fix", "KMM_Fix", ctx), syn)
    by_boss = {}
    for q in rem:
        by_boss.setdefault(q.name.split(" (")[0], []).append(q)
    for boss, f in sorted(fac_of.items()):
        name = "Remnants of " + synergy._clean(M[boss].name or boss)
        qs = by_boss.get(name, [])
        if not qs:
            continue
        own = living._own_squads(L, f, hb.get(f, {}))
        check(own, f"{name}: remnants made for a faction without an own roaming squad")
        for q in qs:
            kind = q.name.rsplit("(", 1)[1].rstrip(")")
            want = own[min(("marauders", "drifters").index(kind), len(own) - 1)][1]
            src = M[want]
            check(want not in OLD_SRC, f"{q.name}: source is a faceless template")
            for cat in ("leader", "squad", "squad2"):
                a = sorted((r.target, r.v0, r.v1) for r in synergy._live(q.refs.get(cat, [])))
                b = sorted((r.target, r.v0, r.v1) for r in synergy._live(src.refs.get(cat, [])))
                check(a == b, f"{q.name}: {cat} differs from {want}")
                for r in synergy._live(q.refs.get(cat, [])):
                    check(not M[r.target].values.get("unique"), f"{q.name}: unique member {r.target}")
            check([r.target for r in q.refs.get("faction", [])] == [f], f"{q.name}: faction")
            check([(r.target, r.v0) for r in q.refs.get("world state", [])] == [(wes_of[boss], 1)], f"{q.name}: world state")
            check(sum(1 for b in m1.items if b.type_name == "BIOME_GROUP" and any(r.target == q.sid for r in b.refs.get("homeless spawns", []))) > 0,
                  f"{q.name}: no biome spawn")
        k = {q.name.rsplit("(", 1)[1] for q in qs}
        check(len(qs) == 2 and k == {"marauders)", "drifters)"}, f"{name}: kinds {k}")
    # ---- T8 carrion ----
    car = [it for it in new if it.type_name == "SQUAD_TEMPLATE" and it.name.startswith("Carrion pack after ")]
    check(car, "no carrion packs")
    check(s1.report.get("liv_aftermath_carrion_squads", 0) == len(car), "carrion counter differs from the squads made")
    wes_set = set(wes_of.values())
    for q in car:
        check(not any(synergy._live(q.refs.get(c, [])) for c in ("squad", "squad2", "leader")), f"{q.name}: human member")
        check(any(synergy._live(q.refs.get(c, [])) for c in ("animals", "animals2")), f"{q.name}: no animals")
        ws = [r.target for r in q.refs.get("world state", [])]
        check(len(ws) == 1 and ws[0] in wes_set, f"{q.name}: world state is not a boss state")
        bs = [b for b in m1.items if b.type_name == "BIOME_GROUP" and any(r.target == q.sid for r in b.refs.get("homeless spawns", []))]
        check(bs, f"{q.name}: no biome spawn")
    print("T8 carrion packs:", len(car))
    check(s1.report.get("liv_aftermath_skip_no_squad", 0) >= 0, "report key")
    print("E3 bosses with remnants:", len(by_boss), "skipped no squad:", s1.report.get("liv_aftermath_skip_no_squad", 0))

    # ---- E8 ----
    arr = [it for it in new if it.type_name == "DIALOGUE" and it.name.startswith("KMM arrival: ")]
    check(arr, "no arrival dialogues")
    A = R["arrival"]
    pk = {p.sid for p in ctx.all("DIALOGUE_PACKAGE") if p.name in A["packages"] and ctx.in_game(p.sid)}
    check(len(pk) == len(A["packages"]), "Player packages not found")
    links = {}
    for it in m1.items:
        if it.type_name == "BIOME_GROUP":
            for r in it.refs.get("arrival dialog", []):
                if r.target in {d.sid for d in arr}:
                    links.setdefault(r.target, []).append(it.sid)
                    check(it.sid in {b for b in hb.get(fac_of_of(arr, r.target, wes_of, fac_of), {})}, f"{r.target} linked to a foreign biome {it.sid}")
    per_biome = {}
    for d in arr:
        check(d.values.get("monologue") is True and d.refs.get("lines"), f"{d.name}: not a monologue with a line")
        ln = res(d.refs["lines"][0].target)
        check({r.target for r in ln.refs.get("has package", [])} == pk, f"{d.name}: packages")
        wes = [r.target for r in ln.refs.get("world state", [])]
        check(len(wes) == 1 and wes[0] in wes_of.values() and [r.target for r in d.refs.get("world state", [])] == wes, f"{d.name}: world state")
        boss = next(b for b, w in wes_of.items() if w == wes[0])
        nm = synergy._clean(M[boss].name or boss)
        texts = [v for k, v in sorted(ln.values.items()) if k.startswith("text")]
        check(texts and all(nm in t for t in texts) and not any("{" in t or "}" in t for t in texts), f"{d.name}: text {texts}")
        check(links.get(d.sid), f"{d.name}: not linked to a biome")
        for b in links.get(d.sid, []):
            per_biome[b] = per_biome.get(b, 0) + 1
    check(all(n <= int(A["max_per_biome"]) for n in per_biome.values()), "max_per_biome exceeded")
    off = copy.deepcopy(R)
    off["arrival"]["enabled"] = False
    json.dump(off, open(rp, "w", encoding="utf-8"))
    s3, m3, _ = run(TS.build_ctx(), rp)
    check(not any(it.name.startswith("KMM arrival") for it in m3.items) and s3.report.get("liv_arrival_on") is None, "switch does not turn arrival off")
    print("E8 dialogues:", len(arr), "biomes:", len(per_biome))
    for d in arr[:3]:
        print("  sample:", [v for k, v in sorted(res(d.refs["lines"][0].target).values.items()) if k.startswith("text")])
    # ---- races_add ----
    RA = copy.deepcopy(R)
    for row in ("aftermath", "arrival"):
        RA[row]["enabled"] = False
    RA["races_add"]["enabled"] = True
    json.dump(RA, open(rp, "w", encoding="utf-8"))
    ctx_a = TS.build_ctx()
    sa, ma, _ = run(ctx_a, rp)
    check(sa.report.get("liv_races_add_added", 0) == len(RA["races_add"]["add"]), "races_add: not every entry added %s" % dict(sa.report))
    forb = fix.forbidden_races(ctx_a)
    for e in RA["races_add"]["add"]:
        fid = next(f.sid for f in ctx_a.all("FACTION") if f.name == e["faction"] and ctx_a.in_game(f.sid))
        check(e["race"] in ctx_a.M and ctx_a.M[e["race"]].type_name == "RACE" and e["race"] not in forb, f"races_add: bad race {e['race']}")
        base = {r.target: r.v0 for r in synergy._live(ctx_a.M[fid].refs.get("races", []))}
        check(e["race"] not in base, f"races_add: {e['race']} already in {e['faction']} before the row")
        it = next((x for x in ma.items if x.sid == fid), None)
        got = {r.target: r.v0 for r in synergy._live(it.refs.get("races", []))} if it is not None else {}
        check(got.get(e["race"]) == e["weight"], f"races_add: {e['faction']} {e['race']} weight {got.get(e['race'])}")
        check(1 <= e["weight"] <= 5, "races_add: weight out of the small range")
        tot = sum(base.values()) + sum(x["weight"] for x in RA["races_add"]["add"] if x["faction"] == e["faction"])
        check(e["weight"] / tot <= 0.05, f"races_add: share of {e['race']} in {e['faction']} above 5 %")
    sa2, ma2, _ = run(TS.build_ctx(), rp)
    check(kmod.write(ma) == kmod.write(ma2), "races_add: two runs give different output")
    off_ra = copy.deepcopy(RA)
    off_ra["races_add"]["enabled"] = False
    json.dump(off_ra, open(rp, "w", encoding="utf-8"))
    s0, _, _ = run(TS.build_ctx(), rp)
    check(s0.report.get("liv_races_add_on") is None and not s0.report.get("liv_races_add_added"), "races_add: switch does not turn the row off")
    print("races_add:", sa.report.get("liv_races_add_added"))
    road_hunters(R, rp, sch)
    law_rows(R, rp)
    print(len(FAILS) and "FAILED" or "OK")
    return 1 if FAILS else 0


def law_rows(R, rp):
    """docs/ideas/law-and-rank.md: row mob (own witness package on poor United Cities residents with no dialogue squad, none on
    thieves or squads that have one) and row rank (+1 on the police and inquisitor hand-in lines only); fixed sids, switches."""
    RL = copy.deepcopy(R)
    for row, v in RL.items():
        if isinstance(v, dict) and "enabled" in v and row not in ("mob", "rank", "bribe"):
            v["enabled"] = False
    RL["bribe"]["enabled"] = True
    json.dump(RL, open(rp, "w", encoding="utf-8"))
    ctx = TS.build_ctx()
    s, m, _ = run(ctx, rp)
    _, m2, _ = run(TS.build_ctx(), rp)
    check(kmod.write(m) == kmod.write(m2), "law_rows: two runs give different output")
    M = ctx.M
    items = {it.sid: it for it in m.items}
    rep = {k: v for k, v in s.report.items() if k.startswith(("liv_mob", "liv_rank", "liv_bribe"))}
    print("law_rows:", json.dumps(rep, sort_keys=True))
    pk = items.get("819100-KMM_Fix.mod")
    check(pk is not None and pk.type_name == "DIALOGUE_PACKAGE", "mob: package 819100 missing")
    check(pk is not None and [(r.target, r.v0) for r in pk.refs["dialogs"]] == [(RL["mob"]["dialogue"], 43)], "mob: package holds not only the thief dialogue")
    got = [it for it in m.items if it.change != kmod.CHANGE_NEW and any(r.target == "819100-KMM_Fix.mod" for c in ("dialog squad", "dialog leader") for r in it.refs.get(c, []))]
    check(len(got) == rep.get("liv_mob_squads") and got, "mob: no squad got the package, or the counter differs")
    for it in got:
        q = M[it.sid]
        check(q.sid.endswith("-" + RL["mob"]["mod"]) and q.name.endswith("(malnourished)"), f"mob: {q.name} is not a poor copy of the slavers world reactions")
        check(not [r for r in q.refs.get("dialog squad", []) if r.target != "819100-KMM_Fix.mod"], f"mob: {q.name} already had a dialogue squad")
        fn = {M[r.target].name for r in q.refs.get("faction", []) if r.target in M}
        check("Shinobi Thieves" not in fn and "Thief" not in q.name, f"mob: thieves got the package: {q.name}")
    check(not [it for it in m.items if it.sid in ("1533544-__world reactions Slavers.mod", "1533550-__world reactions Slavers.mod") and it.change != kmod.CHANGE_NEW and any(r.target == "819100-KMM_Fix.mod" for r in it.refs.get("dialog squad", []))], "mob: Thieves Guild copies changed")
    act = items.get("819240-KMM_Fix.mod")
    check(act is not None and act.values.get("action name") == 35, "rank: effect record 819240 missing or not action 35")
    lines = [it for it in m.items if it.change != kmod.CHANGE_NEW and any(r.target == "819240-KMM_Fix.mod" for r in it.refs.get("effects", []))]
    check(lines and len(lines) == rep.get("liv_rank_lines"), "rank: no hand-in line changed, or the counter differs")
    pay = {k for k, i in M.items() if i.type_name == "DIALOG_ACTION" and i.values.get("action name") == 10}
    for it in lines:
        check(any(r.target in pay for r in M[it.sid].refs.get("effects", [])), f"rank: line {it.sid} holds no PAY_BOUNTY")
    check(all(r.v0 == 1 for it in lines for r in it.refs["effects"] if r.target == "819240-KMM_Fix.mod"), "rank: step is not +1")
    # W14 lower and pass
    lw = items.get("828700-KMM_Fix.mod")
    check(lw is not None and lw.values.get("action name") == 35, "rank lower: record 828700 missing or not action 35")
    low = [it for it in m.items if it.change != kmod.CHANGE_NEW and any(r.target == "828700-KMM_Fix.mod" for r in it.refs.get("effects", []))]
    check(low and len(low) == rep.get("liv_rank_lowered"), "rank lower: no line changed, or the counter differs")
    bounty = {k for k, i in M.items() if i.type_name == "DIALOG_ACTION" and i.values.get("action name") == 32}
    for it in low:
        check(any(r.target in bounty for r in M[it.sid].refs.get("effects", [])), f"rank lower: line {it.sid} books no bounty")
        check([r.v0 for r in it.refs["effects"] if r.target == "828700-KMM_Fix.mod"] == [RL["rank"]["lower"]["step"]], "rank lower: step")
    pc = items.get("828701-KMM_Fix.mod")
    check(pc is not None and pc.values.get("condition name") == 10 and pc.values.get("compare by") == 1 and pc.values.get("who") == 1, "rank pass: record 828701")
    for row in RL["rank"]["pass"]["rows"]:
        it = items.get(row["dialogue"])
        check(it is not None and [(r.target, r.v0) for r in it.refs.get("conditions", [])] == [("828701-KMM_Fix.mod", row["min"])], f"rank pass: {row['dialogue']} condition")
    check(rep.get("liv_rank_pass") == len(RL["rank"]["pass"]["rows"]), "rank pass: counter")
    # L13 bribe
    B = RL["bribe"]
    pk = items.get("828600-KMM_Fix.mod")
    check(pk is not None and [(r.target, r.v0) for r in pk.refs["dialogs"]] == [("828601-KMM_Fix.mod", 9)], "bribe: package holds not only the shoo dialogue on event 9")
    dg = items.get("828601-KMM_Fix.mod")
    check(dg is not None and [r.target for r in dg.refs["lines"]] == [r.target for r in M[B["dialogue"]].refs["lines"]], "bribe: dialogue does not reuse the vanilla top line")
    check(dg is not None and 0 < float(dg.values["chance temporary"]) < 100 and dg.values["repetition limit"] > 0, "bribe: no chance or repeat limit")
    dc = {items[r.target].values["condition name"]: (items[r.target].values["tag"], r.v0) for r in dg.refs["conditions"]}
    check(dc.get(26) == (1, 0) and dc.get(36) == (-1, 1), "bribe: dialogue is not for a non-honourable speaker and the player only")
    ref = items.get(B["refusal"])
    check(ref is not None and [(r.target, r.v0) for r in ref.refs.get("conditions", [])] == [("828603-KMM_Fix.mod", 1)], "bribe: Holy refusal reply not gated to an honourable speaker")
    held = [it for it in m.items if it.change != kmod.CHANGE_NEW and any(r.target == "828600-KMM_Fix.mod" for r in it.refs.get("dialog squad", []))]
    check(held and len(held) == rep.get("liv_bribe_squads"), "bribe: no squad got the package, or the counter differs")
    for it in held:
        q = M[it.sid]
        check(q.sid in B["sids"] or (q.name in B["names"] and q.sid.endswith("-" + B["mod"])), f"bribe: {q.name} is not a listed guard squad")
        ld = M.get(q.refs["leader"][0].target) if q.refs.get("leader") else None
        al = {v for r in (ld.refs.get("personality", []) if ld else []) for k, v in M[r.target].values.items() if k.startswith("tags always") and v}
        check(1 not in al, f"bribe: {q.name} leader is always honourable")
    print("bribe/lower/pass:", {k: v for k, v in rep.items() if k.startswith(("liv_bribe", "liv_rank_low", "liv_rank_pass"))})
    off = copy.deepcopy(RL)
    off["mob"]["enabled"] = off["rank"]["enabled"] = off["bribe"]["enabled"] = False
    json.dump(off, open(rp, "w", encoding="utf-8"))
    s0, m0, _ = run(TS.build_ctx(), rp)
    check(not [k for k in s0.report if k.startswith(("liv_mob_", "liv_rank_", "liv_bribe_"))] and not any(it.sid.startswith(("819100", "819240", "8286", "8287")) for it in m0.items), "law_rows: switches do not turn the rows off")


def road_hunters(R, rp, sch):
    """docs/decisions/0013 stage 1: own road packages with arrest and cage goals, own bounty-spotted package on the leaders
    of the two road squads only, shared records untouched, tiers without overlap, switch, same bytes twice."""
    RH = copy.deepcopy(R)
    for row in ("aftermath", "arrival", "races_add"):
        RH[row]["enabled"] = False
    RH["road_hunters"]["enabled"] = True
    C = RH["road_hunters"]
    json.dump(RH, open(rp, "w", encoding="utf-8"))
    ctx = TS.build_ctx()
    base_view = {sid: copy.deepcopy(ctx.M[sid]) for sid in C["squads"]}
    s, m, _ = run(ctx, rp)
    _, m2, _ = run(TS.build_ctx(), rp)
    check(kmod.write(m) == kmod.write(m2), "road_hunters: two runs give different output")
    items = {it.sid: it for it in m.items}
    res = lambda sid: items.get(sid) or ctx.M.get(sid)   # noqa: E731
    new = [it for it in m.items if it.change == kmod.CHANGE_NEW]
    pks = {it.sid: it for it in new if it.type_name == "AI_PACKAGE" and it.name.startswith(C["package_prefix"])}
    dpk = [it for it in new if it.type_name == "DIALOGUE_PACKAGE" and it.name == C["dialogue"]["package_name"]]
    check(pks and len(dpk) == 1, "road_hunters: records missing")
    if not (pks and dpk):
        return
    for it in list(pks.values()) + dpk:
        for x in fcsdef.validate(it, sch, resolve=res)[0]:
            check(False, "road_hunters schema: " + x)
    for p in pks.values():
        for cat, goals in C["goals"].items():
            have = {r.target for r in synergy._live(p.refs.get(cat, []))}
            check({g[0] for g in goals} <= have, f"road_hunters: {p.name} {cat} lacks a goal")
            w = {r.target: r.v2 for r in synergy._live(p.refs.get(cat, []))}
            check(w["2791-gamedata.base"] < w["1531905-rebirth.mod"], f"road_hunters: {p.name} {cat} bed outranks the cage")
    for q in C["squads"]:
        view = {q: copy.deepcopy(base_view[q])}
        kmod.apply(view, kmod.ModFile(items=[copy.deepcopy(items[q])]))
        before = synergy._live(base_view[q].refs.get("AI packages", []))
        after = synergy._live(view[q].refs.get("AI packages", []))
        check(sorted(r.v0 for r in before) == sorted(r.v0 for r in after), f"road_hunters: {q} priorities changed")
        for r in after:
            sig = res(r.target).values.get("signal func", 0)
            check((r.target in pks) == (sig in C["road_signals"]), f"road_hunters: {q} package {r.target} signal {sig}")
        check(any(r.target in pks for r in after), f"road_hunters: {q} has no own package")
        check([r.target for r in items[q].refs.get("dialog leader", [])] == [dpk[0].sid], f"road_hunters: {q} dialogue package")
    ours = [it for it in new if C["sid_base"] <= int(it.sid.split("-")[0]) < C["sid_base"] + 1000]
    check(set(pks) | {dpk[0].sid} <= {it.sid for it in ours} and len({it.sid for it in ours}) == len(ours), "road_hunters: fixed sids")
    check(not any(k.startswith(("liv:pkg:hunt", "liv:dlg:hunt", "liv:act:hunt")) for k in synergy._Reg("KMM_Fix.mod").sids),
          "road_hunters: a record took a registry number")
    check(not any("12587-gamedata.base" in {r.target for v in p.refs.values() for r in v} for p in pks.values()),
          "road_hunters: hunt task present")
    own = set(pks) | {dpk[0].sid}
    holders = {it.sid for it in m.items if any(r.target in own for v in it.refs.values() for r in v)}
    check(holders == set(C["squads"]), f"road_hunters: own records held by {holders}")
    shared = {r.target for q in C["squads"] for r in synergy._live(base_view[q].refs.get("AI packages", []))}
    edited = {it.sid for it in m.items if it.change != kmod.CHANGE_NEW}
    check(not shared & edited, "road_hunters: a shared package was edited")
    tiers = C["dialogue"]["tiers"]
    dl = dpk[0].refs.get("dialogs", [])
    check(len(dl) == len(tiers) and all(r.v0 == living.EV_BOUNTY_SPOTTED for r in dl), "road_hunters: events")
    for t, r in zip(tiers, dl):
        d = res(r.target)
        check(d.values["target is type"] == 0 and d.values["chance permanent"] == t["chance_permanent"]
              and d.values["repetition limit"] > 0 and not d.values["one at a time"], f"road_hunters: {d.name} limits")
        bounds = {(res(c.target).values["compare by"], c.v0) for c in d.refs["conditions"]
                  if res(c.target).values["condition name"] == living.DC_BOUNTY_AMOUNT_ACTUAL}
        want = {(living.CE_MORE_THAN, t["over"])} | ({(living.CE_LESS_THAN, t["under"])} if t.get("under") else set())
        check(bounds == want, f"road_hunters: {d.name} bounds {bounds}")
        who = {(res(c.target).values["condition name"], res(c.target).values["who"], c.v0) for c in d.refs["conditions"]}
        check({(living.DC_IS_ALLY, 1, 0), (living.DC_IS_IMPRISONED, 1, 0), (living.DC_IN_A_NON_PLAYER_TOWN, 0, 0),
               (living.DC_HAS_AI_CONTRACT, 0, 0)} <= who, f"road_hunters: {d.name} may arrest an ally, a prisoner, in town or when hired")
        ln = res(d.refs["lines"][0].target)
        eff = {res(e.target).values["action name"] for e in ln.refs["effects"]}
        want = {living.DA_ARREST_TARGET} | ({living.DA_ATTACK_CHASE_FOREVER} if t["chase"] else set())
        check(eff == want, f"road_hunters: {d.name} effects {eff}")
    cover = [(t["over"], t.get("under", 10 ** 9)) for t in tiers]
    check(all(sum(a < v < b for a, b in cover) == 1 for v in (1, 3999, 4000, 25000, 25001, 100000)),
          "road_hunters: tiers overlap or leave a gap")
    off = copy.deepcopy(RH)
    off["road_hunters"]["enabled"] = False
    json.dump(off, open(rp, "w", encoding="utf-8"))
    s0, m0, _ = run(TS.build_ctx(), rp)
    check(s0.report.get("liv_road_hunters_on") is None and not any(it.name.startswith("KMM road hunters") for it in m0.items),
          "road_hunters: switch does not turn the row off")
    print("road_hunters:", json.dumps({k: v for k, v in sorted(s.report.items()) if k.startswith("liv_road_hunters")}))


def fac_of_of(arr, dsid, wes_of, fac_of):
    d = next(x for x in arr if x.sid == dsid)
    w = d.refs["world state"][0].target
    boss = next(b for b, x in wes_of.items() if x == w)
    return fac_of[boss]


if __name__ == "__main__":
    sys.exit(main())
