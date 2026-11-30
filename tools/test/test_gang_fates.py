"""Offline test of tools/streams/gang_fates.py (docs/decisions/0014). Builds the context as test_synergy does, runs synergy,
living (rows aftermath and bars off the files: only aftermath) and then gang_fates. Checks: fixed sids 801000-801999 and 806000-807999 of
KMM_Fix.mod, valid records, two equal runs, no state-like power; and, by reading the world state conditions as the engine
combines them (all must hold), for every gang: nothing changes while the chief rules; without a chief no campaign of the
gang can run; a vanished gang spawns nothing; a successor brings raids back; our dialogue triggers follow the same rules.
python -I -X utf8 tools/test/test_gang_fates.py  -> OK, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import collections
import copy
import json
import os
import shutil
import sys
import tempfile

sys.path[:0] = [os.path.join(KMM_ROOT, "tools"), os.path.join(KMM_ROOT, "tools", "build"), os.path.join(KMM_ROOT, "tools", "streams")]
import kmm_build  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402
import synergy  # noqa: E402
import fix  # noqa: E402
import living  # noqa: E402
import gang_fates  # noqa: E402
import test_synergy as TS  # noqa: E402

FAILS = []
LEADERLESS = ("headless", "starving", "splinter")
GONE = ("joined", "extinct", "slaughtered")


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        if len(FAILS) <= 60:
            print("FAIL:", msg)


def base_stream(ctx, tmp):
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
    # the registry is written to the test's own folder: tests borrowing this base run in parallel under verify_all, and
    # a write to rules/synergy_sids.json raced (PermissionError on the replace, a stale .tmp left in rules/)
    reg_real = synergy.REG
    if os.path.dirname(os.path.abspath(reg_real)) != os.path.abspath(tmp):
        synergy.REG = os.path.join(tmp, "synergy_sids.json")
        if os.path.exists(reg_real) and not os.path.exists(synergy.REG):
            shutil.copyfile(reg_real, synergy.REG)
    try:
        syn = synergy.apply(ctx, s)
    finally:
        synergy.REG = reg_real
    R = json.load(open(living.RULES, encoding="utf-8"))
    for row, _ in living.ROWS:
        R[row]["enabled"] = row == "aftermath"
    path = os.path.join(tmp, "living.json")
    json.dump(R, open(path, "w", encoding="utf-8"))
    saved, living.RULES = living.RULES, path
    try:
        living.apply(ctx, s, syn)
    finally:
        living.RULES = saved
    return s, syn


def snapshot(s, ctx, tname):
    sids = {i.sid for i in ctx.all(tname)} | {k for k, v in s.mb.items.items() if v.type_name == tname}
    out = {}
    for sid in sids:
        it = s.mb.resolve(sid)
        if it is not None:
            out[sid] = [(r.target, r.v0) for r in synergy._live(it.refs.get("world state", []))]
    return out


class Eval:
    """Can this list of world state conditions hold? Conditions that say nothing about this gang are taken as satisfiable."""

    def __init__(self, s, d):
        self.s, self.d = s, d

    def one(self, w, chief, flags, heirs_down):
        if w == self.d["down"]:
            return chief != "free"
        if w == self.d["free"]:
            return chief == "free"
        for k, h in enumerate(self.d["heirs"]):
            if w == h["down"]:
                return k + 1 in heirs_down
        for name in gang_fates.RESERVED:
            if w == self.d[name]:
                return name in flags
        it = self.s.mb.resolve(w)
        if it is None:
            return None
        got = []
        for cat in ("NPC is", "NPC is NOT"):
            for r in synergy._live(it.refs.get(cat, [])):
                if r.target != self.d["chief"]:
                    continue
                state = {"free": 1, "jailed": 2, "dead": 0}[chief]
                got.append((state == r.v0) if cat == "NPC is" else (state != r.v0))
        return all(got) if got else None

    def can(self, refs, chief, flags=(), heirs_down=()):
        for w, v in refs:
            x = self.one(w, chief, flags, heirs_down)
            if x is not None and x != (v == 1):
                return False
        return True


def flags_of(fate, heir=1):
    return {"headless": set(), "starving": {"starving"}, "splinter": {"splinter"}, "extinct": {"gone"},
            "slaughtered": {"gone", "slaughtered"}, "joined": {"gone", "joined"},
            "revived": {"led"} | ({"second"} if heir == 2 else set())}[fate]


def levels(s, res, data, squads1, camps1):
    """0015: states, hives, hordes."""
    count = collections.Counter(d.get("level", "gang") for d in data["gangs"].values())
    print("levels:", dict(sorted(count.items())))
    for f, G in res["others"].items():
        d = data["gangs"][f]
        if d["level"] == "state":
            check(d["leaders"], f"{d['name']}: no leader")
            for L in d["leaders"]:
                check(set(s.mb.items[L["down"]].refs) == {"NPC is NOT", "run lua script"}, f"{d['name']}: {L['name']} down state")
            check(set(s.mb.items[d["broken"]].refs) == {"player ally", "player enemy"}, f"{d['name']}: broken is not never-true")
            for c, refs in camps1.items():
                if (d["broken"], 0) in refs:
                    check(c.split("-", 1)[1].startswith("KMM_"), f"{d['name']}: a vanilla campaign {c} gated by broken")
        elif d["level"] == "hive":
            check([r.v0 for r in s.mb.items[d["dead"]].refs["NPC is"]] == [0], f"{d['name']}: dead state")
        else:
            thin = [q for q, refs in squads1.items() if (d["thin"], 0) in refs]
            swell = [q for q, refs in squads1.items() if (d["swell"], 1) in refs]
            check(d["thin_ok"] == bool(thin) and d["swell_ok"] == bool(swell), f"{d['name']}: thin {len(thin)} swell {len(swell)}")
            for q in swell:
                check(s.mb.items[q].change == kmod.CHANGE_NEW, f"{d['name']}: a vanilla squad under swell")
            print("  horde", d["name"], "thin", len(thin), "swell", len(swell))


def checks(tmp):
    R = json.load(open(gang_fates.RULES, encoding="utf-8"))
    ctx = TS.build_ctx()
    s, syn = base_stream(ctx, tmp)
    before_items = set(s.mb.items)
    squads0, camps0 = snapshot(s, ctx, "SQUAD_TEMPLATE"), snapshot(s, ctx, "FACTION_CAMPAIGN")
    out = os.path.join(tmp, "gang_fates.json")
    res = gang_fates.apply(ctx, s, syn, out=out)
    built = kmod.write(s.mb.build())
    rep = {k[len("liv_fate_"):]: v for k, v in sorted(s.report.items()) if k.startswith("liv_fate_")}
    print("report:", json.dumps(rep))
    check(res is not None, "nothing built")
    data = json.load(open(out, encoding="utf-8"))
    want = len(R["gangs"]) + sum(len(R.get(k) or []) for k in ("states", "hives", "hordes"))
    check(data["enabled"] and len(data["gangs"]) == want, f"factions in the data {len(data['gangs'])} of {want}")
    per = collections.Counter(d.get("level") for d in data["gangs"].values())
    check(dict(per) == {"gang": 29, "order": 14, "state": 5, "hive": 2, "horde": 3} and len(data["gangs"]) == 53, f"53 factions by level: {dict(per)}")
    fog = data["gangs"].get("18893-rebirth.mod") or {}
    check(fog.get("level") == "order" and fog.get("chief") == "1535146-Bounties Galore.mod", "Fogmen are an order under the Fog King")
    check(len(data["gangs"]["1088-gamedata.base"]["leaders"]) == 1 and len(data["gangs"]["1084-gamedata.base"]["leaders"]) == 7,
          "Traders Guild keeps Longen alone, Slave Traders hold seven heads")
    sp = {d["name"]: d["splinter_of"] for d in data["gangs"].values() if d.get("splinter_of")}
    check(sp.get("Flotsam Ninjas") == ["1083-gamedata.base"] and sp.get("Kral's Chosen") == ["11624-Dialogue (10).mod"] and
          sp.get("Hounds") == ["1084-gamedata.base"] and len(sp.get("Rebel Farmers", [])) == 1 and "Yabuta Outlaws" in sp, f"splinter_of {sp}")
    check(not [k for k in rep if k.endswith("_missing")] and "campaign_copy_overflow" not in rep, "a faction, leader or campaign copy was left out")

    s2, syn2 = base_stream(TS.build_ctx(), tmp)
    gang_fates.apply(s2.ctx, s2, syn2, out=os.path.join(tmp, "second.json"))
    check(built == kmod.write(s2.mb.build()), "two runs give different output")
    check(open(out, "rb").read() == open(os.path.join(tmp, "second.json"), "rb").read(), "two runs give different data")

    new = [it for sid, it in s.mb.items.items() if sid not in before_items and it.change == kmod.CHANGE_NEW]
    base, base2 = R["sid_base"], R["sid_base2"]
    for it in new:
        num = int(it.sid.split("-", 1)[0])
        check((base <= num < base + 1000 or base2 <= num < base2 + 2000) and it.sid.endswith("-KMM_Fix.mod"), f"sid out of range {it.sid}")
    sch = fcsdef.load(kmm_build.KENSHI)
    for it in new:
        for x in fcsdef.validate(it, sch, resolve=lambda t: s.mb.resolve(t))[0]:
            check(False, "schema: " + x)
        for cat, refs in it.refs.items():
            for r in refs:
                check(s.mb.resolve(r.target) is not None or r.target in ctx.late_items, f"{it.sid} {cat} -> missing {r.target}")
    scripts = [it for it in new if it.type == gang_fates.LUA_SCRIPT_TYPE]
    check(len(scripts) == 2, "two script records")
    for it in scripts:
        f = str(it.values["file"])
        check(os.path.exists(os.path.join(KMM_ROOT, "build", "KMM_Conductor", "scripts", "worldstate", f.rsplit("/", 1)[1])), "script file " + f)

    W = gang_fates.World(living._Ctx(ctx, s, syn))
    squads1, camps1 = snapshot(s, ctx, "SQUAD_TEMPLATE"), snapshot(s, ctx, "FACTION_CAMPAIGN")
    never = {living._Ctx(ctx, s, syn).faction(n) for n in R["never"]}
    table = collections.OrderedDict()
    for g in sorted(R["gangs"], key=lambda g: g["n"]):
        f, G, d = g["faction"], res["gangs"].get(g["faction"]), data["gangs"].get(g["faction"])
        if G is None or d is None:
            continue
        name = g["name"]
        check(f not in never, f"{name}: a state-like power")
        E = Eval(s, d)
        for st in gang_fates.RESERVED:
            it = s.mb.items[d[st]]
            check(set(it.refs) == {"player ally", "player enemy"}, f"{name}: state {st} is not a never-true one")
        modes = sorted(r.v0 for r in s.mb.items[d["down"]].refs["run lua script"])
        check(modes == [1, 2], f"{name}: chief down scripts {modes}")
        own_new = {G.sid(k) for k in range(gang_fates.BLOCK)} & {it.sid for it in new}
        copies = sorted(x for x in own_new if s.mb.items[x].type_name == "FACTION_CAMPAIGN")
        camps = list(G.camps) + copies
        gang_squads = [q for q, k in G.squads.items() if k != "town"] + [x for x in own_new if s.mb.items[x].type_name == "SQUAD_TEMPLATE"
                                        and G.sid(gang_fates.RIVAL) != x and G.sid(gang_fates.JOINED) != x]
        # 1. while the chief rules, nothing changes
        for q in G.squads:
            check(E.can(squads0[q], "free") == E.can(squads1[q], "free"), f"{name}: squad {q} changed under the ruling chief")
        for c in G.camps:
            check(E.can(camps0[c], "free") == E.can(camps1[c], "free"), f"{name}: campaign {c} changed under the ruling chief")
        for x in own_new:
            if s.mb.items[x].type_name in ("SQUAD_TEMPLATE", "FACTION_CAMPAIGN"):
                refs = squads1.get(x) or camps1.get(x)
                check(not E.can(refs, "free"), f"{name}: new record {x} can run under the ruling chief")
        for chief in ("dead", "jailed"):
            # 2. without a chief no campaign of the gang runs
            for fate in LEADERLESS + GONE:
                live = [c for c in camps if E.can(camps1[c], chief, flags_of(fate))]
                check(not live, f"{name}: {fate} ({chief}) can still run campaigns {[W.camps[c].name for c in live][:3]}")
            # 3. a vanished gang spawns nothing
            for fate in GONE:
                live = [q for q in gang_squads if E.can(squads1[q], chief, flags_of(fate))]
                check(not live, f"{name}: vanished ({fate}) still spawns {live[:4]}")
            # 4. a successor brings the raids back, and only his own squad stands for him
            for heir in range(1, len(d["heirs"]) + 1):
                on = flags_of("revived", heir)
                for k in range(1, len(d["heirs"]) + 1):
                    if d["heirs"][k - 1].get("named"):
                        continue   # a lieutenant of the data: his own squads stay as the data has them
                    q = G.sid(gang_fates.HEIR_SQUAD[k - 1])
                    check(E.can(squads1[q], chief, on) == (k == heir), f"{name}: successor squad {k} under heir {heir}")
                    check(not E.can(squads1[q], chief, on, heirs_down=(k,)), f"{name}: the squad of a dead successor spawns")
                for q, kind in G.squads.items():
                    if kind == "down":
                        check(not E.can(squads1[q], chief, on), f"{name}: broken squad {q} under a new chief")
                had = [c for c in G.camps if W.listers.get(c) and (E.can(camps0[c], "free") or "down" in {gang_fates.chief_need(W, kmod.Ref(w, v, 0, 0), G.chief) for w, v in camps0[c]})]
                if had:
                    check(any(E.can(camps1[c], chief, on) for c in camps), f"{name}: no raid under a new chief ({chief})")
            # 5. fates show
            for fate, slot in (("starving", gang_fates.STARVE[0]), ("splinter", gang_fates.SPLINTER[0])):
                q = G.sid(slot)
                if d[fate + "_ok"]:
                    check(E.can(squads1[q], chief, flags_of(fate)), f"{name}: no {fate} squad")
                    check(not E.can(squads1[q], chief, flags_of("headless")), f"{name}: {fate} squad while only headless")
            if d["starving_ok"]:
                for q, kind in G.squads.items():
                    if kind in ("down", "ruled"):
                        check(not E.can(squads1[q], chief, flags_of("starving")), f"{name}: {kind} squad {q} while starving")
        if d["slaughter_ok"]:
            q = G.sid(gang_fates.RIVAL)
            check((d["slaughtered"], 1) in squads1[q], f"{name}: the enemy squad is not gated")
        if d["host"]:
            q = G.sid(gang_fates.JOINED)
            check((d["joined"], 1) in squads1[q] and (data["gangs"][d["host"]]["gone"], 0) in squads1[q], f"{name}: joined squad gates")
        table[name] = (sum(1 for k in G.squads.values()), len(G.camps), len(copies), len(d["heirs"]),
                       int(d["starving_ok"]), int(d["splinter_ok"]), data["gangs"].get(d["host"], {}).get("name", "-"))
    levels(s, res, data, squads1, camps1)
    print("gang: squads, campaigns, raid copies, successors, starving, splinter, host")
    for k, v in table.items():
        print("  ", k, v)
    # dialogue: a revenge trigger for the chief himself only under a successor; every other own trigger needs the chief
    for sid, it in s.mb.items.items():
        if it.type_name != "DIALOGUE" or it.change != kmod.CHANGE_NEW:
            continue
        for lr in it.refs.get("lines", []):
            line = s.mb.items.get(lr.target)
            for t in (line.refs.get("trigger campaign", []) if line else []):
                for f, G in res["gangs"].items():
                    d = data["gangs"][f]
                    if t.target not in G.camps and not t.target.split("-")[0].isdigit():
                        continue
                    if t.target in G.camps or t.target in {G.sid(k) for k in gang_fates.CAMPS}:
                        E = Eval(s, d)
                        refs = [(r.target, r.v0) for r in it.refs.get("world state", [])]
                        for fate in LEADERLESS + GONE:
                            check(not E.can(refs, "dead", flags_of(fate)), f"{d['name']}: dialogue {it.name} triggers a raid while {fate}")
    return 0


def main():
    reg_real = synergy.REG
    tmp = tempfile.mkdtemp(prefix="kmm_fate_")
    synergy.REG = os.path.join(tmp, "synergy_sids.json")
    if os.path.exists(reg_real):
        shutil.copyfile(reg_real, synergy.REG)
    try:
        checks(tmp)
    finally:
        synergy.REG = reg_real
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK" if not FAILS else f"FAIL: {len(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
