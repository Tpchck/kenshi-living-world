"""Recruits belong to places and the strong have prices (docs/ideas/recruits.md; playtest 30.11, ADR 0016).

Called by fix.build() after astartes (every dialogue it copies already names the Astartes races) and after bar_caps (its
clones of bar characters exist). Rules rules/recruits.json, four parts with their own switches and counters (recruits_):

  audit      R9, report only: join-capable characters of the `bar squads` and `residents` of every placed town, with owner
             faction and race, matched against the race treatment table; the rows go to build/recruits_audit.json.
  coverage   T5: reachable non-unique characters of the recruitable NPC classes without a join-after-defeat package get the
             package set of covered characters of the same race, class and faction, else race and class.
  contracts  R11: the hire package on the `dialog leader` of listed squads that field hired captains without a contract.
  ladder     R8: mod unique characters of skill 50 and more get a copy of the RecruitPrisoners pay branch priced by band.
             Lines that ask money are scaled, free joins stay free (counted), the join lines below stay shared.

New records have fixed sids (sid_base .. +499) in KMM_Fix.mod. Data only; no runtime call."""
import collections
import json
import os
import re

import kmod
from kmod import DELETED_REF, F32, FilePath, Ref

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MEMBERS = ("leader", "squad", "squad2", "squad3", "choosefrom list")
SQUAD_NEXT = ("housemates", "slaves", "prisoners", "choosefrom list")
SQUAD_FROM = {"TOWN": ("residents", "bar squads", "default resident", "roaming squads"),
              "BIOME_GROUP": ("homeless spawns",), "BIOMES": ("homeless spawns",),
              "FACTION_CAMPAIGN": ("squads to use",), "ROAD": ("spawns",), "BUILDING": ("spawns", "squad"),
              "SINGLE_DIPLOMATIC_ASSAULT": ("main squad",), "FACTION": ("squads",)}
SQUADS = ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")
DIALOG_CATS = ("dialogue package", "dialogue")
DA_TAKE_MONEY, DA_JOIN_WITH_EDIT, DA_JOIN_FAST = 8, 3, 18
DC_PLAYERMONEY = 2


def load_rules():
    return json.load(open(os.path.join(ROOT, "rules", "recruits.json"), encoding="utf-8"))


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != DELETED_REF]


def _origin(sid):
    return sid.split("-", 1)[1] if "-" in sid else ""


def edit_refs(ctx, s, sid, cat, add=(), drop=()):
    """Add refs to and drop targets from a record: a record of this build is changed in place, a context record by a delta."""
    cur = s.mb.items.get(sid)
    if cur is not None and cur.change == kmod.CHANGE_NEW:
        refs = [r for r in cur.refs.get(cat, []) if r.target not in drop]
        have = {r.target for r in refs}
        cur.refs[cat] = refs + [r for r in add if r.target not in have]
        return True
    if sid not in ctx.M:
        return False
    kw = {}
    if add:
        kw["set_refs"] = {cat: list(add)}
    if drop:
        kw["del_refs"] = {cat: list(drop)}
    return s.change(sid, **kw) is not None


class World:
    """The records as the game gets them from the context plus this stream's pending changes (read only, cached)."""

    def __init__(self, ctx, s):
        self.ctx, self.s, self.cache, self.idx = ctx, s, {}, None
        self._join, self._pay, self._closure = {}, {}, {}

    def get(self, sid):
        if sid in self.cache:
            return self.cache[sid]
        it = self.s.mb.resolve(sid) if sid in self.s.mb.items else self.ctx.M.get(sid)
        if it is not None and (it.values.get("REMOVED") is True or it.values.get("DELETED") is True
                               or (sid not in self.s.mb.items and not self.ctx.in_game(sid))):
            it = None
        self.cache[sid] = it
        return it

    def all(self, tname):
        if self.idx is None:
            self.idx = collections.defaultdict(list)
            for sid in sorted(set(self.ctx.M) | set(self.s.mb.items)):
                it = self.get(sid)
                if it is not None:
                    self.idx[it.type_name].append(sid)
        return [self.get(x) for x in self.idx.get(tname, [])]

    def name(self, sid):
        it = self.get(sid)
        return (it.name or sid) if it is not None else sid

    # ---- dialogue graph
    def line_ids(self, d):
        return [r.target for r in _live(d, "lines") if self.get(r.target) is not None]

    def closure(self, dsid):
        """Line sids below a dialogue (or a line), memoised per dialogue."""
        if dsid in self._closure:
            return self._closure[dsid]
        seen, todo = set(), self.line_ids(self.get(dsid))
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            todo += self.line_ids(self.get(x))
        self._closure[dsid] = seen
        return seen

    def actions(self, line):
        out = []
        for r in _live(line, "effects"):
            a = self.get(r.target)
            if a is not None and a.type_name == "DIALOG_ACTION":
                out.append((a.values.get("action name"), r.v0, r.target))
        return out

    def has_join(self, dsid):
        if dsid not in self._join:
            self._join[dsid] = any(a[0] in (DA_JOIN_WITH_EDIT, DA_JOIN_FAST) for x in self.closure(dsid)
                                   for a in self.actions(self.get(x)))
        return self._join[dsid]

    def has_pay(self, dsid):
        if dsid not in self._pay:
            self._pay[dsid] = any(a[0] == DA_TAKE_MONEY and a[1] > 0 for x in self.closure(dsid) for a in self.actions(self.get(x)))
        return self._pay[dsid]

    def dialogues_of(self, c):
        """[(category, ref, package sid or None, [dialogue sids])] of a character's dialogue refs."""
        out = []
        for cat in DIALOG_CATS:
            for r in _live(c, cat):
                t = self.get(r.target)
                if t is None:
                    continue
                if t.type_name == "DIALOGUE_PACKAGE":
                    out.append((cat, r, r.target, [x.target for x in _live(t, "dialogs") if self.get(x.target) is not None]))
                elif t.type_name == "DIALOGUE":
                    out.append((cat, r, None, [r.target]))
        return out

    def combat(self, c):
        for r in _live(c, "stats"):
            st = self.get(r.target)
            if st is not None and st.values.get("attack") is not None and st.values.get("defence") is not None:
                return (st.values["attack"] + st.values["defence"]) / 2
        return c.values.get("combat stats", 0) or 0

    def reachable(self):
        """Characters of squads that some source places (towns of the placed set, homeless spawns, campaigns, roads, buildings,
        faction squad lists), with the squads they hold in housemates, slaves, prisoners and choose lists."""
        towns = None
        try:
            import gear_reach
            towns = gear_reach.placed_towns(self.ctx)
        except Exception:
            towns = None
        src = set()
        for tname, cats in SQUAD_FROM.items():
            for it in self.all(tname):
                if tname == "TOWN" and towns is not None and it.sid not in towns:
                    continue
                for cat in cats:
                    for r in _live(it, cat):
                        t = self.get(r.target)
                        if t is not None and t.type_name in SQUADS:
                            src.add(r.target)
        todo = sorted(src)
        while todo:
            q = self.get(todo.pop())
            for cat in SQUAD_NEXT:
                for r in _live(q, cat):
                    t = self.get(r.target)
                    if t is not None and t.type_name in SQUADS and r.target not in src:
                        src.add(r.target)
                        todo.append(r.target)
        chars = set()
        for q in src:
            for cat in MEMBERS:
                for r in _live(self.get(q), cat):
                    t = self.get(r.target)
                    if t is not None and t.type_name == "CHARACTER":
                        chars.add(r.target)
        return chars


def apply(ctx, s, R):
    if not R.get("enabled"):
        s.report["recruits_off"] += 1
        return
    W = World(ctx, s)
    if (R.get("audit") or {}).get("enabled"):
        audit(ctx, s, W, R["audit"])
    if (R.get("rivals") or {}).get("enabled"):
        rivals(ctx, s, W, R, R["rivals"])
    if (R.get("coverage") or {}).get("enabled"):
        coverage(ctx, s, W, R["coverage"])
    if (R.get("contracts") or {}).get("enabled"):
        contracts(ctx, s, W, R["contracts"])
    if (R.get("ladder") or {}).get("enabled"):
        ladder(ctx, s, W, R, R["ladder"])
    if (R.get("probes") or {}).get("enabled"):
        probes(ctx, s, W, R["probes"])


# ---------------------------------------------------------------- R9 audit
def audit(ctx, s, W, A):
    treat = [(re.compile(t["owner_rx"], re.I), re.compile(t["race_rx"], re.I), t["note"]) for t in A.get("treatment", [])]
    towns = None
    try:
        import gear_reach
        towns = gear_reach.placed_towns(ctx)
    except Exception:
        pass
    rows = []
    for t in W.all("TOWN"):
        if towns is not None and t.sid not in towns:
            continue
        owner = next((W.name(r.target) for r in _live(t, "faction")), None)
        s.report["recruits_audit_towns"] += 1
        for cat in ("bar squads", "residents"):
            for r in _live(t, cat):
                q = W.get(r.target)
                if q is None or q.type_name not in SQUADS:
                    continue
                for mc in MEMBERS[:4]:
                    for m in _live(q, mc):
                        c = W.get(m.target)
                        if c is None or c.type_name != "CHARACTER":
                            continue
                        if not any(W.has_join(d) for _, _, _, ds in W.dialogues_of(c) for d in ds):
                            continue
                        race = ", ".join(W.name(x.target) for x in _live(c, "race")[:1])
                        note = next((n for o, rr, n in treat if owner and o.search(owner) and rr.search(race)), None)
                        s.report["recruits_audit_rows"] += 1
                        if note:
                            s.report["recruits_audit_mismatch"] += 1
                        rows.append({"town": t.name, "sid": t.sid, "owner": owner, "list": cat, "squad": q.name,
                                     "character": c.name, "race": race, "mismatch": note})
    if getattr(s, "write", False) and A.get("report_file"):
        with open(os.path.join(ROOT, A["report_file"]), "w", encoding="utf-8") as f:
            json.dump({"_doc": "tools/streams/recruits.py audit (R9): join-capable characters of town bar squads and residents; no move.",
                       "rows": rows}, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- T11 rivals
def rivals_names(ctx, s, W, R, V):
    """Names of the mod unique characters a rival faction may claim in a bar (KMM_RecruitRace): a unique of a mod (not a vanilla
    file; a clone of a bar-capped character answers for its original) that a squad source reaches and that can be joined or hired
    (a join action below its dialogue, or the guild hire dialogue). Names, because the runtime reads the name of the character."""
    vanilla = set(R["vanilla_files"])
    clone_of = {}
    try:
        reg = json.load(open(os.path.join(ROOT, R["ladder"]["registry"]), encoding="utf-8")).get("sids", {})
        for k, v in reg.items():
            if k.startswith(("bar:", "res:")):
                clone_of[v] = k.split(":", 1)[1]
    except (OSError, KeyError):
        pass
    hire = V.get("hire_dialogue")
    names = set()
    for sid in W.reachable():
        c = W.get(sid)
        if c is None or not c.values.get("unique"):
            continue
        if _origin(clone_of.get(c.sid, c.sid)) in vanilla:
            continue
        rows = W.dialogues_of(c)
        join = any(W.has_join(d) for _, _, _, ds in rows for d in ds)
        hired = bool(hire) and any(d == hire for _, _, _, ds in rows for d in ds)
        if not (join or hired):
            continue
        s.report["recruits_rivals_join" if join else "recruits_rivals_hire"] += 1
        if c.name:
            names.add(c.name)
    s.report["recruits_rivals_names"] += len(names)
    return sorted(names)


def rivals(ctx, s, W, R, V):
    names = rivals_names(ctx, s, W, R, V)
    if getattr(s, "write", False) and V.get("file"):
        dst = os.path.join(ROOT, V["file"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"_doc": "tools/streams/recruits.py rivals (T11): mod unique characters KMM_RecruitRace lets a rival faction claim.",
                       "names": names}, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- T5 coverage
def coverage(ctx, s, W, C):
    origin = re.compile(C["origin_rx"])
    classes = set(C["classes"])
    dlg = {d.sid for d in W.all("DIALOGUE") if origin.search(_origin(d.sid))}
    pk = {p.sid for p in W.all("DIALOGUE_PACKAGE") if any(r.target in dlg for r in _live(p, "dialogs"))}
    mine = dlg | pk
    reach = W.reachable()
    groups, groups2 = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    want = []

    def keys(c):
        race = tuple(sorted(r.target for r in _live(c, "race")))
        return (race, c.values.get("NPC class"), tuple(sorted(r.target for r in _live(c, "faction")))), (race, c.values.get("NPC class"))

    for sid in sorted(reach):
        c = W.get(sid)
        if c is None or c.values.get("slave"):
            continue
        have = frozenset((cat, r.target, r.v0, r.v1, r.v2) for cat in DIALOG_CATS for r in _live(c, cat) if r.target in mine)
        k1, k2 = keys(c)
        if have:
            groups[k1][have] += 1
            groups2[k2][have] += 1
        elif c.values.get("NPC class") in classes:
            if c.values.get("unique"):
                s.report["recruits_t5_skip_unique"] += 1
            else:
                want.append(sid)

    def pick(counter):
        return sorted(counter.items(), key=lambda kv: (-kv[1], sorted(kv[0])))[0][0]

    for sid in want:
        c = W.get(sid)
        k1, k2 = keys(c)
        if k1 in groups:
            chosen, how = pick(groups[k1]), "faction"
        elif k2 in groups2:
            chosen, how = pick(groups2[k2]), "race"
        else:
            s.report["recruits_t5_skip_no_donor"] += 1
            continue
        for cat in DIALOG_CATS:
            add = [Ref(t, v0, v1, v2) for cc, t, v0, v1, v2 in sorted(chosen) if cc == cat]
            if add:
                edit_refs(ctx, s, sid, cat, add=add)
        s.report["recruits_t5_added"] += 1
        s.report["recruits_t5_donor_" + how] += 1


# ---------------------------------------------------------------- R11 contracts
def contracts(ctx, s, W, K):
    pkg = K["package"]
    if W.get(pkg) is None:
        s.report["recruits_contract_package_missing"] += 1
        return
    for row in K["squads"]:
        sid, cat = row["squad"], row["cat"]
        q = W.get(sid)
        late = False
        if q is None:
            import rw_world
            q = rw_world.full_view(ctx).get(sid) if getattr(ctx, "late", None) else None
            late = q is not None
        if q is None:
            s.report["recruits_contract_skip_missing"] += 1
            continue
        if any(r.target == pkg for r in _live(q, cat)):
            s.report["recruits_contract_skip_has"] += 1
            continue
        if late:
            import astartes
            astartes._add(ctx, s, sid, q, cat, [Ref(pkg, 1, 0, 0)], True)
            s.report["recruits_contract_late"] += 1
        elif not edit_refs(ctx, s, sid, cat, add=[Ref(pkg, 1, 0, 0)]):
            s.report["recruits_contract_skip_missing"] += 1
            continue
        s.report["recruits_contract_squads"] += 1


# ---------------------------------------------------------------- R12 / L13 probes
def probes(ctx, s, W, P):
    """Two first-call probes, one player line each: a dialogue effect (CHOOSE_RECRUITING 45 / CHOOSE_PRISONER_BAIL 43) that the engine is
    not known to run for these speakers, plus a "run lua script" ref that writes one KMM_Probe line to logs/probe.log when it is said.
    Records of the fixed sid block only; a vanilla or mod record is changed only by one `lines` ref on its parent line."""
    n = 0
    for row in P["rows"]:
        parent = row["parent"]
        if W.get(parent) is None:
            s.report["recruits_probe_skip_missing"] += 1
            continue
        base = int(P["sid_base"]) + int(row["at"])
        sids = [f"{base + k}-{s.mb.filename}" for k in range(3)]
        if any(x in ctx.M or x in s.mb.items for x in sids):
            raise RuntimeError("recruits: probe sid is taken")
        eff = row.get("action_record")
        if eff is None:
            eff = s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=sids[0], values={"action name": int(row["action"])}).sid
        elif W.get(eff) is None:
            s.report["recruits_probe_skip_missing"] += 1
            continue
        fn = "kmm_probe_%s.lua" % row["key"]
        if getattr(s, "write", False):
            d = os.path.join(ROOT, P["dir"])
            os.makedirs(d, exist_ok=True)
            body = "\n".join(["-- KMM_Probe: a probe line was said (tools/streams/recruits.py, probes). KenshiLua runs this file in its own sandbox: the module is reached through _G.",
                               "local P = _G and _G.KMM_Probe", "if P and P.emit then",
                               '  pcall(P.emit, "%s", "said", "%s")' % (row["key"], row["note"]), "  if P.flush then pcall(P.flush) end", "end", ""])
            with open(os.path.join(d, fn), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(body)
        script = s.mb.items[sids[1]] = kmod.Item(322, 0, "KMM probe script (%s)" % row["key"], sids[1], kmod.CHANGE_NEW | (1 << 4),
                                                {"file": FilePath(P["script_dir"] + fn), "description": "KMM_Probe: a probe line was said"})
        line = s.new("DIALOGUE_LINE", "DIALOGUE_LINE", sid=sids[2], values={
            "chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0, "speaker": 1,
            "target is type": 0, "text0": row["text"]})
        line.refs["effects"] = [Ref(eff, 0, 0, 0)]
        line.refs["run lua script"] = [Ref(script.sid, 0, 0, 0)]
        if not edit_refs(ctx, s, parent, "lines", add=[Ref(line.sid, 0, 0, 0)]):
            s.report["recruits_probe_skip_missing"] += 1
            continue
        n += 1
        s.report["recruits_probe_" + row["key"]] += 1
    s.report["recruits_probe_lines"] += n


# ---------------------------------------------------------------- R8 ladder
def scale(n, factor, cap):
    """The new price: never lowered, never above cap (a number that is already above stays)."""
    if n >= cap:
        return n
    v = n * factor
    v = int(round(v / 100.0)) * 100 if v < 10000 else int(round(v / 500.0)) * 500
    return max(n, min(cap, v))


class Bands:
    """One copy of the pay branch per band, made on demand (fixed sids)."""

    def __init__(self, ctx, s, W, L, pay_lines):
        self.ctx, self.s, self.W, self.L = ctx, s, W, L
        self.pay = pay_lines
        self.n = collections.Counter()
        self.memo = {}
        self.anc = self._ancestors()
        self.money = {}

    def _ancestors(self):
        """Lines that reach a pay line (the pay lines included): the branch to copy."""
        parent = collections.defaultdict(set)
        for l in self.W.all("DIALOGUE_LINE"):
            for r in _live(l, "lines"):
                parent[r.target].add(l.sid)
        anc, todo = set(self.pay), sorted(self.pay)
        while todo:
            for p in sorted(parent.get(todo.pop(), ())):
                if p not in anc:
                    anc.add(p)
                    todo.append(p)
        return anc

    def sid(self, band):
        n = self.n[band]
        if n >= self.L["band_span"]:
            raise RuntimeError(f"recruits: band {band} needs more than {self.L['band_span']} records")
        self.n[band] += 1
        sid = f"{int(self.L['_base']) + (band - 1) * self.L['band_span'] + n}-{self.s.mb.filename}"
        if sid in self.ctx.M or sid in self.s.mb.items:
            raise RuntimeError(f"recruits: sid {sid} is taken")
        return sid

    def numbers(self, dsid):
        """Money numbers of a pay dialogue: pay amounts and PLAYERMONEY thresholds of its branch lines."""
        if dsid not in self.money:
            nums = set()
            for x in self.W.closure(dsid) & self.anc:
                l = self.W.get(x)
                nums.update(a[1] for a in self.W.actions(l) if a[0] == DA_TAKE_MONEY and a[1] > 0)
                nums.update(r.v0 for r in _live(l, "conditions") if self._is_money(r.target) and r.v0 > 0)
            self.money[dsid] = nums
        return self.money[dsid]

    def _is_money(self, sid):
        c = self.W.get(sid)
        return c is not None and c.type_name == "DIALOG_ACTION" and c.values.get("condition name") == DC_PLAYERMONEY

    def _texts(self, values, nums, f):
        if not nums:
            return values
        table = {}
        for n in nums:
            new = scale(n, f, self.L["cap"])
            table[f"{n:,}"] = f"{new:,}"
            table[str(n)] = str(new)
        rx = re.compile(r"(?<![\d,])(" + "|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)) + r")(?![\d]|,\d)")
        out = dict(values)
        for k in ("text0", "text1", "text2"):
            t = out.get(k)
            if isinstance(t, str) and t:
                out[k] = rx.sub(lambda m: table[m.group(1)], t)
        return out

    def _refs(self, src, band, f, dsid):
        refs = {}
        for cat, lst in src.refs.items():
            new = []
            for r in lst:
                if (r.v0, r.v1, r.v2) == DELETED_REF:
                    continue
                t = r.target
                if cat == "lines" and t in self.anc:
                    t = self.line(band, t, f, dsid)
                elif cat == "conditions" and self._is_money(t) and r.v0 > 0:
                    new.append(Ref(t, scale(r.v0, f, self.L["cap"]), r.v1, r.v2))
                    continue
                elif cat == "effects" and r.v0 > 0:
                    a = self.W.get(t)
                    if a is not None and a.values.get("action name") == DA_TAKE_MONEY:
                        new.append(Ref(t, scale(r.v0, f, self.L["cap"]), r.v1, r.v2))
                        continue
                new.append(Ref(t, r.v0, r.v1, r.v2))
            refs[cat] = new
        return refs

    def line(self, band, lsid, f, dsid):
        key = ("line", band, lsid)
        if key in self.memo:
            return self.memo[key]
        src = self.W.get(lsid)
        sid = self.memo[key] = self.sid(band)
        values = self._texts(src.values, self.numbers(dsid), f)
        self.s.new("DIALOGUE_LINE", src.name, sid=sid, values=values, refs=self._refs(src, band, f, dsid))
        self.s.report["recruits_ladder_lines"] += 1
        return sid

    def dialogue(self, band, dsid, f):
        key = ("dlg", band, dsid)
        if key in self.memo:
            return self.memo[key]
        src = self.W.get(dsid)
        sid = self.memo[key] = self.sid(band)
        self.s.new("DIALOGUE", src.name, sid=sid, values=dict(src.values), refs=self._refs(src, band, f, dsid))
        self.s.report["recruits_ladder_dialogues"] += 1
        return sid

    def package(self, band, psid, f, pay_dialogues):
        key = ("pkg", band, psid)
        if key in self.memo:
            return self.memo[key]
        src = self.W.get(psid)
        sid = self.memo[key] = self.sid(band)
        refs = {cat: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(src, cat)] for cat in src.refs}
        refs["dialogs"] = [Ref(self.dialogue(band, r.target, f) if r.target in pay_dialogues else r.target, r.v0, r.v1, r.v2)
                           for r in _live(src, "dialogs")]
        self.s.new("DIALOGUE_PACKAGE", src.name, sid=sid, values=dict(src.values), refs=refs)
        self.s.report["recruits_ladder_packages"] += 1
        return sid


def ladder(ctx, s, W, R, L):
    L = dict(L, _base=R["sid_base"])
    vanilla = set(R["vanilla_files"])
    bands = sorted(L["bands"], key=lambda b: b["from"])
    pay_rx = re.compile(L["pay_origin_rx"])
    pay_lines = {l.sid for l in W.all("DIALOGUE_LINE") if pay_rx.search(_origin(l.sid))
                 and any(a[0] == DA_TAKE_MONEY and a[1] > 0 for a in W.actions(l))}
    s.report["recruits_ladder_pay_lines"] += len(pay_lines)
    B = Bands(ctx, s, W, L, pay_lines)
    pay_dialogues = {d.sid for d in W.all("DIALOGUE") if W.closure(d.sid) & pay_lines}
    clone_of = {}   # a clone of a bar-capped character answers for its original
    try:
        reg = json.load(open(os.path.join(ROOT, L["registry"]), encoding="utf-8")).get("sids", {})
        for k, v in reg.items():
            if k.startswith(("bar:", "res:")):
                clone_of[v] = k.split(":", 1)[1]
    except OSError:
        pass
    for c in W.all("CHARACTER"):
        if not c.values.get("unique"):
            continue
        if _origin(clone_of.get(c.sid, c.sid)) in vanilla:
            continue
        skill = W.combat(c)
        band = sum(1 for b in bands if skill >= b["from"])
        if band == 0:
            continue
        rows = W.dialogues_of(c)
        if not any(W.has_join(d) for _, _, _, ds in rows for d in ds):
            continue
        s.report[f"recruits_ladder_chars_b{band}"] += 1
        f = bands[band - 1]["factor"]
        swaps = []
        for cat, r, psid, ds in rows:
            hit = [d for d in ds if d in pay_dialogues]
            if not hit:
                continue
            new = B.package(band, psid, f, set(hit)) if psid else B.dialogue(band, ds[0], f)
            swaps.append((cat, r, new))
        if swaps:
            for cat, r, new in swaps:
                edit_refs(ctx, s, c.sid, cat, add=[Ref(new, r.v0, r.v1, r.v2)], drop=[r.target])
            s.report[f"recruits_ladder_priced_b{band}"] += 1
        elif any(W.has_pay(d) for _, _, _, ds in rows for d in ds):
            s.report[f"recruits_ladder_other_price_b{band}"] += 1   # a price of another mod's line: left as it is
        else:
            s.report[f"recruits_ladder_free_b{band}"] += 1   # a free join stays free
