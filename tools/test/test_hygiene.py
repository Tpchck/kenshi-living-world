"""Gate checks of the lessons 30.11 (test hygiene, install stamp, single-instance lock, engine owner table, freeze guard, tree cleanliness).
1. Scan: no `or true` in an assert/check of a test file (a test that cannot fail); the known hits below shrink as they get fixed.
2. Each check is proven on a fake input in a temp folder (never the real rules/).
python -I -X utf8 tools/test/test_hygiene.py -> OK, exit code 1 on failure."""
import glob
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import verify_all as V  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


# Known hits (path, stripped line): fix the test, then delete the row. A new or changed hit fails.
KNOWN = {
    ("build/KMM_Conductor/_dev/test_links2.py", 'check(S.F[pf].strength == (S.F[pf].strength0 or S.F[pf].strength) or true, "игрок не затронут (нет ошибки)")'),
    ("build/KMM_Conductor/_dev/test_predators.py", 'check(e == nil or true, "slot")'),
    ("build/KMM_Conductor/_dev/test_roads.py", 'check(#SPAWNS > s6 or bus_count("courier") > 0 or true, "точка появилась")'),
    ("build/KMM_Conductor/_dev/test_roads.py", 'check(not C.waylay_ok(Aa, Bv) or true, "кулдаун засад - прежний (дирижёр)")'),
    ("build/KMM_Stock/_dev/test_rotation.py", "assert(not next(EV) or true)"),
    ("build/KMM_Tempo/_dev/test_tempo.py", "assert(KMM_Tempo.status().till.after_refresh > 0 or true)"),
}
BAN = re.compile(r"\bor\s+true\b|\bor\s+1\s*==\s*1\b|\bassert\(\s*true\s*\)")


def scan(files, root):
    hits = set()
    for f in files:
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        for ln in open(f, encoding="utf-8", errors="replace").read().splitlines():
            t = ln.strip()
            if BAN.search(t) and not t.startswith(("#", "--")) and "-- always:" not in t and "# always:" not in t:
                hits.add((rel, t))
    return hits


files = sorted(set(glob.glob(os.path.join(ROOT, "build", "*", "_dev", "test_*.py")) + glob.glob(os.path.join(ROOT, "tools", "**", "test_*.py"), recursive=True)))
files = [f for f in files if os.path.abspath(f) != os.path.abspath(__file__)]
hits = scan(files, ROOT)
check(not (hits - KNOWN), "new `or true` style assert: %s" % sorted(hits - KNOWN)[:3])
print("known `or true` hits left: %d of %d" % (len(hits & KNOWN), len(KNOWN)))

with tempfile.TemporaryDirectory(prefix="kmm_hyg_") as d:
    # scan fires on a fake test file, and the mark silences it
    fake = os.path.join(d, "test_fake.py")
    open(fake, "w", encoding="utf-8").write('check(x or true, "a")\ncheck(y or true, "b")  # always: probe\nassert(true)\n')
    got = scan([fake], d)
    check(len(got) == 2, "scan sees `or true` and assert(true), the mark silences one: %s" % got)

    # G1 owner table: a fake tree with a second writer fails, the owner passes
    lua = os.path.join(d, "build", "KMM_X", "scripts", "init")
    os.makedirs(lua)
    open(os.path.join(lua, "owner.lua"), "w").write("local n = 1\nstate:addMoney(5)\n")
    open(os.path.join(lua, "other.lua"), "w").write("-- addMoney only in a comment\nx:affectRelations(1)\n")
    tf = os.path.join(d, "owners.json")
    json.dump({"owners": {"addMoney": ["owner.lua"], "affectRelations": ["owner.lua"]}}, open(tf, "w"))
    bad = V.engine_owner_violations(d, tf)
    check(bad == ["affectRelations in build/KMM_X/scripts/init/other.lua"], "owner table: only the stranger's real call fails: %s" % bad)
    open(os.path.join(lua, "other.lua"), "a").write("m:addMoney(2)\n")
    check(len(V.engine_owner_violations(d, tf)) == 2, "owner table: a new writer of addMoney fails")
    real = V.engine_owner_violations()
    check(real == [], "the real tree passes its own owner table: %s" % real[:3])

    # D2 decode: json.decode outside the loader, and the same literal file read by two files
    open(os.path.join(lua, "a.lua"), "w").write('local s = io.open("t.json"); local v = json.decode(s)\n')
    open(os.path.join(lua, "b.lua"), "w").write('local s = read_file("t.json")\n')
    dd = V.decode_dupes(d)
    check(any("json.decode" in x for x in dd) and any("t.json" in x for x in dd), "decode guard fires: %s" % dd)

    # P1 stamp: green stamp passes, an edited script or rule breaks it, no stamp refuses
    os.makedirs(os.path.join(d, "rules"))
    os.makedirs(os.path.join(d, "logs"))
    open(os.path.join(d, "rules", "x.json"), "w").write("{}")
    sp = os.path.join(d, "logs", "verify_ok.json")
    check(V.stamp_problem(d, sp) is not None, "no stamp: install refused")
    V.write_stamp(V.tree_hash(d), sp)
    check(V.stamp_problem(d, sp) is None, "stamp of the same tree passes")
    open(os.path.join(lua, "owner.lua"), "a").write("-- edit\n")
    check(V.stamp_problem(d, sp) is not None, "edited script after verify: install refused")
    V.write_stamp(V.tree_hash(d), sp)
    open(os.path.join(d, "rules", "x.json"), "w").write('{"a":1}')
    check(V.stamp_problem(d, sp) is not None, "edited rule after verify: install refused")

    # P2 lock: a live owner blocks, a dead pid's lock is removed
    lk = os.path.join(d, "logs", ".build.lock")
    open(lk, "w").write("99999999 t\n")
    saved = os.environ.pop("KMM_LOCK_OWNER", None)
    ok, msg = V.acquire_lock(lk, alive=lambda p: True)
    check(not ok and "99999999" in msg, "second instance exits on a live lock: %s" % msg)
    ok, msg = V.acquire_lock(lk, alive=lambda p: False)
    check(ok and open(lk).read().split()[0] == str(os.getpid()), "stale lock of a dead pid is taken over")
    os.remove(lk)
    os.environ.pop("KMM_LOCK_OWNER", None)
    if saved:
        os.environ["KMM_LOCK_OWNER"] = saved

    # T2 tree snapshot: a stray .tmp in rules/ is reported
    s0 = V.tree_snapshot(d)
    open(os.path.join(d, "rules", "y.json.1234.tmp"), "w").write("x")
    diff = V.snapshot_diff(s0, V.tree_snapshot(d))
    check(len(diff) == 1 and "stray tmp file" in diff[0], "stray tmp in rules/ fails: %s" % diff)

    # D1 freeze count on fake items
    class It:
        def __init__(self, t, refs):
            self.type_name, self.refs = t, refs
    items = [It("WORLD_EVENT_STATE", {"run lua script": [1]}), It("WORLD_EVENT_STATE", {}), It("DIALOGUE_LINE", {"run lua script": [1]})]
    check(V.ws_lua_script_count(items) == 1, "freeze count counts only world states with a script ref")

lim = V.freeze_limit()
check(isinstance(lim, int) and lim > 0, "the cap is set in rules/engine_owners.json")
if FAILS:
    print("FAILED:", len(FAILS))
    sys.exit(1)
print("OK")
