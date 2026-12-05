"""Check of API calls in our Lua (KMM_*) against the KenshiLua reference (BindingsReference.md).
Catches the class of errors "the method does not exist in the game" (getGameData on Faction and the like) offline. Read only. Up to 5 s."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import glob, os, re, sys, collections
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
DOC = (_kp.KENSHILUA + r"\docs\BindingsReference.md")
ROOT = os.environ.get("KMM_AUDIT_ROOT") or (KMM_ROOT + r"\build")   # KMM_AUDIT_ROOT: self-check on fixtures (tools/test/test_api_contract.py)
cls, methods, fields = None, collections.defaultdict(set), collections.defaultdict(set)
sect = None
for line in open(DOC, encoding="utf-8"):
    m = re.match(r"^## (\S+)", line)
    if m: cls = m.group(1); continue
    if line.startswith("### "): sect = line[4:].strip().lower(); continue
    m = re.match(r"^\| (\w+)", line)
    if m and cls and m.group(1) not in ("Lua", "Method", "Name"):
        (fields if sect and sect.startswith("field") else methods)[m.group(1)].add(cls)
allm = set(methods) | set(fields)
used = collections.defaultdict(list)
OWN = set()
for p in glob.glob(ROOT + r"\KMM_*\scripts\**\*.lua", recursive=True):
    src = open(p, encoding="utf-8").read()
    OWN |= set(re.findall(r"function\s+[\w.]*[:.](\w+)\s*\(", src)) | set(re.findall(r"(\w+)\s*=\s*function", src)) | set(re.findall(r"function\s+(\w+)", src)) | set(re.findall(r"M\.(\w+)\s*=", src))
    for i, l in enumerate(src.splitlines(), 1):
        if l.lstrip().startswith("--"): continue
        for m in re.finditer(r"(\w+):(\w+)\s*\(", l):
            used[m.group(2)].append((os.path.relpath(p, ROOT), i, m.group(1)))
LUA_STD = {"format", "gsub", "match", "gmatch", "find", "sub", "lower", "upper", "rep", "byte", "len", "write", "read", "close", "lines", "seek", "flush", "reverse"}
# KenshiLua container methods (docs/ContainersReference.md: ogre/boost/std map/set/lektor) - not part of BindingsReference
CONTAINER = {"toTable", "has", "remove", "clear", "size", "insert", "push_back", "contains"}
unknown = {k: v for k, v in used.items() if k not in allm and k not in LUA_STD and k not in OWN and k not in CONTAINER}
print(f"methods in the reference {len(allm)}, calls in KMM {sum(map(len, used.values()))}, distinct {len(used)}")
print(f"unknown to the reference: {len(unknown)}")
for k, v in sorted(unknown.items(), key=lambda kv: -len(kv[1])):
    print(f"  {k:28s} x{len(v):3d}  e.g. {v[0][0]}:{v[0][1]} ({v[0][2]}:)")
# getGameData on objects that look like a faction
for k in ("getGameData",):
    for f, i, obj in used.get(k, []):
        if re.match(r"(f|fac|faction|f0|fo|fobj)\w*$", obj, re.I): print(f"  WARNING {k} on '{obj}' {f}:{i} (Faction has no getGameData)")

# --- check with the class taken into account: type by variable name, inheritance from the KenshiLib headers
HDR = (KMM_ROOT + r"\tools\ref\KenshiLib\Include")
parents = collections.defaultdict(list)
for h in glob.glob(HDR + r"\**\*.h", recursive=True):
    for m in re.finditer(r"^class\s+(?:KENSHILIB_API\s+)?(\w+)\s*:\s*([^{\n]+)", open(h, encoding="utf-8", errors="replace").read(), re.M):
        parents[m.group(1)] = re.findall(r"public\s+([\w:]+)", m.group(2))
def closure(c):
    out, st = set(), [c]
    while st:
        x = st.pop()
        if x in out: continue
        out.add(x); st += [p.split("::")[-1] for p in parents.get(x, [])]
    return out
GUESS = [(r"^(f|f0|fa|fb|fo|fac|faction|fobj|fx)$", "Faction"), (r"^(ch|c|char|chr|pc|leader|npc)$", "Character"),
         (r"^(t|town|tw|tb)$", "TownBase"), (r"^(b|bb|bld|building|shop)$", "Building"), (r"^(it|item|itm)$", "Item"),
         (r"^(plat|platoon|pl|sq)$", "Platoon|ActivePlatoon"), (r"^(gw|ou)$", "GameWorld"), (r"^(inv|inventory)$", "Inventory")]
bad = []
if not parents:
    # no KenshiLib headers (a worker tree has no tools/ref): without inheritance every Character/Item/Building call on a base-class
    # method looks wrong (seven false hits 30.11), so the class check is skipped and says so
    print("class check skipped: no KenshiLib headers under " + HDR)
for meth, calls in (used.items() if parents else []):
    owners = methods.get(meth, set()) | fields.get(meth, set())
    if not owners: continue
    for f, i, obj in calls:
        for rx, c in GUESS:
            if re.match(rx, obj, re.I):
                if not (set().union(*[closure(x) for x in c.split('|')]) & owners): bad.append((f, i, obj, c, meth, sorted(owners)[:4]))
                break
print(f"suspicious calls with the class taken into account: {len(bad)}")
for b in bad: print(f"  {b[0]}:{b[1]}  {b[2]}:{b[4]}()  - {b[3]} does not have it; {b[5]} has it")

# --- test stubs: methods that do not exist in the game (root of the 2026-11-12 error: tests green, the game not)
stub_bad = collections.defaultdict(list)
OURMOD = re.compile(r"^(KMM_|kmm_|_)")
if ROOT != KMM_ROOT + r"\build":   # fixture run: the tests' stubs still stand for our real modules' methods
    for p in glob.glob(KMM_ROOT + r"\build\KMM_*\scripts\**\*.lua", recursive=True):
        src = open(p, encoding="utf-8").read()
        OWN |= set(re.findall(r"function\s+[\w.]*[:.](\w+)\s*\(", src)) | set(re.findall(r"(\w+)\s*=\s*function", src)) | set(re.findall(r"function\s+(\w+)", src)) | set(re.findall(r"\bM\.(\w+)\s*=", src))
GLOBALS = {"getGameWorld", "getPlayerInterface"}   # KenshiLua global functions (work in the game, log 2026-11-12)
for p in glob.glob(ROOT + r"\*\_dev\test_*.py") + glob.glob((KMM_ROOT + r"\tools\test\test_*.py")) + glob.glob((KMM_ROOT + r"\tools\conductor\test_*.py")):
    src = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r"\b(get\w+|is\w+|set\w+|has\w+)\s*=\s*function", src):
        nm = m.group(1)
        if nm not in allm and nm not in OWN and nm not in GLOBALS and not OURMOD.match(nm):
            stub_bad[nm].append(os.path.basename(p))
print(f"methods in stubs that do not exist in the game: {len(stub_bad)}")
for k, v in sorted(stub_bad.items()): print(f"  {k:28s} {sorted(set(v))[:4]}")

KNOWN_FP = {"close", "lines", "sub", "seek", "read", "write"}   # Lua files/strings under the names f/t
real = [b for b in bad if b[4] not in KNOWN_FP]
EARLY_FAIL = bool(real or stub_bad or unknown)

# --- signatures: argument count and an explicit nil where the game expects a value (squadType bug 2026-11-12)
sigs = collections.defaultdict(list)   # method -> [ [ type, ... ], ... ]
signames = collections.defaultdict(list)   # method -> [ [ name, ... ], ... ]
for line in open(DOC, encoding="utf-8"):
    m = re.match(r"^\| (\w+)(?: \[\d+\])? \| `([^`]*)` \| `[^`]*` \| `obj:", line)
    if m:
        args = [a.strip() for a in m.group(2).split(",") if a.strip()]
        sigs[m.group(1)].append([tuple(x.split(":", 1)[1].strip() for _ in [0]) [0] if ":" in x else x for x in args])
        signames[m.group(1)].append([x.split(":", 1)[0].strip() for x in args])
# checked in the game (log 2026-11-12): createItem accepts nil instead of hand (the messenger's print was issued), createRandomSquad does not
NIL_OK = {("createItem", 2)}
# Engine contract (B3 I1): an object parameter that does NOT accept nil, although most sol2 pointers let nil through
# (createRandomSquad: homeTown/home/ownr/maparea/_activePlatoon = nil work in Traces; createItem: weaponMesh/matData = nil work).
# (method, position without self) -> source. "game" = from the log; ? = an analogue by the same BindingsReference signature, not seen in the game.
NIL_BAD = {("createRandomSquad", 6): "game 2026-11-15: bad argument #6 to 'createRandomSquad' (KenshiLua.GameData expected, got nil)",
           ("createRandomUnloadedSquad", 6): "? analogue of createRandomSquad: the same squad: GameData",
           ("createRandomUnloadedCharacter", 4): "? analogue: characterTemplate: GameData (a template, like squad)"}
VEC_T = {"Vector3", "Quaternion"}   # a table {x=,y=,z=} instead of Vector3 works in the game (Traces, 2026-11-12)
VALUE_T = re.compile(r"^(integer|number|boolean|string|hand|bool|float|int|[A-Z]\w*Type|itemType|AttachSlot|\w+Enum)$")


def split_args(src, i):
    """src[i] == '(' -> list of top-level arguments (strings), the end"""
    depth, cur, out, j, q = 0, "", [], i, None
    while j < len(src):
        ch = src[j]
        if q:
            cur += ch
            if ch == q and src[j - 1] != "\\": q = None
        elif ch in "\"'":
            q = ch; cur += ch
        elif ch in "({[":
            depth += 1
            if depth > 1: cur += ch
        elif ch in ")}]":
            depth -= 1
            if depth == 0:
                if cur.strip(): out.append(cur.strip())
                return out
            cur += ch
        elif ch == "," and depth == 1:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
        j += 1
    return out


def maybe_nil(src, pos, name):
    """Heuristic: in the function body before the call there is `local name = nil` or `local name` without a value; name gets a value only
    deeper by indent (inside an if); there are no `if not name` / `if name == nil` / `assert(name` checks or an unconditional assignment at the
    declaration level -> return the declaration line."""
    fs = max(src.rfind("function", 0, pos), 0)
    body = src[fs:pos].split(chr(10))
    decl = None
    for idx, l in enumerate(body):
        if re.match(r"^\s*local\s+" + name + r"\s*(=\s*nil\s*)?(--.*)?$", l):
            decl = idx
    if decl is None:
        return None
    ind = len(body[decl]) - len(body[decl].lstrip())
    guard = re.compile(r"^\s*(if\s+not\s+\(?\s*" + name + r"\b|if\s+" + name + r"\s*==\s*nil|assert\(\s*" + name + r"\b|" + name + r"\s*=[^=])")
    for l in body[decl + 1:]:
        li = len(l) - len(l.lstrip())
        if l.strip() and li <= ind and guard.match(l):
            return None
    return body[decl].strip()


sig_bad, sig_warn = [], []
for p in glob.glob(ROOT + r"\KMM_*\scripts\**\*.lua", recursive=True):
    src = open(p, encoding="utf-8").read()
    for m in re.finditer(r"(\w+):(\w+)\s*\(", src):
        meth = m.group(2)
        if meth not in sigs or meth in OWN: continue
        ls = src.rfind(chr(10), 0, m.start()) + 1
        if "--" in src[ls:m.start()]: continue   # in a comment
        args = split_args(src, m.end() - 1)
        if any(a == "..." for a in args): continue
        counts = {len(s) for s in sigs[meth]}
        line = src.count("\n", 0, m.start()) + 1
        rel = os.path.relpath(p, ROOT)
        if len(args) not in counts:
            sig_bad.append(f"{rel}:{line}  {m.group(1)}:{meth}() arguments {len(args)}, in the game {sorted(counts)}")
            continue
        for k, a in enumerate(args):
            types = {s[k] for s in sigs[meth] if len(s) == len(args)}
            if a == "nil" and (meth, k + 1) not in NIL_OK:
                if (meth, k + 1) in NIL_BAD:
                    sig_bad.append(f"{rel}:{line}  {m.group(1)}:{meth}() argument #{k + 1} = nil, but the game expects {sorted(types)} ({NIL_BAD[(meth, k + 1)]})")
                elif types and all(VALUE_T.match(t) for t in types):
                    sig_bad.append(f"{rel}:{line}  {m.group(1)}:{meth}() argument #{k + 1} = nil, but the game expects {sorted(types)}")
                continue
            # a literal of the wrong type in place of an engine object (a sid string instead of GameData, a number/true instead of Faction and the like)
            lit = ("string" if a[:1] in "\"'" or a.startswith("[[") else "number" if re.fullmatch(r"-?\d+(\.\d+)?", a)
                   else "boolean" if a in ("true", "false") else "table" if a.startswith("{") else None)
            obj_t = types and all(not VALUE_T.match(t) and t not in ("userdata", "any", "object", "table", "function", "sol::object")
                                  and t[:1].isupper() for t in types)
            if lit and obj_t and not (lit == "table" and types <= VEC_T):
                sig_bad.append(f"{rel}:{line}  {m.group(1)}:{meth}() argument #{k + 1} = {lit} literal, but the game expects {sorted(types)}")
            # a possible nil (warning): local X = nil / local X, assigned only inside an if, no check at the declaration level
            if (meth, k + 1) in NIL_BAD and re.fullmatch(r"[A-Za-z_]\w*", a):
                w = maybe_nil(src, m.start(), a)
                if w:
                    sig_warn.append(f"{rel}:{line}  {m.group(1)}:{meth}() argument #{k + 1} '{a}' may be nil ({w}); {NIL_BAD[(meth, k + 1)]}")
print(f"signature violations: {len(sig_bad)}")
for s in sig_bad: print("  " + s)
print(f"possible nil in engine contract arguments (warning, the exit code is unchanged): {len(sig_warn)}")
for s in sig_warn: print("  " + s)
# --- return type: an explicit comparison with true/false of a call that the reference says returns a non-boolean (4ad74b1: isAnimal() -> CharacterAnimal)
rets = collections.defaultdict(set)   # method -> {return types}
for line in open(DOC, encoding="utf-8"):
    m = re.match(r"^\| (\w+)(?: \[\d+\])? \| `[^`]*` \| `([^`]*)` \| `obj:", line)
    if m: rets[m.group(1)].add(m.group(2).strip())


def call_end(src, i):
    """src[i] == '(' -> index after the matching ')' (strings skipped)."""
    depth, q, j = 0, None, i
    while j < len(src):
        ch = src[j]
        if q:
            if ch == q and src[j - 1] != "\\": q = None
        elif ch in "\"'": q = ch
        elif ch == "(": depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0: return j + 1
        j += 1
    return len(src)


def bool_compares(src, own=()):
    """[(line, method, type)] for `:m(...) == true|false` (also ~=) where every documented return of m is not boolean."""
    out = []
    for m in re.finditer(r"(\w+):(\w+)\s*\(", src):
        meth = m.group(2)
        ts = rets.get(meth)
        if not ts or meth in own or "boolean" in ts or ts & {"", "any", "void", "sol::object"}: continue
        ls = src.rfind(chr(10), 0, m.start()) + 1
        if "--" in src[ls:m.start()]: continue
        e = call_end(src, m.end() - 1)
        if re.match(r"\s*(==|~=)\s*(true|false)(?![\w.])", src[e:e + 24]):
            out.append((src.count(chr(10), 0, m.start()) + 1, meth, sorted(ts)[0]))
    return out


ret_bad = []
for p in glob.glob(ROOT + r"\KMM_*\scripts\**\*.lua", recursive=True):
    _src = open(p, encoding="utf-8").read()   # own methods of THIS file only: a shared name in another module must not hide the engine call
    _own = set(re.findall(r"function\s+[\w.]*[:.](\w+)\s*\(", _src)) | set(re.findall(r"(\w+)\s*=\s*function", _src))
    for line, meth, t in bool_compares(_src, _own):
        ret_bad.append(f"{os.path.relpath(p, ROOT)}:{line}  :{meth}() returns {t} (not boolean), but the code compares with true/false")
print(f"comparisons of a non-boolean return with true/false: {len(ret_bad)}")
for e in ret_bad: print("  " + e)
# --- events: every Events.on("X") must be in CallbacksReference.md
CB = os.path.join(os.path.dirname(DOC), "CallbacksReference.md")
cbtxt = open(CB, encoding="utf-8").read()
ev_bad = []
for p in glob.glob(ROOT + r"\KMM_*\scripts\**\*.lua", recursive=True):
    for ev in set(re.findall(r'Events\.on\("([^"]+)"', open(p, encoding="utf-8").read())):
        if "| `" + ev + "` |" not in cbtxt:
            ev_bad.append(f"{os.path.relpath(p, ROOT)}: event {ev} not found in CallbacksReference")
print(f"unknown events: {len(ev_bad)}")
for e in ev_bad: print("  " + e)
sys.exit(1 if (EARLY_FAIL or sig_bad or ev_bad or ret_bad) else 0)
