"""Fix stream: house loot (rules fix.json house_loot) raises the fill total of non-trader resident squads and their own lists only."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import fix  # noqa: E402

HL = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["house_loot"]
assert HL["enabled"] and HL["mult"] > 1


def R(t):
    return types.SimpleNamespace(target=t, v0=0, v1=0, v2=0)


def rec(sid, tname, values=None, refs=None):
    return types.SimpleNamespace(sid=sid, name=sid, type_name=tname, values=values or {}, refs=refs or {})


L = lambda n, c=None: rec(n, "VENDOR_LIST", {"items count": c} if c else {})
M = {x.sid: x for x in [
    L("own", 10), L("shared", 10), L("shoplist", 10), L("barlist", 10),
    rec("house", "SQUAD_TEMPLATE", {"vendors fill total amount": 30}, {"vendors": [R("own"), R("shared")]}),
    rec("house_default", "SQUAD_TEMPLATE", {}, {"vendors": [R("own")]}),
    rec("house_zero", "SQUAD_TEMPLATE", {"vendors fill total amount": 0}, {"vendors": [R("own")]}),
    rec("shop", "SQUAD_TEMPLATE", {"is trader": 1, "vendors fill total amount": 30}, {"vendors": [R("shared"), R("shoplist")]}),
    rec("barhouse", "SQUAD_TEMPLATE", {"vendors fill total amount": 30}, {"vendors": [R("barlist")]}),
    rec("novend", "SQUAD_TEMPLATE", {}, {}),
]}
town = rec("t", "TOWN", {}, {"residents": [R("house"), R("house_default"), R("house_zero"), R("shop"), R("novend")],
                              "bar squads": [R("barhouse")]})
town2 = rec("t2", "TOWN", {}, {"residents": [R("barhouse")]})


class Ctx:
    pass


ctx = Ctx(); ctx.M = M; ctx.all = lambda t: [town, town2] if t == "TOWN" else []


class S:
    def __init__(self):
        self.report = collections.Counter(); self.ch = {}

    def change(self, sid, values=None, **k):
        self.ch[sid] = values; return object()


s = S(); fix.house_loot(ctx, s, HL)
assert s.ch["house"] == {"vendors fill total amount": int(round(30 * HL["mult"]))}, s.ch
assert s.ch["house_default"] == {"vendors fill total amount": int(round(HL["default_fill"] * HL["mult"]))}, s.ch   # unset reads the default 15
assert "house_zero" not in s.ch and "shop" not in s.ch and "barhouse" not in s.ch and "novend" not in s.ch, s.ch
assert s.ch["own"] == {"items count": int(round(10 * HL["mult"]))}, s.ch
assert "shared" not in s.ch and "shoplist" not in s.ch and "barlist" not in s.ch, s.ch   # lists a shop or bar squad also uses stay
assert s.report["house_loot_fill_raised"] == 2 and s.report["house_loot_list_shared"] == 1, dict(s.report)
off = json.loads(json.dumps(HL)); off["enabled"] = False; s2 = S(); fix.house_loot(ctx, s2, off)
assert not s2.ch
print("ok", dict(s.report))
