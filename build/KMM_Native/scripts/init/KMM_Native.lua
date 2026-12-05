-- KMM_Native: thin Lua adapter over the native plugin (KMM_Native.dll, Lua module "kmm_native").
-- Nothing runs at load time except defining the table. The native module is looked up lazily on first use;
-- if it is missing (plugin disabled, wrong game version, no RE_Kenshi) every call is a harmless no-op.
--
--   KMM_Native.available              -> field (evaluated lazily on access): true if the native module is loaded and the world-state hook is installed
--   KMM_Native.ws_set(sid, true|false)-> true if the override was stored; only own sids "<n>-KMM_<Name>.mod" (not KMM_Merged), else false
--   KMM_Native.is_own_ws(sid)         -> true if ws_set/ws_clear accept this sid; KMM_Native.refused() -> number of refused calls
--   KMM_Native.ws_clear(sid)          -> true if an override existed
--   KMM_Native.ws_clear_all()         -> number of overrides removed
--   KMM_Native.ws_get(sid)            -> true / false / nil (nil = no override)
--   KMM_Native.stats()                -> table {hooked, get_hook, queries_mapped, overrides, hits, unmapped_calls} or nil
--   KMM_Native.version()              -> string or nil
-- v2 (NATIVE2):
--   KMM_Native.getFactionForce(fid)   -> {squads, chars, active_squads, active_chars, unloaded_squads, unloaded_chars,
--                                         dead_squads, imprisoned_squads} or nil (read only, includes unloaded platoons; no tier data)
-- v2.3 (P4, B2): long-term character memory through the plugin (only the LongTerm overload, RVA 0x6732A0 / 0x6745F0):
--   KMM_Native.has_memory()           -> true if the DLL exports remember_lt (older DLL -> false)
--   KMM_Native.remember_lt(npc, who, tag) -> true | false, reason   (tag = CharacterPerceptionTags_LongTerm number 1..10)
--   KMM_Native.memory_lt(npc, who, tag)   -> true | false | nil, reason
-- Overrides live in memory only (not in the save): the caller re-applies them after loading.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = {}
local state = { tried = false, mod = nil, dead = false, t_try = nil }

-- 23.11 (T-001 review): the module is cached only once found. KMM_Gov asks for the clock from the first tick, before the plugin may have
-- registered its module; a miss is retried every 5 s instead of being latched as "no plugin" for the whole session (ws, ko, memory).
local function try_load()
  if state.mod then return state.mod end
  local now = os.clock()
  if state.t_try and now - state.t_try < 5 and now >= state.t_try then return nil end
  state.t_try = now
  state.tried = true
  local ok, mod = pcall(require, "kmm_native")
  if ok and type(mod) == "table" then
    state.mod = mod
    return mod
  end
  -- KenshiLua may not have been ready when the plugin started: open the module straight from the loaded DLL
  local okp, loader = pcall(function()
    return package and package.loadlib and package.loadlib("KMM_Native.dll", "luaopen_kmm_native")
  end)
  if okp and type(loader) == "function" then
    local okc, m2 = pcall(loader)
    if okc and type(m2) == "table" then
      state.mod = m2
      return m2
    end
  end
  return nil
end

-- calls fn(mod) under pcall; the first error disables the adapter (and only the adapter)
local function call(fn, default)
  if state.dead then return default end
  local mod = try_load()
  if not mod then return default end
  local ok, a = pcall(fn, mod)
  if not ok then
    state.dead = true
    return default
  end
  if a == nil then return default end
  return a
end

function M.is_available()
  return call(function(m) return m.ws_hook_active() == true end, false)
end

-- Whitelist (2026-11-16): only OWN world states may be replaced - records of KMM_* mods ("<n>-KMM_<Name>.mod"), except KMM_Merged
-- (it holds carried-over foreign states). Shared vanilla/Kaizo WS are read by their campaigns, lines and templates: their answer is left alone.
local function own_ws(sid)
  if type(sid) ~= "string" or #sid > 200 then return false end
  local mod = sid:match("^%d+%-(KMM_[%w_]+)%.mod$")
  return mod ~= nil and mod ~= "KMM_Merged"
end
M.is_own_ws = own_ws
local refused = 0
function M.refused() return refused end

function M.ws_set(sid, value)
  if type(sid) ~= "string" or type(value) ~= "boolean" then return false end
  if not own_ws(sid) then refused = refused + 1; return false end
  return call(function(m) return m.ws_set(sid, value) == true end, false)
end

function M.ws_clear(sid)
  if type(sid) ~= "string" then return false end
  if not own_ws(sid) then refused = refused + 1; return false end
  return call(function(m) return m.ws_clear(sid) == true end, false)
end

function M.ws_clear_all()
  return call(function(m) return m.ws_clear_all() end, 0)
end

function M.ws_get(sid)
  if type(sid) ~= "string" then return nil end
  local v = call(function(m) return m.ws_get(sid) end, nil)
  return v
end

-- NATIVE2. The module is asked only if it really has the function (older DLL / disabled feature -> no-op).
function M.getFactionForce(fid)
  if type(fid) ~= "string" then return nil end
  return call(function(m)
    if type(m.faction_force) ~= "function" then return nil end
    return m.faction_force(fid)
  end, nil)
end

function M.has_memory()
  return call(function(m) return type(m.remember_lt) == "function" end, false)
end

-- two results (ok, reason); a raised error disables the adapter like every other call
local function call2(name, a, b, c)
  if state.dead then return nil, "adapter off" end
  local mod = try_load()
  if not mod then return nil, "no module" end
  if type(mod[name]) ~= "function" then return nil, "no native " .. name end
  local ok, r, why = pcall(mod[name], a, b, c)
  if not ok then state.dead = true; return nil, tostring(r) end
  return r, why
end

function M.remember_lt(npc, who, tag)
  if npc == nil or who == nil or type(tag) ~= "number" then return false, "bad args" end
  local r, why = call2("remember_lt", npc, who, tag)
  return r == true, why
end

function M.memory_lt(npc, who, tag)
  if npc == nil or who == nil or type(tag) ~= "number" then return nil, "bad args" end
  return call2("memory_lt", npc, who, tag)
end

function M.stats()
  return call(function(m) return m.ws_stats() end, nil)
end

-- hang watchdog (v2.5): one call per runtime tick from KMM_Gov.mark; an older DLL without beat is simply skipped
local beat_fn = nil
function M.beat()
  if beat_fn == false or state.dead then return end
  if beat_fn == nil then
    local mod = try_load()
    beat_fn = (mod and type(mod.beat) == "function") and mod.beat or false
    if not beat_fn then return end
  end
  if not pcall(beat_fn) then beat_fn = false end
end

-- crash.txt module mark (plugin 2.10.1): KMM_Gov calls tick(name) before a module run and tick(prev) after it;
-- an older DLL has no tick and the call is skipped (a found function is cached, a miss is retried on the next call)
local tick_fn = nil
function M.tick(name)
  if state.dead then return end
  if tick_fn == nil then
    local mod = try_load()
    tick_fn = (mod and type(mod.tick) == "function") and mod.tick or nil
    if not tick_fn then return end
  end
  if not pcall(tick_fn, name) then tick_fn = nil end
end

function M.version()
  return call(function(m) return m.version() end, nil)
end

-- v2.7: KO hold through the plugin (MedicalSystem::canGetUpWakeUp is asked on a worker thread, where Lua is not let in).
--   KMM_Native.ko_hold(medical, seconds) -> true | false, reason   (medical = ch:getMedical(); held until the deadline or release)
--   KMM_Native.ko_release(medical)       -> true if it was held, asks, near (v2.7.1: hook answers for this hold, smallest |self-med| seen);
--                                          KMM_Native.ko_release() drops every hold
--   KMM_Native.ko_stats()                -> {hook, calls, asks, miss, near, held} or nil (older DLL: miss/near absent)
function M.ko_hold(med, seconds)
  if med == nil or type(seconds) ~= "number" then return false, "bad args" end
  local r, why = call2("ko_hold", med, seconds)
  return r == true, why
end
function M.ko_release(med)
  if med == nil then   -- release all: the native call must get no arguments at all (call2 passes three nils -> getTop 3 -> not "all")
    if state.dead then return false end
    local mod = try_load()
    if not (mod and type(mod.ko_release) == "function") then return false end
    local ok, r = pcall(mod.ko_release)
    if not ok then state.dead = true; return false end
    return r == true
  end
  -- v2.7.1: the plugin also returns asks (hook answers for this hold) and near (smallest |self - med| the hook saw, -1 none); older DLL: nil
  if state.dead then return false end
  local mod = try_load()
  if not (mod and type(mod.ko_release) == "function") then return false end
  local ok, r, asks, near = pcall(mod.ko_release, med)
  if not ok then state.dead = true; return false end
  return r == true, type(asks) == "number" and asks or nil, type(near) == "number" and near or nil
end
function M.ko_stats()
  local r = call2("ko_stats")
  return type(r) == "table" and r or nil
end
-- v2.8 (limb verb): KMM_Cut publishes whether dismemberment is allowed (the "Amputate <limb>" menu entries show only then) and takes
-- the menu clicks the plugin queued. Older DLL (no such function): false / nil, nothing else changes.
--   KMM_Native.limb_menu(on)  -> true if the plugin took it
--   KMM_Native.limb_take()    -> nil | { seq, limb (0 left arm, 1 right arm, 2 left leg, 3 right leg), vx, vz (body), ox, oz (orderer) }
function M.limb_menu(on)
  if state.dead then return false end
  local mod = try_load()
  if not (mod and type(mod.limb_menu) == "function") then return false end
  return pcall(mod.limb_menu, on == true)
end
function M.limb_take()
  if state.dead then return nil end
  local mod = try_load()
  if not (mod and type(mod.limb_take) == "function") then return nil end
  local ok, seq, limb, vx, vz, ox, oz = pcall(mod.limb_take)
  if ok and type(seq) == "number" then return { seq = seq, limb = limb, vx = vx, vz = vz, ox = ox, oz = oz } end
  return nil
end
-- v2.10 (29.11): NPC drive and routine marks for the Tasker::score and bed-score hooks. Older DLL: false / nil.
--   KMM_Native.drive_mark(medical, seconds) -> true | false, reason     KMM_Native.drive_stats() -> table | nil
--   KMM_Native.routine_mark(medical, seconds) -> true | false, reason   KMM_Native.routine_hour(hour) -> true | false
--   KMM_Native.routine_stats() -> table | nil
--   KMM_Native.marks_clear() -> true: after a reload every held MedicalSystem pointer is stale (marks, KO holds, salvage handles)
local function native_call(name, ...)
  if state.dead then return nil, "adapter off" end
  local mod = try_load()
  if not (mod and type(mod[name]) == "function") then return nil, "no native " .. name end
  local ok, r, why = pcall(mod[name], ...)
  if not ok then state.dead = true; return nil, tostring(r) end
  return r, why
end
function M.drive_mark(med, seconds)
  if med == nil or type(seconds) ~= "number" then return false, "bad args" end
  local r, why = native_call("drive_mark", med, seconds)
  return r == true, why
end
function M.drive_stats()
  local r = native_call("drive_stats")
  return type(r) == "table" and r or nil
end
function M.routine_mark(med, seconds)
  if med == nil or type(seconds) ~= "number" then return false, "bad args" end
  local r, why = native_call("routine_mark", med, seconds)
  return r == true, why
end
function M.routine_hour(hour)
  if type(hour) ~= "number" then return false end
  return native_call("routine_hour", hour) == true
end
-- v2.13: routine_bias(on) arms the bed-score bias (kmm_native.json routine_bias only allows it). Town arms it behind state/probe_routine_bias.lock.
function M.routine_bias(on)
  return native_call("routine_bias", on == true) == true
end
function M.routine_stats()
  local r = native_call("routine_stats")
  return type(r) == "table" and r or nil
end
-- v2.12 (read-only traces, docs/modules/runtime/native.md "Traces 2.12.0"). Older DLL: nil.
--   KMM_Native.trace_id(obj)  -> number | nil: raw id of a MedicalSystem / Character / Platoon / town, to match event numbers
--   KMM_Native.trace_take()   -> nil | { kind, a, b, v, age_ms } (oldest event; main thread; call in a bounded loop)
--   KMM_Native.trace_stats()  -> table | nil
function M.trace_id(obj)
  if obj == nil then return nil end
  local r = native_call("trace_id", obj)
  return type(r) == "number" and r or nil
end
function M.trace_take()
  if state.dead then return nil end
  local mod = try_load()
  if not (mod and type(mod.trace_take) == "function") then return nil end
  local ok, kind, a, b, v, age = pcall(mod.trace_take)
  if ok and type(kind) == "number" then return { kind = kind, a = a, b = b, v = v, age_ms = age } end
  return nil
end
function M.trace_stats()
  local r = native_call("trace_stats")
  return type(r) == "table" and r or nil
end
function M.marks_clear()
  return native_call("marks_clear") == true
end
-- v2.7: seconds from QueryPerformanceCounter (os.clock in the game steps by 1 ms) -> function or nil (older DLL / no module)
function M.clock_fn()
  if state.dead then return nil end
  local m = try_load()
  local f = m and m.clock
  if type(f) ~= "function" then return nil end
  local ok, v = pcall(f)
  return (ok and type(v) == "number") and f or nil
end

setmetatable(M, { __index = function(_, k)
  if k == "available" then return M.is_available() end
  return nil
end })

-- v2.6 (FPS 2026-11-18): writing the KMM_Gov snapshot with one plugin call -> function snap_read or nil (old DLL, no module,
-- adapter off). snap_read(ch) -> false (player character) | x, z, dead, fid|nil, pkey | nil, reason
function M.snap_reader()
  if state.dead then return nil end
  local m = try_load()
  local f = m and m.snap_read
  return type(f) == "function" and f or nil
end

_G.KMM_Native = M
rawset(_G, "KMM_Native", M)

-- Smoke test (tools\smoke.py --world): only if smoke.py left C:/KenshiModMap/logs/smoke_load.txt (save name).
-- In a normal game the file is absent: one io.open check at script load, nothing else.
do
  local okf, fh = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/smoke_load.txt"), "r")
  if okf and fh then
    local name = (fh:read("*l") or ""):gsub("%s+$", ""); fh:close()
    local t0, done = nil, false
    if name ~= "" and Events and Events.on then
      local function guarded(fn) return function(...) if done then return end; local ok = pcall(fn, ...); if not ok then done = true end end end
      Events.on("MyGUI::Gui::eventFrameStart", guarded(function()
        if done then return end
        local ok = pcall(function()
          t0 = t0 or os.clock()
          if os.clock() - t0 < 8 then return end   -- let the menu finish drawing
          done = true
          local mod = try_load()
          local r = mod and mod.smoke_load and mod.smoke_load(name)
          pcall(os.remove, KMM_ROOT("C:/KenshiModMap/logs/smoke_load.txt"))   -- one-shot: the next game start is normal
          if KenshiLua and KenshiLua.log then KenshiLua.log("[KMM_Native] smoke_load(" .. name .. ") -> " .. tostring(r)) end
        end)
        if not ok then done = true end
      end))
    end
  end
end
