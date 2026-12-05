"""Race rules (T-012): children out, vanilla race by first loader, bases, slot lists, monsters. Stubs, no game, no files written.
python -I -X utf8 tools/streams/test_races.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fix  # noqa: E402
import races  # noqa: E402
import _shared  # noqa: E402
from kmod import Ref  # noqa: E402

FIX = json.load(open(os.path.join(HERE, "..", "..", "rules", "streams", "fix.json"), encoding="utf-8"))


class R:
    def __init__(self, sid, name, **values):
        self.sid, self.name, self.type_name = sid, name, "RACE"
        self.values = dict(values)
        self.refs = {}


class C:
    def __init__(self, races):
        self.M = {r.sid: r for r in races}
        self._r = list(races)

    def all(self, tname):
        return [r for r in self._r if r.type_name == tname]


def test_children_names_and_sid():
    names = ["Young Shek", "Shek (Teen)", "Greenlander (Teen)", "Hive Prince Juvenille", "Hive Worker Juvenile", "Shek Child", "Fishman Hatchling",
             "Cannibal Child", "Luna Child"]
    adults = ["Shek", "Greenlander", "Hive Prince", "Cannibal", "Shek (Younger Sister)", "Skeleton", "Tweenie Guard"]
    rs = [R("%d-x.mod" % i, n) for i, n in enumerate(names + adults)]
    rs.append(R("10-Young_Shek.mod", "Shek of the Hub"))   # named by sid, the name alone would pass
    rs.append(R("1535659-Add More Animals.mod", "Land Bat (Shokunin's Kid)"))   # race_keep
    rs += [R(x, "Soul " + x) for g in FIX["race_unlink"]["groups"].values() for x in g.get("races", []) if x != "10-Young_Shek.mod"]
    got = fix.forbidden_races(C(rs), FIX["race_unlink"])
    for i, n in enumerate(names):
        assert ("%d-x.mod" % i) in got, n
    for i, n in enumerate(adults):
        assert ("%d-x.mod" % (len(names) + i)) not in got, n
    assert got["10-Young_Shek.mod"] == "children"
    assert "1535659-Add More Animals.mod" not in got


def test_rules_name_young_shek():
    G = FIX["race_unlink"]["groups"]["children"]
    assert "10-Young_Shek.mod" in G["races"]


def test_playable_left_fails_on_planted_race():
    young = R("10-Young_Shek.mod", "Young Shek", playable=True)
    other = R("2-x.mod", "Other", playable=True)
    M = {young.sid: young, other.sid: other}
    assert fix.playable_left(M, {}, {young.sid}) == ["10-Young_Shek.mod Young Shek"]   # nobody switched it off
    off = R("10-Young_Shek.mod", "Young Shek", playable=False)
    assert fix.playable_left(M, {young.sid: off}, {young.sid}) == []                      # this stream switched it off
    assert fix.playable_left(M, {}, set()) == []


class W(C):
    """World stub: races with origins, characters that use them."""

    def __init__(self, rs, origin, chars=()):
        super().__init__(rs)
        self.origin = origin
        self.van = [("gamedata.base", None, None), ("rebirth.mod", None, None)]
        self.M.update({c.sid: c for c in chars})

    def in_game(self, sid):
        return True

    def all(self, tname):
        return [i for i in self.M.values() if i.type_name == tname]


class Ch:
    def __init__(self, sid, race):
        self.sid, self.name, self.type_name, self.values = sid, sid, "CHARACTER", {}
        self.refs = {"race": [Ref(race, 0, 0, 0)]}


def _world():
    rs = [R("17-gamedata.quack", "Greenlander", male_mesh=1), R("5276-chareditor.mod", "Shek"), R("5346-stick_people.mod", "Hive Prince"),
          R("57770-Newwworld.mod", "Hive Prince South Hive"), R("9-Dark.mod", "Dark Hive Prince"), R("8-Mod.mod", "Astartes Fan"),
          R("43675-rebirth.mod", "Whistler")]
    for r in rs:
        r.values["male mesh"] = {"Greenlander": "a/human.mesh", "Astartes Fan": "A/Human.mesh", "Shek": "a/bone.mesh"}.get(r.name, "a/hive.mesh")
    origin = {"17-gamedata.quack": "gamedata.base", "5276-chareditor.mod": "gamedata.base", "5346-stick_people.mod": "gamedata.base",
              "57770-Newwworld.mod": "gamedata.base", "9-Dark.mod": "Dark.mod", "8-Mod.mod": "Mod.mod", "43675-rebirth.mod": "Pack.mod"}
    chars = [Ch("c1", "9-Dark.mod"), Ch("c2", "8-Mod.mod"), Ch("c3", "43675-rebirth.mod")]
    return W(rs, origin, chars)


def test_vanilla_by_first_loader_not_suffix():
    w = _world()
    assert _shared.is_vanilla(w, "17-gamedata.quack")        # suffix says mod, the first loader is gamedata.base
    assert _shared.is_vanilla(w, "5276-chareditor.mod")
    assert not _shared.is_vanilla(w, "43675-rebirth.mod")    # suffix says rebirth, a mod pack made it
    assert not _shared.is_vanilla(w, "9-Dark.mod")


def test_bases_for_odd_suffix_races():
    w = _world()
    RL = {"exclude_rx": "zzz", "base_by_name": []}
    base, how = races.link_bases(w, RL)
    assert how["8-Mod.mod"] == "m"
    assert base["8-Mod.mod"] == "17-gamedata.quack"          # human mesh -> Greenlander (suffix .quack)
    assert base["9-Dark.mod"] == "5346-stick_people.mod"     # not the South Hive variant: fewest extra words
    assert "17-gamedata.quack" not in base and "5346-stick_people.mod" not in base


def test_pick_base_prefers_close_name():
    cs = [R("2-x", "Hive Prince South Hive", playable=False), R("1-x", "Hive Prince", playable=True)]
    assert races.pick_base("Dark Hive Prince", cs).sid == "1-x"
    assert races.pick_base("Greenlander Soul", [R("1-a", "Shek"), R("2-a", "Greenlander")]).sid == "2-a"


class S:
    """Stream stub: records what races.py asks for."""

    def __init__(self):
        import collections
        self.report, self.overrides, self.added, self.dels, self.vals = collections.Counter(), set(), [], [], {}
        self.mb = type("MB", (), {"items": {}})()

    def add_refs(self, sid, cat, refs):
        self.added.append((sid, cat, [r.target for r in refs]))

    def change(self, sid, values=None, del_refs=None, **k):
        if values:
            self.vals.setdefault(sid, {}).update(values)
        for cat, ts in (del_refs or {}).items():
            self.dels.append((sid, cat, list(ts)))


def _hive_world():
    hp = R("5346-stick_people.mod", "Hive Prince", playable=True, gigantic=True)
    hp.values.update({"male mesh": "a/hp.mesh", "no hats": False, "no shirts": False, "no shoes": True})
    hp.refs = {"heads male": [Ref("h%d" % i) for i in range(5)], "heads female": [Ref("h%d" % i) for i in range(5)], "animation files": [Ref("anim1")]}
    cy = R("7-Cyborg.mod", "Cyborg - Hive Prince", playable=True, gigantic=False)
    cy.values.update({"male mesh": "A/HP.mesh", "no hats": True, "no shirts": False, "no shoes": True})
    cy.refs = {"heads male": [Ref("h0")], "heads female": [Ref("h0")]}
    g = R("17-gamedata.quack", "Greenlander", gigantic=True)
    g.values["male mesh"] = "a/human.mesh"
    g.refs = {}
    ast = R("9-Ast.mod", "Astartes (Elite)", gigantic=False)
    ast.values["male mesh"] = "a/Human.mesh"
    ast.refs = {}
    ghp = R("8-Strangers.mod", "Green Hive Prince", playable=True)
    ghp.values["male mesh"] = "a/hp.mesh"
    ghp.refs = {}
    chars = [Ch("c1", "7-Cyborg.mod"), Ch("c2", "9-Ast.mod"), Ch("c3", "8-Strangers.mod")]
    w = W([hp, cy, g, ast, ghp], {"5346-stick_people.mod": "gamedata.base", "17-gamedata.quack": "gamedata.base", "7-Cyborg.mod": "C.mod",
                                  "9-Ast.mod": "A.mod", "8-Strangers.mod": "S.mod", "c1": "C.mod", "c2": "A.mod", "c3": "S.mod"}, chars)
    return w


def test_traits_gigantic_flags_heads():
    w, s = _hive_world(), S()
    base = {"7-Cyborg.mod": "5346-stick_people.mod"}
    races.traits(w, s, {"enabled": True, "flags_from_base": True, "head_max": 1}, base, {"7-Cyborg.mod": "m"}, set())
    assert s.vals["7-Cyborg.mod"] == {"gigantic": True, "no hats": False}      # like the base; shoes already equal
    assert s.vals["9-Ast.mod"] == {"gigantic": True}                           # no base, but the vanilla Greenlander mesh is gigantic
    heads = [a for a in s.added if a[0] == "7-Cyborg.mod"]
    assert [h[2] for h in heads] == [["h1", "h2", "h3", "h4"]] * 2              # four more heads, male and female
    assert "5346-stick_people.mod" not in s.vals                               # vanilla untouched
    s2 = S()   # a loose match (same animation set only) keeps its own flags and heads; gigantic still follows the base
    races.traits(w, s2, {"enabled": True, "flags_from_base": True, "head_max": 1}, base, {"7-Cyborg.mod": "a"}, set())
    assert s2.vals["7-Cyborg.mod"] == {"gigantic": True} and not [a for a in s2.added if a[0] == "7-Cyborg.mod"]


def test_dedupe_retargets_character_and_hides_copy():
    w, s = _hive_world(), S()
    w.M["c3"].refs = {"race": [Ref("8-Strangers.mod", 3, 0, 0)]}
    RD = {"race_cats": {"CHARACTER": ["race"]}, "items": [{"from": ["RACE", "Green Hive Prince", "8-Strangers.mod"], "to": ["RACE", "Hive Prince", "5346-stick_people.mod"]}]}
    w.find = lambda t, n, sid=None: w.M[sid]
    races.dedupe(w, s, RD)
    assert ("c3", "race", ["5346-stick_people.mod"]) in s.added
    assert ("c3", "race", ["8-Strangers.mod"]) in s.dels
    assert s.vals["8-Strangers.mod"] == {"playable": False}
    assert ("c3", "r:race>8-Strangers.mod") in s.overrides


def test_anim_auto_donor_by_mesh_and_name():
    donor = R("17-gamedata.quack", "Greenlander"); donor.values["male mesh"] = "a/human.mesh"; donor.refs = {"animation files": [Ref("A1"), Ref("A2")]}
    scr = R("57774-Newwworld.mod", "Screamer MkI"); scr.values["male mesh"] = "a/robot/v1.mesh"; scr.refs = {"animation files": [Ref("R1")]}
    sl = R("5-Steel.mod", "Steel Legion Screamer MkI"); sl.values["male mesh"] = "A/Robot/V1.mesh"; sl.refs = {}
    th = R("6-Th.mod", "Thrasher"); th.values["male mesh"] = "a/robot/shooter.mesh"; th.refs = {}
    an = R("7-An.mod", "Wolf"); an.values["male mesh"] = "a/animal/meshes/wolf.mesh"; an.refs = {}
    old = R("8-Old.mod", "Old Lady"); old.values["male mesh"] = "a/human.mesh"; old.refs = {}
    chars = [Ch("c%d" % i, r.sid) for i, r in enumerate([sl, th, an, old])]
    w = W([donor, scr, sl, th, an, old], {"17-gamedata.quack": "gamedata.base", "57774-Newwworld.mod": "gamedata.base"}, chars)
    w.find = lambda t, n, sid=None: w.M[sid]
    s = S()
    RA = {"enabled": True, "donor": ["RACE", "Greenlander", "17-gamedata.quack"], "mesh_rx": "human.mesh",
          "donors": [["^thrasher", ["RACE", "Screamer MkI", "57774-Newwworld.mod"]]]}
    races.anim_auto(w, s, RA)
    got = {a[0]: a[2] for a in s.added}
    assert got["5-Steel.mod"] == ["R1"] and got["6-Th.mod"] == ["R1"] and got["8-Old.mod"] == ["A1", "A2"]
    assert "7-An.mod" not in got                                                # animals keep their own skeleton moves


class A:
    """ARMOUR stub."""

    def __init__(self, sid, slot, allow=(), excl=()):
        self.sid, self.name, self.type_name = sid, sid, "ARMOUR"
        self.values = {"slot": slot}
        self.refs = {"races": [Ref(x) for x in allow], "races exclude": [Ref(x) for x in excl]}


def test_slot_gaps_planted_violation():
    items = [("goggles", 4, {"B"}, set()), ("hat", 3, set(), set()), ("belt", 14, set(), {"B"})]
    miss, extra = races.slot_gaps(items, "R", "B", {}, {})
    assert miss == ["goggles"] and extra == ["belt"]                # R is not on the goggles list, nor on the belt's exclude list; the hat is open to both
    items = [("goggles", 4, {"B", "R"}, set()), ("belt", 14, set(), {"B", "R"})]
    assert races.slot_gaps(items, "R", "B", {}, {}) == ([], [])             # R written beside B in both lists: equal
    miss, _ = races.slot_gaps([("hat", 3, set(), set())], "R", "B", {"no hats": True}, {})
    assert miss == ["hat"]                                                  # a flag the base does not have shuts the slot


def test_report_fails_when_a_mod_race_lacks_a_base_item():
    base, mod = R("1-b", "Base"), R("2-m", "Mod")
    for r in (base, mod):
        r.values["playable"] = True
    arm = A("a1", 4, allow=["1-b"])
    w = W([base, mod, arm], {"1-b": "gamedata.base"})
    st = {"base": {"2-m": "1-b"}, "how": {"2-m": "m"}, "before": {}}
    try:
        races.report(w, S(), st, {}, write=False)
        assert False, "report must fail: Mod is not on the goggles list of Base"
    except RuntimeError as e:
        assert "Mod" in str(e)
    arm.refs["races"].append(Ref("2-m"))
    out = races.report(w, S(), st, {}, write=False)
    assert out["races"][0]["missing"] == 0 and out["races"][0]["after"] == out["races"][0]["base_after"]
    st["how"]["2-m"] = "a"   # a loose base is listed, not enforced
    arm.refs["races"].pop()
    assert races.report(w, S(), st, {}, write=False)["races"][0]["missing"] == 1


def test_fit_as_adds_only_and_report_enforces_it():
    g, ast, can, copy = R("G", "Greenlander"), R("A", "Astartes (Elite)"), R("C", "Cannibal"), R("CC", "Cannibal Chief")
    cap = A("cap", 3, allow=["G"])
    own = A("own", 5, allow=["A"])                       # only the race's: stays
    banned = A("banned", 14, allow=["G"], excl=["A"])    # the author's exclusion stays
    open_ = A("open", 6, excl=["G"])                     # no allow list: never given one, the body's exclusion not copied
    w = W([g, ast, can, copy, cap, own, banned, open_], {})
    w.find = lambda t, n, sid=None: w.M[sid]
    FA = {"enabled": True, "items": [["^astartes", ["RACE", "Greenlander", "G"]], ["^cannibal$", ["RACE", "Greenlander", "G"]]]}
    fit = races.fit_bases(w, FA, {"CC": "C"})
    assert fit == {"A": "G", "C": "G", "CC": "G"}
    st = {"base": {"CC": "C"}, "how": {"CC": "m"}, "fit": fit, "before": {}}
    try:
        races.report(w, S(), st, {}, write=False)
        assert False, "report must fail: the cap is closed to Astartes"
    except RuntimeError as e:
        assert "Astartes" in str(e)
    s = S()
    races.fit_lists(w, s, fit)
    assert sorted(s.added) == [("banned", "races", ["C", "CC"]), ("cap", "races", ["A", "C", "CC"])] and not s.dels and not s.vals
    for sid, cat, targets in s.added:
        w.M[sid].refs[cat] += [Ref(t) for t in targets]
    out = races.report(w, S(), st, {}, write=False)
    assert [x["missing"] for x in out["races"]] == [0, 0, 0]


def test_slot_clone_footprint():
    import wardrobe
    sx = json.load(open(os.path.join(HERE, "..", "..", "rules", "streams", "wardrobe.json"), encoding="utf-8"))["slots_ext"]

    def size(w, h):
        return {"inventory footprint width": w, "inventory footprint height": h}
    assert wardrobe.fit_footprint(size(2, 2), sx["sections"]["armour:eyes"]) == {"inventory footprint height": 1}
    assert wardrobe.fit_footprint(size(4, 6), sx["sections"]["armour:neck"]) == size(2, 2)
    assert wardrobe.fit_footprint(size(2, 1), sx["sections"]["armour:eyes"]) == {}
    bad = A("necklace", sx["enum"]["armour:neck"])
    bad.values.update(size(4, 6))                                           # planted violation
    assert len(wardrobe.slot_misfits([bad], sx["enum"], sx["sections"])) == 1
    bad.values.update(size(2, 2))
    assert wardrobe.slot_misfits([bad], sx["enum"], sx["sections"]) == []


def test_monsters_keep_own_gear_and_lose_generic():
    fish = R("1-f", "Fishman", playable=False)
    fish.values.update({"no hats": False, "no shirts": False, "no shoes": False})
    own_hat = A("own_hat", 3, allow=["1-f"])                  # made for Fishmen: only they are on the list
    worn_legs = A("worn_legs", 6)                              # worn by a Fishman character in a mod's file
    body, hat, shirt, belt = A("body", 5), A("hat", 3), A("shirt", 8), A("belt", 14)
    shared = A("shared_hat", 3, allow=["1-f", "2-g"])         # generic: lists a human race too
    kmm_legs = A("kmm_legs", 6)                                # added by a KMM stream, not in the mods' files
    ch = Ch("c1", "1-f")
    ch.refs["clothing"] = [Ref("worn_legs"), Ref("kmm_legs"), Ref("own_hat")]
    ch.refs["weapons"] = [Ref("sword")]
    w = W([fish, own_hat, worn_legs, body, hat, shirt, belt, shared, kmm_legs], {}, [ch])
    orig = Ch("c1", "1-f")
    orig.refs["clothing"] = [Ref("worn_legs")]
    w.layers = [("Armour.mod", type("MF", (), {"items": [orig]})(), None)]
    s = S()
    RS = {"monster_rx": "^fishman$"}
    rep = races.monsters(w, s, RS, set())
    ex = {a[0] for a in s.added if a[1] == "races exclude"}
    assert ex == {"body", "hat", "belt", "shared_hat", "kmm_legs"}          # the shirt slot is shut by the flag, no exclude needed
    assert "own_hat" not in ex and "worn_legs" not in ex                   # own gear stays open
    assert s.vals["1-f"] == {"no shirts": True, "no shoes": True}          # no own shirt or boots: the flags close them
    assert ("shared_hat", "races", ["1-f"]) in s.dels                      # the generic allow-list entry goes
    assert ("c1", "clothing", ["kmm_legs"]) in s.dels                      # the character loses what is not its own
    assert rep["1-f"]["own"] == {"hat": 1, "legs": 1}


# ---------------------------------------------------------------- placeholder races (T-010)
class H:
    """Any record that holds race refs: an item, a group, a dialogue line, a weapon."""

    def __init__(self, sid, tname, **refs):
        self.sid, self.name, self.type_name, self.values = sid, sid, tname, {}
        self.refs = {k: [Ref(x, 0, 0, 0) for x in v] for k, v in refs.items()}


class SP(S):
    def change(self, sid, values=None, del_refs=None, **k):
        super().change(sid, values=values, del_refs=del_refs, **k)
        return object()


ACP = "Animation - Collection Pack.mod"
RP = {"enabled": True, "origins": [ACP], "keep": [],
      "list_cats": {"ARMOUR": ["races", "races exclude"], "CONTAINER": ["races", "races exclude"], "WEAPON": ["races"]},
      "inert": ["DIALOGUE.*", "DIALOGUE_LINE.*", "WEAPON.race damage"]}


def _acp_world():
    """Greenlander (vanilla), a live placeholder (a character wears it), a playable one, a grouped one, dead ones, a foreign unused race."""
    names = {"G": "gamedata.base", "L": ACP, "P": ACP, "GR": ACP, "D1": ACP, "D2": ACP, "D3": ACP, "DL": ACP, "F": "Other.mod"}
    rs = [R(k, k) for k in names]
    for r in rs:
        r.values["playable"] = r.sid == "P"
    org = dict(names)
    org.update({"c1": "x.mod", "c2": "x.mod", "a1": ACP, "a2": ACP, "a3": ACP, "a4": ACP, "a5": ACP, "w1": ACP, "grp": ACP, "dl": ACP, "co": ACP})
    w = W(rs, org, [Ch("c1", "G"), Ch("c2", "L")])
    items = [H("a1", "ARMOUR", **{"races exclude": ["G", "L", "D1", "D2", "DL", "F"], "races": []}),
             H("a2", "ARMOUR", races=["D1", "D2"]),                         # made only for dead races: stays closed to everybody
             H("a3", "ARMOUR", races=["G", "D1", "L"], **{"races exclude": ["D3"]}),
             H("a4", "ARMOUR", races=["P", "D2"]),
             H("a5", "ARMOUR", races=["F", "GR"]),
             H("w1", "WEAPON", races=["D3"], **{"race damage": ["D1", "D2"]}),
             H("grp", "RACE_GROUP", races=["GR", "G"]),
             H("dl", "DIALOGUE_LINE", **{"my race": ["DL"]}),
             H("co", "CONTAINER", races=["G", "D1"])]
    w.M.update({i.sid: i for i in items})
    return w


def _wears(w, dels, race, sid, cat_allow="races", cat_excl="races exclude"):
    """May `race` use the item after the deletions (the engine's rule: listed in `races exclude` = no, `races` not empty and not listed = no)."""
    gone = {c: set(t) for s_, c, t in dels if s_ == sid}
    it = w.M[sid]
    allow = {r.target for r in it.refs.get(cat_allow, [])} - gone.get(cat_allow, set())
    excl = {r.target for r in it.refs.get(cat_excl, [])} - gone.get(cat_excl, set())
    return races.allowed(allow, excl, race, 0, {})


def test_placeholders_dead_set():
    w = _acp_world()
    holders = [(i.type_name, c, [x.target for x in xs]) for i in w.M.values() if i.type_name != "RACE" for c, xs in i.refs.items()]
    rows = [(r.sid, w.origin.get(r.sid), races.is_van(w, r.sid), bool(r.values.get("playable"))) for r in w.M.values() if r.type_name == "RACE"]
    dead = races.dead_races(rows, holders, RP)
    assert dead == {"D1", "D2", "D3", "DL"}      # not: vanilla G, character's L, playable P, grouped GR, foreign F


def test_placeholders_unlink_keeps_every_live_reading():
    w, s = _acp_world(), SP()
    out = races.unlink_placeholders(w, s, RP)
    assert out["dead"] == {"D1", "D2", "D3", "DL"}
    dels = {(a, b): c for a, b, c in s.dels}
    assert dels[("a1", "races exclude")] == ["D1", "D2", "DL"]
    assert dels[("a2", "races")] == ["D2"]                  # the allow list keeps one entry: still closed to every live race
    assert dels[("a3", "races")] == ["D1"] and dels[("a3", "races exclude")] == ["D3"]
    assert dels[("a4", "races")] == ["D2"] and dels[("co", "races")] == ["D1"]
    assert not [k for k in dels if k[0] in ("a5", "grp", "dl", "w1")]    # group, dialogue, damage bonus untouched; w1 allow list holds only a dead race: kept
    for live in ("G", "L", "P", "GR", "F"):                 # every race that exists in the world reads every item as before
        for sid in ("a1", "a2", "a3", "a4", "a5", "co"):
            assert _wears(w, s.dels, live, sid) == _wears(w, [], live, sid), (live, sid)
    assert s.report["race_placeholder_refs_unlinked"] == 8 and s.report["race_placeholder_races"] == 4
    assert s.report["race_placeholder_allow_lists_kept_one"] == 2
    assert ("a1", "r:races exclude>D1") in s.overrides


def test_placeholders_character_and_clothing_still_resolve():
    w, s = _acp_world(), SP()
    ch = w.M["c2"]
    ch.refs["clothing"] = [Ref("a3", 0, 0, 0), Ref("a1", 0, 0, 0)]
    races.unlink_placeholders(w, s, RP)
    for c in ("c1", "c2"):                                   # character race and worn items are not edited by the step
        assert not [d for d in s.dels if d[0] == c]
    assert _wears(w, s.dels, "L", "a3") and _wears(w, s.dels, "G", "a3")      # worn before, worn after
    assert not _wears(w, s.dels, "L", "a1") and not _wears(w, s.dels, "G", "a1")


def test_placeholders_check_catches_planted_violation():
    before = {("i", "races"): ["D1", "D2"], ("j", "races exclude"): ["L", "D1"]}
    dead = {"D1", "D2"}
    assert races.check_unlink(before, races.unlink_plan(before, dead), dead) == []
    assert races.check_unlink(before, {("i", "races"): ["D1", "D2"]}, dead)                    # emptied allow list
    assert races.check_unlink(before, {("j", "races exclude"): ["L"]}, dead)                   # live race dropped
    assert races.check_unlink(before, {("k", "races"): ["D1"]}, dead)                          # plan for a missing list


def test_placeholders_off_and_rules():
    w, s = _acp_world(), SP()
    assert races.unlink_placeholders(w, s, {"enabled": False}) is None and not s.dels
    rp = FIX["race_placeholders"]
    assert rp["enabled"] and rp["origins"] == [ACP] and "RACE_GROUP" not in rp["list_cats"]


if __name__ == "__main__":
    fails = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            try:
                f()
                print("ok  ", k)
            except AssertionError as e:
                fails += 1
                print("FAIL", k, e)
    sys.exit(1 if fails else 0)
