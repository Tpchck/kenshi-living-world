"""session_report: combat signs (ADR 0008) on temporary folders: constants by load order, plugin ini, people of a save.
python -I -X utf8 tools/test/test_combat_report.py -> ALL OK"""
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402
import session_report as S  # noqa: E402


def mod(path, items):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kmod.write(kmod.ModFile(kmod.FILE_MOD17, kmod.Header(author="t", description="t"), 0, items), path)


def item(tname, sid, values=None, instances=None, name="x"):
    it = kmod.Item(kmod.type_code(tname), 0, name, sid, kmod.CHANGE_NEW, dict(values or {}))
    it.instances = instances or []
    return it


def test_constants_follow_the_load_order_and_the_ini():
    d = tempfile.mkdtemp(prefix="kmm_combat_")
    try:
        game, work = os.path.join(d, "game"), os.path.join(d, "work")
        assert S._combat_rules() == {} and "is off" in S.combat_constants_lines(game=game, work=work)[0]   # the layer is off (ADR 0008)
        with open(os.path.join(S.ROOT, "rules", "streams", "fix.json"), encoding="utf-8") as h:
            keys = json.load(h)["vanilla_combat"]["constants"]["values"]
        S._combat_rules = lambda: dict(keys)   # the comparison itself, as when the layer is on
        vanilla = {k: float(v) for k, v in keys.items()}
        mod(os.path.join(game, "data", "gamedata.base"), [item("CONSTANTS", "c", vanilla)])
        mod(os.path.join(work, "1", "Other.mod"), [item("CONSTANTS", "c", {"max num attack slots": 5, "carry person weight": 80.0})])
        mod(os.path.join(game, "mods", "KMM_Fix", "KMM_Fix.mod"), [item("CONSTANTS", "c", {"medkit drain 1": 20.0})])
        with open(os.path.join(game, "data", "mods.cfg"), "w", encoding="utf-8", newline="") as h:
            h.write("Other.mod\r\nKMM_Fix.mod\r\nGone.mod\r\n")
        values, read, absent = S.installed_constants(sorted(keys), game=game, work=work)
        assert values["medkit drain 1"] == (20.0, "KMM_Fix.mod"), values
        assert values["carry person weight"][1] == "Other.mod" and "Gone.mod" in absent and read == 3, (values, read, absent)
        text = "\n".join(S.combat_constants_lines(game=game, work=work))
        assert "[!] carry person weight = 80" in text and "[+] medkit drain 1 = 20" in text, text
        assert "AttackSlots not readable" in text, text
        with open(os.path.join(game, "RE_Kenshi.ini"), "w", encoding="utf-8") as h:
            json.dump({"AttackSlots": 5, "AttackSlotsOverride": True}, h)
        last = S.combat_constants_lines(game=game, work=work)[-1]
        assert "the plugin value 5 applies" in last and "the build does not change it" in last, last
    finally:
        shutil.rmtree(d, ignore_errors=True)


def person(n, faction, carrying=None, **med):
    hand = lambda p, k: {p + "TYPE": 1, p + "C": k, p + "CS": 7, p + "I": 1, p + "S": 2}  # noqa: E731
    ch = {"name": f"P{n}", "owner faction ID": faction, "carrying": carrying is not None}
    ch.update(hand("handle", n))
    ch.update(hand("carrying", carrying or 0))
    m = {"unconcious": False, "dead": False, "coma": False, "incapacitated": False, "blood": 50.0, "bleeding": 0.5,
         "flesh0": 40.0, "bandage0": 10.0, "flesh1": 100.0, "bandage1": 0.0}
    m.update(med)
    recs = [item("GAMESTATE_CHARACTER", f"{n}-c", ch), item("MEDICAL_STATE", f"{n}-m", m)]
    return recs, kmod.Instance(f"{n}-i", "t", states=[r.sid for r in recs])


def platoon(save, name, people):
    recs = [r for p in people for r in p[0]]
    recs.append(item("INSTANCE_COLLECTION", "col", instances=[p[1] for p in people]))
    mod(os.path.join(save, "platoon", name + ".platoon"), recs)


def test_save_people_are_counted():
    d = tempfile.mkdtemp(prefix="kmm_combat_save_")
    try:
        platoon(d, "Nameless_0", [person(1, S._PLAYER_OWNER)])
        platoon(d, "Rats_0", [person(2, "r", carrying=3), person(3, "r", unconcious=True),
                              person(4, "r", dead=True, unconcious=True), person(5, "r", carrying=1), person(6, "r", carrying=99)])
        sq = {"faction stringID": "r", "dead": False, "runningAwayMode": True, "target townC": 0, "platoon stringID": "Rats_0"}
        mod(os.path.join(d, "quick.save"), [
            item("PLATOON", "p1", sq),
            item("PLATOON", "p2", dict(sq, **{"runningAwayMode": False, "platoon stringID": "Rats_1"})),
            item("PLATOON", "p3", {"faction stringID": "x", "runningAwayMode": True, "platoon stringID": "Nameless_0"})])
        r = S.combat_save_scan(d)
        assert r["counts"]["chars"] == 5 and r["counts"]["unconcious"] == 1 and r["counts"]["dead"] == 1, r
        assert dict(r["carried"]) == {"own": 1, "other": 1, "unknown": 1} and r["own_carry_squads"] == {"Rats_0.platoon"}, r
        assert r["fled"] == (2, 1, 0), r["fled"]
        text = "\n".join(S.combat_save_lines(d))
        assert "P1: blood 50" in text and "bandaged parts 1 of 2" in text and "not readable" in text, text
        assert S.combat_save_scan(os.path.join(d, "none")) is None
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("ALL OK")
