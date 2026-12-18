"""A short digest of one headless run (tools/meitou/run.sh), so that whole logs are never read:
    python -I -X utf8 tools/meitou/run_report.py [run folder | part of its name]     (default: the newest run)
Prints the exit, faults, failed first calls, what each feature did (its acted lines by lever), its last daily line and
the engine's own record of the world (log.txt by topic). At most about 45 lines."""
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "state" / "meitou_runs"
FAULT = re.compile(r"exception|unhandled|\bfault|switched off|was turned off|\bthrew\b|crash", re.I)
STAMP = re.compile(r"^\S+ \S+ ")


def lines(p: Path) -> list:
    return p.read_text(encoding="utf8", errors="replace").splitlines() if p.exists() else []


def pick(arg):
    if arg and Path(arg).is_dir():
        return Path(arg)
    runs = sorted(d for d in RUNS.iterdir() if d.is_dir() and (not arg or arg in d.name))
    return runs[-1] if runs else None


def main() -> int:
    run = pick(sys.argv[1] if len(sys.argv) > 1 else None)
    if run is None:
        print("no such run in", RUNS)
        return 1
    own = [STAMP.sub("", l) for l in lines(run / "kmm_meitou.log")]
    engine, progress = lines(run / "log.txt"), lines(run / "progress.txt")
    print(run.name, "|", next((l for l in reversed(progress) if l.startswith("exit=")), "no exit line: killed or still running"),
          "|", next((l for l in reversed(progress) if l.startswith("hour ")), "no stepped hours"))
    print("code mod:", next((l[:150] for l in own if l.startswith("kmm init")), "NOT LOADED"))
    print("data:", next((l[l.find(".cfg: ") + 6:][:60] for l in lines(run / "mods.txt")), "?"),
          "| test cadences" if (run / "testcfg").is_dir() else "| shipped config", "| loaded a save" if any("fromSave=True" in l for l in own) else "| new game")

    faults = Counter(re.sub(r"\d+", "#", l)[:170] for l in engine + own if FAULT.search(l) and "default" not in l[:8])
    faults.update("stderr: " + l[:150] for l in lines(run / "stderr.txt") if l.strip())
    print(f"faults: {sum(faults.values())}")
    for text, n in faults.most_common(6):
        print(f"  {n}x {text}")
    failed = [l[:150] for l in own if re.search(r"\bfirst .*failed", l)]
    print(f"first calls: {sum(' first ' in l for l in own)} logged, {len(failed)} failed", *failed[:5], sep="\n  " if failed else " ")

    acts, daily = defaultdict(Counter), {}
    for l in own:
        if m := re.match(r"(\w+) acted (\w[\w.+]*)", l):
            acts[m[1]][m[2]] += 1
        elif m := re.match(r"(\w+) day \d+: ", l):
            daily[m[1]] = l
    for f in sorted(set(acts) | set(daily)):
        print(f"{f}: " + (", ".join(f"{k} {n}" for k, n in acts[f].most_common(6)) or "no act"))
        if f in daily:
            nonzero = [t for t in re.findall(r"\w+=[-\d.]+", daily[f]) if not t.endswith("=0")]
            print("   last day: " + (" ".join(nonzero)[:190] or "all zero"))
    topics = Counter(l.split(" ", 1)[0] for l in engine if re.match(r"[a-z-]+ +\S", l))
    print("engine log:", ", ".join(f"{k} {n}" for k, n in topics.most_common(12) if k not in ("mod", "console", "lua")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
