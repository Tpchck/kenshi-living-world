"""Shared Lua test harness for the offline runtime tests (lua51 of KenshiLua via ctypes).

    import lua_harness as _lh                    # tools/test on sys.path
    L, st = _lh.open_lua()                       # lua51.dll loaded, a fresh state with the standard libraries
    run = _lh.runner(L, st)                      # run(code, name="chunk"): RuntimeError "<name>: <lua message>" on error
    run(_lh.stubs(TMP), "stubs")                 # engine stubs from tools/test/test_runtime.py (STUBS), TMPDIR -> TMP

Sandbox: tools/test/log_sandbox.py replaces ctypes.CDLL (verify_all runs every test through it), so open_lua looks
ctypes.CDLL up at call time; every state it opens gets the log sandbox like a hand-written ctypes.CDLL(DLL) would.
"""
import ctypes
import os
import re

import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import paths as _kp  # noqa: E402
DLL = _kp.LUA_DLL
RUNTIME_TEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_runtime.py")

_VP, _I, _S = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
_ARGTYPES = [("luaL_openlibs", [_VP]), ("luaL_loadstring", [_VP, _S]), ("luaL_loadfile", [_VP, _S]),
             ("lua_pcall", [_VP, _I, _I, _I]), ("lua_tolstring", [_VP, _I, _VP]), ("lua_getfield", [_VP, _I, _S]),
             ("lua_settop", [_VP, _I])]


def open_lua(dll=DLL):
    """-> (L, st): the DLL with the usual argtypes set and a new state after luaL_openlibs."""
    L = ctypes.CDLL(dll)
    L.luaL_newstate.restype = _VP
    for fn, at in _ARGTYPES:
        getattr(L, fn).argtypes = at
    L.lua_tolstring.restype = _S
    st = L.luaL_newstate()
    L.luaL_openlibs(st)
    return L, st


_ROOT_FWD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace("\\", "/")


def _own_tree(code):
    """Source paths of the main checkout (build, rules, data) point at the tree this file lives in; logs and state stay as written (the sandbox maps them)."""
    for d in ("build", "rules", "data"):
        code = code.replace("C:/KenshiModMap/" + d + "/", _ROOT_FWD + "/" + d + "/")
    return code


def runner(L, st, settop=False, rc_in_message=False):
    """-> run(code, name="chunk"). settop: clear the stack after an error; rc_in_message: an error without a
    message shows the return code instead of '?'. The default matches the most common copy in the tests."""
    def run(code, name="chunk"):
        code = _own_tree(code)
        rc = L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0)
        if rc:
            msg = L.lua_tolstring(st, -1, None)
            if settop:
                L.lua_settop(st, 0)
            raise RuntimeError(f"{name}: {msg.decode('utf-8', 'replace') if msg else (rc if rc_in_message else '?')}")
    return run


def stubs_src():
    """The engine stubs (STUBS in tools/test/test_runtime.py), TMPDIR not replaced."""
    rt = open(RUNTIME_TEST, encoding="utf-8").read()
    return re.search(r"STUBS = r'''(.*?)'''", rt, re.S).group(1)


# C1: the conductor writes the store only through KMM_Stock.spend/add; this stub does the same on the conductor's own S.stock (cap 3x norm),
# for tests that build S.stock by hand and load no Stock runtime: opt in with run(STOCK_STUB). Not in stubs(): a present KMM_Stock changes other readers.
STOCK_STUB = r'''
KMM_Stock = KMM_Stock or {
  spend = function(t, c, u) local K = rawget(_G, "KMM_Conductor"); local st = K and K.stock_state and K.stock_state(); local s = st and st.towns and st.towns[t]
    if not (s and s.q and s.q[c]) then return 0 end
    local d = math.min(s.q[c], math.max(0, u)); s.q[c] = s.q[c] - d; s.lv = s.lv or {}; if s.tn and s.tn[c] then s.lv[c] = s.q[c] / s.tn[c] end; return d end,
  add = function(t, c, u) local K = rawget(_G, "KMM_Conductor"); local st = K and K.stock_state and K.stock_state(); local s = st and st.towns and st.towns[t]
    if not (s and s.q and s.q[c]) then return 0 end
    local x = s.q[c] + u; local cap = 3 * ((s.tn and s.tn[c]) or math.huge); local n = math.max(0, math.min(x, cap)); local r = n - s.q[c]; s.q[c] = n
    s.lv = s.lv or {}; if s.tn and s.tn[c] then s.lv[c] = n / s.tn[c] end; return r end }
'''


def stubs(tmp):
    """The engine stubs with TMPDIR set to tmp."""
    return stubs_src().replace("TMPDIR", tmp)
