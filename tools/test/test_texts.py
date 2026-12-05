"""Offline check of player-visible texts: the English rumour templates, the event / speech literals of the conductor modules, and
the shared name cleaner (KMM_Conductor.clean_name / mid / tidy) as the event bus and the rumours apply it."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import ctypes, glob, os, re, sys, tempfile  # noqa: E401

B = os.path.join(KMM_ROOT, "build")
COND = os.path.join(B, "KMM_Conductor", "scripts", "init")
RUMORS = os.path.join(B, "KMM_Rumors", "scripts", "init", "KMM_Rumors.lua")
FAILS, N = [], 0


def check(ok, what):
    global N
    N += 1
    if not ok:
        FAILS.append(what)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def code_of(line):
    """The line without its Lua comment (a '--' inside a string stays)."""
    q = False
    i = 0
    while i < len(line):
        c = line[i]
        if q and c == "\\":
            i += 1
        elif c == '"':
            q = not q
        elif not q and line.startswith("--", i):
            return line[:i]
        i += 1
    return line


def literals(code):
    return [s.replace('\\"', '"').replace("\\'", "'") for s in re.findall(r'"((?:[^"\\]|\\.)*)"', code)]


BAD = [
    ("double space", r"\S {2,}\S"),
    ("space before punctuation", r" [,.;:!?](\s|$)"),
    ("double period", r"(?<!\.)\.\.(?!\.)"),
    ("Cyrillic", r"[\u0400-\u04ff]"),
    ("internal word", r"(?i)\b(playtest|agent|token)s?\b|\bT-\d{3}\b|\.lua\b|\.mod\b"),
    ("'of The'", r"\bof The\b"),
    ("raw sid", r"\d+-\w+\.mod"),
    ("'<name> herds'", r"%s herds"),
]


def check_text(where, s):
    for name, pat in BAD:
        check(not re.search(pat, s), "%s in %s: %r" % (name, where, s))


# 1. rumour templates (T.en only; the ru table is not used by the English build)
src = read(RUMORS)
block = src[src.index("\n  en = {"):src.index("\n  ru = {")]
ALLOWED = {"LEADER", "TOWN", "ATT", "DEF", "CAT", "WHERE", "KILL", "TEXT", "DIR", "WHO", "OWNER", "NAME", "BOUNTY", "FAC"}
sets, seen, count = {}, {}, 0
for line in block.split("\n"):
    code = code_of(line)
    for s in literals(code):
        count += 1
        check_text("rumour template", s)
        for ph in re.findall(r"%([A-Z_]+)%", s):
            check(ph in ALLOWED, "unknown placeholder %%%s%% in %r" % (ph, s))
        check(not re.search(r"(?i)\b(he|him|his)\b", s), "gendered pronoun in a rumour: %r" % s)
        check(not re.search(r"%CAT% is\b", s), "'%%CAT%% is' breaks on plural categories: %r" % s)
    m = re.match(r"    (\w+) = \{(.*)\},\s*$", code)
    if m and m.group(1) not in ("cats", "dirs", "hedge", "small", "wrap"):
        key, forms = m.group(1), literals(m.group(2))
        check(len(forms) == len(set(forms)), "a form is repeated inside " + key)
        other = sets.get(frozenset(forms))
        check(other is None, "same set of forms: %s and %s" % (other, key))
        sets[frozenset(forms)] = key
        for s in forms:
            check(seen.get(s, key) == key, "same form in %s and %s: %r" % (seen.get(s), key, s))
            seen[s] = key
check(count > 300 and len(sets) > 60, "templates parsed: %d strings, %d types" % (count, len(sets)))

# 2. event and speech literals of the conductor modules
msgs = 0
for path in sorted(glob.glob(os.path.join(COND, "KMM_*.lua"))):
    inside = False
    for no, line in enumerate(read(path).split("\n"), 1):
        code = code_of(line)
        if re.match(r"(PACE\.LINES|M\.SAY_\w+) = \{", code):
            inside = not code.rstrip().endswith("}")
        elif inside and code.startswith("}"):
            inside = False
            continue
        elif not (inside or re.search(r"\btext = |\btxt = |\.emit\([^)]*string\.format|M\.SAY_\w+ = ", code)):
            continue
        for s in literals(code):
            if " " not in s.strip() or re.search(r"\w=%|^\[", s):   # keys, ids and log formats are not texts
                continue
            msgs += 1
            where = "%s:%d" % (os.path.basename(path), no)
            # a leading fragment such as " near " is joined to a sentence: only the inside of the literal is checked
            check_text(where, s)
            if os.path.basename(path) == "KMM_Fates.lua":
                check(not re.search(r"(?i)\b(he|him|his)\b", s), "gendered pronoun in %s: %r" % (where, s))
check(msgs > 80, "message literals found: %d" % msgs)

# 3. the shared cleaner, the event bus and the composed rumour
TMP = tempfile.mkdtemp(prefix="kmm_texts_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
for f in sorted(glob.glob(os.path.join(COND, "KMM_Conductor*.lua"))):
    run(read(f), os.path.basename(f))
run(src, "KMM_Rumors.lua")
run(r'''
N, FAILS = 0, {}
local function eq(got, want, what) N = N + 1; if got ~= want then FAILS[#FAILS + 1] = what .. ": " .. tostring(got) end end
local C, R = KMM_Conductor, KMM_Rumors
C.reset()
eq(C.clean_name("5007288-Soulbody.mod"), nil, "raw sid")
eq(C.clean_name("5007394-The Shoddy Firearm Mod.mod"), nil, "raw sid with spaces")
eq(C.clean_name("失控的武士实验室"), nil, "unreadable name")
eq(C.clean_name("Hungry Scavenger "), "Hungry Scavenger", "trailing space")
eq(C.clean_name("Expedition 5"), "Expedition 5", "number kept")
eq(C.clean_name("Café Town"), "Café Town", "latin-1 kept")
eq(C.mid("The Holy Nation"), "the Holy Nation", "mid")
eq(C.tidy("A band of The Holy Nation hauls plunder."), "A band of the Holy Nation hauls plunder.", "The inside")
eq(C.tidy("Word is The Gorilla Bandits are near, The Eye too."), "Word is the Gorilla Bandits are near, the Eye too.", "The after word and comma")
eq(C.tidy("The Nameless fought The Holy Nation."), "The Nameless fought the Holy Nation.", "sentence start kept")
eq(C.tidy("Word on the road: The Slave Traders left."), "Word on the road: The Slave Traders left.", "after colon kept")
eq(C.tidy("I ride with the The Hub now."), "I ride with the Hub now.", "doubled article")
eq(C.tidy("Hunters go toward Ruined Mine ."), "Hunters go toward Ruined Mine.", "space before period")
eq(C.tidy("They eye Hungry Scavenger , the best."), "They eye Hungry Scavenger, the best.", "space before comma")
eq(C.tidy("herds are leaving Bark for 失控的武士实验室."), "Herds are leaving Bark for a town.", "unreadable segment")
eq(C.tidy("Witnesses name 失控, the best."), "Witnesses name someone, the best.", "unreadable person")
local ev = C.emit({ type = "herd_move", text = "a band of The Holy Nation left Ruined Mine ." })
eq(ev.text, "A band of the Holy Nation left Ruined Mine.", "emit applies the pass")
eq(R.clean.text("A band of The Holy Nation went by ."), "A band of the Holy Nation went by.", "rumours use the same pass")
_G.TEXTS_RESULT = N .. "|" .. table.concat(FAILS, " ;; ")
''', "checks")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_tolstring.restype = ctypes.c_char_p
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_getfield(st, -10002, b"TEXTS_RESULT")
res = (L.lua_tolstring(st, -1, None) or b"0|no result").decode("utf-8", "replace")
n_lua, bad = res.split("|", 1)
N += int(n_lua)
FAILS += [x for x in bad.split(" ;; ") if x]

sys.stdout.reconfigure(errors="replace")
for f in FAILS[:40]:
    print("FAIL", f)
print("test_texts: %d checks, %d failed" % (N, len(FAILS)))
print("OK" if not FAILS else "FAILED")
sys.exit(1 if FAILS else 0)
