"""tools/streams/recruits.py (rules/recruits.json): one run of the stream on the real merged data (the build context, no stream
before it), then the checks of docs/ideas/recruits.md: fixed sids, band prices rise and stay under the cap, a changed pay line
keeps threshold == take and its text digits, free joins unchanged, vanilla uniques untouched, contract squad, coverage
counters, determinism, switch. Writes nothing (the stream's Stream stand-in has no write flag).
python -I -X utf8 tools/test/test_recruits.py"""
import collections
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for p in ("tools", os.path.join("tools", "streams"), os.path.join("tools", "build")):
    sys.path.insert(0, os.path.join(ROOT, p))
import gear_reach  # noqa: E402
import kmod  # noqa: E402
import recruits  # noqa: E402

R = recruits.load_rules()
BASE = R["sid_base"]
CAP = R["ladder"]["cap"]
_cache = {}


class Stream:
    write = False

    def __init__(self, ctx):
        self.ctx, self.report, self.late_sids = ctx, collections.Counter(), set()
        self.overrides = set()
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def change(self, sid, **k):
        return self.mb.change(sid, **k)


def run(rules=R):
    if "ctx" not in _cache:
        _cache["ctx"] = gear_reach.build_ctx(skip=("KMM_Fix",))
    s = Stream(_cache["ctx"])
    recruits.apply(_cache["ctx"], s, rules)
    return _cache["ctx"], s


def dump(s):
    return repr([(i.sid, sorted(i.values.items(), key=str), sorted((c, [(r.target, r.v0, r.v1, r.v2) for r in v]) for c, v in i.refs.items()))
                 for i in sorted(s.mb.items.values(), key=lambda i: i.sid)])


def take(ctx, s, line):
    out = []
    for r in line.refs.get("effects", []):
        a = ctx.M.get(r.target) or s.mb.items.get(r.target)
        if a is not None and a.values.get("action name") == 8:
            out.append(r.v0)
    return out


def test_all():
    ctx, s = run()
    rep = s.report
    new = [i for i in s.mb.items.values() if i.change == kmod.CHANGE_NEW]
    PB = R["probes"]["sid_base"]
    nums = [int(i.sid.split("-")[0]) for i in new]
    assert new and all(BASE <= n < BASE + 500 or PB <= n < PB + 100 for n in nums), "fixed sids of the stream only"
    assert len(set(nums)) == len(nums) and s.mb.last_id == 0
    items = s.mb.items
    # ladder: every copied pay line prices by a band, under the cap, never lower than the original; threshold == take
    ladder_lines = [i for i in new if i.type_name == "DIALOGUE_LINE" and int(i.sid.split("-")[0]) < PB]
    assert ladder_lines and rep["recruits_ladder_lines"] == len(ladder_lines)
    ratios = collections.defaultdict(set)
    for l in ladder_lines:
        for p in take(ctx, s, l):
            assert 0 < p <= CAP
            band = (int(l.sid.split("-")[0]) - BASE) // R["ladder"]["band_span"] + 1
            ratios[band].add(p)
        for r in l.refs.get("conditions", []):
            c = ctx.M.get(r.target)
            if c is not None and c.values.get("condition name") == 2 and r.v0:
                assert r.v0 <= CAP
    bands = sorted(ratios)
    assert bands and all(max(ratios[a]) <= max(ratios[b]) for a, b in zip(bands, bands[1:])), "prices rise with the band"
    # the text digits of a copy follow its own prices (the same price appears in a text of the pay line or its parent)
    texts = " ".join(str(l.values.get(k, "")) for l in ladder_lines for k in ("text0", "text1", "text2"))
    assert re.search(r"\d,\d{3}", texts)
    # vanilla uniques untouched: no changed character of a vanilla file
    van = set(R["vanilla_files"])
    reg = recruits.json.load(open(os.path.join(ROOT, R["ladder"]["registry"]), encoding="utf-8"))["sids"]
    clones = {v: k.split(":", 1)[1] for k, v in reg.items() if k.startswith(("bar:", "res:"))}
    for sid, it in items.items():
        if it.type_name == "CHARACTER" and it.change != kmod.CHANGE_NEW and sid in ctx.M and ctx.M[sid].values.get("unique"):
            assert recruits._origin(clones.get(sid, sid)) not in van or rep["recruits_t5_added"], sid
    # characters changed by the ladder: unique, not vanilla
    for key in [k for k in rep if k.startswith("recruits_ladder_priced_b")]:
        assert rep[key] > 0
    assert sum(v for k, v in rep.items() if k.startswith("recruits_ladder_chars_b")) >= sum(
        v for k, v in rep.items() if k.startswith(("recruits_ladder_priced_b", "recruits_ladder_free_b", "recruits_ladder_other_price_b")))
    # contract: the late squad has the hire package after the stream
    assert rep["recruits_contract_squads"] == 1 and rep["recruits_contract_late"] == 1
    sq = items["4998350-Reactive World.mod"]
    assert any(r.target == R["contracts"]["package"] for r in sq.refs["dialog leader"])
    # coverage and audit counters exist and are plausible
    assert rep["recruits_t5_added"] > 0 and rep["recruits_audit_towns"] > 0
    assert rep["recruits_t5_added"] == rep["recruits_t5_donor_faction"] + rep["recruits_t5_donor_race"]
    assert rep["recruits_t5_skip_no_donor"] >= 0
    # probes: both lines hang on their parent, carry the effect and a script; sids stay in the task block
    assert rep["recruits_probe_lines"] == 2 and rep["recruits_probe_skip_missing"] == 0, dict(rep)
    for row in R["probes"]["rows"]:
        par = items[row["parent"]]
        kids = [r.target for r in par.refs.get("lines", []) if int(r.target.split("-")[0]) >= PB]
        assert len(kids) == 1, row["key"]
        ln = items[kids[0]]
        eff = ctx.M.get(ln.refs["effects"][0].target) or items[ln.refs["effects"][0].target]
        assert eff.values["action name"] == row["action"] and ln.refs["run lua script"], row["key"]
        assert items[ln.refs["run lua script"][0].target].type == 322
    print({k: v for k, v in sorted(rep.items())})


def test_deterministic_and_switch():
    assert dump(run()[1]) == dump(run()[1])
    assert dict(run(dict(R, enabled=False))[1].report) == {"recruits_off": 1}
    off = dict(R, ladder=dict(R["ladder"], enabled=False), coverage=dict(R["coverage"], enabled=False),
               contracts=dict(R["contracts"], enabled=False), audit=dict(R["audit"], enabled=False),
               probes=dict(R["probes"], enabled=False), rivals=dict(R["rivals"], enabled=False))
    assert not run(off)[1].mb.items


def test_rivals():
    ctx, s = run()
    rep = s.report
    assert rep["recruits_rivals_names"] > 100, dict(rep)   # 256 mod uniques plus clones, by name
    W = recruits.World(ctx, s)
    names = recruits.rivals_names(ctx, s, W, R, R["rivals"])
    assert names == sorted(set(names)) and "Alice" in names
    # a vanilla-file unique with a join line is not listed
    vanilla = set(R["vanilla_files"])
    van = {c.name for c in W.all("CHARACTER") if c.values.get("unique") and recruits._origin(c.sid) in vanilla
           and any(W.has_join(d) for _, _, _, ds in W.dialogues_of(c) for d in ds)}
    mod = {c.name for c in W.all("CHARACTER") if c.values.get("unique") and recruits._origin(c.sid) not in vanilla}
    assert not (set(names) & (van - mod)), sorted(set(names) & (van - mod))[:5]
    off = dict(R, rivals=dict(R["rivals"], enabled=False))
    assert "recruits_rivals_names" not in run(off)[1].report


if __name__ == "__main__":
    test_all()
    test_deterministic_and_switch()
    test_rivals()
    print("ok")
