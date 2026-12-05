"""Self-test of tools/modmap.py on synthetic mods: owner chain order, skipped change of a missing record, touch scan.
python -I -X utf8 tools/test/test_modmap.py -> ALL OK / FAIL (exit 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import os, sys, json, tempfile
sys.path.insert(0, os.path.join(KMM_ROOT, "tools"))
import kmod, modmap

FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


def mod(*items):
    return kmod.ModFile(items=list(items))


def it(sid, name, change=0, **vals):
    return kmod.Item(type=1, id=1, name=name, sid=sid, save_data=change, values=vals)


A = mod(it("1-A.mod", "Rec", 0, hp=1))
B = mod(it("1-A.mod", "Rec2", 1, hp=2, cost=3), it("9-B.mod", "Own", 0))
C = mod(it("1-A.mod", "Rec2", 1, cost=4), it("5-Z.mod", "Ghost", 1, x=1))   # 5-Z.mod does not exist: skipped
recs, st = modmap.analyze([("A.mod", A), ("B.mod", B), ("C.mod", C)])
r = recs["1-A.mod"]
check(r[2] == 0 and [i for i, _ in r[3]] == [1, 2], "owner A, later changes B then C in load order")
check(sorted(r[3][0][1]) == ["cost", "hp"] and r[3][1][1] == ["cost"], "fields per mod")
check(r[1] == "Rec2", "the last name wins")
check(recs["9-B.mod"][2] == 1 and "5-Z.mod" not in recs and st["skip"][2] == 1, "own record of B; a change of a missing record is skipped")
check(st["chg"][1][0] == 1 and st["chg"][2][0] == 1, "changes counted by owner mod")
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, "rules"))
    os.makedirs(os.path.join(d, "tools", "streams"))
    os.makedirs(os.path.join(d, "build", "KMM_X", "scripts"))
    json.dump({"a": ["12-Mod One.mod", "Other.mod"]}, open(os.path.join(d, "rules", "foo.json"), "w"))
    open(os.path.join(d, "tools", "streams", "bar.py"), "w").write('X = "Mod One.mod"\nY = "Xmod One.mod"\n')
    open(os.path.join(d, "build", "KMM_X", "scripts", "kmm_x.lua"), "w").write("local s = '7-Other.mod'\n")
    t = modmap.scan_touches(d, {"Mod One.mod", "Other.mod"})
    check(t["Mod One.mod"] == {"r:foo": 1, "s:bar": 1}, "touch scan: sid suffix and quoted name, no partial name")
    check(t["Other.mod"] == {"r:foo": 1, "l:kmm_x": 1}, "touch scan: Lua and rules")
print("ALL OK" if not FAILS else f"FAIL {len(FAILS)}")
sys.exit(1 if FAILS else 0)
