"""Common KMM generator (owner: the integrator). Builds stream mods over the merged context
vanilla -> base (official LO) -> WH and checks that each field of an existing record is changed by at most one stream.

Data streams: tools/streams/<name>.py (function build(ctx, s, rules)) + rules/streams/<name>.json -> build/KMM_<Name>/KMM_<Name>.mod
Lua streams: only the folder build/KMM_<Name>/ (scripts/...); the generator puts an empty KMM_<Name>.mod there for the launcher.

python -I -X utf8 tools/build/kmm_build.py                  # build everything in memory, checks, write nothing
python -I -X utf8 tools/build/kmm_build.py --write merged   # rebuild only build/KMM_Merged (merge of small mods)
python -I -X utf8 tools/build/kmm_build.py --write economy  # write only its own mod (for streams)
python -I -X utf8 tools/build/kmm_build.py --write all --install   # integrator ONLY: tools/verify_all.py first (on FAIL it does not install; --no-verify only for debugging), write + copy to Kenshi/mods + mods.cfg (tools/build/mods_cfg.py) + rules/installed_manifest.json
Switches (rules/features.json) are laid out by features.py on every run.
T-002: build/KMM_Conductor/conductor.json = rules/conductor_params.json + rules/conductor_world.json (tools/build/conductor_data.py);
campaigns/outlaws/relicrace.json are written by the GEN_STAGES stage after the streams (their inputs: game data, traces.json, conductor.json).
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import importlib
import json
import os
import re
import shutil
import struct
import sys
import subprocess as _subprocess

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
import ctx as _ctx  # noqa: E402
import fcsdef  # noqa: E402
import kmod  # noqa: E402

KENSHI = _kp.GAME
# order matters: later streams see the new records of earlier ones (they may reference them, but not change them)
DATA_STREAMS = [("core", "KMM_Core"), ("relics", "KMM_Relics"), ("wardrobe", "KMM_Wardrobe"), ("economy", "KMM_Economy"), ("behavior", "KMM_Behavior"), ("traces", "KMM_Traces"), ("tech", "KMM_Tech"), ("build", "KMM_Build"), ("diplo", "KMM_Diplo"), ("town", "KMM_Town"), ("elite", "KMM_Elite"), ("atlas", "KMM_Atlas"), ("fix", "KMM_Fix")]
ASSET_MODS = ["KMM_Vram", "KMM_Harness"]   # no stream: shrunk copies of heavy textures (video memory, crash 18.11); the test harness (tools/harness/build.ps1, docs/engine/harness.md)
# T-002: the conductor's data generators are a build stage (outputs are not in git); order: outlaws reads traces.json of the traces stream,
# relicrace - conductor.json. gen_conductor (world), gen_gear_scores and gen_townlife are not included: their snapshots lag behind
# the current game data, and a rerun changes the campaign world (run deliberately).
GEN_STAGES = ["gen_campaigns.py", "gen_outlaws.py", "gen_relicrace.py", "gen_herds.py"]   # T-003: herds.json for KMM_Herds
LUA_STREAMS = [("conductor", "KMM_Conductor"), ("rumors", "KMM_Rumors"), ("stock", "KMM_Stock"), ("tempo", "KMM_Tempo"), ("native", "KMM_Native")]   # native: Lua adapter + DLL (tools/cpp/kmm_native/build.bat puts the DLL into build/KMM_Native)
f32 = lambda v: struct.unpack("<f", struct.pack("<f", v))[0]  # noqa: E731


class Ctx:
    def __init__(self):
        # The streams' view keeps records flagged REMOVED (kmod.REMOVED_DELETES = False): sequential KMM sids keep their
        # meaning for the running save. What the game removes is tracked in self.removed; removed_cut drops written edits
        # of such records and refs to them (both do nothing in game).
        kmod.REMOVED_DELETES = False
        self.lo, self.van, self.base, self.wh = _ctx.load()
        # Late world mods (rules/late_world.json: Reactive World and its patches) load after every stream input in game, but
        # stay out of the streams' view: KMM records keep their sid and meaning for the running save (new squads and towns of
        # the late mod would shift every sequential sid). ctx.late keeps them; tools/streams/rw_world.py reads them.
        LATE = set(json.load(open(os.path.join(ROOT, "rules", "late_world.json"), encoding="utf-8"))["mods"])
        self.late = [(n, m) for n, m, _ in self.wh if n in LATE and m is not None]
        self.wh = [x for x in self.wh if x[0] not in LATE]
        # View-only mods (rules/excluded_mods.json view_only: Children of Kenshi): out of mods.cfg, but the streams see them
        # at their old place, so sequential KMM sids keep their meaning for the running save. ctx.ghost = the records only
        # they create; ghost_filter cuts KMM refs to them and KMM edits of them before a stream's output is written.
        have = {n: (n, m, e) for n, m, e in self.base}
        view = self.lo.get("base_view") or []
        self.ghost_mods = [b["file"] for b in view if b.get("view_only")]
        if self.ghost_mods:
            extra = {n: (n, m, e) for n, m, e in _ctx.mods([(b["file"], b["path"]) for b in view if b.get("view_only")])}
            self.base = [have.get(b["file"]) or extra[b["file"]] for b in view]
        self.layers = self.van + self.base + self.wh
        self.M = {}
        for _, m, _ in self.layers:
            kmod.apply(self.M, m)
        # names the late mods give (Cannibals -> Canhead Exiles, 15 records): Stream.change writes them back, so a KMM
        # change of such a record does not undo the rename in game
        full = {}
        for _, m in self.late:
            for it in m.items:
                if it.sid in self.M and it.sid not in full:
                    full[it.sid] = kmod._copy(self.M[it.sid])
            kmod.apply(full, m)
        self.late_names = {sid: it.name for sid, it in full.items() if sid in self.M and it.name != self.M[sid].name}
        self.view_names = {sid: self.M[sid].name for sid in self.late_names}
        self.origin = {}
        for n, m, _ in self.layers:
            for it in m.items:
                self.origin.setdefault(it.sid, n)
        made = {it.sid for n, m, _ in self.layers if m is not None and n not in self.ghost_mods for it in m.items
                if not it.change & 1 and it.values.get("REMOVED") is not True}   # change 0 and 2 create a record in game
        CK = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("ck_off") or {}
        self.ghost_keep = {x["sid"] for x in CK.get("keep", [])} | set(CK.get("races", {})) if CK.get("enabled") else set()
        self.ghost = {it.sid for n, m, _ in self.layers if n in self.ghost_mods and m is not None for it in m.items
                      if not it.change & 1} - made - self.ghost_keep
        for sid in self.ghost_keep:   # stubs live in KMM_Fix (loads last): a ref to them needs no header dependency
            self.origin.pop(sid, None)
        self.removed = set()
        for n, m, _ in self.layers:
            if m is not None and n not in self.ghost_mods:
                track_removed(self.removed, m.items)
        self.removed_found = collections.defaultdict(list)   # mod -> samples of cut edits and refs (report)
        self.rejected = set(json.load(open(os.path.join(ROOT, "rules", "game_rejected_sids.json"), encoding="utf-8"))["sids"])
        ws = json.load(open(os.path.join(ROOT, "rules", "world_seed.json"), encoding="utf-8"))
        import time
        self.world_seed_rules = ws
        self.world_seed = int(time.time()) % 1000000007 if ws.get("mode") == "per_build" else int(ws.get("seed", 2026))
        # Records of the late world mods that a stream edits without owning them (T-012 step 5: Reactive World cannibal tribes get
        # relations from KMM_Behavior): sid -> the late record. They stay out of ctx.M (see above); resolve() lets the checks
        # find them, and the stream's header lists the late mod as a dependency.
        self.late_items = {}
        self._reindex()

    def resolve(self, sid):
        return self.M.get(sid) or self.late_items.get(sid)

    def _reindex(self):
        self._rw_full = None
        self.idx = collections.defaultdict(list)
        for it in self.M.values():
            self.idx[(it.type_name, it.name)].append(it)

    def in_game(self, sid):
        """False for records the game discards (test log -> rules/game_rejected_sids.json)."""
        return sid not in self.rejected

    def find(self, tname, name, sid=None):
        if sid:
            it = self.M.get(sid)
            if it is None or it.type_name != tname:
                raise KeyError(f"{tname} {sid} not found")
            return it
        hits = self.idx.get((tname, name), [])
        if len(hits) != 1:
            raise KeyError(f"{tname} {name!r}: found {len(hits)} (exactly 1 needed)")
        return hits[0]

    def all(self, tname):
        return [i for i in self.M.values() if i.type_name == tname and self.in_game(i.sid)]


def track_removed(removed, items):
    """Game semantics: REMOVED/DELETED takes a record out; only a creating record (change 0 or 2) brings the sid back."""
    for it in items:
        if it.values.get("REMOVED") is True or it.values.get("DELETED") is True:
            removed.add(it.sid)
        elif not it.change & 1:
            removed.discard(it.sid)


def removed_cut(ctx, mod, m, rep):
    """Written output only: edits of records the game removed earlier in the chain and refs to them go (skipped in game,
    «modified by … does not exist»; a ref to a removed record leads nowhere). Returns the uncut items for the view."""
    view = [kmod._copy(it) for it in m.items]
    out = []
    for it in m.items:
        if it.sid in ctx.removed and it.change != kmod.CHANGE_NEW:
            rep["removed_edits_cut"] += 1
            ctx.removed_found[mod].append(f"edit {it.sid} {it.name}")
            continue
        for cat in list(it.refs):
            keep = [r for r in it.refs[cat] if r.target not in ctx.removed]
            if len(keep) != len(it.refs[cat]):
                rep["removed_refs_cut"] += len(it.refs[cat]) - len(keep)
                ctx.removed_found[mod] += [f"ref {it.sid} {cat} -> {r.target}" for r in it.refs[cat] if r.target in ctx.removed]
                if keep:
                    it.refs[cat] = keep
                else:
                    del it.refs[cat]
        out.append(it)
    m.items = out
    return view


def ghost_filter(ctx, name, m, rep):
    """Cut what a view-only mod (Ctx.ghost) would leave dangling in game from a stream's output: edits of its records go,
    refs to them go. Edits of the stubs (Ctx.ghost_keep, NEW in KMM_Fix, which loads last) by earlier streams stay in the
    view (the fix stream copies the record from the view into the stub) but are not written: returned as `held`."""
    held, out = [], []
    for it in m.items:
        if it.sid in ctx.ghost and it.change != kmod.CHANGE_NEW:
            rep["ghost_edits_cut"] += 1
            continue
        for cat in list(it.refs):
            keep = [r for r in it.refs[cat] if r.target not in ctx.ghost]
            if len(keep) != len(it.refs[cat]):
                rep["ghost_refs_cut"] += len(it.refs[cat]) - len(keep)
                if keep:
                    it.refs[cat] = keep
                else:
                    del it.refs[cat]
        if it.sid in ctx.ghost_keep and it.change != kmod.CHANGE_NEW and name != "fix":
            rep["ghost_keep_edits_folded"] += 1
            held.append(it)
            continue
        out.append(it)
    m.items = out
    return held


class Stream:
    """ModBuilder wrapper for a stream: accounting of touched records and the report."""

    def __init__(self, name, mod, ctx, write=False):
        self.name, self.mod, self.ctx = name, mod, ctx
        self.write = write
        self.mb = kmod.ModBuilder(f"{mod}.mod", ctx.M, author="KMM", description=f"KMM stream: {name}")
        self.report = collections.Counter()
        self.overrides = set()   # (sid, "r:<cat>><target>"): refs this stream removes on purpose over an earlier stream
        self.late_sids = set()   # records of late world mods this stream edits (ctx.late_items): they leave the view after the stream

    def _english(self, it, own=False):
        """A name or description in another script is written in English (fix.EnglishNames, the one owner of the table): a copy of
        a foreign-named record, or a change that carries the foreign name, never leaves a KMM_* mod with it."""
        import fix
        en = fix.english_names(self.ctx)
        if not en.on or it.type_name not in en.types:
            return
        n = it.name or ""
        d = it.values.get("description")
        if en.wants(it.type_name, it.sid, n, d if own else None):
            new, _, _ = en.resolve(it.sid, n)
            if new and new != n:
                it.name = new
                self.report["english_name:" + it.type_name] += 1
        if own:   # a new record copies the description of its template; a change record writes only the values it changes
            d2 = en.description(d)
            if d2 is not None:
                it.values["description"] = d2

    def new(self, *a, **k):
        it = self.mb.new(*a, **k)
        dealt = getattr(self.ctx, "weapon_dealt", None)
        if dealt and k.get("template") in dealt:   # a copy keeps the dealt weapon chances (streams/weapon_share.py)
            dealt.add(it.sid)
        self._english(it, own=True)
        return it

    def change(self, sid, **k):
        if not self.ctx.in_game(sid):
            self.report["skipped_rejected_sid"] += 1
            return None
        it = self.mb.change(sid, **k)
        if sid in self.ctx.late_names and not k.get("rename"):
            it.name = self.ctx.late_names[sid]   # the late mod's name stays in game (see Ctx)
        elif not k.get("rename") and it.change != kmod.CHANGE_NEW:
            self._english(it)
        return it

    def add_refs(self, sid, cat, refs):
        """Add references that are not there yet (into an existing record as a delta, into its own new one directly)."""
        cur = self.mb.items.get(sid)
        if cur is not None and cur.change == kmod.CHANGE_NEW:
            have = {x.target for x in cur.refs.get(cat, [])}
            cur.refs.setdefault(cat, []).extend(r for r in refs if r.target not in have)
            return
        have = {r.target for r in self.ctx.M[sid].refs.get(cat, [])} if sid in self.ctx.M else set()
        new = [r for r in refs if r.target not in have]
        if new:
            self.change(sid, set_refs={cat: new})

    def raise_values(self, sid, values):
        """Raise numeric values (upwards only)."""
        it = self.ctx.M[sid]
        out = {}
        for k, v in values.items():
            cur = it.values.get(k, 0)
            if f32(float(cur)) < f32(float(v)):
                out[k] = v
        if out:
            self.change(sid, values=out)
        return out


_STAMP_CHECK = True   # kmm_build --install --no-verify (debug) switches the stamp check off
_LAST = {}   # the last build of this process: for install_built after verify_all


def check_install_safety():
    processes = _subprocess.check_output(["tasklist"], text=True)
    for line in processes.splitlines():
        fields = line.split()
        if fields and fields[0].casefold() == "kenshi_x64.exe":
            sys.exit("INSTALL REFUSED: kenshi_x64.exe is running; close Kenshi before installing.")
    git_dir = _subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--git-dir"], text=True).strip()
    common_dir = _subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], text=True).strip()
    git_dir = os.path.normcase(os.path.abspath(os.path.join(ROOT, git_dir)))
    common_dir = os.path.normcase(os.path.abspath(os.path.join(ROOT, common_dir)))
    if git_dir != common_dir:
        sys.exit("INSTALL REFUSED: linked Git worktree; run installs from the main checkout.")


def run(write=(), install=False):
    # auto-check before the build (tools/build/mods_cfg.py): mods on disk, dependencies, excluded ones, body files, Dust
    import mods_cfg
    import features
    for ch in features.apply():   # switches rules/features.json -> kmm_native.json, conductor.json, wardrobe.json, merge.json
        print("switch:", ch)
    import merge_mods   # merged stream -> build/KMM_Merged (rules/merge.json, tools/build/merge_mods.py)
    mrep = merge_mods.step(write=("all" in write or "merged" in write))
    if mrep.get("enabled") and not mrep.get("ok"):
        sys.exit("PRE-BUILD CHECK FAILED: KMM_Merged merge (equivalence/reading)")
    cfg_lines = mods_cfg.generate()   # also refreshes tools/build/out/final_lo.json for the context
    if "all" in write or "fix" in write:   # reference body masks into build/KMM_Fix before the check: the files are not there yet on a clean tree
        print("Community Part Map body masks -> build/KMM_Fix:", mods_cfg.reassert(cfg_lines))
    cerr, cwarn, unknown = mods_cfg.check(cfg_lines)
    merged_src = set(mods_cfg.merge_state(cfg_lines)["ok"])   # merged mods: a dependency on them = a dependency on KMM_Merged
    for w_ in cwarn:
        print("WARNING:", w_)
    if cerr:
        for e in cerr:
            print("mods.cfg ERROR:", e)
        sys.exit(f"PRE-BUILD CHECK FAILED: {len(cerr)} errors")
    import subprocess as _sp   # static Lua check (tools/build/lua_lint.py): hooks at load, guarded, sdata
    lint = _sp.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "tools", "build", "lua_lint.py")], capture_output=True, text=True, encoding="utf-8")
    if lint.returncode != 0:
        print(lint.stdout[-3000:])
        sys.exit("PRE-BUILD CHECK FAILED: lua_lint")
    ctx = Ctx()
    sch = fcsdef.load(KENSHI)
    touched = collections.defaultdict(list)  # (sid, field) -> [stream]; field = "v:<value>" or "r:<category>><target>" (the engine merges references by target); only changes of existing records
    built = []
    overrides = set()
    for name, mod in DATA_STREAMS:
        rp = os.path.join(ROOT, "rules", "streams", f"{name}.json")
        if not os.path.exists(rp):
            continue
        rules = _kp.expand_root(json.load(open(rp, encoding="utf-8")))   # "$ROOT/..." path values -> this checkout
        s = Stream(name, mod, ctx, write=bool("all" in write or name in write or "conductor" in write))
        importlib.import_module(name).build(ctx, s, rules)
        overrides |= s.overrides
        m = s.mb.build()
        held = ghost_filter(ctx, name, m, s.report)
        if held:
            kmod.apply(ctx.M, kmod.ModFile(items=held))
        view = removed_cut(ctx, mod, m, s.report)
        track_removed(ctx.removed, view)
        if not m.items:
            kmod.apply(ctx.M, kmod.ModFile(items=view))
            continue
        for it in m.items:
            if it.change != kmod.CHANGE_NEW:
                for k in it.values:
                    touched[(it.sid, "v:" + k)].append(name)
                for cat, rs in it.refs.items():   # the engine merges a ref list by target: one ref = one field
                    for r in rs:
                        touched[(it.sid, "r:" + cat + ">" + r.target)].append(name)
                if it.change & kmod.CHANGE_RENAMED:
                    touched[(it.sid, "name")].append(name)
        # header dependencies: mods whose records we change or reference
        need = set()
        for it in m.items:
            if it.change != kmod.CHANGE_NEW and it.sid in ctx.origin:
                need.add(ctx.origin[it.sid])
            for refs in it.refs.values():
                for r in refs:
                    if r.target in ctx.origin:
                        need.add(ctx.origin[r.target])
        need = {"KMM_Merged.mod" if n in merged_src else n for n in need}
        order = [n for n, _, _ in ctx.layers] + [n for n, _ in ctx.late] + ["KMM_Merged.mod"] + [b[1] + ".mod" for b in built]
        m.header.dependencies = [n for n in order if n in need]
        pre = set()  # schema errors that were in the record before the stream (flaws of foreign mods) - not ours
        for it in m.items:
            if it.sid in ctx.M:
                pre |= set(fcsdef.validate(ctx.M[it.sid], sch, resolve=ctx.resolve)[0])
        kmod.apply(ctx.M, kmod.ModFile(items=view))   # the view keeps what removed_cut dropped from the written file
        for sid in s.late_sids:   # a late world record the stream edited is not part of the view (Ctx.late_items)
            ctx.M.pop(sid, None)
        for sid, nm in ctx.view_names.items():   # the late name a stream wrote back stays out of the view (see Ctx)
            if sid in ctx.M:
                ctx.M[sid].name = nm
        for it in m.items:  # a stream's new records are visible to the following streams
            ctx.origin.setdefault(it.sid, f"{mod}.mod")
        ctx._reindex()
        built.append((name, mod, m, s.report, pre))

    for mod, xs in sorted(ctx.removed_found.items()):
        print(f"FINDING: {mod}: {len(xs)} edits and references to records deleted earlier in the chain (cut out): {xs[:4]}")
    # top tier by the build's final tiers -> build/elite_trophy_top.json -> the Stock runtime table without T5/RELIC
    if "all" in write or "stock" in write:
        sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
        import elite_trophy
        import stock
        elite_trophy.write_top(ctx)
        stock.main(ctx)
    # --- checks ---------------------------------------------------------------------
    errors = []
    # rule (DECISIONS 2026-11-11): conflict = two streams change the SAME FIELD of one record (different fields are fine)
    conflicts = {key: st for key, st in touched.items() if len(set(st)) > 1 and key not in overrides}
    for (sid, field), st in sorted(conflicts.items()):
        errors.append(f"CONFLICT: {sid} «{ctx.M[sid].name if sid in ctx.M else '?'}» field {field[2:] if field[1] == ':' else field} is changed by streams {sorted(set(st))}")
    # save: created records of the installed KMM_* keep sid, type and name (tools/build/sid_lock.py)
    import sid_lock
    for name, mod, m, rep, pre in built:
        errors += sid_lock.check(mod, m)
    # view-only mods (Children of Kenshi): no written KMM record refs their records or their files; children stay unlinked
    if ctx.ghost_mods:
        import re as _re
        rx = _re.compile(r"mods[\\/]+(%s)[\\/]" % "|".join(_re.escape(os.path.splitext(g)[0]) for g in ctx.ghost_mods), _re.I)
        for name, mod, m, rep, pre in built:
            for it in m.items:
                errors += [f"VIEW-ONLY: {mod} {it.sid} {cat} -> {r.target}" for cat, rs in it.refs.items() for r in rs if r.target in ctx.ghost]
                errors += [f"VIEW-ONLY: {mod} {it.sid} {k} = {v}" for k, v in it.values.items() if isinstance(v, str) and rx.search(v)]
        _ru = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("race_unlink") or {}
        if not (_ru.get("enabled") and (_ru.get("groups") or {}).get("children", {}).get("enabled", True) and "children" in (_ru.get("groups") or {})):
            errors.append("VIEW-ONLY: race_unlink children group must stay on")
    # every item of a plugin slot fits that slot's box (rules/streams/wardrobe.json slots_ext sections), after all streams
    import wardrobe
    _sx = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["slots_ext"]
    errors += ["SLOT FOOTPRINT: " + x for x in wardrobe.slot_misfits(
        [i for i in ctx.all("ARMOUR") if i.sid not in ctx.removed], _sx["enum"], _sx["sections"])]
    # top-tier gear stays in the world (rules/gear_guard.json): thresholds and "taken off sale - there is somewhere to get it"
    import gear_reach
    errors += gear_reach.guard(ctx)
    # one tier scale (T-006 step 1): every weapon maker ranked, every catalog item on the arms scale
    sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
    import _shared
    errors += _shared.scale_check(ctx)
    # gear map (T-006 step 2): faction x role x place -> worn refs per arms tier; calibration of the scale
    import gear_map
    ctx.kmm_mods = [m for _, _, m, _, _ in built]   # game order for the gear map view: base, late world mods, KMM
    gmap = gear_map.build_map(ctx)
    gear_map.write(gmap)
    errors += gear_map.check(gmap)
    print(gear_map.summary(gmap))
    # freeze guard (lessons 30.11 D1): a world state with a "run lua script" ref costs ~0.55 s when a character carries it at load (50a7722)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import verify_all as _va
    ws_lua, ws_lim = _va.ws_lua_script_count([it for _n, _m, mm, _r, _p in built for it in mm.items]), _va.freeze_limit()
    print(f"WORLD_EVENT_STATE with a run lua script ref: {ws_lua} (cap {ws_lim}, rules/engine_owners.json limits)")
    if ws_lim is not None and ws_lua > ws_lim:
        errors.append(f"FREEZE GUARD: {ws_lua} world states run a lua script, cap {ws_lim}: each costs ~0.55 s per load; "
                      "use a free state without a script, or raise the cap in rules/engine_owners.json with the reason")
    # origin budget (rules/budget.json): the share of WH in spawns and of exotics in wardrobe issues
    import budget
    wrep = next((dict(rep) for name, mod, m, rep, pre in built if name == "wardrobe"), {})
    bres, berr = budget.check(ctx, wrep)
    errors += berr
    print("ORIGIN BUDGET:", json.dumps(bres, ensure_ascii=False))
    summary = []
    for name, mod, m, rep, pre in built:
        data = kmod.write(m)
        back = kmod.read(data)
        assert kmod.write(back) == data, f"{mod}: round-trip"
        ours = []
        warns = 0
        gone = []   # edits of records the game removes by then (REMOVED/DELETED earlier in the chain): skipped in game
        late_sids = {x.sid for _, lm in ctx.late for x in lm.items}   # records of the late world mods: the streams do not see them, KMM_Fix edits some (lorefit renames)
        for it in back.items:
            if it.sid not in ctx.M:
                if it.sid in ctx.late_items:
                    continue
                if not (it.values.get("REMOVED") is True or it.values.get("DELETED") is True or it.sid in late_sids):
                    gone.append(it.sid)
                continue
            e, w = fcsdef.validate(ctx.M[it.sid], sch, resolve=ctx.resolve)
            ours += [x for x in e if x not in pre]
            warns += len(w)
        if gone:
            rep["edits_of_removed_records"] = len(gone)
            print(f"FINDING: {mod} edits {len(gone)} records deleted earlier in the chain (the game will skip them): {sorted(gone)[:6]}")
        missing = [(it.sid, c, r.target) for it in back.items for c, rs in it.refs.items() for r in rs
                   if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target not in ctx.M and r.target not in ctx.late_items]
        rej = [it.sid for it in back.items if it.sid in ctx.rejected]
        errors += [f"{mod}: {e}" for e in ours] + [f"{mod}: broken reference {x}" for x in missing[:20]] + [f"{mod}: sid rejected by the game {x}" for x in rej]
        summary.append({"stream": name, "mod": mod, "records": len(back.items),
                        "new": sum(1 for i in back.items if i.change == kmod.CHANGE_NEW),
                        "changed": sum(1 for i in back.items if i.change != kmod.CHANGE_NEW),
                        "deps": len(m.header.dependencies), "fcs_errors": len(ours), "warnings": warns, "report": dict(rep)})
        if ("all" in write or name in write) and not errors:
            out = os.path.join(ROOT, "build", mod)
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, f"{mod}.mod"), "wb").write(data)
    if ("all" in write or "conductor" in write) and not errors:
        # T-002 step 5: KC.load_json reads wardrobe_tiers.json from the mod folder; the wardrobe stream writes a fresh table into data/ -
        # the mod gets it (earlier the mod held a copy of 12.11)
        _wt, _wd = os.path.join(ROOT, "data", "wardrobe_tiers.json"), os.path.join(ROOT, "build", "KMM_Conductor", "wardrobe_tiers.json")
        if os.path.exists(_wt) and (not os.path.exists(_wd) or open(_wt, "rb").read() != open(_wd, "rb").read()):
            shutil.copyfile(_wt, _wd)
            print("wardrobe_tiers.json -> build/KMM_Conductor (from data/, wardrobe stream)")
        import subprocess as _sg
        for g in GEN_STAGES:
            r = _sg.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "tools", "conductor", g)], capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0:
                errors.append(f"stage {g}: code {r.returncode} {(r.stdout + r.stderr).strip()[-300:]}")
            else:
                print(f"stage {g}: {(r.stdout.strip().splitlines() or ['ok'])[-1][:150]}")
    if "all" in write and not errors:   # T-002 step 6: repository root for the runtime (KMM_ROOT in Lua is read from scripts/kmm_paths.lua of its mod)
        import glob as _gp
        import paths as _paths
        _kpl = ("-- generated by tools/build/kmm_build.py from tools/paths.py, do not edit\n"
               "return { root = %s }\n" % json.dumps(_paths.ROOT_FWD)).encode("utf-8")
        for _sd in sorted(_gp.glob(os.path.join(ROOT, "build", "KMM_*", "scripts"))):
            _pf = os.path.join(_sd, "kmm_paths.lua")
            if not os.path.exists(_pf) or open(_pf, "rb").read() != _kpl:
                open(_pf, "wb").write(_kpl)
    # Lua streams: an empty .mod next to scripts/
    for name, mod in LUA_STREAMS:
        d = os.path.join(ROOT, "build", mod)
        if os.path.isdir(os.path.join(d, "scripts")) and ("all" in write or name in write):
            e = kmod.ModFile(kmod.FILE_MOD17, kmod.Header(author="KMM", description=f"KMM Lua stream: {name}"), 0, [])
            kmod.write(e, os.path.join(d, f"{mod}.mod"))
            summary.append({"stream": name, "mod": mod, "lua_files": sum(len(f) for _, _, f in os.walk(os.path.join(d, "scripts")))})
    for mod in ASSET_MODS:   # ready resource folders (KMM_Vram: tools/vram/shrink.py) are installed as they are
        d = os.path.join(ROOT, "build", mod)
        if os.path.exists(os.path.join(d, f"{mod}.mod")):
            summary.append({"stream": "assets", "mod": mod, "files": sum(len(f) for _, _, f in os.walk(d))})
    rep = {"errors": errors, "budget": bres, "world_seed": ctx.world_seed, "gear_map": gear_map.summary(gmap), "streams": summary}
    _LAST["summary"], _LAST["merged_src"], _LAST["ctx"] = summary, merged_src, ctx
    json.dump(rep, open(os.path.join(ROOT, "build", "kmm_build_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:6000])
    if errors:
        print(f"\nBUILD STOPPED: {len(errors)} errors")
        sys.exit(1)
    if write:   # world reference of this build (data/world_ref.json; query: tools/world_ref.py q TEXT), read only
        try:
            import gear_reach as _gr
            import world_ref
            print(world_ref.build_and_write(_gr.build_ctx()))
        except Exception as e:   # a reference, not a build product: a failure is reported, the build stands
            print(f"world_ref: not written ({type(e).__name__}: {e})")
    if install:
        install_built(summary, merged_src)
    return rep


def install_built(summary, merged_src):
    """Install an already built set (run(write=all)): checks, save copy, snapshot, copy into Kenshi/mods, mods.cfg, manifest.
    T-020: checks run before the first change to the game; a failed replacement restores the snapshot just made."""
    import mods_cfg
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import release                      # snapshot of what is installed before replacing: one-command rollback
    release.require_game_closed()
    # the mod list is checked before folders are replaced: mod_paths() takes its mods from build/ - this is what will be installed
    if merged_src:
        summary.append({"stream": "merged", "mod": "KMM_Merged"})   # merged small mods (merge_mods.py)
    cfg_lines = mods_cfg.generate()
    cerr, _, unknown = mods_cfg.check(cfg_lines)
    if cerr:
        sys.exit("install not started, game untouched: " + "; ".join(cerr))
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import verify_all as _va
    why = _va.stamp_problem() if _STAMP_CHECK else None   # P1: only the tree the last green verify ran on goes to the game
    if why:
        sys.exit("INSTALL REFUSED: " + why)
    _nl = json.load(open(os.path.join(ROOT, "rules", "load_order.json"), encoding="utf-8")).get("new_game", {})
    if any(v is True for v in _nl.values()):   # the new-game layer (KMM_Cleanup) is rebuilt by its one owner on every install: no stale layer reaches the game
        import subprocess
        _cp = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "tools", "cleanup", "build_cleanup.py"), "--write"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        if _cp.returncode != 0:
            sys.exit("install not started, game untouched: build_cleanup failed:\n" + (_cp.stdout + _cp.stderr)[-1500:])
        _crep = json.load(open(os.path.join(ROOT, "build", "cleanup_report.json"), encoding="utf-8"))
        if _crep.get("errors") or not _crep.get("written"):
            sys.exit("install not started, game untouched: build_cleanup: " + "; ".join(map(str, _crep.get("errors") or ["not written"])))
        print("KMM_Cleanup rebuilt:", _crep.get("records"), "records")
    release.backup_save("pre_install")   # without a save copy the install does not go
    release.require_game_closed()        # the build and checks take minutes: the game is checked right before the snapshot and the replacement
    before = release.snapshot("pre_install")

    def replace():
        _lo = json.load(open(os.path.join(ROOT, "rules", "load_order.json"), encoding="utf-8"))
        for m in _lo.get("disabled", {}):   # disabled mods (wave 1: KMM_Rumors, KMM_Ore - both came back in T-003): the folder leaves Kenshi\mods, snapshot above
            dst = os.path.join(KENSHI, "mods", m)
            if m.startswith("KMM_") and os.path.isdir(dst):
                shutil.rmtree(dst)
                print("removed →", dst)
        for s in summary:
            src = os.path.join(ROOT, "build", s["mod"])
            dst = os.path.join(KENSHI, "mods", s["mod"])
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("_dev", "tools", "__pycache__", "*.txt"))
            print("installed →", dst)
        for m, on in _lo.get("new_game", {}).items():   # new-game mods (KMM_Cleanup): only the enabled ones are installed
            src, dst = os.path.join(ROOT, "build", m), os.path.join(KENSHI, "mods", m)
            if on is True and os.path.isdir(src):
                if os.path.isdir(dst):
                    shutil.rmtree(dst)
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("_dev", "tools", "__pycache__", "*.txt"))
                print("installed (new game) →", dst)
        return mods_cfg.write(cfg_lines, unknown)

    stamp = release.replace_with_restore(before, replace)
    import verify_all   # manifest of what is installed (md5 .mod) for the following checks
    print("rules/installed_manifest.json:", verify_all.write_manifest(cfg_lines), "mods")
    print(f"mods.cfg written: {len(cfg_lines)} mods (backup backup/cfg/mods.cfg.{stamp}), launcher registry +{len(unknown)}")


if __name__ == "__main__":
    args = sys.argv[1:]
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import verify_all as _va0
    _va0.lock_or_exit()   # P2: a second build or verify exits at once; the stale lock of a dead pid is removed
    if "--no-verify" in args:
        _STAMP_CHECK = False
    w = args[args.index("--write") + 1].split(",") if "--write" in args else []
    if "--install" in args:
        check_install_safety()
    if "--install" in args and "--no-verify" not in args:
        # T-002 step 7: one build is the real build, then checks on its output (verify_all without a dry build, and lua_lint),
        # then installing the same built set; --no-verify only for debugging
        _rep = run(write=w, install=False)
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import verify_all
        if not verify_all.run(built=True)[0]:
            sys.exit("INSTALL CANCELLED: verify_all FAIL")
        install_built(_LAST["summary"], _LAST["merged_src"])
    else:
        run(write=w, install="--install" in args)
