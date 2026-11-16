r"""Сравнение двух сейвов одной кампании (только чтение): что изменилось в мире движка между ними.

python -I -X utf8 tools\save_diff.py <сейв A> <сейв B>      имена папок в %LOCALAPPDATA%\kenshi\save (A старше, B новее)
python -I -X utf8 tools\save_diff.py <сейв>                 сводка одного сейва

Источник — quick.save (PLATOON, GAMESTATE_TOWN, GAMESTATE_FACTION, WAR_SAVESTATE) и platoon\*.platoon (инвентарь).
Показывает то, чем проверяется работа сборки без логов:
  отряды      — сколько, по каким пакетам ИИ живут (в т.ч. расписания KMM_Town), новые и пропавшие по фракциям;
  деньги      — касса отрядов: у кого выросла и упала (жители покупают, торговцы продают);
  товар       — число вещей в инвентарях отрядов-торговцев (полка лавки);
  цены        — множители цен городов (trade goods), сколько городов с неванильными значениями и что изменилось;
  города      — смена владельца, вариант города, население;
  отношения   — изменившиеся отношения фракций;
  кампании    — активные военные кампании.
"""
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmod  # noqa: E402

SAVE = os.path.expandvars(r"%LOCALAPPDATA%\kenshi\save")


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
        """число вещей в инвентарях отряда (сумма quantity) -> (вещей, персонажей) или None."""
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
    print(f"== {s.name}: отрядов {len(s.plat)}, городов {len(s.town)}, фракций {len(s.fac)}")
    pk = collections.Counter(p.values.get("currentPackage") or "-" for p in P)
    own = sum(n for k, n in pk.items() if "KMM_" in k)
    print(f"пакеты ИИ: всего разных {len(pk)}; на пакетах KMM_*: {own} отрядов")
    for k, n in pk.most_common(8):
        print(f"   {n:4d}  {k}")
    res = [p for p in P if p.values.get("is resident")]
    print(f"жители: {len(res)} отрядов, касса всего {sum(p.values.get('money', 0) for p in res)}; "
          f"прочие: касса всего {sum(p.values.get('money', 0) for p in P if not p.values.get('is resident'))}")
    tg = {k: refs(t, "trade goods") for k, t in s.town.items()}
    mod = {k: v for k, v in tg.items() if any(x != 10000 for x in v.values())}
    print(f"цены: городов с множителями {sum(1 for v in tg.values() if v)}, из них с неванильными (≠1.0) {len(mod)}")
    act = [w for w in s.war if (w.values.get("num actives") or 0) > 0]
    print(f"кампании: активных {sum(w.values.get('num actives', 0) for w in act)} у {len(act)} фракций"
          + ("" if not act else ": " + ", ".join(str(w.values.get("faction")) for w in act[:6])))


def diff(a, b):
    summary(a)
    summary(b)
    print(f"\n== изменения {a.name} -> {b.name}")
    ka, kb = set(a.plat), set(b.plat)
    new, gone = kb - ka, ka - kb
    fn = lambda s, keys: collections.Counter(s.plat[k].values.get("faction name") for k in keys).most_common(8)
    print(f"отряды: новых {len(new)} {fn(b, new)}")
    print(f"        пропало {len(gone)} {fn(a, gone)}")
    both = ka & kb
    # деньги
    rows = []
    for k in both:
        ma, mb = a.plat[k].values.get("money", 0), b.plat[k].values.get("money", 0)
        if ma != mb:
            rows.append((mb - ma, k, bool(b.plat[k].values.get("is resident")), ma, mb))
    up = [r for r in rows if r[0] > 0]
    dn = [r for r in rows if r[0] < 0]
    print(f"деньги: изменилась касса у {len(rows)} отрядов из {len(both)}: выросла у {len(up)} (+{sum(r[0] for r in up)}), "
          f"упала у {len(dn)} ({sum(r[0] for r in dn)}); из них жителей {sum(1 for r in rows if r[2])}")
    for r in sorted(rows, key=lambda r: -abs(r[0]))[:12]:
        print(f"   {r[0]:+8d}  {r[1]:34s} {'житель' if r[2] else '      '} {r[3]} -> {r[4]}")
    # товар у отрядов с изменившейся кассой и у жителей с canref
    inv = []
    for k in both:
        p = b.plat[k]
        if not (p.values.get("canref") and p.values.get("is resident")) and not any(r[1] == k for r in rows):
            continue
        ia, ib = a.items_of(k), b.items_of(k)
        if ia and ib and ia[0] != ib[0]:
            inv.append((ib[0] - ia[0], k, ia[0], ib[0]))
    print(f"товар: изменилось число вещей у {len(inv)} отрядов (жители с пополнением и отряды с изменившейся кассой)")
    for r in sorted(inv, key=lambda r: -abs(r[0]))[:10]:
        print(f"   {r[0]:+6d}  {r[1]:34s} {r[2]} -> {r[3]}")
    # пакеты
    pkc = [(k, a.plat[k].values.get("currentPackage"), b.plat[k].values.get("currentPackage")) for k in both
           if a.plat[k].values.get("currentPackage") != b.plat[k].values.get("currentPackage")]
    print(f"пакеты ИИ: сменили пакет {len(pkc)} отрядов")
    # цены
    ch = 0
    rows = []
    for k in set(a.town) & set(b.town):
        ta, tb = refs(a.town[k], "trade goods"), refs(b.town[k], "trade goods")
        d = [(i, ta.get(i), tb.get(i)) for i in set(ta) | set(tb) if ta.get(i) != tb.get(i)]
        if d:
            ch += 1
            rows.append((len(d), town_name(b.town[k]), d[:3]))
    print(f"цены: множители изменились в {ch} городах")
    for n, nm, d in sorted(rows, key=lambda r: -r[0])[:8]:
        print(f"   {nm}: {n} товаров, напр. " + ", ".join(f"{i} {x}->{y}" for i, x, y in d))
    # города
    for k in set(a.town) & set(b.town):
        va, vb = a.town[k].values, b.town[k].values
        for f, label in (("faction", "владелец"), ("replacementTown", "вариант"), ("ded", "разрушен")):
            if va.get(f) != vb.get(f):
                print(f"город {town_name(b.town[k])}: {label} {va.get(f)} -> {vb.get(f)}")
    # отношения (номер пары в каждом сейве свой: сопоставление по relationSID)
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
    print(f"отношения: изменилось пар {len(rel)} (порог 0.5)")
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
