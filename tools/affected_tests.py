"""Tests touched by a change: every test that names a changed file (by base name) or lives in the _dev folder of a changed
module. Catches before the final pass what only verify_all would catch (a module change breaking another module's test).
python -I -X utf8 tools/affected_tests.py [--base REF] [--run] [-j N]
  --base REF  compare with REF (default HEAD: uncommitted change; in a worker tree with its commit use HEAD~1)
  --run       run them (N at a time, default 4), print only failures and a total"""
import glob
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TEST_GLOBS = ("tools/test/*.py", "tools/streams/test_*.py", "build/*/_dev/test_*.py")
SKIP_NAMES = {"README.md", "__init__.py"}


def changed(base):
    out = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", base], capture_output=True, text=True).stdout.split()
    out += subprocess.run(["git", "-C", ROOT, "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True).stdout.split()
    return sorted({p for p in out if not p.startswith("docs/") and os.path.basename(p) not in SKIP_NAMES})


def affected(files):
    tests = sorted({t for g in TEST_GLOBS for t in glob.glob(os.path.join(ROOT, g))})
    names = {os.path.basename(f) for f in files}
    stems = {os.path.splitext(n)[0] for n in names if len(os.path.splitext(n)[0]) >= 6}
    hit = []
    for t in tests:
        rel = os.path.relpath(t, ROOT).replace("\\", "/")
        if rel in files:
            hit.append(rel)
            continue
        try:
            src = open(t, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if any(n in src for n in names) or any(s in src for s in stems):
            hit.append(rel)
    return hit


def run_one(rel):
    p = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, rel)], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900)
    tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
    return rel, p.returncode, tail


def main():
    a = sys.argv[1:]
    base = a[a.index("--base") + 1] if "--base" in a else "HEAD"
    jobs = int(a[a.index("-j") + 1]) if "-j" in a else 4
    files = changed(base)
    hit = affected(files)
    print("changed %d files, affected tests %d" % (len(files), len(hit)))
    if "--run" not in a:
        print("\n".join(hit))
        return 0
    bad = 0
    with ThreadPoolExecutor(jobs) as ex:
        for rel, rc, tail in ex.map(run_one, hit):
            if rc:
                bad += 1
                print("FAIL %s: %s" % (rel, " | ".join(tail)[:400]))
    print("affected: %d run, %d failed" % (len(hit), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
