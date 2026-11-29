"""Fronts and aftermaths by data only (rules/living.json row `frontline`; run by living.py, ADR 0011).

Groups of biome "homeless spawns", all gated by vanilla or third-party world states, nothing in the runtime:
  antislaver  patrol copies in the biomes where a master's slave caravan walks, while Tinfist and that caravan's masters live.
  wars        patrol copies of both sides of a standing vanilla war in shared border biomes, while both leaders live.
  fall        after a leader falls: freed slaves where a master's caravans walked, a starving column in the Great Desert
              (the lore's famine), wild packs of the biome's own species on the Holy land.
  inquisitors more biome entries for the two roaming inquisitor templates under their own states (no new records).
An entry with `n` makes one squad copy with the fixed sid `sid_base` + n and the entry's `states` as its only world states;
an entry without `n` adds the source squad itself. The weight a group adds to a biome stays under `cap` of the biome's spawn
weight (squads listed in `counts` count against it), and all groups together under `total_cap`."""
import collections

from kmod import Ref

import synergy as SY

PEOPLE = ("housemates", "slaves", "prisoners")
SPAN = 1000


def biomes(L):
    """Biome name -> (sid, total spawn weight); of records sharing a name the heaviest one."""
    out = {}
    for b in sorted(L.ctx.all("BIOME_GROUP"), key=SY._key):
        if not L.ctx.in_game(b.sid):
            continue
        total = sum(max(0, r.v0) for r in SY._live(b.refs.get("homeless spawns", [])))
        if total > out.get(b.name, ("", 0))[1]:
            out[b.name] = (b.sid, total)
    return out


def _ok(L, sid, tname):
    return sid in L.M and L.M[sid].type_name == tname and L.ctx.in_game(sid)


def apply(L, R):
    s, M = L.s, L.M
    where = biomes(L)
    base = int(R["sid_base"])
    used, every = set(), collections.Counter()
    for group, G in R["groups"].items():
        if not G.get("enabled"):
            continue
        added = collections.Counter()

        def rep(key, n=1):
            L.rep("frontline", f"{group}_{key}", n)

        for e in G["entries"]:
            src, states = e["squad"], e.get("states", [])
            if not _ok(L, src, "SQUAD_TEMPLATE") or any(not _ok(L, w, "WORLD_EVENT_STATE") for w, _ in states):
                rep("missing")
                continue
            plan = []
            for name, want in e["biomes"].items():
                if name not in where:
                    rep("biome_missing")
                    continue
                sid, total = where[name]
                spawns = SY._live(M[sid].refs.get("homeless spawns", []))
                if "n" not in e and any(r.target == src for r in spawns):
                    rep("kept")
                    continue
                held = sum(max(0, r.v0) for r in spawns if r.target in G.get("counts", []))
                room = min(int(total * float(G["cap"])) - held - added[sid], int(total * float(R["total_cap"])) - every[sid])
                weight = min(int(want), room)
                if weight < 1:
                    rep("skip_cap")
                    continue
                if weight < int(want):
                    rep("capped")
                plan.append((sid, weight))
            if not plan:
                continue
            target = src
            if "n" in e:
                n = int(e["n"])
                target = f"{base + n}-{s.mb.filename}"
                if n in used or not 0 <= n < SPAN:
                    raise RuntimeError(f"frontline: bad or repeated entry number {n}")
                if target in M or target in s.mb.items:
                    raise RuntimeError(f"frontline: sid {target} is taken")
                used.add(n)
                q = s.new("SQUAD_TEMPLATE", e["name"], template=src, sid=target)
                q.refs["world state"] = [Ref(w, int(v), 0, 0) for w, v in states]
                for cat in PEOPLE:
                    q.refs.pop(cat, None)
                rep("squads")
            for sid, weight in plan:
                s.add_refs(sid, "homeless spawns", [Ref(target, weight, 0, 0)])
                added[sid] += weight
                every[sid] += weight
                rep("biome_spawns")
