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
        item("pa-body", "ARMOUR", "armour:body", "T5", "imperial", ["plate"]),
        item("pa-hat", "ARMOUR", "armour:hat", "T5", "imperial"),
        item("imp-body-b", "ARMOUR", "armour:body", "T4", "imperial", ["plate"]),
        item("imp-body-a", "ARMOUR", "armour:body", "T4", "imperial", ["plate"]),
        item("other-body", "ARMOUR", "armour:body", "T4", "chaos", ["plate"]),
        item("imp-hat", "ARMOUR", "armour:hat", "T3", "imperial"),
        item("pa-sword", "WEAPON", "weapon:sabre", "T5", "imperial"),
        item("imp-sabre", "WEAPON", "weapon:sabre", "T4", "imperial"),
        item("imp-hammer", "WEAPON", "weapon:blunt", "T4", "imperial"),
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
