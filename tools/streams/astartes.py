"""The Astartes are treated as humans who arouse wariness (playtest word 29.11, docs/ideas/mod-adaptation.md X1).

Called by fix.build() after every step that adds dialogues and after living (it reads the street dialogues). Rules
rules/streams/fix.json `astartes`, three rows with their own switches and counters (prefix astartes_). Data only; no
equipment, race groups, damage bonuses or relations.

  union   every DIALOGUE and DIALOGUE_LINE whose `target race`, `my race`, `my subrace` or `no target race` names the human race
          (Greenlander) names the three Astartes races too, with the values of the Greenlander ref. Additions only. A race is
          passed over on a line when a sibling line (same parent) already names it for the same person: the author gave it a
          line of its own; and where the addition would admit and exclude it at once. Late world mods (Reactive World) included.
  wary    own short barks: guards, traders and town civilians who see a neutral Astartes (player or NPC). Rare, long
          repetition limit, one at a time, no effects. Never said by a player's, hired or enslaved character.
  street  each street check dialogue (tools/streams/street.py, tag KMM_Street) gets a second, low-chance copy for an Astartes
          target: the same conditions and lines, so the same law for the player and for NPCs.
New records have fixed sids (`sid_base` + offset, 796000-796999) in the stream's own mod; the sequential sids do not move."""
import kmod
from kmod import DELETED_REF, F32, Ref

HUMAN_CATS = ("target race", "my race", "my subrace", "no target race")
SIBLING_GROUP = {"target race": ("target race",), "my race": ("my race", "my subrace"), "my subrace": ("my race", "my subrace")}
OPPOSITE = {"target race": "no target race", "no target race": "target race"}
TYPES = ("DIALOGUE", "DIALOGUE_LINE")
T_ME, T_TARGET = 0, 1
CE_EQUALS = 0
DC_TARGET_IN_TALKING_RANGE, DC_IS_ENEMY, DC_IS_ALLY, DC_IS_PLAYER = 16, 25, 24, 36
DC_IS_KO, DC_IN_COMBAT, DC_IS_SLAVE, DC_HAS_AI_CONTRACT = 41, 56, 59, 78
EV_SEE_NEUTRAL = 3
OFF = {"cond": (0, 100), "line": (100, 200), "dialogue": (200, 300), "street": (300, 1000)}


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != DELETED_REF]


def apply(ctx, s, R):
    if not R.get("enabled"):
        s.report["astartes_off"] += 1
        return
    races = [x for x in R["races"] if x in ctx.M and ctx.M[x].type_name == "RACE" and ctx.in_game(x)]
    s.report["astartes_race_missing"] += len(R["races"]) - len(races)
    if not races:
        return
    if R["union"].get("enabled"):
        union(ctx, s, R["human"], races)
    new = _Records(s, ctx, int(R["sid_base"]))
    if R["wary"].get("enabled"):
        wary(ctx, s, R["wary"], races, new)
    if R["street"].get("enabled"):
        street(ctx, s, R["street"], races, new)


# ---------------------------------------------------------------- union
def _view(ctx, s):
    """The dialogue records as the game gets them: the context with this stream's pending changes, plus the records only the
    late world mods make. -> (records by sid, sids of the late ones)."""
    view = {}
    for sid in set(ctx.M) | set(s.mb.items):
        it = s.mb.resolve(sid) if sid in s.mb.items else ctx.M[sid]
        if it is not None and it.type_name in TYPES and ctx.in_game(sid):
            view[sid] = it
    late = set()
    if getattr(ctx, "late", None):
        import rw_world
        for sid, it in rw_world.full_view(ctx).items():
            if sid not in ctx.M and sid not in view and it.type_name in TYPES and ctx.in_game(sid):
                view[sid] = it
                late.add(sid)
    return view, late


def _add(ctx, s, sid, src, cat, refs, late):
    if not late:
        s.add_refs(sid, cat, refs)
        return
    it = s.mb.items.get(sid)
    if it is None:   # a record of a late world mod: a change of its own, outside the streams' view (behavior.tribes_seed)
        it = s.mb.items[sid] = kmod.Item(src.type, 0, src.name, sid, kmod.CHANGE_CHANGED | (1 << 4))
        s.late_sids.add(sid)
        ctx.late_items[sid] = src
        ctx.origin.setdefault(sid, sid.split("-", 1)[1])
    it.refs.setdefault(cat, []).extend(refs)


def union(ctx, s, human, races):
    view, late = _view(ctx, s)
    siblings = {}
    for it in view.values():
        group = [r.target for r in _live(it, "lines")]
        for sid in group:
            siblings.setdefault(sid, set()).update(x for x in group if x != sid)
    plan = []   # decided on the untouched view, so the order of records does not matter
    for sid in sorted(view):
        it = view[sid]
        for cat in HUMAN_CATS:
            base = next((r for r in _live(it, cat) if r.target == human), None)
            if base is None:
                continue
            have = {r.target for r in _live(it, cat)}
            against = {r.target for r in _live(it, OPPOSITE[cat])} if cat in OPPOSITE else set()
            covered = set()
            for o in siblings.get(sid, ()):
                if o in view:
                    covered.update(r.target for c in SIBLING_GROUP.get(cat, ()) for r in _live(view[o], c))
            add = []
            for race in races:
                if race in have:
                    s.report["astartes_union_kept"] += 1
                elif race in against:
                    s.report["astartes_union_skip_opposite"] += 1
                elif race in covered:
                    s.report["astartes_union_skip_sibling"] += 1
                else:
                    add.append(Ref(race, base.v0, base.v1, base.v2))
            if add:
                plan.append((sid, cat, add))
    for sid, cat, add in plan:
        _add(ctx, s, sid, view[sid], cat, add, sid in late)
        key = f"{view[sid].type_name}.{cat}"
        s.report["astartes_union_records:" + key] += 1
        s.report["astartes_union_refs:" + key] += len(add)
        if sid in late:
            s.report["astartes_union_late_records"] += 1


# ---------------------------------------------------------------- own records
class _Records:
    def __init__(self, s, ctx, base):
        self.s, self.ctx, self.base = s, ctx, base
        self.n, self.conds = {k: 0 for k in OFF}, {}

    def new(self, kind, tname, name, **kw):
        offset = OFF[kind][0] + self.n[kind]
        if offset >= OFF[kind][1]:
            raise RuntimeError(f"astartes: too many {kind} records")
        self.n[kind] += 1
        sid = f"{self.base + offset}-{self.s.mb.filename}"
        if sid in self.ctx.M or sid in self.s.mb.items:
            raise RuntimeError(f"astartes: sid {sid} is taken")
        return self.s.new(tname, name, sid=sid, **kw)

    def cond(self, cname, who, value):
        key = (cname, who)
        if key not in self.conds:
            self.conds[key] = self.new("cond", "DIALOG_ACTION", "DIALOG_ACTION",
                                       values={"compare by": CE_EQUALS, "condition name": cname, "tag": 0, "who": who}).sid
        return Ref(self.conds[key], value, 0, 0)


def wary(ctx, s, R, races, new):
    for role, spec in sorted(R["roles"].items()):
        packages = [p for p in spec["packages"] if p in ctx.M and ctx.M[p].type_name == "DIALOGUE_PACKAGE" and ctx.in_game(p)]
        s.report["astartes_wary_package_missing"] += len(spec["packages"]) - len(packages)
        if not packages:
            continue
        line = new.new("line", "DIALOGUE_LINE", f"KMM wary of Astartes: {role}", values=dict(
            {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
             "speaker": T_ME, "target is type": 0}, **{f"text{i}": t for i, t in enumerate(spec["texts"])}))
        conds = [new.cond(DC_IS_PLAYER, T_ME, 0), new.cond(DC_HAS_AI_CONTRACT, T_ME, 0), new.cond(DC_IS_SLAVE, T_ME, 0),
                 new.cond(DC_IN_COMBAT, T_ME, 0), new.cond(DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1),
                 new.cond(DC_IS_ENEMY, T_TARGET, 0), new.cond(DC_IS_ALLY, T_TARGET, 0), new.cond(DC_IS_KO, T_TARGET, 0)]
        d = new.new("dialogue", "DIALOGUE", f"KMM wary of Astartes: {role}", values={
            "for enemies": False, "locked": False, "monologue": True, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(R["chance"])),
            "repetition limit": int(R["repetition_limit"]), "score bonus": 0, "target is type": 0, "tag": "KMM_Astartes"},
            refs={"conditions": conds, "lines": [Ref(line.sid, 0, 0, 0)], "target race": [Ref(x, 0, 0, 0) for x in races]})
        for p in packages:
            s.add_refs(p, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
            s.report["astartes_wary_packages"] += 1
        s.report["astartes_wary_dialogues"] += 1


def street(ctx, s, R, races, new):
    checks = {sid for sid, it in s.mb.items.items() if it.type_name == "DIALOGUE" and it.values.get("tag") == "KMM_Street"}
    hung = sorted((p, r.target, r.v0) for p, it in s.mb.items.items() if it.type_name == "DIALOGUE_PACKAGE"
                  for r in _live(it, "dialogs") if r.target in checks)
    made = {}
    for package, src, event in hung:
        if src not in made:
            it = s.mb.items[src]
            refs = {c: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for c, v in it.refs.items()}
            refs["target race"] = [Ref(x, 0, 0, 0) for x in races]
            made[src] = new.new("street", "DIALOGUE", it.name.replace("KMM street check", "KMM street check, Astartes"), values=dict(
                it.values, **{"chance temporary": F32(float(R["chance"])), "tag": "KMM_Astartes"}), refs=refs).sid
            s.report["astartes_street_dialogues"] += 1
        s.add_refs(package, "dialogs", [Ref(made[src], event, 0, 0)])
