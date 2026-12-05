import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))

import traces  # noqa: E402

traces.recruit_race_template = lambda: None   # the real template of KMM_RecruitRace is not in these mock records


def test_runtime_lists_require_town_variants():
    out = {
        "factions": {
            "faction-a": {"tiers": {"T1": "1-squad"}},
            "faction-b": {"refugees": "2-refugees"},
        },
        "caravans": {"faction-a": "3-caravan"},
    }
    variants = {sid: sid + "-town" for sid in ("1-squad", "2-refugees", "3-caravan")}
    traces.validate_runtime_variants(out, variants)


def test_runtime_list_without_town_variant_fails():
    out = {"factions": {"faction-a": {"tiers": {"T1": "1-squad"}}}}
    try:
        traces.validate_runtime_variants(out, {})
    except RuntimeError as exc:
        assert "outlaws.json" in str(exc)
        assert "nemesis" in str(exc)
        assert "fates" in str(exc)
        assert "1-squad" in str(exc)
    else:
        raise AssertionError("an uncapped runtime template passed the build check")


def test_town_variant_clones_members_without_over_cap_gear():
    class Record:
        def __init__(self, sid, type_name, name, refs):
            self.sid, self.type_name, self.name, self.refs = sid, type_name, name, refs

    char = Record("1-char", "CHARACTER", "Fighter", {
        "clothing": [traces.Ref("over-item", 1, 50, 0), traces.Ref("safe-item", 1, 50, 0)]
    })
    squad = Record("2-squad", "SQUAD_TEMPLATE", "Patrol", {"leader": [traces.Ref(char.sid)]})

    class Context:
        M = {char.sid: char, squad.sid: squad}

    class Stream:
        def __init__(self):
            self.mb = type("Builder", (), {"items": {}})()
            self.next_sid = 10

        def new(self, type_name, name, template):
            src = self.mb.items.get(template) or Context.M[template]
            sid = str(self.next_sid) + "-clone"
            self.next_sid += 1
            clone = Record(sid, type_name, name, {
                cat: [traces.Ref(r.target, r.v0, r.v1, r.v2) for r in refs]
                for cat, refs in src.refs.items()
            })
            self.mb.items[sid] = clone
            return clone

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    stream = Stream()
    variants = traces.runtime_town_variants(Context(), stream, out, {"over-item"})
    cloned_squad = stream.mb.items[variants[squad.sid]]
    cloned_char = stream.mb.items[cloned_squad.refs["leader"][0].target]
    clothing = {r.target for r in cloned_char.refs["clothing"]}
    assert variants[squad.sid] != squad.sid
    assert cloned_squad.refs["leader"][0].target != char.sid
    assert clothing == {"safe-item"}


def _stream(records):
    class Stream:
        def __init__(self):
            self.mb = type("Builder", (), {"items": {}})()
            self.next_sid = 10

        def new(self, type_name, name, template):
            src = self.mb.items.get(template) or records[template]
            sid = str(self.next_sid) + "-clone"
            self.next_sid += 1
            clone = Record(sid, type_name, name, {
                cat: [traces.Ref(r.target, r.v0, r.v1, r.v2) for r in refs]
                for cat, refs in src.refs.items()
            })
            self.mb.items[sid] = clone
            return clone
    return Stream()


class Record:
    def __init__(self, sid, type_name, name, refs):
        self.sid, self.type_name, self.name, self.refs = sid, type_name, name, refs


def test_town_variant_caps_weapon_makers_with_fallback():
    char = Record("1-char", "CHARACTER", "Fighter", {"weapon level": [traces.Ref("top-maker", 40, 0, 0)]})
    squad = Record("2-squad", "SQUAD_TEMPLATE", "Patrol", {"leader": [traces.Ref(char.sid)]})
    records = {char.sid: char, squad.sid: squad}

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    stream = _stream(records)
    variants = traces.runtime_town_variants(Context(), stream, out, set(), {"top-maker"}, "cap-maker")
    cloned_char = stream.mb.items[stream.mb.items[variants[squad.sid]].refs["leader"][0].target]
    assert [(r.target, r.v0) for r in cloned_char.refs["weapon level"]] == [("cap-maker", 40)]


def test_town_variant_traverses_choosefrom_list():
    char = Record("1-char", "CHARACTER", "Fighter", {"clothing": [traces.Ref("over-item", 1, 50, 0), traces.Ref("ok", 1, 50, 0)]})
    squad = Record("2-squad", "SQUAD_TEMPLATE", "Patrol", {"choosefrom list": [traces.Ref(char.sid)]})
    records = {char.sid: char, squad.sid: squad}

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    stream = _stream(records)
    variants = traces.runtime_town_variants(Context(), stream, out, {"over-item"})
    assert variants[squad.sid] != squad.sid


def _catalog_world():
    def item(sid, type_name, group, arms, origin, styles=()):
        return {"sid": sid, "type": type_name, "group": group, "arms": arms, "origin": origin, "styles": list(styles)}

    items = {x["sid"]: x for x in (
        item("pa-body", "ARMOUR", "armour:body", "T5", "culture:X", ["plate"]),
        item("pa-hat", "ARMOUR", "armour:hat", "T5", "culture:X"),
        item("imp-body-b", "ARMOUR", "armour:body", "T4", "culture:X", ["plate"]),
        item("imp-body-a", "ARMOUR", "armour:body", "T4", "culture:X", ["plate"]),
        item("other-body", "ARMOUR", "armour:body", "T4", "culture:Y", ["plate"]),
        item("imp-hat", "ARMOUR", "armour:hat", "T3", "culture:X"),
        item("pa-sword", "WEAPON", "weapon:sabre", "T5", "culture:X"),
        item("imp-sabre", "WEAPON", "weapon:sabre", "T4", "culture:X"),
        item("imp-hammer", "WEAPON", "weapon:blunt", "T4", "culture:X"),
    )}
    char = Record("1-char", "CHARACTER", "Marine", {
        "clothing": [traces.Ref("pa-body", 1, 100, 0), traces.Ref("pa-hat", 1, 100, 0)],
        "weapons": [traces.Ref("pa-sword", 1, 100, 0)],
    })
    squad = Record("2-squad", "SQUAD_TEMPLATE", "Marines", {"leader": [traces.Ref(char.sid)]})
    records = {char.sid: char, squad.sid: squad}
    records.update({k: Record(k, v["type"], k, {}) for k, v in items.items()})
    return items, squad, records


def test_capped_variant_keeps_full_outfit_from_same_culture():
    items, squad, records = _catalog_world()

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    stream = _stream(records)
    blocked = {"pa-body", "pa-hat", "pa-sword"}
    variants = traces.runtime_town_variants(Context(), stream, out, blocked, catalog=items)
    clone = stream.mb.items[stream.mb.items[variants[squad.sid]].refs["leader"][0].target]
    assert [r.target for r in clone.refs["clothing"]] == ["imp-body-a", "imp-hat"]   # same slot, same culture, sorted pick
    assert [r.target for r in clone.refs["weapons"]] == ["imp-sabre"]
    assert all((r.v0, r.v1, r.v2) == (1, 100, 0) for r in clone.refs["clothing"] + clone.refs["weapons"])


def test_capped_variant_without_replacement_fails_the_build():
    items, squad, records = _catalog_world()

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    try:
        traces.runtime_town_variants(Context(), _stream(records), out, set(items), catalog=items)
    except RuntimeError as exc:
        assert "no clothing left" in str(exc) or "no weapons left" in str(exc)
    else:
        raise AssertionError("a capped variant with an empty outfit passed")


def test_offworld_templates_get_no_town_variant():
    items, squad, records = _catalog_world()
    for it in items.values():
        it["origin"] = "imperial"   # every item of the marine is imperial: an off-world squad
    other = Record("3-char", "CHARACTER", "Guard", {"clothing": [traces.Ref("pa-body", 1, 100, 0)]})
    plain = Record("4-squad", "SQUAD_TEMPLATE", "Guards", {"leader": [traces.Ref(other.sid)]})
    records.update({other.sid: other, plain.sid: plain})

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}, "faction-b": {"tiers": {"T1": plain.sid}}}}
    stream = _stream(records)
    blocked = {"pa-body", "pa-hat", "pa-sword"}
    away = traces.offworld_templates(records.get, [squad.sid], items)
    assert away == {squad.sid: "gear"}
    variants = traces.runtime_town_variants(Context(), stream, out, blocked, catalog=items, wh_templates={squad.sid})
    assert variants[squad.sid] == squad.sid   # kept as is: KMM_Traces keeps it out of civilised towns
    assert variants[plain.sid] == plain.sid   # the guard also wears imperial gear only: off-world by the gear origin too
    items["pa-body"] = dict(items["pa-body"], origin="culture:Holy Nation")
    assert traces.offworld_templates(records.get, [squad.sid, plain.sid], items) == {squad.sid: "gear"}
    assert traces.offworld_templates(records.get, [plain.sid], items, {plain.sid}) == {plain.sid: "faction"}   # by faction
    variants = traces.runtime_town_variants(Context(), _stream(records), out, blocked, catalog=items)
    assert variants[plain.sid] != plain.sid   # a normal squad still gets its capped variant


def test_stand_ins_respect_the_race_of_the_wearer():
    items, squad, records = _catalog_world()
    for it in items.values():
        it["origin"] = "culture:X"   # not off-world
    records["imp-body-a"].refs["races exclude"] = [traces.Ref("drone")]   # the best stand-in is not for a drone
    records["imp-hat"].refs["races"] = [traces.Ref("human")]               # the hat slot is for humans only
    records["1-char"].refs["race"] = [traces.Ref("drone")]

    class Context:
        M = records

    out = {"factions": {"faction-a": {"tiers": {"T1": squad.sid}}}}
    stream = _stream(records)
    variants = traces.runtime_town_variants(Context(), stream, out, {"pa-body", "pa-hat", "pa-sword"}, catalog=items)
    assert variants[squad.sid] != squad.sid
    clone = stream.mb.items[stream.mb.items[variants[squad.sid]].refs["leader"][0].target]
    assert [r.target for r in clone.refs["clothing"]] == ["imp-body-b"]   # no excluded body, no hat for a drone
    assert [r.target for r in clone.refs["weapons"]] == ["imp-sabre"]
    assert traces.race_allows(records["imp-hat"], "human") and not traces.race_allows(records["imp-hat"], "drone")
    assert traces.race_allows(records["imp-body-a"], "human") and traces.race_allows(records["imp-body-a"], None)


def test_offworld_share_counts_all_members_together():
    items, squad, records = _catalog_world()
    for it in items.values():
        it["origin"] = "culture:X"
    items["pa-body"]["origin"] = "imperial"
    items["pa-hat"]["origin"] = "imperial"
    wh = Record("5-char", "CHARACTER", "Marine", {"clothing": [traces.Ref("pa-body", 1, 100, 0), traces.Ref("pa-hat", 1, 100, 0)]})
    plain = [Record(f"{i}-char", "CHARACTER", "Guard", {"clothing": [traces.Ref("imp-body-a", 1, 100, 0)] * 3}) for i in (6, 7)]
    mixed = Record("8-squad", "SQUAD_TEMPLATE", "Mixed", {"leader": [traces.Ref(wh.sid)], "squad": [traces.Ref(c.sid) for c in plain]})
    alone = Record("9-squad", "SQUAD_TEMPLATE", "Alone", {"leader": [traces.Ref(wh.sid)]})
    records.update({c.sid: c for c in [wh, *plain, mixed, alone]})
    away = traces.offworld_templates(records.get, [mixed.sid, alone.sid], items)
    assert away == {alone.sid: "gear"}   # one marine among six normal fighters does not make the squad off-world


def test_race_allows_every_race_of_the_wearer():
    item = Record("item", "ARMOUR", "Boots", {"races exclude": [traces.Ref("drone")]})
    assert traces.race_allows(item, ["human", "drone"]) is False
    assert traces.race_allows(item, ["human", "shek"]) is True
    assert traces.race_allows(item, "drone") is False and traces.race_allows(item, None) is True


def test_elite_squads_get_a_capped_variant():
    import elite
    items, squad, records = _catalog_world()
    for it in items.values():
        it["origin"] = "culture:X"

    class Context:
        M = records

    class Rep(dict):
        def __setitem__(self, k, v):
            dict.__setitem__(self, k, v)

    stream = _stream(records)
    stream.report = Rep()
    stream.mb.items[squad.sid] = squad
    out = {"units": {"faction-a": {"squad": squad.sid}}}
    import bar_caps
    orig = bar_caps.over_items, bar_caps.maker_over, bar_caps.rules
    bar_caps.over_items = lambda ctx, cap, get=None: {"pa-body", "pa-hat", "pa-sword"}
    bar_caps.maker_over = lambda cap: set()
    bar_caps.rules = lambda: {"enabled": True, "bar": {}}
    try:
        elite.town_squads(Context(), stream, out, items)
    finally:
        bar_caps.over_items, bar_caps.maker_over, bar_caps.rules = orig
    unit = out["units"]["faction-a"]
    assert unit["town_squad"] != unit["squad"]
    assert stream.report["town_squads"] == 1


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
