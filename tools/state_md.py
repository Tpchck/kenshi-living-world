"""Writes the generated part of docs/state.md (between the "generated: begin" and "generated: end" markers);
the hand part around it is kept byte for byte.

python -I -X utf8 tools/state_md.py           # rewrite the generated part
python -I -X utf8 tools/state_md.py --print   # print it, write nothing

Sources: rules/installed_manifest.json (install time, commit, mod count), backup/releases (last snapshot),
tools/cpp/kmm_native/src/kmm_native.cpp (plugin version), rules/features.json + the KMM_Gov names in the build Lua
(modules on/off, tools/build/features.py), logs/session_last.txt (tools/session_report.py: last session, its verdict,
probe totals, the signs seen).
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [TOOLS, os.path.join(TOOLS, "build")]
from paths import ROOT  # noqa: E402

STATE = os.path.join(ROOT, "docs", "state.md")
BEGIN = "<!-- generated: begin"
END = "<!-- generated: end -->"
SIGNS_MAX = 20


def _git(*a):
    try:
        r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True, encoding="utf-8")
        return r.stdout.strip() if r.returncode == 0 else ""
    except OSError:
        return ""


def installed():
    p = os.path.join(ROOT, "rules", "installed_manifest.json")
    if not os.path.exists(p):
        return "Installed: nothing recorded (rules/installed_manifest.json is missing)."
    m = json.load(open(p, encoding="utf-8"))
    stamp = str(m.get("stamp", ""))
    try:
        t = time.strptime(stamp, "%Y%m%d_%H%M%S")
        when = time.strftime("%Y-%m-%d %H:%M", t)
        iso = time.strftime("%Y-%m-%dT%H:%M:%S", t)
    except ValueError:
        when, iso = stamp or "?", ""
    commit = m.get("commit")
    how = ""
    if not commit and iso:   # manifests written before the commit field: last commit before the install time
        commit, how = _git("log", "-1", "--before=" + iso, "--format=%h"), " (by time)"
    subj = _git("log", "-1", "--format=%s", commit) if commit else ""
    dirty = " + uncommitted changes" if m.get("dirty") else ""
    snaps = sorted(d for d in glob.glob(os.path.join(ROOT, "backup", "releases", "*")) if os.path.isdir(d))
    snap = ("backup/releases/" + os.path.basename(snaps[-1])) if snaps else "none"
    ver = "?"
    cpp = os.path.join(ROOT, "tools", "cpp", "kmm_native", "src", "kmm_native.cpp")
    if os.path.exists(cpp):
        mm = re.search(r'#define KMM_VERSION "([^"]+)"', open(cpp, encoding="utf-8", errors="replace").read())
        ver = mm.group(1) if mm else ver
    head = f"commit {commit}{how}{dirty}" + (f" ({subj[:70]})" if subj else "") if commit else "commit unknown"
    return (f"Installed {when}: {head}. mods.cfg {m.get('count', '?')}. KMM_Native {ver} (source).\n"
            f"Snapshot before install: {snap}.")


def modules():
    import features
    f = features.load()
    names = sorted(features.modules())
    off = [str(x) for x in f.get("runtime_off") or []]
    line = f"Runtime modules ({len(names)} KMM_Gov names): " + (("off: " + ", ".join(off)) if off else "all on")
    parts = []
    for k, v in f.items():
        if k.startswith("_") or k == "runtime_off":
            continue
        if isinstance(v, bool) and not v:
            parts.append(k)
        elif isinstance(v, dict):
            parts += [f"{k}.{kk}" for kk, vv in v.items() if vv is False]
    line += " (`rules/features.json` runtime_off). Build switches off: " + (", ".join(parts) if parts else "none") + "."
    return line


def session():
    p = os.path.join(ROOT, "logs", "session_last.txt")
    if not os.path.exists(p):
        return ["Last analysed session: no logs/session_last.txt (run tools/kmm.py report after a play session)."]
    txt = open(p, encoding="utf-8", errors="replace").read()
    made = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p)))

    def grab(rx, default="?"):
        mm = re.search(rx, txt, re.M)
        return mm.group(1).strip() if mm else default

    span = grab(r"^last session:\s*(\S+ \S+ \.\. \S+ \S+)")
    before = " (before the last install)" if re.search(r"^\s*the session was BEFORE the last KMM_\* install", txt, re.M) else ""
    verdict = grab(r"^RESULT:\s*(.+)$")
    lua = grab(r"^Lua errors \[ERROR\]:\s*(.+)$")
    crash = grab(r"^crash guard:\s*(.+)$")
    probe = grab(r"^result:\s*(ok=\d+ fail=\d+ absent=\d+(?: off=\d+)?)")
    out = [f"Last analysed session (report {made}): {span}{before}. Verdict: {verdict}. Lua errors: {lua}. "
           f"Crash watch: {crash}. Probe: {probe}."]
    signs = re.findall(r"^\s*\[\+\]\s*(.+?):\s*(\d+)\s*$", txt, re.M)
    if signs:
        out.append(f"Signs seen ({len(signs)}, text as in the report):")
        for s, n in signs[:SIGNS_MAX]:
            out.append(f"- {s[:110]} — {n}")
        if len(signs) > SIGNS_MAX:
            out.append(f"- … {len(signs) - SIGNS_MAX} more in logs/session_last.txt")
    return out


def block():
    return "\n".join([installed(), modules()] + session())


def main(argv):
    body = block()
    if "--print" in argv:
        print(body)
        return 0
    raw = open(STATE, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    b = t.find(BEGIN)
    e = t.find(END)
    if b < 0 or e < b:
        print("state_md: markers not found in docs/state.md; nothing written")
        return 1
    b_end = t.index("\n", b) + 1
    new = t[:b_end] + body + "\n" + t[e:]
    if new != t:
        open(STATE, "wb").write(new.replace("\n", nl).encode("utf-8"))
        print("docs/state.md: generated part rewritten")
    else:
        print("docs/state.md: generated part unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
