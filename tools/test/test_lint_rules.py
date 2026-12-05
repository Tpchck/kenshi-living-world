"""Self-test of lua_lint rules engine_const, worker_event, worker_mutator (lessons 30.11, checks 3 and 5).
Each rule gets a positive sample (must be flagged) and a negative one (must pass).
python -I -X utf8 tools/test/test_lint_rules.py -> ALL OK / FAIL (exit 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import sys

sys.path.insert(0, KMM_ROOT + r"\tools\build")
import lua_lint as L  # noqa: E402

FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


events, members = L.doc_events(), L.doc_enum_members()
check(bool(events) and members is not None, f"doc lists read: {len(events)} worker events, {members and len(members)} enum members")


def consts(src):
    return [v for v in L.engine_consts("t.lua", L.tokens(src), members)]


def wev(src):
    return [v for v in L.worker_events("t.lua", L.tokens(src), src, events)]


# engine_const
check(len(consts("local x = (a == CE_LESS_THAN)")) == 1, "bare CE_LESS_THAN never defined -> flagged")
check(not consts("local CE_LESS_THAN = 7\nlocal x = (a == CE_LESS_THAN)"), "bare name defined by local -> clean")
check(not consts("N.LT = { LT_MY_CAPTOR = 5 }\nlocal v = N.LT.LT_MY_CAPTOR\nlocal w = LT_MY_CAPTOR"), "name defined as table field and read -> clean")
check(not consts('local s = "LT_STOLE_FROM_ME"'), "name inside a string -> clean")
check(len(consts("local v = Tags.LT_NO_SUCH_THING")) == 1, "member not in EnumsReference -> flagged")
check(not consts("local v = CharacterPerceptionTags_LongTerm.LT_STOLE_FROM_ME"), "member present in EnumsReference -> clean")

# worker_event
ev = "Character::_NV_hitByMeleeAttack"
check(ev in events, "sample event is in the doc list")
check(len(wev(f'Events.on("{ev}", guarded("h", function() end))')) == 1, "supported event without workerThread -> flagged")
check(not wev(f'Events.on("{ev}", guarded("h", function() end), {{ workerThread = true }})'), "supported event with workerThread -> clean")
check(not wev(f'-- main: only the player is read\nEvents.on("{ev}", guarded("h", function() end))'), "supported event with '-- main:' mark -> clean")
check(not wev('Events.on("GameWorld::charsUpdate", guarded("h", function() end))'), "main-thread event -> clean")

# worker_mutator
bad = f'Events.on("{ev}", guarded("h", function(self, a) a:addItem(1) end), {{ workerThread = true }})'
good = f'Events.on("{ev}", guarded("h", function(self, a) Q[#Q + 1] = a:toString() end), {{ workerThread = true }})'
check(any(v[2] == "worker_mutator" for v in wev(bad)), "mutator call in a workerThread handler -> flagged")
check(not any(v[2] == "worker_mutator" for v in wev(good)), "queue push in a workerThread handler -> clean")
check(not any(v[2] == "worker_mutator" for v in wev(bad.replace(", { workerThread = true }", "").replace(ev, "GameWorld::charsUpdate"))),
      "mutator in a main-thread handler -> clean")
print("ALL OK" if not FAILS else "FAIL %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
