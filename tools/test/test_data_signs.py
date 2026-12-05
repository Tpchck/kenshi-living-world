"""Offline test of tools/data_signs.py on a small save written with kmod: every row gives one line, a record is seen by sid
and by sid range, absent records are "not seen", growth compares the same characters with the earlier save of the campaign.
python -I -X utf8 tools/test/test_data_signs.py  -> OK, exit code 1 on failure."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import data_signs as D  # noqa: E402
import kmod  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def item(tname, sid, values, name="x"):
    return kmod.Item(type=kmod.type_code(tname), id=0, name=name, sid=sid, values=values)


def write(path, items):
    kmod.write(kmod.ModFile(ftype=kmod.FILE_DATA, header=None, items=items), path)


def save(root, name, attack, mtime):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "platoon"))
    plats = [("Nameless_0", D.PLAYER, "1-x.mod", 0), ("Tax_0", "f", "800001-KMM_Fix.mod", 500)]
    write(os.path.join(d, "quick.save"), [item("PLATOON", k, {"platoon stringID": k, "faction stringID": f, "squad template": t,
          "money": m, "position": kmod.Vec3((9000.0, 0.0, 9000.0)), "map area name": "The Bast"}) for k, f, t, m in plats])
    col = item("INSTANCE_COLLECTION", "c", {})
    col.instances = [kmod.Instance("i", "95766-rebirth.mod", states=["ch", "st"])]
    write(os.path.join(d, "platoon", "Nameless_0.platoon"), [col,
          item("GAMESTATE_CHARACTER", "ch", {"name": "A", "handleS": 1, "handleCS": 7, "amount0": 100, "in something": D.IN_CAGE}),
          item("STATS", "st", {"attack": attack, "defence": attack, "dodge": attack, "strength": 5.0, "toughness2": 5.0}),
          item("INVENTORY_ITEM_STATE", "it", {"base data sid": "799100-KMM_Fix.mod"})])
    os.utime(os.path.join(d, "quick.save"), (mtime, mtime))
    return d


def main():
    check(len({r[0] for r in D.ROWS}) == len(D.ROWS), "row ids repeat")
    hit = D.matcher(["5-a.mod", "10-12@KMM_Fix.mod"])
    check(hit("5-a.mod") and hit("11-KMM_Fix.mod") and not hit("13-KMM_Fix.mod") and not hit("11-a.mod"), "matcher")
    with tempfile.TemporaryDirectory() as root:
        save(root, "old", 10.0, 1000)
        new = save(root, "new", 20.0, 2000)
        out = D.report(new, [(0.0, 0.0, 100.0, "T")], root=root)
        text = "\n".join(out)
        lines = {r[0]: next((l for l in out if l.startswith(r[0] + " " + r[3])), "") for r in D.ROWS}
        for rid, line in lines.items():
            check(any(s in line for s in (": seen", ": not seen", ": cannot read (")), "no state line for " + rid)
        for rid, state in (("A02", "not seen"), ("A07 poster", "seen"), ("A08", "seen"), ("A14", "seen"), ("A06", "cannot read")):
            check(f": {state}" in lines[rid], f"{rid} expected {state}: {lines[rid]}")
        check("Error" not in text, text)
        check("growth old -> new:" in text and "combat 10.0 -> 20.0 (+10.0)" in text, "growth: " + text)
        check("data/world" not in text and "no town coordinates" in D.k_money(D.World(new), D.ROWS[[r[0] for r in D.ROWS].index("A14")][2])[1],
              "money without towns")
    print("OK" if not FAILS else f"{len(FAILS)} failures")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
