"""T-015 D1: the Castaway start (raid source in range, strongbox illegal where the start town trades, castaway text) and what catches
the eye (no RELIC for sale in bars, no foreign-script unexplored names, tier words without brackets). Rule-level checks and stub
records need no game; checks of a built mod run when build/KMM_Fix/KMM_Fix.mod exists."""
import collections
import json
import math
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402

START = (19462, 47373)


def _fix():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))


def _built():
    p = os.path.join(ROOT, "build", "KMM_Fix", "KMM_Fix.mod")
    return kmod.read(p, strict=False) if os.path.isfile(p) else None


def test_raid_source_within_range_of_the_start():
    CW = _fix()["castaway_world"]
    C, R = CW["camp"], CW["raid"]
    d = math.hypot(C["pos"][0] - START[0], C["pos"][2] - START[1])
    assert R["range"][0] <= d <= R["range"][1], d
    assert C["instance_id"].endswith("-KMM_Fix-INGAME")
    assert C["instance_id"] != _fix()["castaway_wreck"]["town"]["instance_id"]
    assert R["inherits"] == "BASE normal assault", "not the cannibal raid with cages and cooking pots"
    assert isinstance(R["announce"], list) and R["announce"] and all(t.isascii() for t in R["announce"])
    assert _fix()["survival_start"]["enabled"]


def test_raid_source_built():
    m = _built()
    reg = json.load(open(os.path.join(ROOT, "rules", "synergy_sids.json"), encoding="utf-8"))["sids"]
    if m is None or "cast:camp:var" not in reg:
        return
    items = {it.sid: it for it in m.items}
    var = items.get(reg["cast:camp:var"])
    if var is None:
        return
    CW = _fix()["castaway_world"]
    assert [r.target for r in var.refs["world state"]] == [reg["cast:state"]]
    assert var.refs["faction"][0].target == CW["raid"]["faction"]
    camp = items[reg["cast:raid"]]
    assert camp.refs["dialog announcement"][0].target in items
    ann = items[camp.refs["dialog announcement"][0].target]
    assert items[ann.refs["lines"][0].target].values.get("text0")


def test_strongbox_illegal_in_the_start_town_cultures():
    B = _fix()["castaway_world"]["strongbox"]
    assert {"62854-rebirth.mod", "1532813-rebirth.mod", "62174-rebirth.mod", "1535238-Books+.mod"} <= set(B["cultures"])
    assert set(B["flats_lagoon_factions"]) == {"Free Traders", "Tech Hunters", "Machinists", "Cyber Punks"}
    assert B["template"] != "2288-gamedata.base", "not Armour Plating"
    m = _built()
    box = next((it for it in m.items if it.type_name == "ITEM" and it.name == B["name"]), None) if m else None
    if box is None:
        return
    for cul in B["cultures"]:
        it = next((x for x in m.items if x.sid == cul), None)
        assert it is not None and any(r.target == box.sid for r in it.refs.get("illegal goods", [])), cul


def test_marker_faction_is_not_real():
    import castaway
    src = open(castaway.__file__, encoding="utf-8").read()
    assert '"not real": True' in src and '"not real": False, "offers' not in src
    m = _built()
    reg = json.load(open(os.path.join(ROOT, "rules", "synergy_sids.json"), encoding="utf-8"))["sids"]
    if m is not None and "cast:marker" in reg:
        mk = next((it for it in m.items if it.sid == reg["cast:marker"]), None)
        if mk is not None:
            assert mk.values["not real"] is True and mk.values["default relation"] == 0


def test_recovery_guards_have_their_own_stats():
    """fcs.def: "combat stats" apply only if no STATS record is assigned; the Samurai Police template carries one (50), so the guards
    get STATS records of their own at the intended level, below the raid's."""
    C = _fix()["castaway_world"]["recovery"]
    assert C["stats_template"][0] == "STATS" and C["stat_value"] <= C["sergeant"]["combat"]
    assert set(C["combat_fields"]) >= {"attack", "defence", "dodge"}
    R = _fix()["castaway_world"]["raid"]
    party = C["sergeant"]["combat"] + C["members"][1] * C["guard"]["combat"]
    assert party < R["num_forces"] * 28, "the party as a whole is below the raid (a Dust Bandit squad: boss 28, men 10-16, num forces)"
    m = _built()
    reg = json.load(open(os.path.join(ROOT, "rules", "synergy_sids.json"), encoding="utf-8"))["sids"]
    if m is None or "cast:guard:stats" not in reg:
        return
    items = {it.sid: it for it in m.items}
    for key, want in (("guard", C["guard"]["combat"]), ("sergeant", C["sergeant"]["combat"])):
        ch = items[reg["cast:" + key]]
        st = items[ch.refs["stats"][0].target]
        assert ch.refs["stats"][0].target == reg["cast:%s:stats" % key], "own STATS record, not the template's"
        assert st.values["attack"] == want and st.values["defence"] == want and want < 50


def test_castaway_talk_has_no_chains():
    K = _fix()["castaway_wreck"]["talk"]
    for text in K["trade"] + K["guard"] + K["nomad"]:
        assert "chain" not in text.lower() and "shackle" not in text.lower(), text
    assert "shackle" not in _fix()["castaway_world"]["strongbox"]["description"].lower()


def test_no_relic_in_bar_vendor_lists():
    import bar_caps
    mb = kmod.ModBuilder("t.mod", {})
    relic = mb.new("ARMOUR", "Ultramarines MKX Power Armor", sid="1-t.mod")
    plain = mb.new("ARMOUR", "Ragged Shirt", sid="2-t.mod")
    vl = mb.new("VENDOR_LIST", "stock", sid="3-t.mod",
                refs={"clothing": [Ref(relic.sid, 100, 0, 0), Ref(plain.sid, 100, 0, 0)],
                      "armour blueprints": [Ref(relic.sid, 100, 0, 0)]})
    sq = mb.new("SQUAD_TEMPLATE", "Strange Merchant", sid="4-t.mod", refs={"vendors": [Ref(vl.sid, 100, 0, 0)]})
    other = mb.new("SQUAD_TEMPLATE", "Other Merchant", sid="5-t.mod", refs={"vendors": [Ref(vl.sid, 100, 0, 0)]})
    ctx = types.SimpleNamespace(M={})
    W = types.SimpleNamespace(get=mb.items.get)
    s = types.SimpleNamespace(mb=mb, overrides=set(), report=collections.Counter(), new=mb.new, change=mb.change)

    class Reg:
        def sid(self, key):
            return "9-" + key.replace(":", "_") + ".mod"
    held = {vl.sid: {(sq.sid, "vendors"), (other.sid, "vendors")}}
    rep = collections.Counter()
    bar_caps.vendor_lists(ctx, s, W, held, {sq.sid: "bar"}, {}, {"bar": {relic.sid}}, rep, Reg(), {})
    mine = [r.target for r in mb.items[sq.sid].refs["vendors"]]
    assert mine != [vl.sid], "a list also held elsewhere is replaced by a capped copy"
    cap = mb.items[mine[0]]
    assert [r.target for r in cap.refs["clothing"]] == [plain.sid] and not cap.refs["armour blueprints"]
    assert {r.target for r in vl.refs["clothing"]} == {relic.sid, plain.sid}, "the shared original keeps its stock"
    only = mb.new("VENDOR_LIST", "own stock", sid="6-t.mod", refs={"clothing": [Ref(relic.sid, 100, 0, 0)]})
    sq2 = mb.new("SQUAD_TEMPLATE", "Solo", sid="7-t.mod", refs={"vendors": [Ref(only.sid, 100, 0, 0)]})
    bar_caps.vendor_lists(ctx, s, W, {only.sid: {(sq2.sid, "vendors")}}, {sq2.sid: "bar"}, {}, {"bar": {relic.sid}}, rep, Reg(), {})
    assert not only.refs["clothing"], "a list held only by the capped squad is cut in place"
    m = _built()
    if m is not None:
        over = {it.sid for it in m.items if it.type_name == "ARMOUR" and "Ultramarine" in it.name}
        for it in m.items:
            if it.type_name == "VENDOR_LIST" and it.name.startswith("barv"):
                assert not any(r.target in over for rs in it.refs.values() for r in rs)


def test_unexplored_and_display_names_are_audited():
    import fix
    rules = _fix()
    ft = rules["font"]["field_text"]
    assert ft["fields"]["TOWN"] == ["unexplored name"] and "display name" in ft["fields"]["FACTION_CAMPAIGN"]
    for foreign, english in ft["dict"].items():
        assert fix.foreign_script(foreign) and not fix.foreign_script(english) and all(fix._font_ok(c) for c in english), foreign

    class It:
        def __init__(self, sid, t, name, values):
            self.sid, self.type_name, self.name, self.values, self.refs, self.change = sid, t, name, values, {}, 0

    class Mb:
        items = {}
    town = It("1-m.mod", "TOWN", "Plain Town", {"unexplored name": "实验体工厂遗迹"})
    camp = It("2-m.mod", "FACTION_CAMPAIGN", "internal", {"display name": "绞杀"})
    ctx = types.SimpleNamespace(M={town.sid: town, camp.sid: camp}, late=[], in_game=lambda sid: True)
    s = types.SimpleNamespace(mb=Mb(), report=collections.Counter())
    try:
        fix.names_audit(ctx, s, rules)
        raise AssertionError("a foreign unexplored name must fail the audit")
    except RuntimeError as e:
        assert "TOWN 1-m.mod unexplored name" in str(e) and "FACTION_CAMPAIGN 2-m.mod display name" in str(e), str(e)
    changes = {}
    s.change = lambda sid, values=None, **k: changes.setdefault(sid, values)
    fix.field_fold(ctx, s, rules)
    assert changes == {"1-m.mod": {"unexplored name": "Test Subject Factory Ruins"}, "2-m.mod": {"display name": "Garrote"}}, changes
    m = _built()
    if m is not None:
        for it in m.items:
            for k in ("unexplored name", "display name"):
                assert not fix.foreign_script(str(it.values.get(k, ""))), (it.sid, k)


def test_tier_words_without_brackets():
    W = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["t0"]["items"]
    assert [x["prefix"] for x in W] == ["Scavenged ", "Failing ", "Jammed "]
    for x in W:
        assert "suffix" not in x and "[" not in x["prefix"]


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
    print(f"test_t015_d1: OK ({n})")
