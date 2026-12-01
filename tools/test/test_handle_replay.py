"""Poisoned-handle replay (26.11 crash: a Lua Platoon:getSquadLeader on a Platoon freed by a second in-session reload).
Loads every runtime script under the engine stubs, runs a world, then simulates a load twice (KMM_Gov.quiet = the load gate
closes and the world epoch advances). At each load every Platoon, Character and Building stub still reachable from a module
(its globals, upvalues, event handlers) turns into a poisoned stub: any field or method access records a touch and raises.
Then the world is rebuilt with new objects and every module ticks. A touch fails the test, naming the holder (module and
field path of the kept object) and the file:line that used it. Handles (HAND) resolve to nil once their object is poisoned.
python -I -X utf8 tools/test/test_handle_replay.py -> OK, exit code 1 on a touch. Writes only to a temp folder."""
import ctypes
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import lua_harness as lh  # noqa: E402

TMP = tempfile.mkdtemp(prefix="kmm_hr_").replace("\\", "/")
L, st = lh.open_lua()
run = lh.runner(L, st)
L.luaL_loadbuffer.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]


def run_named(code, chunk):
    """Like run, but the chunk is named so a Lua traceback shows the file."""
    code = lh._own_tree(code)
    b = code.encode("utf-8")
    rc = L.luaL_loadbuffer(st, b, len(b), ("=" + chunk).encode()) or L.lua_pcall(st, 0, 0, 0)
    if rc:
        msg = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, 0)
        raise RuntimeError(chunk + ": " + (msg.decode("utf-8", "replace") if msg else "?"))


run(lh.stubs(TMP), "stubs")

PRELUDE = r'''
TAGS = setmetatable({}, { __mode = "k" })   -- engine stub -> kind
TOUCH, TOUCHN = {}, 0
local function tag(o, kind) if type(o) == "table" then TAGS[o] = kind end; return o end
do   -- tag the stubs the way the engine would hand them out (every call a fresh or cached object)
  local mk, pf = MKCH, PLATOON
  function MKCH(nm, fid, x, z, opt)
    local c = mk(nm, fid, x, z, opt); tag(c, "Character")
    local gp = c.getPlatoon; c.getPlatoon = function(self) return tag(gp(self), "Platoon") end
    return c
  end
  function PLATOON(key, tsid) return tag(pf(key, tsid), "Platoon") end
  local ofac = FAC
  function FAC(id)
    local fresh = FACS[id] == nil
    local f = ofac(id)
    if fresh then
      local gn = f.warMgr.getNearestTown
      f.warMgr.getNearestTown = function(self, p) return tag(gn(self, p), "Building") end
    end
    return f
  end
  local og = getGameWorld
  function getGameWorld()
    local w = og(); local cr = w.theFactory.createRandomSquad
    w.theFactory.createRandomSquad = function(...) return tag(cr(...), "Platoon") end
    return w
  end
end
'''
run(PRELUDE, "prelude")

LOADED, SKIPPED = [], []
for p in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "scripts", "init", "*.lua"))):
    try:
        run_named(open(p, encoding="utf-8").read(), os.path.basename(p))
        LOADED.append(os.path.basename(p))
    except RuntimeError as e:
        SKIPPED.append(str(e)[:120])

run_named(r'''
function WORLD(first)
  local C = KMM_Conductor
  C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end
  if first then C.reset() end
  local S = C.state()
  local fk = {}; for fid in pairs(S.F) do fk[#fk + 1] = fid end; table.sort(fk)
  local pick
  for _, fid in ipairs(fk) do local x = C.fpos(fid); if not pick and x and S.F[fid].alive and not S.F[fid].player then pick = fid end end
  PICK = PICK or pick
  PX, PZ = C.fpos(PICK)
  PCS = { MKCH("Nameless", C.cfg().player_faction or "player", PX, PZ, { player = true, platoon = "player_squad" }) }
  CHARS = { PCS[1] }
  for i = 1, 4 do CHARS[#CHARS + 1] = MKCH("bandit" .. i, PICK, PX + 300, PZ, { combat = true, down = i <= 3, platoon = "band1", leader = i == 1 }) end
  CHARS[#CHARS + 1] = MKCH("trader", PICK, PX + 200, PZ + 100, { platoon = "traders1" })
end
function TICKS(n, dt, dday)
  for i = 1, n do CLOCK = CLOCK + dt; DAYV = DAYV + dday; pcall(FIRE, "GameWorld::charsUpdate", {}) end
end
-- who holds what: walk from the module globals and the event handlers (their upvalues are the modules' locals)
function HOLDERS()
  local held, seen = {}, {}
  local function src(f) local i = debug.getinfo(f, "S"); return (i and i.source or "?"):gsub("^=", "") end
  local function walk(v, path, mod, depth)
    local tv = type(v)
    if tv ~= "table" and tv ~= "function" then return end
    if seen[v] or depth > 12 then return end
    seen[v] = true
    if tv == "table" then
      if TAGS[v] then held[v] = { path = path, mod = mod }; return end
      if v == TAGS or v == _G or v == package then return end
      for k, x in pairs(v) do
        local ks = (type(k) == "string" or type(k) == "number") and tostring(k) or type(k)
        if type(k) == "table" and TAGS[k] then held[k] = { path = path .. "{key}", mod = mod } end
        walk(x, path .. "." .. ks, mod, depth + 1)
      end
      local mt = getmetatable(v); if type(mt) == "table" then walk(mt, path .. ".<mt>", mod, depth + 1) end
    else
      mod = mod or src(v)
      for i = 1, 60 do
        local n, x = debug.getupvalue(v, i)
        if not n then break end
        walk(x, path .. "^" .. n, mod, depth + 1)
      end
    end
  end
  for name, v in pairs(_G) do
    if type(name) == "string" and name:find("^KMM_") and type(v) == "table" and name ~= "KMM_TEST" then walk(v, name, name, 0) end
  end
  for ev, list in pairs(Events.h) do for i, f in ipairs(list) do walk(f, "handler[" .. ev .. "#" .. i .. "]", nil, 0) end end
  return held
end
function POISON(load_no)
  CHARS, PCS, PLATOONS = {}, {}, {}   -- the test world itself lets go of its objects; only the modules' own references remain
  collectgarbage(); collectgarbage()
  local held, n, nheld = HOLDERS(), 0, 0
  for o, kind in pairs(TAGS) do
    if rawget(o, "gone") then goto skip end   -- poisoned at an earlier load
    local h = held[o]; n = n + 1; if h then nheld = nheld + 1; KEPT = KEPT or {}; KEPT[#KEPT + 1] = load_no .. " " .. kind .. " " .. h.path end
    local where = h and h.path or "(only a closure of a handle or the stubs)"
    local mod = h and h.mod or "?"
    for k in pairs(o) do rawset(o, k, nil) end
    local function hit(_, key)
      local tb = debug.traceback("", 2); local site = tb:match("([%w_]+%.lua:%d+)") or "?"
      for l in tb:gmatch("[^\n]+") do local s = l:match("([%w_]+%.lua:%d+)"); if s and s:find("^[Kk][Mm][Mm]") then site = s; break end end
      TOUCHN = TOUCHN + 1
      TOUCH[#TOUCH + 1] = { load = load_no, kind = kind, mod = mod, path = where, key = tostring(key), site = site }
      error("poisoned " .. kind .. " touched: " .. tostring(key), 2)
    end
    setmetatable(o, { __index = hit, __newindex = hit })
    rawset(o, "gone", true)   -- a handle to it resolves to nil
    ::skip::
  end
  return n, nheld
end
''', "helpers")

# positive control: a module that keeps a Platoon across the load and calls it on its tick must be caught
CANARY = os.environ.get("KMM_HR_CANARY", "1") == "1"
if CANARY:
    run_named(r'''
KMM_Canary = { keep = nil }
Events.on("GameWorld::charsUpdate", function()
  local ch = CHARS and CHARS[2]
  if not KMM_Canary.keep and ch then KMM_Canary.keep = ch:getPlatoon() end
  if KMM_Canary.keep and not KMM_Canary.stop then KMM_Canary.keep:getSquadLeader() end
end)
''', "KMM_Canary.lua")
run_named("WORLD(true)", "world1")
run_named("TICKS(600, 1.0, 0.01)", "ticks0")
for i in (1, 2):
    run_named("KMM_Gov.quiet('test load %d'); local a, b = POISON(%d); POISONED_N = (POISONED_N or 0) + a; HELD_N = (HELD_N or 0) + b" % (i, i), "poison%d" % i)
    run_named("WORLD(false); CLOCK = CLOCK + 30; TICKS(450, 1.0, 0.01)", "ticks%d" % i)

# read the touches back through a file in TMP (no new ctypes accessors)
out = os.path.join(TMP, "touch.txt").replace("\\", "/")
run_named(r'''
local f = io.open("%s", "w")
local seen = {}
for _, t in ipairs(TOUCH) do
  local k = t.mod .. "|" .. t.path .. "|" .. t.key .. "|" .. t.site
  if not seen[k] then seen[k] = true; f:write(string.format("load %%d  module %%s  held in %%s  (%%s)  .%%s  used at %%s\n", t.load, t.mod, t.path, t.kind, t.key, t.site)) end
end
f:write("POISONED " .. (POISONED_N or 0) .. " HELD " .. (HELD_N or 0) .. "\n")
for _, k in ipairs(KEPT or {}) do f:write("KEPT " .. k .. "\n") end
f:write("TOTAL " .. TOUCHN .. "\n")
f:close()
''' % out, "report")
lines = open(out, encoding="utf-8").read().splitlines()
total = int(lines[-1].split()[1])
kept = [x for x in lines if x.startswith("KEPT ")]
lines = [x for x in lines if not x.startswith("KEPT ")]
counts = lines[-2]
fails = lines[:-2]
print("scripts loaded: %d, not loaded: %s" % (len(LOADED), SKIPPED or "none"))
for ln in fails:
    print("FAIL:", ln)
print(counts.lower(), "(objects poisoned over both loads, of them found in a module)")
for k in kept:
    print("kept across a load:", k[5:])
print("touches of a poisoned object: %d (%d distinct)" % (total, len(fails)))
if CANARY and not any("KMM_Canary" in ln for ln in fails):
    print("FAIL: the replay did not catch its own canary (the test cannot see a stale object)")
    sys.exit(1)
fails = [ln for ln in fails if "KMM_Canary" not in ln]
if fails:
    sys.exit(1)
print("OK")
