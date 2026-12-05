"""Static check of the Lua scripts of the KMM mods (without the game, without the network).
python -I -X utf8 tools/build/lua_lint.py [root=C:/KenshiModMap/build]   -> a list of violations; exit code 1 if there are any.

Rules (by DECISIONS "Fail-safety", KMM_Ore v2, the save in sdata):
  syntax     - the file compiles with lua51.dll from KenshiLua (luaL_loadstring, without execution);
  top_event  - Events.on at the top level of a file (outside functions) only for ALLOWED_TOP_EVENTS;
  guarded    - the second argument of every Events.on is a guarded(...) call (a handler error disables only it);
  top_io     - no io.open / os.* at the top level (side effects on mod load);
  data_string - no access to data_string (there is no such field; the save is gameData.sdata);
  late_local - the name `local function NAME` is not used above its definition without an earlier `local NAME`
               (T-003 review 3 B2: there it is an empty global, the call fails with a nil error).
  held_ptr   - an engine pointer is not put into a module table (T-017, crash 26.11: a freed Platoon; pcall does not catch access to a
               freed object). Names pl, ch, leader, npc, pc, ap, board, inv, it, victim: a table constructor field with such a name
               and a write into a file-level table (by field or value name). Allowed only with a mark
               at the end of the line "-- ptr: frame|has|hand|key (why)": frame - does not live longer than a tick; has - before each call
               the set:has of the live set is checked; hand - it is a handle (a value); key - it is a string or a number.
  engine_const - a bare name CE_*/DC_*/LT_* (not a string) without a definition in the file, or a field X.NAME that is not in EnumsReference (80e305b:
               CE_LESS_THAN was not defined, a comparison with nil is silently false);
  worker_event - Events.on of an event that CallbacksReference marks "Worker threads: supported", without { workerThread = true } and without
               the mark "-- main: why" on the call lines (otherwise the handler is silently not called from a worker thread);
  worker_mutator - in the body of a handler with { workerThread = true } (the function written right in the call) there is no call of engine mutator methods
               (addItem, setMoney, affectRelations, ...): a worker-thread handler only reads and puts into a queue.
The top level = outside the body of any function (if/do blocks at the top level are the top level too).
Comments and strings do not take part in the token check."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import glob
import os
import re
import sys

DLL = _kp.LUA_DLL
ROOT = sys.argv[1] if len(sys.argv) > 1 else (KMM_ROOT + r"\build")
ALLOWED_TOP_EVENTS = (
    "GameWorld::charsUpdate",
    "PlayerInterface::serialise",
    "PlayerInterface::loadFromSerialise",
    "Character::_NV_hitByMeleeAttack",   # an existing conductor hook (an attack on the player)
    "MyGUI::Gui::eventFrameStart",       # only the smoke hook of KMM_Native.lua: registered only with the flag file smoke.py --world
)
# smoke hook of KMM_Native.lua: one check of the flag file on load and self-deletion of the flag (2026-11-12, tools\smoke.py --world)
TOP_IO_FILES = ("KMM_Native.lua",)
GUARD_NAMES = ("guarded",)
TOP_FORBIDDEN = (("io", "open"), ("os", None))   # (module, field); None = any field

TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<lcomment>--\[(?P<lceq>=*)\[.*?\](?P=lceq)\])
  | (?P<comment>--[^\n]*)
  | (?P<lstr>\[(?P<lseq>=*)\[.*?\](?P=lseq)\])
  | (?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<num>0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>\.\.\.|\.\.|==|~=|<=|>=|.)
""", re.S | re.X)


def tokens(src):
    out, pos, line = [], 0, 1
    while pos < len(src):
        m = TOKEN.match(src, pos)
        kind = None
        for k in ("ws", "lcomment", "comment", "lstr", "str", "num", "name", "op"):
            if m.group(k) is not None:
                kind = k
                break
        text = m.group(0)
        if kind in ("name", "op", "str", "lstr", "num"):
            out.append((kind, text, line))
        line += text.count("\n")
        pos = m.end()
    return out


def str_value(tok):
    kind, text, _ = tok
    if kind == "str":
        return text[1:-1]
    if kind == "lstr":
        return re.sub(r"^\[=*\[\n?|\]=*\]$", "", text)
    return None


def lint_tokens(path, toks):
    viol = []
    stack = []   # "F" - function body, "B" - a block (if/do/while/for), "R" - repeat
    n = len(toks)
    for i, (kind, text, line) in enumerate(toks):
        top = "F" not in stack
        prev = toks[i - 1][1] if i > 0 else ""
        member = prev in (".", ":")   # obj.end / obj.function are impossible in Lua, but obj.do too - kept as a safeguard
        if kind == "name" and not member:
            if text == "function":
                stack.append("F")
            elif text in ("if", "do"):
                stack.append("B")
            elif text == "repeat":
                stack.append("R")
            elif text in ("end", "until"):
                if stack:
                    stack.pop()
                else:
                    viol.append((path, line, "parse", f"unbalanced '{text}'"))
        if kind == "name" and text == "data_string":
            viol.append((path, line, "data_string", "data_string access (save field is gameData.sdata)"))
        # Events.on( / Events:on(
        if kind == "name" and text == "Events" and i + 3 < n and toks[i + 1][1] in (".", ":") and toks[i + 2][1] == "on" and toks[i + 3][1] == "(":
            ev = str_value(toks[i + 4]) if i + 4 < n else None
            if top and ev not in ALLOWED_TOP_EVENTS:
                viol.append((path, line, "top_event", f"top-level Events.on({ev!r}) not in allowed list"))
            j = i + 5
            ok_guard = False
            if j + 1 < n and toks[j][1] == ",":
                ok_guard = toks[j + 1][0] == "name" and toks[j + 1][1] in GUARD_NAMES and j + 2 < n and toks[j + 2][1] == "("
            if not ok_guard:
                what = toks[j + 1][1] if j + 1 < n else "?"
                viol.append((path, line, "guarded", f"Events.on({ev!r}) handler is not guarded(...) (got '{what}')"))
        # io.open / os.* at the top level
        if top and kind == "name" and not member and i + 2 < n and toks[i + 1][1] == ".":
            for mod, field in TOP_FORBIDDEN:
                if text == mod and (field is None or toks[i + 2][1] == field) and os.path.basename(path) not in TOP_IO_FILES:
                    viol.append((path, line, "top_io", f"top-level {text}.{toks[i + 2][1]}"))
    if stack:
        viol.append((path, toks[-1][2] if toks else 0, "parse", f"{len(stack)} unclosed block(s)"))
    return viol


def late_locals(path, toks):
    """T-003 review 3 B2: a name used above its `local function NAME` with no earlier declaration of that name (local list,
    function parameter, local or global function definition) is a nil global at that point."""
    n = len(toks)
    later = {}   # name -> index of its `local function NAME`
    for i in range(n - 2):
        if toks[i][1] == "local" and toks[i + 1][1] == "function" and toks[i + 2][0] == "name":
            later.setdefault(toks[i + 2][1], i + 2)
    declared, viol, seen = set(), [], set()
    i = 0
    while i < n:
        kind, text, line = toks[i]
        prev = toks[i - 1][1] if i > 0 else ""
        if text == "local" and kind == "name":
            j = i + 1
            if j < n and toks[j][1] == "function":
                if j + 1 < n:
                    declared.add(toks[j + 1][1])
            else:
                while j < n and toks[j][0] == "name":
                    declared.add(toks[j][1])
                    if j + 1 < n and toks[j + 1][1] == ",":
                        j += 2
                    else:
                        break
        elif text == "for" and kind == "name":   # loop variables: for a, b in / for i =
            j = i + 1
            while j < n and toks[j][1] not in ("in", "="):
                if toks[j][0] == "name":
                    declared.add(toks[j][1])
                j += 1
        elif text == "function" and kind == "name":
            j = i + 1
            if j < n and toks[j][0] == "name" and prev != "local":
                declared.add(toks[j][1])   # function NAME(...) assigns the visible local or the global
            while j < n and toks[j][1] != "(":
                j += 1
            j += 1
            while j < n and toks[j][1] != ")":
                if toks[j][0] == "name":
                    declared.add(toks[j][1])
                j += 1
        elif kind == "name" and text in later and i < later[text] and text not in declared and prev not in (".", ":")                 and not (prev in ("{", ",") and i + 1 < n and toks[i + 1][1] == "=") and (text, line) not in seen:
            seen.add((text, line))
            viol.append((path, line, "late_local", f"'{text}' used above its local function (line {toks[later[text]][2]}) with no earlier 'local {text}'"))
        i += 1
    return viol


PTR_NAMES = ("pl", "ch", "leader", "npc", "pc", "ap", "board", "inv", "it", "victim",
             "chr", "champ", "member", "plat")
PTR_MARK = re.compile(r"--.*\bptr: (frame|has|hand|key)\b")
_NOT_A_POINTER = ("nil", "true", "false", "function", "not")


def _literal(tok):
    return tok[0] in ("num", "str", "lstr") or tok[1] in _NOT_A_POINTER or tok[1] in ("{", "-", "#")


def _bare_pointer(toks, j):
    """The value that starts at toks[j] is a plain name chain ending in a pointer name (`leader`, `r.ch`), not a call or index."""
    n = len(toks)
    if j >= n or toks[j][0] != "name":
        return False
    while j + 2 < n and toks[j + 1][1] == "." and toks[j + 2][0] == "name":
        j += 2
    after = toks[j + 1] if j + 1 < n else ("", "", 0)
    return toks[j][1] in PTR_NAMES and after[1] not in ("(", ":", "[", "{", "and", "==", "~=") and after[0] not in ("str", "lstr")


def _scopes(toks):
    """For each token the innermost open construct around it: "F" function body, "B" block, "R" repeat, "{", "(", "[" or ""
    and whether it lies inside any function."""
    stack, out = [], []
    for i, (kind, text, _) in enumerate(toks):
        out.append((stack[-1] if stack else "", "F" in stack))
        member = i > 0 and toks[i - 1][1] in (".", ":")
        if kind == "name" and not member:
            if text == "function":
                stack.append("F")
            elif text in ("if", "do"):
                stack.append("B")
            elif text == "repeat":
                stack.append("R")
            elif text in ("end", "until") and stack:
                stack.pop()
        elif kind == "op" and text in ("{", "(", "["):
            stack.append(text)
        elif kind == "op" and text in ("}", ")", "]") and stack:
            stack.pop()
    return out


def _lvalue(toks, i):
    """The assignment target that ends right before toks[i] ('='): -> (base name, last field name or None, is a field/index)."""
    j, last, deep = i - 1, None, False
    if j >= 0 and toks[j][0] == "name" and j >= 1 and toks[j - 1][1] == ".":
        last = toks[j][1]
    while j >= 0:
        if toks[j][1] == "]":
            depth = 0
            while j >= 0:
                if toks[j][1] == "]":
                    depth += 1
                elif toks[j][1] == "[":
                    depth -= 1
                    if depth == 0:
                        break
                j -= 1
            j -= 1
            deep = True
        elif toks[j][0] == "name" and j >= 1 and toks[j - 1][1] == ".":
            j -= 2
            deep = True
        elif toks[j][0] == "name":
            return toks[j][1], last, deep
        else:
            break
    return None, last, deep


def held_pointers(path, toks, src):
    """T-017: an engine object kept in a module-level table outlives its tick; a later call on it is an access violation."""
    lines = src.split("\n")
    scopes = _scopes(toks)
    n = len(toks)
    module = set()   # names that live as long as the module: top-level locals and top-level globals
    for i, (kind, text, _) in enumerate(toks):
        if scopes[i][1]:
            continue
        if kind == "name" and text == "local" and i + 1 < n and toks[i + 1][1] != "function":
            j = i + 1
            while j < n and toks[j][0] == "name":
                module.add(toks[j][1])
                if j + 1 < n and toks[j + 1][1] == ",":
                    j += 2
                else:
                    break
        elif kind == "name" and i + 1 < n and toks[i + 1][1] == "=" and scopes[i][0] in ("", "B") and (i == 0 or toks[i - 1][1] not in (".", ":", ",", "local")):
            module.add(text)
    viol, seen = [], set()
    for i, (kind, text, line) in enumerate(toks):
        if text != "=" or kind != "op" or i == 0 or i + 1 >= n:
            continue
        value = toks[i + 1]
        what = None
        if scopes[i][0] == "{":   # a constructor field NAME = value
            key = toks[i - 1]
            if key[0] == "name" and i >= 2 and toks[i - 2][1] in ("{", ",", ";") and not _literal(value):
                if key[1] in PTR_NAMES or _bare_pointer(toks, i + 1):
                    what = f"table field '{key[1]}'"
        else:
            base, last, deep = _lvalue(toks, i)
            if base in module and not _literal(value):
                if (deep and last in PTR_NAMES) or _bare_pointer(toks, i + 1):
                    if deep or base not in PTR_NAMES:
                        what = f"write into module table '{base}'"
        if not what or (line, what) in seen:
            continue
        seen.add((line, what))
        if line - 1 < len(lines) and PTR_MARK.search(lines[line - 1]):
            continue
        viol.append((path, line, "held_ptr", f"{what}: an engine pointer must not outlive its tick (keep a handle or a key; "
                                              f"else mark the line '-- ptr: frame|has|hand|key (why)')"))
    return viol


DOCS = os.path.dirname(DLL) + r"\docs"
CONST_RX = re.compile(r"^(CE|DC|LT)_[A-Z0-9_]+$")
# engine mutators that do not belong in a worker-thread handler (docs/engine/lua-and-native.md, Threading)
WORKER_MUTATORS = {"addItem", "removeItem", "setMoney", "addMoney", "giveMoney", "takeMoney", "affectRelations", "setRelation",
                   "setPersistentSquad", "createRandomSquad", "createRandomUnloadedSquad", "createItem", "declareDead", "addOrder",
                   "setPrisonMode", "setPosition", "setHealth", "addSmell", "destroy", "kill", "addRelation"}


def doc_events(docs=None):
    """Events that CallbacksReference marks 'Worker threads: supported' (empty set when the doc is absent)."""
    fn = os.path.join(docs or DOCS, "CallbacksReference.md")
    if not os.path.exists(fn):
        return set()
    out, cur = set(), None
    for l in open(fn, encoding="utf-8", errors="replace"):
        m = re.match(r"#### `([^`]+)`", l)
        if m:
            cur = m.group(1)
        if cur and "**Worker threads**: supported" in l:
            out.add(cur)
    return out


def doc_enum_members(docs=None):
    fn = os.path.join(docs or DOCS, "EnumsReference.md")
    if not os.path.exists(fn):
        return None
    return set(re.findall(r"`[\w.]*?\.((?:CE|DC|LT)_[A-Z0-9_]+)`", open(fn, encoding="utf-8", errors="replace").read()))


def engine_consts(path, toks, members):
    viol, defined = [], set()
    for i, (kind, text, line) in enumerate(toks):
        if kind == "name" and CONST_RX.match(text):
            nxt = toks[i + 1][1] if i + 1 < len(toks) else ""
            prev = toks[i - 1][1] if i else ""
            if prev not in (".", ":") and nxt == "=" or prev == "local":
                defined.add(text)
    for i, (kind, text, line) in enumerate(toks):
        if kind != "name" or not CONST_RX.match(text):
            continue
        prev = toks[i - 1][1] if i else ""
        if prev == ".":
            if members is not None and text not in members and text not in defined:
                viol.append((path, line, "engine_const", f"{text} is not an engine enum member (EnumsReference)"))
        elif prev != ":" and text not in defined:
            viol.append((path, line, "engine_const", f"{text} is read but never defined in this file (a nil global)"))
    return viol


def worker_events(path, toks, src, events):
    viol, lines = [], src.splitlines()
    n = len(toks)
    for i, (kind, text, line) in enumerate(toks):
        if not (kind == "name" and text == "Events" and i + 4 < n and toks[i + 1][1] in (".", ":") and toks[i + 2][1] == "on" and toks[i + 3][1] == "("):
            continue
        ev = str_value(toks[i + 4])
        depth, j = 0, i + 3
        while j < n:
            t = toks[j][1]
            if toks[j][0] == "op" and t in "({[":
                depth += 1
            elif toks[j][0] == "op" and t in ")}]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        span = toks[i:j + 1]
        end_line = span[-1][2]
        wt = any(a[1] == "workerThread" for a in span)
        if ev in events and not wt:
            near = chr(10).join(lines[max(line - 3, 0):end_line + 1])
            if "-- main:" not in near:
                viol.append((path, line, "worker_event", f"Events.on({ev!r}) is raised on worker threads (CallbacksReference): "
                             f"register with {{ workerThread = true }} or mark '-- main: why' on the call"))
        if wt:
            for k in range(len(span) - 2):
                if span[k][1] == ":" and span[k + 1][1] in WORKER_MUTATORS and span[k + 2][1] == "(":
                    viol.append((path, span[k][2], "worker_mutator", f"{span[k + 1][1]}() inside a workerThread handler ({ev}): queue it and act on the main thread"))
    return viol


def compile_check(L, st, src):
    if L is None:
        return None
    rc = L.luaL_loadstring(st, src.encode("utf-8"))
    msg = None
    if rc:
        m = L.lua_tolstring(st, -1, None)
        msg = m.decode("utf-8", "replace") if m else f"rc={rc}"
    L.lua_settop(st, 0)
    return msg


def main():
    L = st = None
    if os.path.exists(DLL):
        L = ctypes.CDLL(DLL)
        L.luaL_newstate.restype = ctypes.c_void_p
        L.luaL_loadstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        L.lua_tolstring.restype = ctypes.c_char_p
        L.lua_settop.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.lua_close.argtypes = [ctypes.c_void_p]
        st = L.luaL_newstate()
    files = sorted(glob.glob(os.path.join(ROOT, "KMM_*", "scripts", "**", "*.lua"), recursive=True))
    viol = []
    events, members = doc_events(), doc_enum_members()
    for p in files:
        rel = os.path.relpath(p, ROOT)
        src = open(p, encoding="utf-8-sig", errors="replace").read()
        err = compile_check(L, st, src)
        if err:
            viol.append((rel, 0, "syntax", err))
        tk = tokens(src)
        viol.extend(lint_tokens(rel, tk))
        viol.extend(late_locals(rel, tk))
        viol.extend(held_pointers(rel, tk, src))
        viol.extend(engine_consts(rel, tk, members))
        viol.extend(worker_events(rel, tk, src, events))
    if L is not None:
        L.lua_close(st)
    for p, line, rule, msg in viol:
        print(f"{p}:{line}: [{rule}] {msg}")
    print(f"lua_lint: {len(files)} files, {len(viol)} violation(s){'' if L else ' (lua51.dll not found: syntax not checked)'}")
    return 1 if viol else 0


if __name__ == "__main__":
    sys.exit(main())
