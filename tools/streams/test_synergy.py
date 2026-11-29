"""Offline test for tools/streams/synergy.py (rules/synergy.json).

Builds the in-memory context (current build/KMM_*.mod applied, except KMM_Fix, which already holds the layer after a build),
runs synergy.apply on a KMM_Fix stream with a scratch copy of rules/synergy_sids.json and checks:
  every created record validates against fcs.def and every reference target exists; the world states are
  "NPC is NOT" + player involvement for a unique character; every revenge campaign is listed by its faction; the ladder
  is wired (loss trigger hours and chance of rules ladder); changed existing records stay inside the allowed fields (FACTION campaigns,
  CHARACTER faction importance raised from 0/unset, DIALOGUE_PACKAGE dialogs outside the packages diplo extends);
  caps hold; switches turn parts off; two runs give identical bytes; a different ranking (another world seed) keeps every
  registered record with its sid and name; the special leader is the victim's own successor.
  Wave 2: recognition dialogues carry the vanilla memory conditions and sit only in gang leader packages; every hunt campaign
  aims at characters, uses its own faction's squads, is gated by a "player enemy" state of that faction, is listed by it and
  is started only by a monologue of that faction ("trigger campaign"), never at random.
python -I -X utf8 tools/streams/test_synergy.py  -> OK, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import copy
import re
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

ROOT = KMM_ROOT
FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def build_ctx():
    ctx = kmm_build.Ctx()
    for _, mod in kmm_build.DATA_STREAMS:
        q = os.path.join(ROOT, "build", mod, mod + ".mod")
        if mod != "KMM_Fix" and os.path.exists(q):
            kmod.apply(ctx.M, kmod.read(q))
    ctx._reindex()
    return ctx


def run(ctx, rules=None):
    saved = synergy.RULES
    tmp = None
    if rules is not None:
        fd, tmp = tempfile.mkstemp(suffix=".json", prefix="kmm_syn_")
        os.close(fd)
        json.dump(rules, open(tmp, "w", encoding="utf-8"))
        synergy.RULES = tmp
    try:
        s = kmm_build.Stream("fix", "KMM_Fix", ctx)
        ids = [int(sid.split("-", 1)[0]) for sid in ctx.M if sid.endswith("-KMM_Fix.mod") and sid.split("-", 1)[0].isdigit()]
        s.mb.last_id = max(ids, default=0)   # records of KMM_Fix written earlier in the build are already in the context
        fx = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
        s0 = kmm_build.Stream("fix", "KMM_Fix", ctx)   # as in the fix stream: names are English before synergy
        fix.rename_auto(ctx, s0, fx["junk_unlink"].get("rename_auto") or {})
        for sid, it in s0.mb.items.items():
            if sid in ctx.M and it.name and it.name != ctx.M[sid].name:
                ctx.M[sid] = copy.copy(ctx.M[sid])
                ctx.M[sid].name = it.name
        synergy.apply(ctx, s)
        return s, s.mb.build()
    finally:
        synergy.RULES = saved
        if tmp:
            os.remove(tmp)


def main():
    reg_real = synergy.REG
    fd, synergy.REG = tempfile.mkstemp(suffix=".json", prefix="kmm_synreg_")
    os.close(fd)
    if os.path.exists(reg_real):
        shutil.copyfile(reg_real, synergy.REG)
    else:
        os.remove(synergy.REG)
    try:
        return checks()
    finally:
        if os.path.exists(synergy.REG):
            os.remove(synergy.REG)
        synergy.REG = reg_real


def wall_checks(R, ctx, new, chg, items):
    """Poster wall (stage 7): frozen file -> fixed sids, one record per poster, decoration only, shelf share by list weight."""
    import poster_wall
    pw = R["poster_wall"]
    wall = poster_wall.load()["posters"]
    base, span = pw["sid_base"], pw["sid_span"]
    rec = {it.sid: it for it in new if it.type_name == "ITEM" and base <= int(it.sid.split("-")[0]) < base + span}
    check(len(wall) == len(rec) and len(wall) >= 500, f"poster wall emits {len(rec)} of {len(wall)}")
    check([p["i"] for p in wall] == list(range(len(wall))), "poster wall indices are not 0..n-1")
    check(len({p["name"] for p in wall}) == len(wall), "poster wall names repeat")
    tiers = collections.Counter()
    for p in wall:
        it = rec.get(f"{base + p['i']}-KMM_Fix.mod")
        check(it is not None and it.name == p["name"] and it.values.get("description") == p["text"] and it.values.get("value") == 0
              and not it.refs, f"poster wall record {p['i']}")
        m = re.search(r"REWARD: c\.([\d,]+)", p["text"])
        amount = int(m.group(1).replace(",", "")) if m else -1
        check(amount > 0 and p["name"].startswith("WANTED: ") and all(synergy._plain(x) for x in p["text"].split(chr(10)) if x) and p["lists"], f"poster wall text {p['i']}")
        if p["cls"] != "real":
            check(p["char"] is None, f"anonymous poster {p['i']} names a character")
            tiers[p["cls"]] += 1
            ok = {"small": amount < 4000, "mid": 4000 <= amount <= 25000, "legend": amount > 25000}[p["cls"]]
            check(ok, f"poster {p['i']} amount {amount} outside its tier")
    check(tiers["small"] > 2 * tiers["mid"] > 0 and tiers["legend"] < tiers["mid"] / 2, f"tier mix {dict(tiers)}")
    check(len({p["char"] for p in wall if p["char"]}) == sum(1 for p in wall if p["char"]), "a character has two wall posters")
    # shelf share: every wall poster sits in a poster list with a weight in 1..100, and the new weight is about `share` of the old one
    by_list = collections.defaultdict(int)
    for it in chg:
        if it.type_name == "VENDOR_LIST":
            for r in it.refs.get("items", []):
                if r.target in rec:
                    check(1 <= r.v0 <= 100, f"poster weight {r.v0}")
                    by_list[it.sid] += r.v0
        elif it.type_name == "BUILDING":
            check(sum(1 for r in it.refs.get("limit inventory", []) if r.target in rec) == len(rec), f"{it.sid} board misses wall posters")
    check(by_list, "no wall poster in any list")
    for sid, w in by_list.items():
        old = sum(r.v0 for r in ctx.M[sid].refs.get("items", []))
        check(0.8 * pw["share"] * old <= w <= 1.2 * pw["share"] * old + len(wall), f"{sid}: wall weight {w} against list weight {old}")
    sold = {r.target for it in chg if it.type_name == "VENDOR_LIST" for r in it.refs["items"]}
    check(set(rec) <= sold, "a wall poster is on no shelf")
    # the registry is not used for them: no wall sid in the sequential range
    check(all(int(it.sid.split("-")[0]) >= base + span or int(it.sid.split("-")[0]) < base for it in new if it.sid not in rec),
          "a record of another part sits in the wall range")


def checks():
    duplicate = copy.deepcopy(json.load(open(synergy.REG, encoding="utf-8")))
    keys = sorted(duplicate["sids"])
    duplicate["sids"][keys[-1]] = duplicate["sids"][keys[0]]
    fd, reg_test = tempfile.mkstemp(suffix=".json", prefix="kmm_synreg_duplicate_")
    os.close(fd)
    reg_saved = synergy.REG
    try:
        with open(reg_test, "w", encoding="utf-8") as f:
            json.dump(duplicate, f)
        synergy.REG = reg_test
        try:
            synergy._Reg("KMM_Fix.mod")
        except ValueError as e:
            check("duplicate assignments" in str(e), "duplicate registry assignment error is unclear")
        else:
            check(False, "duplicate registry assignment accepted")
    finally:
        synergy.REG = reg_saved
        os.remove(reg_test)

    ctx = build_ctx()
    R = json.load(open(synergy.RULES, encoding="utf-8"))
    sch = fcsdef.load(kmm_build.KENSHI)
    s1, m1 = run(ctx)
    s2, m2 = run(ctx)
    b1, b2 = kmod.write(m1), kmod.write(m2)
    check(b1 == b2, "two runs give different output")
    check(dict(s1.report) == dict(s2.report), "two runs give different reports")
    items = {it.sid: it for it in m1.items}
    new = [it for it in m1.items if it.change == kmod.CHANGE_NEW]
    chg = [it for it in m1.items if it.change != kmod.CHANGE_NEW]
    res = lambda sid: items.get(sid) or ctx.M.get(sid)   # noqa: E731
    print("report:", json.dumps(dict(sorted(s1.report.items())), indent=0))

    for it in new:
        check(it.sid not in ctx.M, f"{it.sid} already exists in the context")
        e, _ = fcsdef.validate(it, sch, resolve=res)
        for x in e:
            check(False, "schema: " + x)
    for it in m1.items:
        for cat, refs in it.refs.items():
            for r in refs:
                if (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                    check(res(r.target) is not None, f"{it.sid} {cat} -> {r.target} missing")
    ids = [int(it.sid.split("-", 1)[0]) for it in new]
    check(all(i > synergy.REG_BASE and it.sid.endswith("-KMM_Fix.mod") for i, it in zip(ids, new)), "new sids outside the registry range")
    check(len(set(ids)) == len(ids), "duplicate sids")

    wes = [it for it in new if it.type_name == "WORLD_EVENT_STATE" and "NPC is NOT" in it.refs]
    hunt_wes = {it.sid: it for it in new if it.type_name == "WORLD_EVENT_STATE" and "NPC is NOT" not in it.refs
                and "asleep" not in (it.values.get("notes") or "")}
    camps = [it for it in new if it.type_name == "FACTION_CAMPAIGN"]
    revenge = [c for c in camps if c.name.startswith("KMM revenge: ")]
    ladder = [c for c in camps if c.name.startswith("KMM revenge ladder: ")]
    check(len(wes) == len(revenge) > 0, f"states {len(wes)} vs revenge campaigns {len(revenge)}")
    check(len(revenge) <= R["revenge"]["max_campaigns"], "revenge cap exceeded")
    check(len(ladder) == len(revenge), "a ladder campaign per revenge campaign")
    wes_by = {w.sid: w for w in wes}
    for w in wes:
        ref = w.refs.get("NPC is NOT", [])
        check(w.values.get("player involvement") is True and len(ref) == 1 and (ref[0].v0, ref[0].v1, ref[0].v2) == (1, 0, 0)
              and not w.refs.get("NPC is"), f"state {w.name!r} fields")
        c = ctx.M.get(ref[0].target) if ref else None
        check(c is not None and c.type_name == "CHARACTER" and c.values.get("unique") and w.name == f"{c.name} is not alive (player)",
              f"state {w.name!r} target")
    listed = {}
    for it in chg:
        if it.type_name == "FACTION":
            for r in it.refs.get("campaigns", []):
                listed.setdefault(r.target, []).append(it.sid)
    for c in revenge:
        check(len(listed.get(c.sid, [])) == 1, f"{c.name!r} listed by {len(listed.get(c.sid, []))} factions")
        ws = c.refs.get("world state", [])
        check(len(ws) == 1 and ws[0].target in wes_by and ws[0].v0 == 1, f"{c.name!r} world state")
        check(c.values.get("target characters") is True and c.values.get("territorial triggers") is True, f"{c.name!r} values")
        lt = c.refs.get("loss trigger", [])
        LD = json.load(open(synergy.RULES, encoding="utf-8"))["ladder"]
        want = (LD["loss_hours"][0], LD["loss_hours"][1], int(LD["loss_chance"]))
        check(len(lt) == 1 and (lt[0].v0, lt[0].v1, lt[0].v2) == want and items.get(lt[0].target) in ladder, f"{c.name!r} loss trigger")
        sl = c.refs.get("special leader", [])
        victim = wes_by[ws[0].target].refs["NPC is NOT"][0].target if ws and ws[0].target in wes_by else None
        succ = {r.target for r in ctx.M[victim].refs.get("unique replacement spawn", [])} if victim in ctx.M else set()
        check(len(sl) <= 1 and all(r.target in succ and ctx.M[r.target].values.get("unique") for r in sl),
              f"{c.name!r} special leader is not the victim's successor")
        check(c.refs.get("inherits from") or c.refs.get("squads to use"), f"{c.name!r} has no forces")
    for c in ladder:
        check(c.sid not in listed, f"{c.name!r} must not be listed (chain only)")
        check(c.values.get("territorial triggers") is False and c.values.get("chance per day") == 0.0, f"{c.name!r} values")
        ws = c.refs.get("world state", [])
        check(len(ws) == 1 and ws[0].target in wes_by, f"{c.name!r} world state")
    per_f = {}
    for c in revenge:
        per_f[listed[c.sid][0]] = per_f.get(listed[c.sid][0], 0) + 1
    check(all(n <= R["revenge"]["max_per_faction"] for n in per_f.values()), "per-faction cap exceeded")

    posters = [it for it in new if it.type_name == "ITEM"]
    sold = {r.target for it in chg if it.type_name == "VENDOR_LIST" for r in it.refs["items"]}
    check(posters, "no posters")
    for it in posters:
        d = it.values.get("description", "")
        check(it.name.startswith("WANTED: ") and synergy._plain(it.name) and all(synergy._plain(x) for x in d.split(chr(10)) if x)
              and "REWARD: c." in d and it.sid in sold, f"{it.name!r} poster text or shelf")
    wall_checks(R, ctx, new, chg, items)
    import arms_audit
    tier = {k: p.get("t1") for k, p in arms_audit.plan(ctx)["plan"].items()}
    relic_rs = {r.sid for r in ctx.all("RESEARCH") for cat, refs in r.refs.items() if cat.startswith("enable")
                for x in refs if tier.get(x.target) == "RELIC"}
    diplo_pk = set()
    for pks in json.load(open(os.path.join(ROOT, "rules", "streams", "diplo.json"), encoding="utf-8"))["world"]["packages"].values():
        diplo_pk.update(pks)
    hunt_packages = {it.sid for it in new if it.type_name == "DIALOGUE_PACKAGE" and (it.name or "").startswith("KMM hunt package:")}
    for it in chg:
        old_it = ctx.M[it.sid]
        if it.type_name == "FACTION":
            check(not it.values and set(it.refs) == {"campaigns"}, f"{it.sid} faction delta outside campaigns")
        elif it.type_name == "CHARACTER":
            cur = old_it.values.get("faction importance")
            check(set(it.values) <= {"faction importance"} and set(it.refs) <= {"blueprints"} and (it.values or it.refs),
                  f"{it.sid} character delta outside importance/blueprints")
            if it.values:
                check(float(it.values["faction importance"]) == R["importance"]["value"] and (cur is None or float(cur) == 0.0),
                      f"{it.sid} importance delta")
            if it.refs:
                bp = it.refs["blueprints"]
                check(not [r for r in old_it.refs.get("blueprints", []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
                      and 0 < len(bp) <= R["loot"]["max_per_boss"]
                      and all(ctx.M[r.target].type_name == "RESEARCH" and ctx.M[r.target].values.get("blueprint only")
                              and r.target not in relic_rs for r in bp), f"{it.sid} blueprint loot")
        elif it.type_name == "DIALOGUE_PACKAGE":
            check(not it.values and set(it.refs) == {"dialogs"} and it.sid not in diplo_pk, f"{it.sid} package delta")
            n = len([r for r in it.refs["dialogs"] if (items.get(r.target).name or "").startswith("KMM react")])
            check(n <= R["reactions"]["max_dialogs_per_package"], f"{it.sid} package cap")
        elif it.type_name == "SQUAD_TEMPLATE":
            check(not it.values and set(it.refs) == {"dialog leader"}
                  and all(r.target in hunt_packages for r in it.refs["dialog leader"]), f"{it.sid} hunt package attachment")
        elif it.type_name == "VENDOR_LIST":
            check(not it.values and set(it.refs) == {"items"} and (old_it.name or "").lower().startswith("wanted posters")
                  and all(items.get(r.target) in posters for r in it.refs["items"]), f"{it.sid} poster list delta")
        elif it.type_name == "BUILDING":
            check(not it.values and set(it.refs) == {"limit inventory"} and all(items.get(r.target) in posters for r in it.refs["limit inventory"]),
                  f"{it.sid} board delta")
        else:
            check(False, f"{it.sid} unexpected changed type {it.type_name}")
    check(any(i.type_name == "CHARACTER" and i.values for i in chg), "no importance changes")
    check(any(i.type_name == "CHARACTER" and i.refs.get("blueprints") for i in chg), "no blueprint loot")
    check(any(i.type_name == "DIALOGUE" and i.name.startswith("KMM react hostile") for i in new), "no hostile reactions")
    check(any(i.type_name == "DIALOGUE" and i.name.startswith("KMM react grateful") for i in new), "no grateful reactions")
    attached = {r.target for it in chg if it.type_name == "DIALOGUE_PACKAGE" for r in it.refs["dialogs"]}
    for d in (i for i in new if i.type_name == "DIALOGUE" and i.name.startswith("KMM react")):
        check(len(d.refs.get("world state", [])) == 1 and d.refs["world state"][0].target in wes_by
              and (d.refs.get("my faction") or d.sid not in attached)
              and d.values.get("monologue") is True and d.refs.get("lines") and d.refs.get("conditions"), f"{d.name!r} gating")

    # wave 2: recognition and hunts
    recog = [i for i in new if i.type_name == "DIALOGUE" and i.name.startswith("KMM recognition")]
    check(len(recog) == 4, f"recognition dialogues: {len(recog)}")
    for d in recog:
        cn = {(items[r.target].values.get("condition name"), items[r.target].values.get("who"), r.v0) for r in d.refs.get("conditions", [])}
        want = (synergy.DC_MET_TARGET_BEFORE, synergy.T_ME, 1) if " met" in d.name else (synergy.DC_I_HATE_THIS_GUY, synergy.T_TARGET, 1)
        check(want in cn and (synergy.DC_IS_PLAYER, synergy.T_TARGET, 1) in cn and d.values.get("monologue") is True and d.refs.get("lines"),
              f"{d.name!r} conditions")
    rec_pk = {it.sid for it in chg if it.type_name == "DIALOGUE_PACKAGE" and any(items.get(r.target) in recog for r in it.refs["dialogs"])}
    check(rec_pk, "recognition reaches no package")
    hunts = [c for c in camps if c.name.startswith("KMM hunt: ") and "asleep" not in (c.values.get("notes") or "")]
    attached_any = {r.target for it in chg + new if it.type_name == "DIALOGUE_PACKAGE" for r in it.refs["dialogs"]}
    squad_changes = {it.sid: it for it in chg if it.type_name == "SQUAD_TEMPLATE"}
    check(0 < len(hunts) <= R["hunts"]["max_campaigns"], f"hunts: {len(hunts)}")
    for c in hunts:
        fl = listed.get(c.sid, [])
        check(len(fl) == 1, f"{c.name!r} listed by {len(fl)} factions")
        f = fl[0] if fl else None
        check(c.values.get("target characters") is True and c.values.get("territorial triggers") is False and c.values.get("is hostile") is True,
              f"{c.name!r} values")
        sq = c.refs.get("squads to use", [])
        check(sq and len(sq) <= R["hunts"]["max_squads"] and all(any(r.target == f for r in ctx.M[q.target].refs.get("faction", [])) for q in sq),
              f"{c.name!r} squads not of its faction")
        ws = c.refs.get("world state", [])
        w = (items.get(ws[0].target) or ctx.M.get(ws[0].target)) if len(ws) == 1 else None
        check(w is not None and ws[0].v0 == 1 and [(r.target, r.v0) for r in w.refs.get("player enemy", [])] == [(f, 1)], f"{c.name!r} gate")
        lt = c.refs.get("loss trigger", [])
        check(len(lt) == 1 and lt[0].target == c.sid, f"{c.name!r} repeat")
        check(float(c.values.get("chance per day")) == 0.0, f"{c.name!r} must not pretend a random start")
        trig = [d for d in new if d.type_name == "DIALOGUE" and d.name == "KMM hunt trigger: " + c.name[len("KMM hunt: "):]]
        tl = [items.get(r.target) for d in trig for r in d.refs.get("lines", [])]
        check(len(trig) == 1 and [r.target for r in trig[0].refs.get("my faction", [])] == [f] and tl and tl[0] is not None
              and [r.target for r in tl[0].refs.get("trigger campaign", [])] == [c.sid] and trig[0].sid in attached_any,
              f"{c.name!r} has no encounter that starts it")
        if len(trig) == 1:
            dedicated = {p.sid for p in new if p.type_name == "DIALOGUE_PACKAGE"
                         and any(r.target == trig[0].sid for r in p.refs.get("dialogs", []))}
            if dedicated:
                check(any(any(r.target in dedicated for r in squad_changes.get(q.target, p_).refs.get("dialog leader", []))
                          for q in sq for p_ in [ctx.M[q.target]]),
                      f"{c.name!r} dedicated hunt package is not on its squads")
    check(all(any(c.refs["world state"][0].target == w for c in hunts) for w in hunt_wes), "orphan hunt state")
    # wave 2: revenge reaches a player with no base: the hostile line of the victim's faction triggers his revenge campaign
    rev_by_wes = {c.refs["world state"][0].target: c.sid for c in revenge}
    trig = 0
    for d in (i for i in new if i.type_name == "DIALOGUE" and i.name.startswith("KMM react hostile")):
        ln = items.get(d.refs["lines"][0].target)
        tc = ln.refs.get("trigger campaign", []) if ln is not None else []
        want = rev_by_wes.get(d.refs["world state"][0].target)
        if R["reactions"].get("revenge_trigger", {}).get("enabled") and want:
            check([r.target for r in tc] == [want], f"{d.name!r} does not trigger its revenge")
            trig += bool(tc)
    check(trig > 0, "no revenge trigger lines")

    # another world seed ranks the bosses differently: the registry keeps every record of the first build
    other = copy.deepcopy(R)
    other["revenge"]["max_per_faction"] = 1
    other["revenge"]["max_campaigns"] = 5
    _, m3 = run(ctx, other)
    got = {it.sid: (it.type_name, it.name) for it in m3.items if it.change == kmod.CHANGE_NEW}
    lost = [it.name for it in new if got.get(it.sid) != (it.type_name, it.name)]
    check(not lost, f"registered records lost or renamed under another ranking: {lost[:5]}")

    # switches: each part off on its own
    off = copy.deepcopy(R)
    off["revenge"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if (i.type_name == "WORLD_EVENT_STATE" and "NPC is NOT" in i.refs) or (i.name or "").startswith("KMM revenge")],
          "revenge off still creates states/campaigns")
    react = lambda mm: [i for i in mm.items if i.type_name == "DIALOGUE" and (i.name or "").startswith("KMM react")]   # noqa: E731
    check(not react(m), "revenge off still writes reactions")
    off = copy.deepcopy(R)
    off["importance"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if i.type_name == "CHARACTER" and i.values], "importance off still changes importance")
    off = copy.deepcopy(R)
    off["reactions"]["enabled"] = False
    _, m = run(ctx, off)
    check(not react(m), "reactions off still creates dialogues")
    off = copy.deepcopy(R)
    off["recognition"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if (i.name or "").startswith("KMM recognition")], "recognition off still creates dialogues")
    off = copy.deepcopy(R)
    off["hunts"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if (i.name or "").startswith("KMM hunt")], "hunts off still creates campaigns")
    off = copy.deepcopy(R)
    off["ladder"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if (i.name or "").startswith("KMM revenge ladder")], "ladder off still creates campaigns")
    off = copy.deepcopy(R)
    off["loot"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if i.type_name == "CHARACTER" and i.refs.get("blueprints")], "loot off still adds blueprints")
    off = copy.deepcopy(R)
    off["posters"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if i.type_name in ("ITEM", "VENDOR_LIST", "BUILDING") and not i.sid.startswith("794")
               and not (i.type_name != "ITEM" and any(r.target.startswith("794") for rs in i.refs.values() for r in rs))],
          "posters off still writes posters")
    off["poster_wall"]["enabled"] = False
    _, m = run(ctx, off)
    check(not [i for i in m.items if i.type_name in ("ITEM", "VENDOR_LIST", "BUILDING")], "poster wall off still writes posters")
    off = copy.deepcopy(R)
    off["enabled"] = False
    _, m = run(ctx, off)
    check(not m.items, "disabled synergy still writes records")

    # T-010 review: revenge.json is not written when write is False
    rev_tmp = tempfile.mktemp(suffix=".json", prefix="kmm_rev_")
    old_out = synergy.REVENGE_OUT
    try:
        synergy.REVENGE_OUT = rev_tmp
        s_test = kmm_build.Stream("fix", "KMM_Fix", ctx)
        synergy.apply(ctx, s_test, write=False)
        check(not os.path.exists(rev_tmp), "revenge.json written on dry run (write=False)")
        synergy.apply(ctx, s_test, write=True)
        check(os.path.exists(rev_tmp), "revenge.json not written when write=True")
    finally:
        synergy.REVENGE_OUT = old_out
        if os.path.exists(rev_tmp):
            os.remove(rev_tmp)

    if FAILS:
        print(f"test_synergy: {len(FAILS)} failures")
        return 1
    print(f"test_synergy: OK ({len(wes)} states, {len(revenge)} revenge, {len(ladder)} ladder, {len(hunts)} hunts, "
          f"{len(rec_pk)} recognition packages, {len(chg)} changed records)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
