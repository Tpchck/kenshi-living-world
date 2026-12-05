"""The world chronicle out of the player's sight and the check of what is installed (session_report.world_unseen / install_signs), without the game and without saves:
saves and scans are substituted, the chronicle and debug.log are given as strings.
python -I -X utf8 tools/test/test_session_unseen.py -> ALL OK / FAIL (exit code 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import sys

sys.path.insert(0, (KMM_ROOT + r"\tools"))
import session_report as S  # noqa: E402

FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


CHR = [
    "6.42\t1\traid\t\t\tRed Sabres\tSwamp Ninjas\t\tapplied\tRed Sabres raided Swamp Ninjas.",
    "6.42\t2\traid\t\t\tRed Sabres\tSwamp Ninjas\t\tapplied\tRed Sabres raided Swamp Ninjas.",
    "6.50\t3\tfate_death\tx\tSlave Farm\tSlave Traders\t\t\tFenmak\tdead\tBig Al was killed in battle.",
    "6.60\t4\tsettlement_founded\tx\tHideout\tNomads\t\t\t\tapplied\tNomads raised a settlement.",
    "6.70\t5\tplayer_raid\t\t\tNameless\tShark\t\t\tapplied\tThe Nameless fought a shark.",
]
S._CACHE.clear()
S._CACHE[("chronicle.log", None)] = (CHR, "ts")
S._session_saves = lambda t0, save_root=None: []
out = "\n".join(S.world_unseen(None))
check("no saves for the session" in out and "chronicle (5 events, days 6..7)" in out and "raids 2" in out
      and "Red Sabres>Swamp Ninjas 2" in out and "settlements founded 1" in out and "with the player (not counted) 1" in out,
      "chronicle without saves: the chronicle is counted, the player separately")

# check: a relic in a bar is a contradiction, the gate squad and remains are found, a lost squad with a reason is found
S._CACHE[("unseen", None, None)] = {"chr": S._chronicle_unseen(None), "saves": [], "diff": None, "same": None}
S._session_saves = lambda t0, save_root=None: [(0, "A", "A")]
S._remnant_bosses = lambda: ["Big Al", "Shade"]
scan = {"save": "A", "squads": 10, "named": 10, "gate_towns": ["Flats Lagoon"], "start_town": "Flats Lagoon",
        "gates": [("KMM_1", "KMM Gate Hunter Gate Mercenaries", "Flats Lagoon")], "remnants": [("T_5", "Shade", "marauders")],
        "bar_squads": S.collections.Counter({"Flats Lagoon": 3}), "bar_over": [], "have_world_ref": True}
S._install_scan = lambda d: scan
dbg = ["2026-11-27 07:00:00 [KMM_Traces] native lost ext:herd key G_0: not in faction lists 3 times - slot freed (age 1.0 days, faction lists hold 5 squads, 0 loaded with template 1-x: destroyed)",
       "2026-11-27 07:01:00 [KMM_Self] shelter walk: K_0 d0 900 -> 400 to Town after 90 s, package P",
       "2026-11-27 07:02:00 [KMM_Self] regroup: K_0 5-x back on its feet 3/3 after 80 s (ran a at 1/3 down), package a -> b"]
st = {l: s for s, l, _ in S.install_signs(None, dbg)}
txt = "\n".join(st)
check(all(v == "found" for k, v in st.items() if any(w in k for w in ("live gate squad", "bars without", "remains of a fallen", "squad with a named reason", "shelter: the squad", "regroup after")))
      and "(passive)" in txt and "(random)" in txt, f"check: found on all signs with the kind mark ({sorted(st.values())})")
check(any("fighter on entering" in k and v == "missing" for k, v in st.items()), "check: the line on entering is named unmeasurable")
scan["bar_over"] = [("Flats Lagoon", "K_2", "Merchant", "Power Armor", "PA", "armour")]
scan["gates"] = []
dbg[0] = dbg[0].split(" (age")[0]
st = {l: s for s, l, _ in S.install_signs(None, dbg)}
check(any("relics/T5" in k and v == "contradicted" for k, v in st.items()) and any("without a named reason" in k and v == "contradicted" for k, v in st.items())
      and any("no gate squad in the save" in k and v == "missing" for k, v in st.items()),
      "check: a relic in a bar and a loss without a reason are a contradiction, no gate squad - no event")

print("ALL OK" if not FAILS else "FAIL %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
