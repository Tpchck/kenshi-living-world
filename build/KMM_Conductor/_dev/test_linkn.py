"""Offline test LINKN (2026-11-12): town owner change -> a real variant through KMM_Native (fake plugin that records calls).
Apply, refusal on conflict, refusal of a risky one, removal with reference counting, re-apply after a «load», no plugin,
self-disable on failure, leader killed/not killed, the real table modules/kmm_ws_lut.lua and the real adapter KMM_Native.lua.
python -I -X utf8 build/KMM_Conductor/_dev/test_linkn.py -> OK, exit code 1 on failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import sys
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
LUT = (KMM_ROOT + r"\build\KMM_Conductor\scripts\modules\kmm_ws_lut.lua")
ADAPTER = (KMM_ROOT + r"\build\KMM_Native\scripts\init\KMM_Native.lua")
TMP = tempfile.mkdtemp(prefix="kmm_linkn_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run("ADAPTER_SRC = [==[" + open(ADAPTER, encoding="utf-8").read() + "]==]\nLUT_PATH = '" + LUT.replace("\\", "/") + "'", "paths")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
local P = C.cfg().params
C._set("tick_days", 1e9); C._set("first_tick_days", 1e9); C._set("first_event_after_days", 1e9)
C.reset()

-- fake plugin that records calls
NAT = { avail = true, calls = {}, st = {}, throw = false, failset = false }
local function ncount(prefix) local n = 0; for _, c in ipairs(NAT.calls) do if c:sub(1, #prefix) == prefix then n = n + 1 end end; return n end
local fake = setmetatable({}, { __index = function(_, k) if k == "available" then return NAT.avail end end })
function fake.ws_set(sid, v) if NAT.throw then error("boom") end; NAT.calls[#NAT.calls + 1] = "set:" .. sid .. ":" .. tostring(v); if NAT.failset then return false end; NAT.st[sid] = v; return true end
function fake.ws_clear(sid) NAT.calls[#NAT.calls + 1] = "clear:" .. sid; local had = NAT.st[sid] ~= nil; NAT.st[sid] = nil; return had end
function fake.ws_clear_all() NAT.calls[#NAT.calls + 1] = "clear_all"; NAT.st = {}; return 0 end
local function with_native(on) if on then KMM_Native = fake else KMM_Native = nil end end

-- ws_* events
EV = {}
C.subscribe("ws_*", function(e) EV[#EV + 1] = { t = e.type, town = e.town_sid, owner = e.owner, reason = e.reason } end)
local function evn(ty, town, reason) local n = 0; for _, e in ipairs(EV) do if e.t == ty and (not town or e.town == town) and (not reason or e.reason == reason) then n = n + 1 end end; return n end

-- towns and factions
local ORIG = {}
for fid, f in pairs(C.cfg().factions) do for _, t in ipairs(f.towns or {}) do ORIG[t] = fid end end
local S = C.state()
local cand = {}
for fid, f in pairs(S.F) do if f.alive and not f.player and not f.relic then cand[#cand + 1] = fid end end
table.sort(cand)
local X, Y, Zf = cand[1], cand[2], cand[3]
local ts = {}
for t in pairs(C.cfg().town_info) do if ORIG[t] and ORIG[t] ~= X and ORIG[t] ~= Y and ORIG[t] ~= Zf then ts[#ts + 1] = t end end
table.sort(ts)
check(#ts >= 8, "enough towns for the test")
local t1, t2, t3, t4, t5, t6, t7 = ts[1], ts[2], ts[3], ts[4], ts[5], ts[6], ts[7]
local function own(t, fid, free)
  S = C.state()
  for _, f in pairs(S.F) do f.towns[t] = nil end
  S.free[t] = free and true or nil
  if fid then S.F[fid].towns[t] = true end
end
local D = 0
local function step(n) D = D + (n or 1); C.advance(D) end
local function reset_all()
  EV = {}; NAT.calls = {}; NAT.st = {}; NAT.throw = false; NAT.failset = false; NAT.avail = true
  C.ws_reset(); C.reset(); S = C.state()
end
-- variant table fixture
local FIX = { v = 1, F = { X, Y, Zf }, W = { "wsA", "wsB", "wsC", "wsD" }, N = { "leaderL" }, T = {
  [t1] = { { o = 1, c = { 1, 1 } } },                       -- clean: wsA=1 -> X
  [t6] = { { o = 1, c = { 1, 1 } } },                       -- shares wsA with t1 (reference counter)
  [t7] = { { o = 1, c = { 1, 0 } } },                       -- wsA=0: conflict with t1
  [t2] = { { o = 1, c = { 2, 1 }, x = { t3, 2 } } },        -- touches t3: needs owner Y
  [t3] = { { o = 2, c = { 2, 1 } } },                       -- wsB=1 -> Y (the same state is also switched by t2)
  [t4] = { { o = 1, c = { 3, 1 }, d = { 1, "k" } } },       -- needs leader L killed
  [t5] = { { o = 1, r = 1 } },                              -- risky
} }

-- 1) no plugin: silent, nothing is written
with_native(false); C.ws_inject(FIX); reset_all(); with_native(false)
own(t1, X); step()
check(#EV == 0 and #NAT.calls == 0, "no plugin: no ws_* events and no calls")
check(C.ws_stats().active == false and C.ws_stats().off == false, "no plugin: the subsystem is inactive but not disabled")
step(); step()
check(#EV == 0, "no plugin: and silent afterwards")
NAT.avail = false; with_native(true); reset_all(); C.ws_inject(FIX); with_native(true); NAT.avail = false
own(t1, X); step()
check(#EV == 0 and #NAT.calls == 0, "available=false: silent")

-- 2) apply
NAT.avail = true; reset_all(); C.ws_inject(FIX); with_native(true)
step()   -- lazy start: ws_clear_all
check(ncount("clear_all") == 1, "one ws_clear_all after the start")
own(t1, X); C.emit({ type = "town_captured", a = X, town_sid = t1, town_name = "T1" }); step()
check(evn("ws_applied", t1) == 1, "town_captured -> ws_applied")
check(NAT.st.wsA == true, "wsA is on")
check(C.ws_applied()[t1] == X, "t1 -> X in the registry")
local e1; for _, e in ipairs(EV) do if e.t == "ws_applied" then e1 = e end end
check(e1 and e1.owner == X and e1.town == t1, "the event carries town_sid and owner")
local s0 = C.ws_stats()
check(s0.changes == 1 and s0.applied == 1, "statistics: 1 change, 1 apply")
-- no log spam: ws_* do not go into S.events
local nj = 0; for _, e in ipairs(C.state().events) do if e.type:sub(1, 3) == "ws_" then nj = nj + 1 end end
check(nj == 0, "ws_* are not written to the log")

-- 3) reference counter: t6 also asks for wsA; returning t1 does not clear wsA
own(t6, X); step()
check(evn("ws_applied", t6) == 1 and ncount("set:wsA:true") == 2, "t6 applied (wsA set again)")
own(t1, ORIG[t1]); step()
check(evn("ws_cleared", t1) == 1, "return of t1: ws_cleared")
check(NAT.st.wsA == true and ncount("clear:wsA") == 0, "wsA stays: t6 holds it")
own(t6, ORIG[t6]); step()
check(NAT.st.wsA == nil and ncount("clear:wsA") == 1, "t6 returned too: wsA cleared exactly once")

-- 4) conflict: t1 holds wsA=1, t7 asks for wsA=0
own(t1, X); step()
own(t7, X); step()
check(evn("ws_skip", t7, "ws_conflict") == 1, "ws conflict -> ws_skip ws_conflict")
check(ncount("set:wsA:false") == 0, "the conflicting state is not set")
step(); step(); step()
check(evn("ws_skip", t7) == 1, "ws_skip does not repeat (no spam)")
own(t7, ORIG[t7]); own(t1, ORIG[t1]); step()

-- 5) touched town: t2 requires t3 to belong to Y
own(t2, X); step()
check(evn("ws_skip", t2, "other_town") == 1 and NAT.st.wsB == nil, "t3 not with Y: ws_skip other_town, nothing is set")
local ar = C.ws_stats().applied_retry
own(t3, Y); step()
check(evn("ws_applied", t3) == 1 and evn("ws_applied", t2) == 1, "t3 went to Y: both t3 and the postponed t2 are applied")
check(C.ws_stats().applied_retry == ar + 1, "t2 applied by retry")
own(t3, Zf); step()   -- t3 went to Z (no variants): the condition of t2 is broken
check(evn("ws_cleared", t2) == 1 and C.ws_applied()[t2] == nil, "t3 with Z: the variant of t2 cleared (revalidate)")
check(NAT.st.wsB == nil, "wsB cleared")
own(t2, ORIG[t2]); own(t3, ORIG[t3]); step()

-- 6) risky
own(t5, X); step()
check(evn("ws_skip", t5, "risky") == 1 and C.ws_applied()[t5] == nil, "the risky variant is not applied, ws_skip risky")
own(t5, ORIG[t5]); step()

-- 7) leader: needs L killed
own(t4, X); step()
check(evn("ws_skip", t4, "risky_npc") == 1 and NAT.st.wsC == nil, "the leader is alive in the model: ws_skip risky_npc")
S = C.state(); S.resolved["leaderL"] = "leader_killed"
C.emit({ type = "leader_killed", a = X, b = Y, town_sid = t4, town_name = "T4", leader_sid = "leaderL", leader_name = "L" }); step()
check(evn("ws_applied", t4) == 1 and NAT.st.wsC == true, "the leader was killed by the conductor: the variant is applied")
S.resolved["leaderL"] = "leader_captured"; step(); step()
check(C.ws_applied()[t4] == nil and evn("ws_cleared", t4) == 1, "wrong outcome type (captured, death needed): the variant is cleared")
S.resolved["leaderL"] = nil
own(t4, ORIG[t4]); step()

-- 8) «game load»: plugin overrides are not in the save; S change -> clear_all and recount by current owners
reset_all(); C.ws_inject(FIX); with_native(true)
NAT.st["stale"] = true   -- left over from the previous session
S = C.state(); own(t1, X); own(t6, X)
step()
check(ncount("clear_all") == 1 and NAT.st.stale == nil, "after load: ws_clear_all removed foreign overrides")
check(NAT.st.wsA == true and evn("ws_applied", t1) == 1 and evn("ws_applied", t6) == 1, "after load: variants applied by the conductor state")
-- another load (new S): everything anew, references do not accumulate
C.reset(); S = C.state(); own(t1, X)
step()
check(ncount("clear_all") == 2, "second load: one more ws_clear_all")
check(NAT.st.wsA == true and NAT.st.wsC == nil, "second load: only t1 applied")
own(t1, ORIG[t1]); step()
check(NAT.st.wsA == nil, "after the second load returning t1 clears wsA (counter restarted)")

-- 9) a free town clears the variant
reset_all(); C.ws_inject(FIX); with_native(true); step()
own(t1, X); step()
check(C.ws_applied()[t1] == X, "t1 applied")
own(t1, nil, true); step()
check(C.ws_applied()[t1] == nil and evn("ws_cleared", t1) == 1, "the town became free: variant cleared")

-- 10) self-disable: a plugin failure does not bring down the rest
reset_all(); C.ws_inject(FIX); with_native(true); step()
NAT.throw = true
own(t1, X)
local okadv = pcall(step)
check(okadv, "a plugin failure does not propagate outward")
for _ = 1, 4 do pcall(step) end   -- a raised error is one native_fail (pcall at the call); the third switches off
check(C.ws_stats().off == true, "the subsystem disabled itself")
NAT.throw = false
local ev0 = #EV
own(t6, X); step(); step()
check(#EV == ev0 and C.ws_stats().off == true, "silent after disable")
check(C.state().F[X].towns[t6] == true, "the rest of the conductor logic is alive")
-- ws_set returns false three times -> disable
reset_all(); C.ws_inject(FIX); with_native(true); step()
NAT.failset = true
own(t1, X); own(t6, X); step(); step()
check(evn("ws_skip", t1, "native_fail") == 1, "ws_set=false: ws_skip native_fail")
for _, t in ipairs({ t2 }) do own(t, X) end
step(); step()
check(NAT.st.wsA == nil, "after the plugin refusal nothing is left on")

-- 11) real table (2026-11-16: own WS only, one WS per town->owner pair): the file is read lazily, the variant is applied without leader conditions
reset_all(); with_native(true); P.ws.lut_path = LUT_PATH
step()
S = C.state()
local f = assert(loadfile(LUT_PATH)); local LU = f()
check(type(LU) == "table" and LU.v == 1 and LU.own == 1, "kmm_ws_lut.lua is read as pure data (own=1)")
local allown = true
for _, w in ipairs(LU.W) do local m = w:match("^%d+%-(KMM_[%w_]+)%.mod$"); if not m or m == "KMM_Merged" then allown = false end end
check(allown, "real table: all WS are own (<n>-KMM_*.mod)")
local pick, pv
for t, list in pairs(LU.T) do
  if C.cfg().town_info[t] then
    for _, v in ipairs(list) do
      if not v.r and not v.x and not v.d and #v.c == 2 and S.F[LU.F[v.o]] and S.F[LU.F[v.o]].alive and LU.F[v.o] ~= ORIG[t] then
        if not pick or t < pick then pick, pv = t, v end
      end
    end
  end
end
check(pick ~= nil, "the real table has a variant to check")
if pick then
  local fid = LU.F[pv.o]
  own(pick, fid); step()
  check(evn("ws_applied", pick) == 1, "real table: owner change -> ws_applied (without a false leader death)")
  check(NAT.st[LU.W[pv.c[1]]] == true, "real table: the own WS of the variant is set")
  local n = 0; for _ in pairs(NAT.st) do n = n + 1 end
  check(n == 1, "real table: exactly one state is set")
  own(pick, ORIG[pick]); step()
  local left = 0; for _ in pairs(NAT.st) do left = left + 1 end
  check(left == 0, "real table: after the return nothing is left on")
end

-- 12) real adapter KMM_Native.lua over the fake kmm_native module
package.loaded["kmm_native"] = { ws_hook_active = function() return true end, ws_set = function(s, v) NAT.calls[#NAT.calls + 1] = "mset:" .. s; NAT.st[s] = v; return true end,
  ws_clear = function(s) NAT.st[s] = nil; return true end, ws_clear_all = function() NAT.st = {}; return 0 end, ws_get = function() return nil end, ws_stats = function() return {} end, version = function() return "t" end }
reset_all(); KMM_Native = nil
assert(loadstring(ADAPTER_SRC, "@adapter"))()
check(KMM_Native and KMM_Native.available == true, "real adapter: available=true")
local OWNW = "900001-KMM_Elite.mod"
C.ws_inject({ v = 1, F = { X }, W = { OWNW, "wsA" }, N = {}, T = { [t1] = { { o = 1, c = { 1, 1 } } }, [t6] = { { o = 1, c = { 2, 1 } } } } }); step()
own(t1, X); step()
check(evn("ws_applied", t1) == 1 and NAT.st[OWNW] == true and ncount("mset:" .. OWNW) == 1, "real adapter: own WS applied through ws_set")
own(t6, X); step()
check(ncount("mset:wsA") == 0 and NAT.st.wsA == nil and C.ws_applied()[t6] == nil, "real adapter: a foreign sid does not reach the plugin (whitelist)")

local rf = io.open("TMPDIR/result.txt", "w"); rf:write(N .. " " .. #FAILS .. "|" .. table.concat(FAILS, "|")); rf:close()
'''.replace("TMPDIR", TMP), "test")
res = open(TMP + "/result.txt", encoding="utf-8").read().split("|")
n, nf = map(int, res[0].split())
print("LINKN: checks", n, "fails", nf)
for x in res[1:]:
    if x:
        print("FAIL:", x)
print("OK" if nf == 0 else "FAILED")
sys.exit(1 if nf else 0)
