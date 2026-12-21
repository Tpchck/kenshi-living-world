"""Generator of Kenshi/data/mods.cfg + auto-check before the build (owner: the integrator).

Order: base (official LO, tools/build/lo.py) -> WH layer -> EXTRA -> our KMM_* (rules/load_order.json).
Checks (any error stops the build):
  1) every mod is on disk (Workshop, Kenshi/mods, or build/ for our own);
  2) each has all its dependencies - from the .mod header and rules/excluded_mods.json -> required_items - and they come earlier;
  3) no mods excluded by audit (rules/excluded_mods.json -> mods);
  4) nobody except the owners (Community Part Map and its fix) supplies base body files (masks, skeletons) - Ogre looks them up by name;
  3c) module layer (rules/modules.json): every mod has a module, resource overlaps by name come from the whitelist;
  5) the launcher registry (data/__mods.list) knows all mods on disk - otherwise the launcher appends new subscriptions to the end of mods.cfg itself
     (that is how Deathstroke came back and Crafting Redux / RobolimbNPCs got in on 2026-11-12); on write the missing names are appended to the registry.
python -I -X utf8 tools/build/mods_cfg.py check        # check the generated list and the live mods.cfg (writes nothing)
python -I -X utf8 tools/build/mods_cfg.py write        # check and write mods.cfg (+ backup, + launcher registry)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = KMM_ROOT
GAME = _kp.GAME
W = _kp.WORKSHOP
CFG = os.path.join(GAME, "data", "mods.cfg")
REG = os.path.join(GAME, "data", "__mods.list")
VANILLA = {"gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"}
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
import kmod  # noqa: E402


def rules():
    ex = json.load(open(os.path.join(ROOT, "rules", "excluded_mods.json"), encoding="utf-8"))
    lo = json.load(open(os.path.join(ROOT, "rules", "load_order.json"), encoding="utf-8"))
    return ex, lo


def mod_paths():
    """.mod name -> path: Workshop, then Kenshi/mods, then build/ (our own, not installed yet)."""
    p = {}
    for d in os.listdir(W):
        for f in glob.glob(os.path.join(W, d, "*.mod")):
            p.setdefault(os.path.basename(f), f)
    for f in glob.glob(os.path.join(GAME, "mods", "*", "*.mod")):
        p[os.path.basename(f)] = f
    for f in glob.glob(os.path.join(ROOT, "build", "KMM_*", "KMM_*.mod")):
        p[os.path.basename(f)] = f   # our own - from build/ (what will be installed)
    return p


def merge_state(lines, paths=None):
    """KMM_Merged (rules/merge.json + rules/merged_manifest.json): → dict(active, ok, stale, errors, warns).
    ok - sources with a matching md5 (switched off), stale - changed/gone (stay in mods.cfg as separate mods)."""
    st = {"active": False, "ok": [], "stale": [], "errors": [], "warns": []}
    fl = os.path.join(ROOT, "rules", "merge.json")
    try:
        if not json.load(open(fl, encoding="utf-8")).get("enabled"):
            return st
    except (OSError, ValueError):
        return st
    mp = os.path.join(ROOT, "rules", "merged_manifest.json")
    mf = os.path.join(ROOT, "build", "KMM_Merged", "KMM_Merged.mod")
    if not os.path.exists(mp) or not os.path.exists(mf):
        st["warns"].append("merge is on, but KMM_Merged is not built (tools/build/merge_mods.py --write): the mods stay separate")
        return st
    man = json.load(open(mp, encoding="utf-8"))
    if _md5(mf) != man["merged_md5"]:
        st["errors"].append("build/KMM_Merged/KMM_Merged.mod does not match rules/merged_manifest.json (rebuild with merge_mods.py --write)")
        return st
    paths = paths or mod_paths()
    for s in man["sources"]:
        n = s["name"]
        p = paths.get(n) or s["path"]
        if not os.path.exists(p) or _md5(p) != s["md5"]:
            st["stale"].append(n)
        else:
            st["ok"].append(n)
    if st["stale"]:
        st["warns"].append(f"KMM_Merged sources changed (did Steam update?) - returned to mods.cfg as separate mods, KMM_Merged is stale until "
                           f"merge_mods.py --write: {st['stale']}")
    anchors = [man.get("insert_after"), man.get("insert_before")]
    if not (anchors[0] is None or anchors[0] in lines or anchors[1] in lines):
        st["errors"].append(f"merge: the KMM_Merged position anchor is not in the list ({anchors})")
        return st
    st["active"] = True
    st["man"] = man
    return st


def apply_merge(lines, paths=None):
    st = merge_state(lines, paths)
    if not st["active"]:
        return lines
    man, drop = st["man"], set(st["ok"])
    rest = [l for l in lines if l not in drop]
    a, b = man.get("insert_after"), man.get("insert_before")
    if a is None:
        i = 0
    elif a in rest:
        i = rest.index(a) + 1
    else:
        i = rest.index(b)   # the "after" anchor is gone - go before the next one
    return rest[:i] + ["KMM_Merged.mod"] + rest[i:]


def generate(merge=True):
    import lo as _lo
    r = _lo.build()
    ex, lorder = rules()
    lines = [b["file"] for b in r["base"]] + [w["file"] for w in r["wh"]] + [x["file"] for x in r["extra"]]
    for m in lorder["kmm"]:
        if m in lorder.get("disabled", {}):
            continue
        if lorder.get("new_game", {}).get(m) is False:   # new game only, currently off
            continue
        if os.path.exists(os.path.join(ROOT, "build", m, m + ".mod")):
            lines.append(m + ".mod")
    return apply_merge(lines) if merge else lines


def check(lines, paths=None, live=None):
    ex, lorder = rules()
    paths = paths or mod_paths()
    errors, warns = [], []
    if len(lines) != len(set(lines)):
        errors.append("duplicates in the list: " + str(sorted({x for x in lines if lines.count(x) > 1})))
    seen = set(VANILLA)
    pos = {l: i for i, l in enumerate(lines)}
    ms = merge_state(lines, paths)
    errors += ms["errors"]
    # KMM_Vram: a resource mod without a stream, not in git and not written by kmm_build; without it generate() silently drops it
    # from the list, and the resource check sees a different picture than the game (boots_n.dds: EVA over Compressed Textures Project)
    if "KMM_Vram" in lorder["kmm"] and "KMM_Vram" not in lorder.get("disabled", {}) \
            and not os.path.exists(os.path.join(ROOT, "build", "KMM_Vram", "KMM_Vram.mod")):
        (errors if _kp.LOCAL.get("require_vram") else warns).append(
            "KMM_Vram is not built: python -I -X utf8 tools/vram/shrink.py (without it the install drops it from mods.cfg); "
            "an error when kmm.local.json has \"require_vram\": true")
    warns += ms["warns"]
    merged_src = set(ms["ok"]) if ms["active"] else set()
    for l in sorted(merged_src & set(lines)):
        errors.append(f"{l}: merged into KMM_Merged and also in the list (double application)")
    if ms["active"] and "KMM_Merged.mod" not in lines:
        errors.append("merge is active, but KMM_Merged.mod is not in the list")
    for l in lines:
        if l in ex["mods"]:
            errors.append(f"excluded by audit: {l} - {ex['mods'][l]}")
        if l not in paths:
            errors.append(f"not on disk: {l}")
            seen.add(l)
            continue
        try:
            h = kmod.read(paths[l]).header
            deps = [d for d in (h.dependencies or []) if d]
        except Exception as e:  # noqa: BLE001
            errors.append(f"unreadable {l}: {type(e).__name__}: {e}"[:200])
            deps = []
        deps += [d for d in ex.get("required_items", {}).get(l, [])]
        for d in deps:
            if d in VANILLA:
                continue
            if d in merged_src:   # a dependency on a merged mod = on KMM_Merged (it stands in their place)
                d = "KMM_Merged.mod"
            if d not in pos and d in ex.get("removed_deps", {}):   # removed on purpose: the game skips this mod's edits of its records
                warns.append(f"{l}: dependency {d} removed ({ex['removed_deps'][d]})")
                continue
            if d not in pos:
                errors.append(f"{l}: missing dependency {d}" + (" (on disk, but not in mods.cfg)" if d in paths else " (not on disk)"))
            elif d not in seen:
                errors.append(f"{l}: dependency {d} comes later")
        seen.add(l)
    # 3b) "do not take" by Workshop title (.info)
    import re as _re
    brx = [_re.compile(x) for x in ex.get("blocked_titles", {}).get("rx", [])]
    for l in lines:
        if l in paths and brx:
            info = glob.glob(os.path.join(os.path.dirname(paths[l]), "_*.info"))
            t = _re.search(r"<title>([^<]*)</title>", open(info[0], encoding="utf-8", errors="replace").read()) if info else None
            if t and any(r.search(t.group(1).strip()) for r in brx):
                errors.append(f"\"do not take\" by accepted decisions: {l} ({t.group(1).strip()})")
    # 3c) module layer (rules/modules.json, tools/build/modules.py): every mod and every KMM_Merged source has a module;
    # a resource with the same name and different content overrides an earlier mod only from the dup_ok whitelist
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import modules
    mm = modules.load()
    errors += modules.cover(lines, merged_src, mm)
    errors += modules.dups(lines, paths, mm)
    # 4) base body files: the last supplier of a file with this name wins; it must match the owner's version
    for e in body_resources(lines, paths, ex)[1]:
        errors.append(e)
    # 5) launcher registry
    reg = set(open(REG, "rb").read().decode("utf-8", "replace").replace("\r", "").split("\n")) if os.path.exists(REG) else set()
    unknown = sorted(n for n in paths if n.endswith(".mod") and n[:-4] not in reg and not paths[n].startswith(os.path.join(ROOT, "build")))
    if unknown:
        warns.append(f"the launcher does not know {len(unknown)} mods on disk (at launch it appends them to mods.cfg): {unknown[:8]} - write appends them to the registry")
    # 6) Dust: our preset and shadows without swapping the atlas (otherwise a crash when shadows are enabled in settings, DECISIONS 2026-11-12)
    dust = os.path.join(W, "3703458265")
    if not _kp.LOCAL.get("dust_preset"):
        warns.append("Dust checks skipped: set \"dust_preset\" (e.g. \"laptop\") in kmm.local.json to require that Dust preset")
    elif os.path.isdir(dust):
        ini = open(os.path.join(dust, "Dust.ini"), encoding="utf-8", errors="replace").read()
        sh = open(os.path.join(dust, "effects", "Shadows.ini"), encoding="utf-8", errors="replace").read()
        if "LastPreset=" + _kp.LOCAL["dust_preset"] not in ini:
            errors.append("Dust.ini: no LastPreset=" + _kp.LOCAL["dust_preset"] + " (kmm.local.json dust_preset); Dust would load its default preset")
        if "Resolution=0" not in sh or "PCSS=0" not in sh:
            errors.append("Dust effects/Shadows.ini: Resolution/PCSS is not 0 - swapping the shadow atlas crashes when shadows are enabled")
        for fx in ("Letterbox",):   # owner 2026-11-12: no black bar (drawing - half, at the owner's wish)
            fp = os.path.join(dust, "effects", fx + ".ini")
            if os.path.exists(fp) and "Enabled=0" not in open(fp, encoding="utf-8", errors="replace").read():
                errors.append(f"Dust effects/{fx}.ini is on - black bar (the owner asked to remove it)")
    if live is not None:
        stray = [l for l in live if l not in set(lines)]
        missing = [l for l in lines if l not in set(live)]
        if stray:
            errors.append(f"extra in the live mods.cfg (not from the generator): {stray}")
        if missing:
            warns.append(f"missing from the live mods.cfg: {missing[:10]}{' ...' if len(missing) > 10 else ''}")
    return errors, warns, unknown


def _md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def body_resources(lines, paths, ex):
    """-> ({file name: reference path}, errors). The reference is the file of the last owner in load order (else vanilla).
    A foreign mod's skeleton is acceptable if the order of vanilla bones matches (animation packs)."""
    import mesh_skel
    pr = ex["protected_resources"]
    owners = set(pr["owners"])
    van = {}
    for d in pr["dirs"]:
        for dp, _, fs in os.walk(os.path.join(GAME, "data", *d.split("/"))):
            for f in fs:
                van[f.lower()] = os.path.join(dp, f)
    providers = {}   # name -> [(mod, path)] in load order
    ref = dict(van)
    for l in lines:
        if l not in paths:
            continue
        root = os.path.dirname(paths[l])
        for dp, _, fs in os.walk(root):
            for f in fs:
                k = f.lower()
                if l in owners and any(os.path.normcase(os.path.join(root, *d.split("/"))) == os.path.normcase(dp) for d in pr["dirs"]):
                    ref[k] = os.path.join(dp, f)
                    providers.setdefault(k, []).append((l, os.path.join(dp, f)))
                elif k in van or (l not in owners and k.endswith(".png") and "mask" in k and "skins" in dp.lower()):
                    providers.setdefault(k, []).append((l, os.path.join(dp, f)))
    errors = []
    for k, pv in providers.items():
        if k not in ref:
            continue
        win_mod, win = pv[-1]
        if win_mod in owners or _md5(win) == _md5(ref[k]):
            continue
        if k.endswith(".mesh") and mesh_skel.check_mesh(win, [os.path.dirname(win)]) is None:
            continue   # body of an animation pack on a skeleton with the vanilla bone order
        if k.endswith(".skeleton"):
            a, b = mesh_skel.skeleton_bones(win), mesh_skel.skeleton_bones(ref[k])
            if all(a.get(i) == n for i, n in b.items()):
                continue
            errors.append(f"{win_mod}: skeleton {k} changes the base bone order")
            continue
        errors.append(f"{win_mod} overwrites the base body file {k} (last in load order; reference - "
                      f"{next((m for m, _ in reversed(pv) if m in owners), 'vanilla')}); the reference must be repeated in KMM_Fix")
    return ref, errors


def reassert(lines, paths=None):
    """Puts the reference body files (Community Part Map masks) into build/KMM_Fix - it loads last and wins
    over foreign copies (Death Korps of Krieg, Mark-X - their masks are Deathstroke's masks). -> number of files."""
    ex, _ = rules()
    paths = paths or mod_paths()
    ref, _ = body_resources([l for l in lines if l != "KMM_Fix.mod"], paths, ex)
    fixed = 0
    for d in ex["protected_resources"]["dirs"]:
        if "masks" not in d:
            continue
        dst = os.path.join(ROOT, "build", "KMM_Fix", *d.split("/"))
        os.makedirs(dst, exist_ok=True)
        for k, src in ref.items():
            if os.path.normcase(os.path.dirname(src)).endswith(os.path.normcase(os.path.join(*d.split("/")))):
                shutil.copy2(src, os.path.join(dst, os.path.basename(src)))
                fixed += 1
    return fixed


def read_live():
    if not os.path.exists(CFG):
        return []
    return [l for l in open(CFG, "rb").read().decode("utf-8").split("\r\n") if l]


def write(lines, unknown):
    if "kenshi_x64.exe" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower():
        sys.exit("Kenshi is running - close the game")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(os.path.join(ROOT, "backup", "cfg"), exist_ok=True)
    if os.path.exists(CFG):
        shutil.copy2(CFG, os.path.join(ROOT, "backup", "cfg", f"mods.cfg.{stamp}"))
    open(CFG, "wb").write("".join(l + "\r\n" for l in lines).encode("utf-8"))
    if unknown and os.path.exists(REG):
        shutil.copy2(REG, os.path.join(ROOT, "backup", "cfg", f"__mods.list.{stamp}"))
        raw = open(REG, "rb").read()
        nl = b"\r\n" if b"\r\n" in raw else b"\n"
        if raw and not raw.endswith(nl):
            raw += nl
        raw += b"".join(n[:-4].encode("utf-8") + nl for n in unknown)
        open(REG, "wb").write(raw)
    return stamp


def main(mode):
    lines = generate()
    errors, warns, unknown = check(lines, live=read_live() if mode == "check" else None)
    for w in warns:
        print("WARNING:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"mods.cfg (generator): {len(lines)} mods; tail: {lines[-14:]}")
    gen_errors = [e for e in errors if not e.startswith("extra in the live mods.cfg")]
    if gen_errors:
        sys.exit(f"PRE-BUILD CHECK FAILED: {len(gen_errors)} errors")
    if mode == "write":
        stamp = write(lines, unknown)
        print(f"written {CFG} (backup backup/cfg/mods.cfg.{stamp}); launcher registry +{len(unknown)}")
    return lines


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "check")
