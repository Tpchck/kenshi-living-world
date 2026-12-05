r"""Log sandbox for offline tests (B3 I9, 2026-11-15): tests do not write into the live C:\KenshiModMap\logs\.

How it works: after every luaL_openlibs of lua51.dll (ctypes) a wrapper over io.open / io.lines /
os.remove / os.rename is put into the Lua state. Paths under C:/KenshiModMap/logs/ (any case, / or \) go to the sandbox folder
(env KMM_TEST_LOG_DIR, otherwise a new temporary folder). Subfolders are flattened: logs/a/b.log -> <sandbox>/a__b.log.
Other paths are untouched. The harness's own redirects (STUBS test_runtime, save_world) are laid on top and fire first.
Each intercepted path is written once into <sandbox>/_redirected.txt (the test test_log_sandbox checks this).

Hooking up:
  1) the launch wrapper (as verify_all does):  python -I -X utf8 tools/test/log_sandbox.py <test.py> [args]
  2) in the test itself before ctypes.CDLL:  sys.path.insert(0, r"C:\KenshiModMap\tools\test"); import log_sandbox; log_sandbox.install()
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import ctypes
import os
import runpy
import sys
import tempfile

ENV_DIR = "KMM_TEST_LOG_DIR"
LIVE_LOGS = (KMM_ROOT + r"\logs")
_ORIG_CDLL = getattr(ctypes, "_kmm_orig_CDLL", ctypes.CDLL)
_HELPERS = {}

LUA = r'''
do
  if rawget(_G, "__KMM_LOG_SANDBOX") then return end
  local DIR = [==[@DIR@]==]
  local PFX = "c:/kenshimodmap/logs/"
  local seen = {}
  local r_open, r_lines, r_remove, r_rename = io.open, io.lines, os.remove, os.rename
  local function map(p)
    if type(p) ~= "string" then return p end
    local n = p:gsub("\\", "/"):gsub("/+", "/")
    if n:sub(1, #PFX):lower() ~= PFX then return p end
    local rest = n:sub(#PFX + 1)
    if rest == "" then return p end
    rest = rest:gsub("/", "__")
    if not seen[rest] then
      seen[rest] = true
      local f = r_open(DIR .. "/_redirected.txt", "a")
      if f then f:write(rest, "\n"); f:close() end
    end
    return DIR .. "/" .. rest
  end
  io.open = function(p, ...) return r_open(map(p), ...) end
  io.lines = function(p, ...) if p == nil then return r_lines() end; return r_lines(map(p), ...) end
  os.remove = function(p) return r_remove(map(p)) end
  os.rename = function(a, b) return r_rename(map(a), map(b)) end
  __KMM_LOG_SANDBOX = DIR
end
'''


def sandbox_dir():
    """The sandbox folder: env KMM_TEST_LOG_DIR (created if needed) or a new temporary one; written into env for child processes."""
    d = os.environ.get(ENV_DIR)
    if not d:
        d = tempfile.mkdtemp(prefix="kmm_testlogs_")
        os.environ[ENV_DIR] = d
    os.makedirs(d, exist_ok=True)
    if os.path.normcase(os.path.abspath(d)).startswith(os.path.normcase(LIVE_LOGS)):
        raise RuntimeError(f"{ENV_DIR} points into the live logs/: {d}")
    return d.replace("\\", "/").rstrip("/")


def lua_code():
    return LUA.replace("@DIR@", sandbox_dir())


def _helper(path):
    h = _HELPERS.get(path)
    if h is None:
        h = _ORIG_CDLL(path)
        for fn, at in [("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
                       ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]),
                       ("lua_settop", [ctypes.c_void_p, ctypes.c_int])]:
            getattr(h, fn).argtypes = at
        h.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        h.lua_tolstring.restype = ctypes.c_char_p
        _HELPERS[path] = h
    return h


def inject(dll_path, st):
    """Put the wrapper into an already open Lua state (after luaL_openlibs)."""
    h = _helper(dll_path)
    p = ctypes.c_void_p(st.value if isinstance(st, ctypes.c_void_p) else st)
    if h.luaL_loadstring(p, lua_code().encode("utf-8")) or h.lua_pcall(p, 0, 0, 0):
        msg = h.lua_tolstring(p, -1, None)
        h.lua_settop(p, -2)
        raise RuntimeError("log_sandbox: " + (msg.decode("utf-8", "replace") if msg else "?"))


class _OpenLibs:
    """A luaL_openlibs proxy: attributes (argtypes/restype) go to the real function, the call + inject."""

    def __init__(self, real, dll_path):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "_dll", dll_path)

    def __setattr__(self, k, v):
        setattr(self._real, k, v)

    def __getattr__(self, k):
        return getattr(self._real, k)

    def __call__(self, st, *a):
        r = self._real(st, *a)
        inject(self._dll, st)
        return r


class _SandboxCDLL(_ORIG_CDLL):
    def __getattr__(self, name):
        f = super().__getattr__(name)
        if name == "luaL_openlibs" and "lua" in os.path.basename(str(self._name)).lower():
            f = _OpenLibs(f, self._name)
            setattr(self, name, f)
        return f


def install():
    """Replace ctypes.CDLL: all following lua51 states get the log sandbox. A repeated call is harmless."""
    sandbox_dir()
    if not getattr(ctypes, "_kmm_orig_CDLL", None):
        ctypes._kmm_orig_CDLL = _ORIG_CDLL
    ctypes.CDLL = _SandboxCDLL
    return os.environ[ENV_DIR]


def redirected(d=None):
    """Which logs/ files were intercepted in the sandbox d (by _redirected.txt)."""
    p = os.path.join(d or os.environ.get(ENV_DIR, ""), "_redirected.txt")
    try:
        return sorted({x.strip() for x in open(p, encoding="utf-8") if x.strip()})
    except OSError:
        return []


def main(argv):
    if not argv:
        sys.exit("usage: log_sandbox.py <script.py> [args]")
    install()
    script = os.path.abspath(argv[0])
    sys.argv = [script] + argv[1:]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1:])
