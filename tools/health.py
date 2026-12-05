r"""Log analysis after a player session (RELY): python -I -X utf8 tools\health.py   (<= 10 s, read only, writes nothing into the game folder)

Reads: Kenshi\RE_Kenshi_log.txt, Kenshi\kenshi.log, ...\workshop\content\233860\3817000612\logs\KenshiLua.log,
C:\KenshiModMap\logs\debug.log (KMM_Gov throttling per session).
Prints a short report in English: session time, RE_Kenshi plugins, KMM_Native lines, Lua errors, disabled KMM_* modules
("disabled until restart"), KMM_Gov throttling, exceptions/crash in kenshi.log. The player does not need to send logs.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import glob
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GAME = _kp.GAME
LUA_LOG = (_kp.KENSHILUA + r"\logs\KenshiLua.log")
RE_LOG = os.path.join(GAME, "RE_Kenshi_log.txt")
K_LOG = os.path.join(GAME, "kenshi.log")
DEBUG_LOG = (KMM_ROOT + r"\logs\debug.log")
MODS = os.path.join(GAME, "mods")


def rd(p):
    try:
        return open(p, "rb").read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None


def ts(p):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(p)))


def short(s, n=170):
    s = s.strip()
    return s if len(s) <= n else s[:n] + "..."


def main():
    t0 = time.time()
    out, bad = [], 0
    install_m = max([os.path.getmtime(p) for p in glob.glob(os.path.join(MODS, "KMM_*", "KMM_*.mod"))] or [0])
    out.append("health: log analysis (read only)")

    # --- KenshiLua.log: take the last session ---
    lua = rd(LUA_LOG)
    if lua is None:
        out.append("KenshiLua.log: no file")
        bad += 1
        lua = []
    starts = [i for i, l in enumerate(lua) if "KenshiLua logger initialized" in l]
    lua = lua[starts[-1]:] if starts else lua
    t_first = lua[0][:19] if lua else "?"
    t_last = lua[-1][:19] if lua else "?"
    if lua:
        age = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(LUA_LOG)))
        out.append(f"last session: {t_first} .. {t_last} (log updated {age})")
        if os.path.getmtime(LUA_LOG) < install_m:
            out.append("  the session was BEFORE the last KMM_* install (" + time.strftime("%Y-%m-%d %H:%M", time.localtime(install_m)) + "): new modules/plugin did not take part in it")
    # script loading
    loaded = {m.group(1) for l in lua for m in [re.search(r"ScriptLoader: loaded @(\S+)", l)] if m}
    m = next((re.search(r"discovered (\d+) script\(s\) across (\d+) active", l) for l in lua if "discovered" in l), None)
    if m:
        out.append(f"KenshiLua: found {m.group(1)} scripts in {m.group(2)} active mods, loaded {len(loaded)}")
    expect = set()
    for p in glob.glob(os.path.join(MODS, "KMM_*", "scripts", "init", "*.lua")):
        parts = p.split(os.sep)
        expect.add(f"{parts[-4]}/scripts/init/{parts[-1]}")
    miss = sorted(e for e in expect if e not in loaded)
    if lua and miss:
        out.append("  KMM scripts are installed but not loaded in the log: " + ", ".join(miss))
        if os.path.getmtime(LUA_LOG) >= install_m:
            bad += 1
    # disables and errors
    dis = [l for l in lua if "disabled until restart" in l]
    if dis:
        bad += 1
        out.append(f"disabled until restart ({len(dis)}):")
        for l in dis:
            m = re.search(r"\[(KMM_\w+)\] (\S+) disabled until restart: (.*)", l)
            out.append("  " + (f"{m.group(1)}.{m.group(2)}: {short(m.group(3), 150)}" if m else short(l[24:])))
    else:
        out.append("KMM_* module disables: none")
    errs = [l for l in lua if "[ERROR]" in l or "[ERR]" in l]
    warns = [l for l in lua if "[WARN]" in l]
    other = [l for l in lua if re.search(r"KMM_\w+\].*\b(unavailable|error|failed|exception)\b", l, re.I) and "disabled until restart" not in l]
    if errs:
        bad += 1
        out.append(f"Lua errors ({len(errs)}):")
        out += ["  " + short(l[24:]) for l in errs[:8]]
    else:
        out.append("Lua errors [ERROR]: none")
    if other:
        out.append(f"other KMM problems ({len(other)}):")
        out += ["  " + short(l[24:]) for l in other[:6]]
    out.append(f"warnings [WARN]: {len(warns)}")
    # T-001 F: KMM_Gov writes the mode change into logs/debug.log (G.cfg.debug_log), not into KenshiLua.log: take this session's lines from there
    gtxt = lambda l: "KMM_Gov" in l and ("throttle" in l or "recover" in l or "disabled" in l)
    dbg = [l for l in (rd(DEBUG_LOG) or []) if gtxt(l) and (t_first == "?" or l[:19] >= t_first)]
    gov = dbg + [l for l in lua if gtxt(l)]
    if gov:
        cnt = collections.Counter(re.sub(r"\d+(\.\d+)?", "N", l[l.find("[KMM_Gov]"):] if "[KMM_Gov]" in l else l[24:])[:90] for l in gov)
        out.append(f"KMM_Gov throttling ({len(gov)} lines, debug.log {len(dbg)}):")
        out += [f"  {n}x {k}" for k, n in cnt.most_common(5)]
    else:
        out.append("KMM_Gov: no throttling in the log")

    # --- RE_Kenshi_log.txt ---
    re_l = rd(RE_LOG)
    if re_l is None:
        out.append("RE_Kenshi_log.txt: no file")
        bad += 1
        re_l = []
    plugins = [l for l in re_l if re.match(r"[\d.]+ RE_Kenshi: .+ -> ", l) and "Override" not in l]
    overrides_from = {m.group(1) for l in re_l for m in [re.search(r'Loading mod overrides from "(.+?)"', l)] if m}
    plug_names = {re.match(r"[\d.]+ RE_Kenshi: (.+?) -> ", l).group(1) for l in plugins}
    ver = next((l.split("RE_Kenshi: ", 1)[1] for l in re_l if "RE_Kenshi: RE_Kenshi " in l), "?")
    last_t = re_l[-1].split(" ", 1)[0] if re_l else "?"
    out.append(f"RE_Kenshi: {ver}, plugins loaded {len(plug_names)}, log up to {last_t} s from start, updated {ts(RE_LOG) if re_l else '?'}")
    noload = sorted(overrides_from - plug_names - {"Terrain Fog Overhaul", "Heightmap Fix"})
    if noload:
        out.append("  in the RE_Kenshi list without a dll load line (maybe overrides only): " + ", ".join(noload[:10]))
    hookerr = [l for l in re_l if (l.startswith("Error") or re.search(r"\b(failed|could not|cannot|exception)\b", l, re.I))
               and "failed='-'" not in l and "Override" not in l and "NGX init failed" not in l and "crash reporting" not in l]
    if hookerr:
        out.append(f"RE_Kenshi hook errors/failures ({len(hookerr)}):")
        out += ["  " + short(l) for l in hookerr[:8]]
    else:
        out.append("RE_Kenshi: no hook errors")
    nat = [l for l in re_l + (rd(K_LOG) or []) + lua if "KMM_Native" in l and "KMM_Native/scripts" not in l]
    if nat:
        out.append(f"KMM_Native ({len(nat)} lines):")
        seen = set()
        for l in nat:
            k = re.sub(r"^[\d.:\s-]+", "", l)
            if k not in seen:
                seen.add(k)
                out.append("  " + short(l))
        if any(re.search(r"nothing hooked|skipped|failed|not found|disabled|not supported", l, re.I) for l in nat):
            bad += 1
            out.append("  there are hook refusals/skips - see above")
        if not any("hook installed" in l for l in nat):
            out.append("  no 'hook installed' line (ws_hook is off or refused)")
    else:
        out.append("KMM_Native: no lines in the logs" + (" (the session was before the plugin install)" if os.path.exists(LUA_LOG) and os.path.getmtime(LUA_LOG) < install_m else " - the plugin did not load or wrote nothing"))

    # --- kenshi.log ---
    k = rd(K_LOG)
    if k is None:
        out.append("kenshi.log: no file")
        k = []
    exc = collections.Counter()
    for l in k:
        m = re.search(r"OGRE EXCEPTION\((\d+):(\w+)\)", l)
        if m:
            exc[m.group(2)] += 1
    crash = [l for l in k if re.search(r"access violation|unhandled|assertion|fatal|crash dump|stack trace|0xC0000|RenderingAPIException|887a000[56]|"
                                            r"blitToMemory failed|purecall|device (hung|removed)", l, re.I)]
    out.append(f"kenshi.log: {len(k)} lines, up to {k[-1][:8] if k else '?'}, updated {ts(K_LOG) if k else '?'}; OGRE exceptions: " +
               (", ".join(f"{a} {b}" for a, b in exc.most_common(4)) if exc else "none") + " (textures/skeletons of foreign mods - noise)")
    if crash:
        bad += 1
        out.append(f"  crash signs ({len(crash)}):")
        out += ["  " + short(l) for l in crash[:5]]
    else:
        out.append("  no crash signs in kenshi.log")
    for d in glob.glob(os.path.join(GAME, "crashDump*")):
        if os.path.getmtime(d) > install_m - 10 * 86400 and os.path.getmtime(d) > os.path.getmtime(K_LOG) - 3600:
            out.append("  fresh crashDump: " + os.path.basename(d) + " " + ts(d) + "  -> CRASH; analysis: python tools/mdmp.py <unpacked .dmp>")
            bad += 1   # 2026-11-13: a crash with a dump must not yield "nothing critical"
    out.append(("RESULT: something to analyse (" + str(bad) + " groups)") if bad else "RESULT: nothing critical in the logs")
    out.append(f"({time.time() - t0:.1f} s)")
    print("\n".join(out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
