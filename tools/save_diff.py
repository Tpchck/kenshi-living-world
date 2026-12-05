r"""Compare two saves of one campaign (read only): what changed in the engine world between them.

python -I -X utf8 tools\save_diff.py <save A> <save B>      folder names in %LOCALAPPDATA%\kenshi\save (A older, B newer)
python -I -X utf8 tools\save_diff.py <save>                 summary of one save

Source: quick.save (PLATOON, GAMESTATE_TOWN, GAMESTATE_FACTION, WAR_SAVESTATE) and platoon\*.platoon (inventory).
Shows what checks the build's work without logs:
  squads      - how many, on which AI packages they live (incl. KMM_Town schedules), new and vanished ones by faction;
  money       - squad cash: whose grew and fell (residents buy, traders sell);
  goods       - number of items in trader squads' inventories (the shop shelf);
  prices      - town price multipliers (trade goods), how many towns have non-vanilla values and what changed;
  towns       - owner change, town variant, population;
  relations   - changed faction relations;
  campaigns   - active war campaigns.
"""
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmod  # noqa: E402

import paths as _kp  # noqa: E402
SAVE = _kp.SAVES


def tn(it):
    return kmod.type_name(it.type) if isinstance(it.type, int) else str(it.type)


class Save:
    def __init__(self, name):
        self.name = name
        self.dir = name if os.path.isdir(name) else os.path.join(SAVE, name)
        m = kmod.read(os.path.join(self.dir, "quick.save"), strict=False)
        self.plat, self.town, self.fac, self.war = {}, {}, {}, []
        for it in m.items:
            t = tn(it)
            if t == "PLATOON":
                self.plat[it.values.get("platoon stringID") or it.name] = it
            elif t == "GAMESTATE_TOWN":
                self.town[it.values.get("instance") or it.name] = it
            elif t == "GAMESTATE_FACTION":
                self.fac[it.values.get("gamedata stringID") or it.name] = it
            elif t == "WAR_SAVESTATE":
                self.war.append(it)
        self._inv = {}

    def items_of(self, key):
        """number of items in a squad's inventories (sum of quantity) -> (items, characters) or None."""
        if key not in self._inv:
            p = os.path.join(self.dir, "platoon", key + ".platoon")
            r = None
            if os.path.isfile(p):
                try:
                    m = kmod.read(p)
                    n = sum(int(it.values.get("quantity", 1) or 1) for it in m.items if tn(it) == "INVENTORY_ITEM_STATE")
                    c = sum(1 for it in m.items if tn(it) == "GAMESTATE_CHARACTER")
                    r = (n, c)
                except Exception:
                    r = None
            self._inv[key] = r
        return self._inv[key]


def refs(it, cat):
    r = getattr(it, "refs", None) or {}
    return {x.target: x.v0 for x in r.get(cat, [])}


def town_name(it):
    return (it.name or "").replace("Town state ", "")


def summary(s):
    P = s.plat.values()
    print(f"== {s.name}: squads {len(s.plat)}, towns {len(s.town)}, factions {len(s.fac)}")
    pk = collections.Counter(p.values.get("currentPackage") or "-" for p in P)
    own = sum(n for k, n in pk.items() if "KMM_" in k)
    print(f"AI packages: {len(pk)} distinct in total; on KMM_* packages: {own} squads")
    for k, n in pk.most_common(8):
        print(f"   {n:4d}  {k}")
    res = [p for p in P if p.values.get("is resident")]
    print(f"residents: {len(res)} squads, total cash {sum(p.values.get('money', 0) for p in res)}; "
          f"others: total cash {sum(p.values.get('money', 0) for p in P if not p.values.get('is resident'))}")
    tg = {k: refs(t, "trade goods") for k, t in s.town.items()}
    mod = {k: v for k, v in tg.items() if any(x != 10000 for x in v.values())}
    print(f"prices: towns with multipliers {sum(1 for v in tg.values() if v)}, of them non-vanilla (!=1.0) {len(mod)}")
    act = [w for w in s.war if (w.values.get("num actives") or 0) > 0]
    print(f"campaigns: active {sum(w.values.get('num actives', 0) for w in act)} at {len(act)} factions"
          + ("" if not act else ": " + ", ".join(str(w.values.get("faction")) for w in act[:6])))


def diff(a, b):
    summary(a)
    summary(b)
    print(f"\n== changes {a.name} -> {b.name}")
    ka, kb = set(a.plat), set(b.plat)
    new, gone = kb - ka, ka - kb
    fn = lambda s, keys: collections.Counter(s.plat[k].values.get("faction name") for k in keys).most_common(8)
    print(f"squads: new {len(new)} {fn(b, new)}")
    print(f"        vanished {len(gone)} {fn(a, gone)}")
    both = ka & kb
    # money
    rows = []
    for k in both:
        ma, mb = a.plat[k].values.get("money", 0), b.plat[k].values.get("money", 0)
        if ma != mb:
            rows.append((mb - ma, k, bool(b.plat[k].values.get("is resident")), ma, mb))
    up = [r for r in rows if r[0] > 0]
    dn = [r for r in rows if r[0] < 0]
    print(f"money: cash changed in {len(rows)} squads of {len(both)}: grew in {len(up)} (+{sum(r[0] for r in up)}), "
          f"fell in {len(dn)} ({sum(r[0] for r in dn)}); of them residents {sum(1 for r in rows if r[2])}")
    for r in sorted(rows, key=lambda r: -abs(r[0]))[:12]:
        print(f"   {r[0]:+8d}  {r[1]:34s} {'resident' if r[2] else '        '} {r[3]} -> {r[4]}")
    # goods of squads with changed cash and of residents with canref
    inv = []
    for k in both:
        p = b.plat[k]
        if not (p.values.get("canref") and p.values.get("is resident")) and not any(r[1] == k for r in rows):
            continue
        ia, ib = a.items_of(k), b.items_of(k)
        if ia and ib and ia[0] != ib[0]:
            inv.append((ib[0] - ia[0], k, ia[0], ib[0]))
    print(f"goods: item count changed in {len(inv)} squads (residents with restocking and squads with changed cash)")
    for r in sorted(inv, key=lambda r: -abs(r[0]))[:10]:
        print(f"   {r[0]:+6d}  {r[1]:34s} {r[2]} -> {r[3]}")
    # packages
    pkc = [(k, a.plat[k].values.get("currentPackage"), b.plat[k].values.get("currentPackage")) for k in both
           if a.plat[k].values.get("currentPackage") != b.plat[k].values.get("currentPackage")]
    print(f"AI packages: {len(pkc)} squads changed package")
    # prices
    ch = 0
    rows = []
    for k in set(a.town) & set(b.town):
        ta, tb = refs(a.town[k], "trade goods"), refs(b.town[k], "trade goods")
        d = [(i, ta.get(i), tb.get(i)) for i in set(ta) | set(tb) if ta.get(i) != tb.get(i)]
        if d:
            ch += 1
            rows.append((len(d), town_name(b.town[k]), d[:3]))
    print(f"prices: multipliers changed in {ch} towns")
    for n, nm, d in sorted(rows, key=lambda r: -r[0])[:8]:
        print(f"   {nm}: {n} goods, e.g. " + ", ".join(f"{i} {x}->{y}" for i, x, y in d))
    # towns
    for k in set(a.town) & set(b.town):
        va, vb = a.town[k].values, b.town[k].values
        for f, label in (("faction", "owner"), ("replacementTown", "variant"), ("ded", "destroyed")):
            if va.get(f) != vb.get(f):
                print(f"town {town_name(b.town[k])}: {label} {va.get(f)} -> {vb.get(f)}")
    # relations (the pair number differs in each save: matched by relationSID)
    def rels(it):
        v = it.values
        return {v[k]: v.get("relation" + k[11:]) for k in v if k.startswith("relationSID")}
    names = {k: it.name for k, it in b.fac.items()}
    rel = []
    for k in set(a.fac) & set(b.fac):
        ra, rb = rels(a.fac[k]), rels(b.fac[k])
        for sid, y in rb.items():
            x = ra.get(sid)
            if isinstance(x, (int, float)) and isinstance(y, (int, float)) and abs(y - x) >= 0.5:
                rel.append((abs(y - x), names.get(k, k), names.get(sid, sid), x, y))
    print(f"relations: {len(rel)} pairs changed (threshold 0.5)")
    for r in sorted(rel, key=lambda r: -r[0])[:14]:
        print(f"   {r[1]} -> {r[2]}: {r[3]:.1f} -> {r[4]:.1f}")


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not argv:
        print(__doc__)
        for d in sorted(glob.glob(os.path.join(SAVE, "*")), key=os.path.getmtime)[-12:]:
            print("  ", os.path.basename(d))
        return 0
    if len(argv) == 1:
        summary(Save(argv[0]))
    else:
        diff(Save(argv[0]), Save(argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
