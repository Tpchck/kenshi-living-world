"""Test of fix.rename_auto (B4 N1/N2): visible names without non-Latin script and franchises. Context stubs, no game and no file writes.
python -I -X utf8 tools/streams/test_rename_auto.py"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fix  # noqa: E402

RULES = json.load(open(os.path.join(HERE, "..", "..", "rules", "streams", "fix.json"), encoding="utf-8"))
RA = RULES["junk_unlink"]["rename_auto"]


class It:
    def __init__(self, sid, t, name, values=None):
        self.sid, self.type_name, self.name, self.values, self.refs = sid, t, name, dict(values or {}), {}


class Mod:
    def __init__(self, items):
        self.items = items


class Ctx:
    def __init__(self, layers, origin=None):
        self.layers = [(n, Mod(items), None) for n, items in layers]
        self.M = {}
        for _, m, _ in self.layers:
            for it in m.items:
                self.M[it.sid] = it
        self.origin = origin or {}

    def in_game(self, sid):
        return not sid.startswith("rej")


class S:
    def __init__(self):
        self.report = collections.Counter()
        self.ch = {}

    def change(self, sid, rename=None, values=None, **k):
        self.ch[sid] = (rename, values)
        return True


def run(ctx, ra=RA):
    s = S()
    fix.rename_auto(ctx, s, ra)
    return s


def test_flag():
    assert fix.is_nonlatin("失控") and fix.is_nonlatin("Шлем Улья") and fix.is_nonlatin("Hemo‑dogs")
    assert not fix.is_nonlatin("Holy Nation") and not fix.is_nonlatin("Café")


def test_dict_restore_strip_left():
    van = [It("1-gamedata.base", "BUILDING", "Medicrate"), It("2-a.mod", "FACTION", "Ohio")]
    over = [It("1-gamedata.base", "BUILDING", "医疗板条箱"), It("3-k.mod", "FACTION", "失控"),
            It("4-m.mod", "ARMOUR", "猎兵兜帽Hunting Hood"), It("5-k.mod", "ITEM", "完全未知"),
            It("6-k.mod", "SQUAD_TEMPLATE", "游荡小队"), It("rej-7.mod", "FACTION", "祭品"),
            It("8-w.mod", "ARMOUR", "Savlar Hemo‑dogs boots"), It("9-x.mod", "CHARACTER", "终端机械师守卫")]
    ctx = Ctx([("gamedata.base", van), ("x.mod", over)], origin={"9-x.mod": "KMM_Traces.mod"})
    s = run(ctx)
    assert s.ch["1-gamedata.base"][0] == "Medicrate", s.ch          # a foreign mod put non-Latin over it - return the name of the lower layer
    assert s.ch["3-k.mod"][0] == "Rogue Constructs"                 # dictionary
    assert s.ch["2-a.mod"][0] == "Wanderers of the Waste"           # a franchise in Latin letters - also the dictionary
    assert s.ch["4-m.mod"][0] == "Hunting Hood"                     # Latin part of a mixed name
    assert s.ch["8-w.mod"][0] == "Savlar Hemo-dogs boots"           # typography
    assert s.ch["9-x.mod"][0] == "Terminal Mechanic Guard"          # copies of own streams (Traces) too
    assert "6-k.mod" not in s.ch and "rej-7.mod" not in s.ch        # an invisible type and a record rejected by the game are untouched
    assert s.report["nonlatin_left:ITEM|完全未知"] == 1 and "5-k.mod" not in s.ch


def test_dict_sid_description():
    ctx = Ctx([("TIHYD_Zoo.mod", [It("5000410-TIHYD_Zoo.mod", "ITEM", "Deathclaw"), It("1-TIHYD.mod", "ANIMAL_CHARACTER", "Deathclaw")])])
    s = run(ctx)
    assert s.ch["5000410-TIHYD_Zoo.mod"] == ("Clawbeast Claw", {"description": "The severed claw from a clawbeast."})
    assert s.ch["1-TIHYD.mod"][0] == "Clawbeast"


def test_dictionary_is_clean():
    vals = [v for k, v in RA["dict"].items() if not k.startswith("_")]
    vals += [v if isinstance(v, str) else v["name"] for k, v in RA["dict_sid"].items() if not k.startswith("_")]
    bad = [v for v in vals if fix.is_nonlatin(v) or not v.strip()]
    assert not bad, bad
    franchise = ("deathclaw", "ohio", "genzee", "metro", "artyom", "ak-2012")
    assert not [v for v in vals if any(w in v.lower() for w in franchise)]
    assert all(fix.latin_name(v, RA["punct"]) is None or not fix.is_nonlatin(fix.latin_name(v, RA["punct"])) for v in vals)


def test_descriptions():
    ctx = Ctx([("m.mod", [It("1-m.mod", "ARMOUR", "Hunting Hood", {"description": "猎兵兜帽，适合沙漠"}),
                          It("2-m.mod", "ITEM", "Notes", {"description": "Old notes — it’s torn"}),
                          It("3-m.mod", "ITEM", "Plain", {"description": "plain text"})])])
    s = run(ctx)
    assert s.ch["1-m.mod"] == (None, {"description": ""})                    # hieroglyphs without English - empty
    assert "2-m.mod" not in s.ch                                             # typography alone in the description - untouched
    assert "3-m.mod" not in s.ch


def test_homoglyph_and_edges():
    assert fix.latin_name("Spider legs in sauсe, tasty", {}) == "Spider legs in sauce, tasty"          # Cyrillic look-alike inside a Latin word
    assert fix.latin_name("Шлем Улья", {}) is None                                                      # whole Cyrillic words stay foreign
    assert fix.latin_name("猎兵兜帽, A hood that guards", {}) == "A hood that guards"                      # no stray comma in front


def test_stream_copies_take_english():
    """Stream.new / Stream.change (kmm_build) write the English name: a copy of a foreign-named guard, a change of a foreign-named item."""
    sys.path.insert(0, os.path.join(HERE, "..", "build"))
    import kmm_build

    class Rep(collections.Counter):
        pass

    class Item(It):
        change = 0

    class St:
        def __init__(self, ctx):
            self.ctx, self.report = ctx, Rep()
    over = [It("9-x.mod", "CHARACTER", "终端机械师守卫"), It("5-m.mod", "ITEM", "钢珠")]
    ctx = Ctx([("x.mod", over)])
    ctx._english_names = fix.EnglishNames(ctx, RA)
    new = It("1-KMM_Traces.mod", "CHARACTER", "终端机械师守卫", {"description": "终端的守卫"})
    kmm_build.Stream._english(St(ctx), new, own=True)
    assert new.name == "Terminal Mechanic Guard" and new.values["description"] == ""
    ch = It("5-m.mod", "ITEM", "钢珠")
    kmm_build.Stream._english(St(ctx), ch)
    assert ch.name == "Steel Shot"
    sq = It("7-KMM_Fix.mod", "SQUAD_TEMPLATE", "00-实验体游荡小队")
    kmm_build.Stream._english(St(ctx), sq, own=True)
    assert sq.name == "00-实验体游荡小队"                                                                   # an internal type is not renamed


def test_names_audit():
    class Mb:
        items = {}

    class S2(S):
        mb = Mb()
    over = [It("1-m.mod", "ITEM", "钢珠"), It("2-m.mod", "ITEM", "Steel Shot", {"description": "钢珠"}),
            It("3-m.mod", "VENDOR_LIST", "地铁货单 (shop)"), It("4-m.mod", "DIALOGUE_LINE", "line", {"text0": "你好"}),
            It("5-m.mod", "ITEM", "Plain", {"description": "plain"})]
    ctx = Ctx([("m.mod", over)])
    ctx.late = []
    ctx.in_game = lambda sid: True
    rules = {"font": {"types": ["ITEM"]}, "names_audit": {"enabled": True, "accept_sids": {}}}
    try:
        fix.names_audit(ctx, S2(), rules)
        raise AssertionError("foreign texts must fail the audit")
    except RuntimeError as e:
        msg = str(e)
    assert "ITEM 1-m.mod name" in msg and "ITEM 2-m.mod description" in msg and "DIALOGUE_LINE 4-m.mod text0" in msg, msg
    assert "VENDOR_LIST" not in msg and "5-m.mod" not in msg                                             # internal type and clean record are not listed
    rules["names_audit"]["accept_sids"] = {"1-m.mod": "r", "2-m.mod": "r", "4-m.mod": "r"}
    fix.names_audit(ctx, S2(), rules)                                                                    # accepted with a reason: passes


def test_disabled():
    ctx = Ctx([("k.mod", [It("3-k.mod", "FACTION", "失控")])])
    assert not run(ctx, dict(RA, enabled=False)).ch


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
    print(f"test_rename_auto: OK ({n})")
