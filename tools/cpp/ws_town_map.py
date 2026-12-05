"""Offline map "town -> which world states (WORLD_EVENT_STATE) switch on its town override" for KMM_Native.

Reads ONLY vanilla data\\*.base/.mod (VANILLA in tools/build/ctx.py) and the base mods from mods.cfg
(tools/build/out/final_lo.json -> "base"); does not take the WH layer or KMM_*. Writes nothing except rules/ws_town_map.json.

Kenshi model (fcs.def, [TOWN]): a base town T has "override town" links -> replacement towns O.
O has a "world state" (WORLD_EVENT_STATE, v0: 1 = the state must be true, 0 = false; conditions are joined by AND)
and a "faction" (the new owner). If the conditions of O hold, the town is resettled as O. O may have its own "override town" (a chain).
To change the owner of town T to faction F, the conductor finds an override O with faction == F and calls
KMM_Native.ws_set(sid, want) for each world state in O.world_states (sid is taken from here, the stringID field of the record).

python -I -X utf8 tools/cpp/ws_town_map.py [--out path]
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import sys

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
import kmod  # noqa: E402
import ctx  # noqa: E402

OUT_DEFAULT = os.path.join(ROOT, "rules", "ws_town_map.json")
MAX_CHAIN = 8   # guard against override -> override cycles


def nm(M, sid):
    it = M.get(sid)
    return it.name if it is not None else None


def main():
    out_path = OUT_DEFAULT
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    lo, van, base, _wh = ctx.load(with_wh=False)
    bad = [(n, e) for n, m, e in van + base if m is None]
    M = {}
    for _n, m, _e in van + base:
        if m is not None:
            kmod.apply(M, m)

    def ws_refs(it):
        return [{"sid": r.target, "name": nm(M, r.target), "want": int(r.v0)} for r in it.refs.get("world state", [])
                if r.target in M and M[r.target].type_name == "WORLD_EVENT_STATE"]

    def fac(it):
        r = it.refs.get("faction", [])
        return (r[0].target, nm(M, r[0].target)) if r else (None, None)

    def overrides_of(t, seen, depth, path_states):
        """All override towns under t (depth first), with the accumulated conditions of the chain."""
        res = []
        if depth >= MAX_CHAIN:
            return res
        for r in t.refs.get("override town", []):
            o = M.get(r.target)
            if o is None or o.type_name != "TOWN" or o.sid in seen:
                continue
            fsid, fname = fac(o)
            own = ws_refs(o)
            res.append({
                "town": o.sid, "name": o.name, "faction": fsid, "faction_name": fname,
                "depth": depth,
                "world_states": own,                       # AND conditions of the override itself
                "chain_states": path_states,               # conditions of the overrides above it in the chain (if depth > 0)
            })
            res.extend(overrides_of(o, seen | {o.sid}, depth + 1, path_states + own))
        return res

    # override towns (referenced as a replacement) are not "base" towns themselves
    referenced = {r.target for t in M.values() if t.type_name == "TOWN" for r in t.refs.get("override town", [])}
    towns = {}
    for t in M.values():
        if t.type_name != "TOWN" or not t.refs.get("override town") or t.sid in referenced:
            continue
        fsid, fname = fac(t)
        ovs = overrides_of(t, {t.sid}, 0, [])
        if ovs:
            towns[t.sid] = {"name": t.name, "faction": fsid, "faction_name": fname, "overrides": ovs}

    by_state = collections.defaultdict(lambda: {"name": None, "uses": []})
    for tsid, t in towns.items():
        for o in t["overrides"]:
            for w in o["world_states"]:
                e = by_state[w["sid"]]
                e["name"] = w["name"]
                e["uses"].append({"base_town": tsid, "base_name": t["name"], "override_town": o["town"], "override_name": o["name"],
                                  "want": w["want"], "new_owner": o["faction"], "new_owner_name": o["faction_name"],
                                  "other_states": [x["sid"] for x in o["world_states"] if x["sid"] != w["sid"]]})

    states = {}
    for sid in by_state:
        it = M[sid]
        states[sid] = {"name": it.name,
                       "player_involvement": bool(it.values.get("player involvement", False)),
                       "npc_is": [{"sid": r.target, "name": nm(M, r.target), "state": int(r.v0)} for r in it.refs.get("NPC is", [])],
                       "npc_is_not": [{"sid": r.target, "name": nm(M, r.target), "state": int(r.v0)} for r in it.refs.get("NPC is NOT", [])],
                       "town_okay": [{"sid": r.target, "name": nm(M, r.target), "okay": int(r.v0)} for r in it.refs.get("town okay", [])],
                       "player_ally": [r.target for r in it.refs.get("player ally", [])],
                       "player_enemy": [r.target for r in it.refs.get("player enemy", [])]}

    rep = {
        "_doc": "Generated by tools/cpp/ws_town_map.py (vanilla + base from mods.cfg, read only). towns[base_town_sid].overrides[*].world_states "
                "= AND conditions (want 1 = the state must be true, 0 = false). by_state[ws_sid].uses = which towns the state switches on. "
                "states[ws_sid] = what the state checks (NPC alive/dead/captive, town intact). sid = stringID of the gamedata record = the KMM_Native.ws_set key.",
        "meta": {"mods_read": len([1 for _n, m, _e in van + base if m is not None]), "read_failures": [f"{n}: {e}" for n, e in bad[:20]],
                 "base_towns_with_overrides": len(towns), "overrides_total": sum(len(t["overrides"]) for t in towns.values()),
                 "world_states_used": len(by_state)},
        "towns": towns,
        "by_state": by_state,
        "states": states,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(json.dumps(rep["meta"], ensure_ascii=False))
    print("->", out_path, os.path.getsize(out_path), "bytes")


if __name__ == "__main__":
    main()
