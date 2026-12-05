"""Self-check of api_audit (B3 I1): the engine contract for object arguments.
Fixture KMM_X: a literal nil in squad (createRandomSquad #6, as Runtime until 2026-11-15) and a string instead of GameData -> a violation (code 1);
"local gd = nil" assigned only inside an if -> a warning; correct calls (like Elite/createItem with nil in weaponMesh) -> clean.
On the live build/ there are 0 signature violations. python -I -X utf8 tools/test/test_api_contract.py -> ALL OK / FAIL (exit code 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import os
import subprocess
import sys
import tempfile

AUDIT = (KMM_ROOT + r"\tools\api_audit.py")
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


def audit(root):
    env = dict(os.environ)
    if root:
        env["KMM_AUDIT_ROOT"] = root
    else:
        env.pop("KMM_AUDIT_ROOT", None)
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", AUDIT], env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
    return r.returncode, r.stdout + r.stderr


def fixture(lua):
    root = tempfile.mkdtemp(prefix="kmm_audit_")
    d = os.path.join(root, "KMM_X", "scripts", "init")
    os.makedirs(d)
    open(os.path.join(d, "x.lua"), "w", encoding="utf-8").write(lua)
    return root


BAD = '''
local function probe(fobj, p, h)
  return getGameWorld().theFactory:createRandomSquad(fobj, p, nil, 3, nil, nil, nil, nil, nil, false, h, nil, 1.0, 2, false)
end
local function by_sid(fobj, p, h)
  return getGameWorld().theFactory:createRandomSquad(fobj, p, nil, 3, nil, "sq_sid", nil, nil, nil, false, h, nil, 1.0, 2, false)
end
'''
WARN = '''
local function spawn(fobj, sid, p, h)
  local gw = getGameWorld()
  local gd = nil
  if sid then
    gd = gw.gamedata:getData(sid, 52)
    if not gd then error("no template") end
  end
  return gw.theFactory:createRandomSquad(fobj, p, nil, 5, nil, gd, nil, nil, nil, false, h, nil, 1.0, 2, false)
end
'''
GOOD = '''
local function spawn(fobj, sid, p, h)
  local gw = getGameWorld()
  local gd = gw.gamedata:getData(sid, 52)
  if not gd then error("no template") end
  local it = gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
  return gw.theFactory:createRandomSquad(fobj, { x = 1, y = 2, z = 3 }, nil, 5, nil, gd, nil, nil, nil, false, h, nil, 1.0, 2, false)
end
local function spawn2(fobj, sid, p, h)
  local gd
  gd = getGameWorld().gamedata:getData(sid, 52)
  return getGameWorld().theFactory:createRandomSquad(fobj, p, nil, 5, nil, gd, nil, nil, nil, false, h, nil, 1.0, 2, false)
end
'''

rc, out = audit(fixture(BAD))
check(rc == 1, f"literal nil / a string in squad -> code 1 (code {rc})")
check("createRandomSquad() argument #6 = nil" in out, "nil in #6 caught")
check("argument #6 = string literal" in out, "a string instead of GameData caught")
rc, out = audit(fixture(WARN))
check(rc == 0 and "argument #6 'gd' may be nil" in out, f"local gd = nil + if -> a warning, code 0 (code {rc})")
rc, out = audit(fixture(GOOD))
check(rc == 0 and "signature violations: 0" in out and "may be nil (" not in out, f"correct calls -> clean (code {rc})")
# return type: isAnimal() gives a CharacterAnimal object, comparing with true is the 4ad74b1 error; isUnique() is boolean, comparing is fine
RET_BAD = "local function f(c)" + chr(10) + "  if c:isAnimal() == true then return 1 end" + chr(10) + "  if c:isAnimal() ~= false then return 2 end" + chr(10) + "end" + chr(10)
RET_GOOD = "local function f(c)" + chr(10) + "  if c:isAnimal() then return 1 end" + chr(10) + "  if c:isUnique() == true then return 2 end" + chr(10) + "end" + chr(10)
rc, out = audit(fixture(RET_BAD))
check(rc == 1 and "comparisons of a non-boolean return with true/false: 2" in out, f"isAnimal() == true / ~= false -> 2 violations, code 1 (code {rc})")
rc, out = audit(fixture(RET_GOOD))
check("comparisons of a non-boolean return with true/false: 0" in out, "isAnimal() as an object and isUnique() == true -> clean")
rc, out = audit(None)
check("comparisons of a non-boolean return with true/false: 0" in out, "live build/: no comparisons of a non-boolean return")
rc, out = audit(None)
check("signature violations: 0" in out, "live build/: signature violations 0")
print("ALL OK" if not FAILS else "FAIL %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
