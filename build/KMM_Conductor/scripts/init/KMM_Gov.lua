-- KMM_Gov - shared Lua load control of our modules (2026-11-12). Publishes _G.KMM_Gov.
-- API: KMM_Gov.run(name, fn, ...) - calls fn(...) with os.clock timing; KMM_Gov.stats() - a table for debugging.
-- The module keeps a moving average and a peak; when the budget is exceeded it turns on throttling: the module runs 1 tick of N
-- (N: 2 -> 4 -> 8), skipped ticks do not call fn. Recovery: the average fell below half the budget -> N is halved.
-- Fail-safe: all bookkeeping under pcall; if Gov is broken, run just calls fn (modules do not depend on Gov).
-- KMM_Gov.snapshot(ttl) - a shared snapshot of loaded NPCs (PERF phase 1): one walk of getCharacterUpdateList per window, cached fields, lazy filling.
--   snap = { t, n, list = { rec... }, by_pkey = { [platoon key] = { rec... } } }, rec: ch, x, z, fid, dead, ap, pl, pkey (always),
--   lazily on first access: trader, tsid, down, unique, h (handle string), combat, town. Players do not enter the snapshot.
--   Returns nil on any error (modules fall back to their own walk). The snapshot goes stale up to ttl seconds: actions on rec.ch - with an isDead check at the moment of action.
--   Config: KMM_Gov.cfg.snap = { enabled, ttl, ttl_rt, same_frame, max_chars, fail_pause }.
-- T2 (2026-11-15): the snapshot lives up to ttl_rt seconds of real time (not one frame). In a new frame a record is served only if its character
--   is still in the engine's live set: ogre_unordered_set:has(ch) (ContainersReference: hash lookup by pointer, the object is not dereferenced) -
--   unloaded/deleted ones (loot, zone unload) drop out of list/by_pkey of this frame. Pointers of the platoon and town (ap, pl, town) in the build frame
--   come from the build, in later frames - anew from the verified character (the address of a deleted character could be taken by a new one: the old ap/pl would hang).
--   Scalar fields (x, z, fid, dead, pkey, down, combat...) go stale up to ttl_rt. No has on the set (offline stubs) - the old "one frame" rule.
--   There is no incremental build: without an API call (getHandle) there is nothing to match a character of the new walk with a record of the previous one.
-- SLICE (playtest 2026-11-17 "the build stutters": build 6-9 ms, peak 32 ms with 1100+ NPCs in a town, ~0.7 times per second, each in
--   one frame). If the previous snapshot can still be served (has() exists, age not above the consumer's ttl and stale_max), the rebuild goes
--   in portions of slice characters per frame: pointers are taken from the set in the first frame, in the next ones a character is read only if has()
--   still finds it in the live set (as in validate). While the new snapshot is not ready, the previous one is served after has(); older than ttl - the rest
--   is collected at once. A ready snapshot is checked by has() (records of previous frames), its age counts from the start of the rebuild.
-- The cost of snapshot() (build/check) accrues separately (stats()["gov:snapshot"]) and is subtracted from the Gov.run measurement of the calling module.
-- It has no Events.on of its own, does nothing at start; writes to debug.log on a mode change (<= once per 60 s per module)
-- and a summary every report_s seconds: markers "[KMM_Gov] summary:" and "[KMM_Gov] modules:".
-- MODS (R1: a silent module must be readable): with the summary and at every save (G.mod_report) one line per runtime module,
--   «[KMM_Gov] mod <name>: <state> | tries T ok K | last <cause> | why a=n; b=n | stats k=v», from the in-memory counters of the
--   modules; a module whose line did not change is only named («mods unchanged»). API: G.tried / G.did / G.why (block at the end).
-- HEALTH (2026-11-15): mechanic health registry KMM_Gov.health + h_up/h_ok/h_fail/h_off/h_guard/health_list (block at the bottom of the file).
-- NATIVE (FPS 2026-11-18): writing a snapshot record (player?, x, z, dead, fid, pkey) - one KMM_Native.snap_read call instead of ~9 calls
--   from Lua. The first snap.native_check records of a session and then one record of each build are compared with the Lua path; any mismatch
--   or a plugin refusal on 3 records in a row -> the native path is off until restart (line "native off" in debug.log), the snapshot
--   is built by the old Lua path. Without DLL 2.6 - the Lua path. Summary: "native N/M checked K".
-- FPS (playtest 2026-11-18 "relieve the engine without removing mechanics"):
--   FRAME - frame budget frame_cap for all G.run: the frame (getTimeStamp stamp) has already spent frame_cap -> the module tick is deferred to the
--     next frame (module timers inside fn, a skip = a shift by a frame). A deferred one goes in the next frame and over budget (no more than
--     one such per frame), so the delay is a frame or two, and heavy ticks of different modules do not add up in one frame.
--   GC - LuaJIT garbage collection at the start of a frame in portions: when the heap has grown to gc.grow of its size after the previous cycle (the autocollector
--     starts at 2x), each frame collectgarbage("step", gc.kb) up to gc.steps times until the cycle ends. The collector's work moves
--     from the middle of module ticks to the start of the frame. No collectgarbage in the sandbox - off (summary: gc n/a).
--   Snapshot: ttl_rt left at 0.75 - a measurement (Traces+Self+Stock, 200 NPCs) showed no gain from 2.0, and it shifted the module checks.
--   Summary: "... def N" (ticks deferred by the frame budget), "gc heap X MB, cycles N, step avg/peak ms".
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local G = rawget(_G, "KMM_Gov") or {}
G.cfg = G.cfg or {
  frame_budget = 0.002,   -- sum of averages over all modules, s
  module_budget = 0.0006, -- moving average of one module, s
  peak = 0.008,           -- peak of one call, s
  peak_hits = 3,          -- this many peaks in a row -> escalation
  alpha = 0.2,            -- (not used since 23.11: the average is over a window of win_runs measurements)
  min_runs = 5,           -- minimum measurements between mode changes
  win_runs = 20,          -- window of a module average: sum/count of the last measurements (halved when full)
  qpc = true,             -- measured by the plugin's QueryPerformanceCounter timer (KMM_Native.clock); no plugin - os.clock (1 ms step)
  calm_runs = 10,         -- measurements with a low average to step back one level
  max_n = 8,
  frame_cap = 0.002,      -- FRAME: frame budget for all G.run, s (0 = off)
  gc = { enabled = true, grow = 1.8, kb = 16, steps = 4 },   -- GC: collection portions at the start of a frame
  log_gap = 60,           -- s between log lines per module
  report_s = 300,         -- s between load summaries in debug.log (0 = off)
  debug_log = KMM_ROOT("C:/KenshiModMap/logs/debug.log"),
  snap = { enabled = true, ttl = 2.0, ttl_rt = 0.75, same_frame = 0.25, max_chars = 3000, fail_pause = 20, slice = 300, stale_max = 4.0,
           native = true, native_check = 300 },
}
G.cfg.snap = G.cfg.snap or {}
do
  local d = { enabled = true, ttl = 2.0, ttl_rt = 0.75, same_frame = 0.25, max_chars = 3000, fail_pause = 20, slice = 300, stale_max = 4.0,
              native = true, native_check = 300 }
  for k, v in pairs(d) do if G.cfg.snap[k] == nil then G.cfg.snap[k] = v end end
  if G.cfg.report_s == nil then G.cfg.report_s = 300 end
  if G.cfg.win_runs == nil then G.cfg.win_runs = 20 end
  if G.cfg.qpc == nil then G.cfg.qpc = true end
  if G.cfg.frame_cap == nil then G.cfg.frame_cap = 0.002 end
  if G.cfg.gc == nil then G.cfg.gc = { enabled = true, grow = 1.8, kb = 16, steps = 4 } end
end
local S = G._s or {}
G._s = S
local SN = G._snap or {}
G._snap = SN
local NV = G._nv or { fn = nil, off = false, looked = false, used = 0, checked = 0, faults = 0, run = 0, chk_build = -1 }   -- NATIVE (below)
G._nv = NV
do
  local d = { pause_until = -1, builds = 0, hits = 0, fails = 0, chars = 0, skipped = 0, vals = 0, dropped = 0, acc = 0,
              t_build = 0, t_val = 0, pk_build = 0, pk_val = 0, calls = 0, slices = 0, sliced = 0 }
  for k, v in pairs(d) do if SN[k] == nil then SN[k] = v end end
end

local function dlog(st, name, msg)
  local ok = pcall(function()
    local now = os.time()
    if st.logged and now - st.logged < G.cfg.log_gap then return end
    st.logged = now
    local fh = io.open(G.cfg.debug_log, "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Gov] ", name, ": ", msg, "\n"); fh:close() end
  end)
  return ok
end

-- OFF (2026-11-16): modules switched off by config (rules/features.json runtime_off -> conductor params.runtime_off).
-- The tick of a switched-off module is not called; the module's code and state are not touched. The conductor is not loaded yet -> ask later.
function G.off(name)
  local t = G._off
  if t == nil then
    local ok, p = pcall(function() return rawget(_G, "KMM_Conductor").cfg().params.runtime_off end)
    if not ok then return false end
    t = type(p) == "table" and p or {}
    G._off = t
        -- 23.11: Gov switches from rules/conductor.json params.gov (qpc, win_runs)
    pcall(function()
      local g = rawget(_G, "KMM_Conductor").cfg().params.gov
      if type(g) ~= "table" then return end
      if type(g.qpc) == "boolean" then G.cfg.qpc = g.qpc end
      if type(g.win_runs) == "number" and g.win_runs >= 2 then G.cfg.win_runs = g.win_runs end
    end)
  end
  return t[name] == true
end

-- FRAME: the frame is the engine stamp getTimeStamp (the same as the snapshot's); read in G.busy() together with the load flag (once per 10 ms)
local FR = G._fr or { s = nil, spent = 0, ow = false, deferred = 0, frames = 0 }
G._fr = FR

-- GC: garbage collection portions at the start of a frame (see the header)
local GCS = G._gc or { base = nil, active = false, calls = 0, t = 0, pk = 0, cycles = 0, kb = 0, ok = nil, a0 = nil }
G._gc = GCS
local function gc_frame()
  local c = G.cfg.gc
  if type(c) ~= "table" or c.enabled == false or GCS.ok == false then return end
  local cg = rawget(_G, "collectgarbage")
  if type(cg) ~= "function" then GCS.ok = false; return end
  GCS.ok = true
  local kb = cg("count")
  GCS.kb = kb
  if not GCS.base then GCS.base = kb end
  if not GCS.active then
    if kb < GCS.base then GCS.base = kb end   -- the autocollector finished the cycle by itself: the base is the heap after it
    if kb < GCS.base * (c.grow or 1.8) then return end
    GCS.active = true; GCS.a0 = kb
  elseif kb < (GCS.a0 or kb) * 0.7 then   -- the cycle was finished by the autocollector (the heap fell sharply): do not start a new one
    GCS.active = false; GCS.base = kb
    return
  end
  local t0 = os.clock()
  for _ = 1, (c.steps or 4) do
    GCS.calls = GCS.calls + 1
    if cg("step", c.kb or 16) then
      GCS.cycles = GCS.cycles + 1; GCS.active = false; GCS.base = cg("count")
      break
    end
    if os.clock() - t0 >= 0.001 then break end
  end
  local dt = os.clock() - t0
  GCS.t = GCS.t + dt; if dt > GCS.pk then GCS.pk = dt end
  FR.spent = FR.spent + dt
end

local function pre(name)   -- true if this tick is to be skipped
  local st = S[name]
  if not st then st = { avg = 0, peak = 0, runs = 0, skipped = 0, hits = 0, since = 0, calm = 0, n = 1, ctr = 0 }; S[name] = st end
  if G.busy and G.busy() then st.skipped = st.skipped + 1; G._lg.skipped = G._lg.skipped + 1; return true end   -- LOAD GATE
  if G.off(name) then
    if not st.off_logged then st.off_logged = true; st.logged = nil; dlog(st, name, "off by config (runtime_off)") end
    st.skipped = st.skipped + 1
    return true
  end
  local s = G._lg and G._lg.ts
  if type(s) == "number" then
    if s ~= FR.s then
      FR.s = s; FR.spent = 0; FR.ow = false; FR.frames = FR.frames + 1
      G.mark(name)          -- HEARTBEAT: once per frame (enough for the hang guard)
      pcall(gc_frame)
    end
    local cap = G.cfg.frame_cap or 0
    if cap > 0 and FR.spent >= cap then
      if st.owed and not FR.ow then FR.ow = true   -- deferred in the previous frame: goes over budget, one such per frame
      else
        st.owed = true; st.deferred = (st.deferred or 0) + 1; FR.deferred = FR.deferred + 1
        return true
      end
    end
  end
  st.owed = nil
  if st.n > 1 then
    st.ctr = st.ctr + 1
    if st.ctr % st.n ~= 0 then st.skipped = st.skipped + 1; return true end
  end
  return false
end

-- 23.11 (playtest 22.11: "bridge avg 250000000000000000.00", "diplo avg 633241812232881784.44" at a peak of 1-2 ms): an EMA over os.clock measurements
-- (1 ms step: almost all measurements 0, a rare 1 ms) went into subnormal numbers, %.2f printed garbage, and throttling chased the noise
-- of quantization (one 3 ms measurement). Now: measured by a high-resolution timer (the plugin's QPC), the average is sum/count of the window's measurements
-- (win_runs), values below 1e-9 s are zero; throttling and the summary read this average.
local CLK = { f = nil, tried = -1e9, src = "os.clock" }
local function clock_fn()
  if CLK.f then return CLK.f end
  local now = os.clock()
  if G.cfg.qpc ~= false and now - CLK.tried >= 10 then   -- the plugin loads later than Gov: ask once per 10 s until found
    CLK.tried = now
    local n = rawget(_G, "KMM_Native")
    local ok, f = pcall(function() return type(n) == "table" and type(n.clock_fn) == "function" and n.clock_fn() or nil end)
    if ok and type(f) == "function" then CLK.f = f; CLK.src = "qpc"; return f end
  end
  return os.clock
end
local function tiny0(v) if type(v) ~= "number" or v ~= v or v < 1e-9 then return 0 end; return v end
local function wavg(st) local n = st.wc or 0; if n <= 0 then return 0 end; return tiny0((st.wt or 0) / n) end

local function total_avg()
  local t = 0
  for _, s in pairs(S) do t = t + s.avg / (s.n > 1 and s.n or 1) end
  return t
end

local function post(name, dt)
  local c, st = G.cfg, S[name]
  st.runs = st.runs + 1; st.since = st.since + 1
  dt = tiny0(dt)
  st.wt = (st.wt or 0) + dt; st.wc = (st.wc or 0) + 1   -- throttling window
  st.rt = (st.rt or 0) + dt; st.rc = (st.rc or 0) + 1   -- summary window
  st.avg = wavg(st)
  local wn = c.win_runs or 20
  if st.wc >= wn then st.wt, st.wc = st.wt / 2, st.wc / 2 end
  if dt > st.peak then st.peak = dt end
  if dt > (st.wpeak or 0) then st.wpeak = dt end
  if dt > c.peak then st.hits = st.hits + 1 else st.hits = 0 end
  local why
  if st.hits >= c.peak_hits then why = string.format("peak %.1f ms x%d", dt * 1000, st.hits)
  elseif st.since >= c.min_runs and st.avg > c.module_budget then why = string.format("avg %.2f ms > %.2f ms", st.avg * 1000, c.module_budget * 1000)
  elseif st.since >= c.min_runs and st.avg > c.module_budget * 0.5 and total_avg() > c.frame_budget then
    local worst = true
    for k, s in pairs(S) do if k ~= name and s.avg > st.avg then worst = false end end
    if worst then why = string.format("frame sum %.2f ms > %.2f ms", total_avg() * 1000, c.frame_budget * 1000) end
  end
  if why and st.n < c.max_n and st.since >= c.min_runs then
    st.n = st.n * 2; st.since = 0; st.hits = 0; st.calm = 0; st.ctr = 0; st.wt, st.wc = 0, 0
    st.reason = why
    st.thr = (st.thr or 0) + 1
    dlog(st, name, "throttle 1/" .. st.n .. " (" .. why .. ")")
  elseif st.n > 1 then
    if st.avg < c.module_budget * 0.5 then st.calm = st.calm + 1 else st.calm = 0 end
    if st.calm >= c.calm_runs then
      st.n = math.max(1, math.floor(st.n / 2)); st.calm = 0; st.since = 0; st.ctr = 0; st.wt, st.wc = 0, 0
      dlog(st, name, "recover -> " .. (st.n > 1 and ("1/" .. st.n) or "full") .. string.format(" (avg %.2f ms)", st.avg * 1000))
    end
  end
end

-- summary in debug.log once per report_s seconds: snapshot rebuilds/checks per second, their mean/peak cost, share of skips by module
local RP = G._rep or {}
G._rep = RP
local function report(now)
  local every = G.cfg.report_s
  if not every or every <= 0 then return end
  if not RP.t then RP.t = now; RP.b, RP.v, RP.h, RP.tb, RP.tv, RP.dr, RP.f, RP.sc, RP.sl = SN.builds, SN.vals, SN.hits, SN.t_build, SN.t_val, SN.dropped, SN.fails, SN.sliced, SN.slices; return end
  local w = now - RP.t
  if w < 0 then RP.t = now; return end
  if w < every then return end
  local nb, nv, nh = SN.builds - RP.b, SN.vals - RP.v, SN.hits - RP.h
  local gcs
  if GCS.ok == false then gcs = "gc n/a"
  else
    local nc = GCS.calls - (RP.gn or 0)
    gcs = string.format("gc heap %.1f MB, cycles %d, step avg %.2f peak %.2f ms", (GCS.kb or 0) / 1024, GCS.cycles - (RP.gcy or 0),
      nc > 0 and (GCS.t - (RP.gt or 0)) / nc * 1000 or 0, GCS.pk * 1000)
  end
  local s1 = string.format("summary: %.0fs, snap builds %.2f/s avg %.2f ms peak %.2f ms, validated %.2f/s avg %.2f ms peak %.2f ms, reuse %.2f/s, dropped %d, fails %d, chars %d, sliced %d in %d slices, frames %d, def %d, native %d/%d checked %d%s, %s",
    w, nb / w, nb > 0 and (SN.t_build - RP.tb) / nb * 1000 or 0, SN.pk_build * 1000, nv / w, nv > 0 and (SN.t_val - RP.tv) / nv * 1000 or 0, SN.pk_val * 1000,
    nh / w, SN.dropped - RP.dr, SN.fails - RP.f, SN.cur and SN.cur.n or 0, SN.sliced - (RP.sc or 0), SN.slices - (RP.sl or 0),
    FR.frames - (RP.fr or 0), FR.deferred - (RP.df or 0), NV.used - (RP.nu or 0), (NV.used - (RP.nu or 0)) + (NV.faults - (RP.nf or 0)), NV.checked,
    NV.off and " off" or (NV.fn and "" or " n/a"), gcs)
  local names = {}
  for k in pairs(S) do names[#names + 1] = k end
  table.sort(names)
  local parts = {}
  for _, k in ipairs(names) do
    local s = S[k]
    local dr, dk = s.runs - (s.r0 or 0), s.skipped - (s.k0 or 0)
    local ra = (s.rc or 0) > 0 and tiny0(s.rt / s.rc) or 0   -- average of measurements over the summary window
    parts[#parts + 1] = string.format("%s avg %.3f peak %.2f ms thr %d%% 1/%d def %d", k, ra * 1000, tiny0(s.wpeak) * 1000, (dr + dk) > 0 and math.floor(dk * 100 / (dr + dk) + 0.5) or 0, s.n,
      (s.deferred or 0) - (s.d0 or 0))
    s.r0, s.k0, s.wpeak, s.d0, s.rt, s.rc = s.runs, s.skipped, 0, s.deferred or 0, 0, 0
  end
  local fh = io.open(G.cfg.debug_log, "a")
  if fh then
    local ts = os.date("%Y-%m-%d %H:%M:%S")
    fh:write(ts, " [KMM_Gov] ", s1, "\n", ts, " [KMM_Gov] modules: ", (#parts > 0 and table.concat(parts, "; ") or "-"), "; clock ", CLK.src, "\n")
    local hl = G.health_line and G.health_line()
    if hl then fh:write(ts, " [KMM_Gov] health: ", hl, "\n") end
    fh:close()
  end
  RP.t = now; RP.b, RP.v, RP.h, RP.tb, RP.tv, RP.dr, RP.f, RP.sc, RP.sl = SN.builds, SN.vals, SN.hits, SN.t_build, SN.t_val, SN.dropped, SN.fails, SN.sliced, SN.slices
  RP.fr, RP.df, RP.gn, RP.gt, RP.gcy = FR.frames, FR.deferred, GCS.calls, GCS.t, GCS.cycles
  RP.nu, RP.nf = NV.used, NV.faults
  SN.pk_build, SN.pk_val, GCS.pk = 0, 0, 0
  if G.mod_report then G.mod_report("timer") end
end

-- LOAD GATE (2026-11-17, playtest: crash 2 s after importing a save while module ticks and hooks still ran over the world
-- the engine was tearing down). While GameWorld:isLoadingFromASaveGame() is true, after a save load event (G.quiet from
-- the conductor's loadFromSerialise) and for settle_s seconds after either, module ticks are skipped (G.run / pre) and
-- hooks return without work (G.busy). A flag that stays true longer than stuck_s is treated as unreliable and ignored,
-- so a wrong reading can never keep the runtime asleep. Markers in debug.log: "load gate: closed" / "load gate: open".
-- WORLD EPOCH (T-017, crash 26.11 23:03: a module kept a Platoon pointer over an in-session world reload; the conductor's
-- loadFromSerialise did not fire and its state table kept its identity): the epoch advances every time the gate goes from
-- open to closed, whatever the reason, and is written into the "closed" line. Whoever holds something of the world
-- (handles, keys, caches) keys its reset on (state table, KMM_Gov.epoch()).
local LG = G._lg or { until_t = -1, bt = -1, bv = false, flag_t = nil, flag_bad = false, skipped = 0, closed = false }
G._lg = LG
local function lg_log(msg)
  pcall(function()
    local fh = io.open(G.cfg.debug_log, "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Gov] load gate: ", msg, string.char(10)); fh:close() end
  end)
end
function G.quiet(why)
  local now = os.clock()
  local was_open = not LG.closed or now >= LG.until_t   -- the window ran out and nobody asked since: open in effect
  LG.until_t = math.max(LG.until_t, now + (G.cfg.settle_s or 8))
  LG.bt = -1
  SN.pend, SN.cur, SN.view = nil, nil, nil   -- no snapshot, finished or being rebuilt, outlives a load (its records hold pointers)
  if was_open then
    LG.closed = true; LG.t0 = now; LG.skipped = 0; LG.epoch = (LG.epoch or 0) + 1
    lg_log("closed (" .. tostring(why) .. ") epoch " .. LG.epoch)
    -- native marks keyed by raw MedicalSystem pointers (drive, routine, KO holds, salvage handles) are stale after a reload
    pcall(function()
      local nat = rawget(_G, "KMM_Native")
      if nat and type(nat.marks_clear) == "function" then nat.marks_clear() end
    end)
    if G.trace_drain then pcall(G.trace_drain, true) end   -- G3: trace events of the old world carry stale ids
  end
end
function G.epoch() return LG.epoch or 0 end
-- WORLD LOADED (R1, 05.12: the engine event PlayerInterface::loadFromSerialise no longer reaches Lua since the KenshiLua
-- update of 26.11): one list of subscribers, called once per epoch on the main thread, from the first module tick after the
-- gate opens. The list is a shared table (rawset), so modules that load before this one register too:
-- WL.subs = { {name, fn} }; a module whose real event did fire marks it (G.world_loaded_by_event) and is skipped for that epoch.
local WL = rawget(_G, "KMM_WorldLoaded") or { subs = {}, ev = {}, n = 0 }   -- fired: nil until the first call (epoch 0 too: the first world of the session)
rawset(_G, "KMM_WorldLoaded", WL)
function G.on_world_loaded(name, fn) WL.subs[#WL.subs + 1] = { name = name, fn = fn } end
function G.world_loaded_by_event(name) WL.ev[name] = LG.epoch or 0 end
local function world_loaded_fire()
  local ep = LG.epoch or 0
  if (WL.fired or -1) == ep or LG.closed then return end
  WL.fired = ep
  local ran, skipped = 0, 0
  for _, sb in ipairs(WL.subs) do
    if WL.ev[sb.name] == ep then skipped = skipped + 1
    elseif type(sb.fn) == "function" then
      local ok, e = pcall(sb.fn, ep); ran = ran + 1
      if not ok then lg_log("world loaded: " .. tostring(sb.name) .. " failed: " .. tostring(e)) end
    end
  end
  WL.n = WL.n + 1
  lg_log(string.format("world loaded: epoch %d, %d subscribers ran, %d already loaded by the engine event", ep, ran, skipped))
end
G._world_loaded_fire = world_loaded_fire
-- handles held from before a new epoch, passed by the module that drops them: the first call of an epoch writes one line
-- "epoch N: held hands valid k/n" (k still resolve to a character; how handles behave over a reload is not observed in game
-- yet, so the first call of the session runs under the crash lock state/probe_held_hands).
function G.held_report(hands)
  pcall(function()
    local ep = LG.epoch or 0
    if LG.held_ep == ep or type(hands) ~= "table" or #hands == 0 then return end
    LG.held_ep = ep
    local ran, k = G.probe_call("held_hands", function()
      local n = 0
      for _, h in ipairs(hands) do
        local ok, c = pcall(function() if h:isValid() then return h:getCharacter() end end)
        if ok and c then n = n + 1 end
      end
      return n
    end)
    if not ran then return end
    local fh = io.open(G.cfg.debug_log, "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), string.format(" [KMM_Gov] epoch %d: held hands valid %d/%d", ep, k, #hands), string.char(10)); fh:close() end
  end)
end
local function lg_read()   -- the load flag is required; the frame stamp - if present (its failure does not lose the flag)
  local gw = getGameWorld()
  local ld = gw:isLoadingFromASaveGame()
  local okt, ts = pcall(gw.getTimeStamp, gw)
  return ld, okt and ts or nil
end
function G.busy()
  local now = os.clock()
  if now - LG.bt < 0.01 then return LG.bv end   -- one engine read per frame for all modules
  LG.bt = now
  local ok, ld, ts = pcall(lg_read)
  LG.ts = (ok and type(ts) == "number") and ts or nil   -- FRAME: the frame stamp for the budget (in the same read)
  local edge = ok and ld == true and LG.flag_was ~= true   -- a load begins: the flag went up
  if ok then LG.flag_was = ld == true end
  if LG.flag_bad and edge then G.quiet("engine loading, new edge") end   -- T-017: a once stuck flag must not stop the epoch
  if not LG.flag_bad then
    if ok and ld == true then
      LG.flag_t = LG.flag_t or now
      if now - LG.flag_t > (G.cfg.stuck_s or 180) then
        LG.flag_bad = true; LG.until_t = -1
        lg_log(string.format("isLoadingFromASaveGame stayed true %.0f s - flag ignored from now on", now - LG.flag_t))
      else
        G.quiet("engine loading")
      end
    else
      LG.flag_t = nil
    end
  end
  LG.bv = now < LG.until_t
  if not LG.bv and LG.closed then
    LG.closed = false
    lg_log(string.format("open after %.1f s, %d module ticks skipped", now - (LG.t0 or now), LG.skipped))
  end
  return LG.bv
end

-- HEARTBEAT (2026-11-17): every runtime tick tells the KMM_Native hang watchdog that the main thread is alive; after 120 s
-- of silence the plugin writes logs/hang_stack.txt and logs/hang.dmp (that is how the WANTED poster hang was found).
function G.mark(what)
  local nat = rawget(_G, "KMM_Native")
  if nat and nat.beat then pcall(nat.beat) end
end

local function prep(name) local f = clock_fn(); SN.clk = f; return pre(name), f(), SN.acc, f end   -- SN.clk: the snapshot is measured by the same timer
local function fin(name, t0, a0, f)
  local now = os.clock()
  local full = (f or os.clock)() - t0
  if full > 0 then FR.spent = FR.spent + full end   -- FRAME: into the frame budget - the whole tick time, with the snapshot
  local dt = full - (SN.acc - a0)   -- a snapshot built/checked inside fn goes to the gov:snapshot account, not the module's
  post(name, dt > 0 and dt or 0)
  report(now)
end
local NT, NTt   -- kmm_native.tick (plugin 2.10.1+): the running module's name for crash.txt; only a found function is cached, a miss retries at most once a second
local TCUR = ""   -- name last handed to the plugin
local function tick_mark(name)
  if not NT then
    local now = os.clock()
    if NTt and now - NTt < 1 and now >= NTt then return end
    NTt = now
    local nat = rawget(_G, "KMM_Native")
    local f = nat and nat.tick
    if type(f) ~= "function" then return end
    NT = f
  end
  TCUR = name
  if not pcall(NT, name) then NT = nil end
end
function G.run(name, fn, ...)
  local hb = G.hookbus; if hb and hb.dirty then pcall(G._hb_drain) end   -- HOOKBUS: one flag read per tick
  local trc = G.trace; if trc and os.clock() - trc.last >= 1 then pcall(G.trace_tick) end   -- G3 trace drain: once a second (os.clock cannot fail; trc.last is a number)
  local ok, skip, t0, a0, f = pcall(prep, name)
  if not ok then return fn(...) end
  if skip then return end
  if (WL.fired or -1) ~= (LG.epoch or 0) then pcall(world_loaded_fire) end   -- R1: the gate is open on this tick
  local prev = TCUR
  tick_mark(name)
  local okf, a, b = pcall(fn, ...)
  tick_mark(prev)
  if not okf then error(a, 0) end
  pcall(fin, name, t0, a0, f)
  return a, b
end

function G.stats()
  local out = {}
  pcall(function()
    for k, s in pairs(S) do out[k] = { avg_ms = s.avg * 1000, peak_ms = s.peak * 1000, runs = s.runs, skipped = s.skipped, n = s.n, reason = s.reason } end
    local nr = SN.builds + SN.vals
    out["gov:snapshot"] = { avg_ms = nr > 0 and (SN.t_build + SN.t_val) / nr * 1000 or 0, peak_ms = math.max(SN.pk_build, SN.pk_val) * 1000, runs = nr, skipped = 0, n = 1,
                            builds = SN.builds, vals = SN.vals, total_ms = SN.acc * 1000 }
  end)
  return out
end

---------------------------------------------------------------------------------------------- shared snapshot of loaded NPCs
local function f_core(ch, r)
  local pos = ch:getPosition()
  r.x, r.z = pos.x or pos[1], pos.z or pos[3]
  if not (r.x and r.z) then error("no pos") end
  r.dead = ch:isDead() and true or false
end
local function f_fac(ch, r)   -- the faction is optional: without it the record stays (fid = nil)
  local f = ch:getFaction(); local gd = f and (f:getData() or f.data)
  r.fid = gd and gd.stringID
end
local function f_plat(ch, r)
  local ap = ch:getPlatoon()
  r._ap = ap
  r._pl = ap and ap.me
  local me = ap and (ap.me or ap)
  local k = me and me:getPlatoonStringID()
  r.pkey = (k and k ~= "") and k or ""
end
local LAZY = {   -- scalars: cached in the record until the rebuild (go stale up to ttl_rt)
  trader = function(r) return (r.ap and r.ap:getIsTrader()) and true or false end,
  tsid = function(r) local t = r.pl and r.pl.squadTemplate; return t and t.stringID end,
  down = function(r) return (r.dead or r.ch:isDown() or r.ch:isUnconcious()) and true or false end,
  unique = function(r) return r.ch:isUnique() and true or false end,
  h = function(r) local h = r.ch:getHandle(); local ok, s = pcall(function() return h:toString() end); if ok and type(s) == "string" then return s end; return tostring(h) end,   -- hand:toString(): tostring(hand) is a new address on every call
  combat = function(r) return r.ch:isInCombatMode(true, true) and true or false end,
}
local PLAZY = {   -- pointers: per frame (in the build frame - from the build)
  ap = function(r) return r.ch:getPlatoon() end,
  pl = function(r, c) local ap = c.ap; if ap == nil then ap = r.ap end; return ap and ap.me end,
  town = function(r) return r.ch:getCurrentTownLocation() end,
}
local function pget(r, k)
  local vs = SN.vstamp
  local c = rawget(r, "_pc")
  if not c or c.s ~= vs then
    c = { s = vs }; rawset(r, "_pc", c)
    if rawget(r, "_bs") == vs and rawget(r, "_ap") ~= nil then c.ap = rawget(r, "_ap"); c.pl = rawget(r, "_pl") or false end   -- a native record without _ap: lazily
  end
  local v = c[k]
  if v == nil then
    local ok, val = pcall(PLAZY[k], r, c)
    v = (ok and val) or false
    c[k] = v
  end
  if v == false and k ~= "town" then return nil end
  return v
end
local RMT = { __index = function(r, k)
  if PLAZY[k] then return pget(r, k) end
  local fn = LAZY[k]
  if not fn then return nil end
  local ok, v = pcall(fn, r)
  if not ok or v == nil then v = false end
  rawset(r, k, v)
  return v
end }

local function index_pkey(list)
  local by_pkey = {}
  for _, r in ipairs(list) do
    local k = r.pkey
    if k ~= "" then local b = by_pkey[k]; if b then b[#b + 1] = r else by_pkey[k] = { r } end end
  end
  return by_pkey
end

-- NATIVE: state of the native record read (per session)
local function nv_off(why)
  NV.fn, NV.off = nil, true
  dlog({}, "native", "native off: " .. tostring(why) .. " (snapshot keeps the Lua path)")
end
local function nv_reader()
  if NV.off then return nil end
  if NV.fn then return NV.fn end
  if NV.looked or G.cfg.snap.native == false then return nil end
  NV.looked = true
  local KN = rawget(_G, "KMM_Native")
  local ok, f = pcall(function() return KN and KN.snap_reader and KN.snap_reader() end)
  if ok and type(f) == "function" then NV.fn = f; dlog({}, "native", "native snapshot reader on (KMM_Native snap_read)") end
  return NV.fn
end
local function nv_same(a, b) return a == b or (type(a) == "number" and type(b) == "number" and math.abs(a - b) < 0.05) end
-- reconciliation of a native record with the Lua path; false - mismatch (the native path is switched off)
local function nv_check(ch, r)
  local q = {}
  local okp, isp = pcall(ch.isPlayerCharacter, ch)
  if not okp then return true end   -- the Lua path itself does not read this character: nothing to reconcile
  if isp then nv_off("player flag differs"); return false end
  if not pcall(f_core, ch, q) then return true end
  pcall(f_fac, ch, q)
  if not pcall(f_plat, ch, q) then q.pkey = "" end
  NV.checked = NV.checked + 1
  for _, k in ipairs({ "x", "z", "dead", "fid", "pkey" }) do
    if not nv_same(r[k], q[k]) then
      nv_off(string.format("%s native=%s lua=%s", k, tostring(r[k]), tostring(q[k])))
      return false
    end
  end
  r._ap, r._pl = q._ap, q._pl
  return true
end

local function take_lua(ch, stamp, P)
  local okp, isp = pcall(ch.isPlayerCharacter, ch)
  if okp and isp then P.players = P.players + 1; return end
  local r = { ch = ch, _bs = stamp }   -- ptr: has (a record outlives its frame only through validate: set:has)
  if okp and pcall(f_core, ch, r) then
    pcall(f_fac, ch, r)
    if not pcall(f_plat, ch, r) then r.pkey = "" end
    setmetatable(r, RMT)
    P.n = P.n + 1; P.list[P.n] = r
    if r.pkey ~= "" then local b = P.by_pkey[r.pkey]; if b then b[#b + 1] = r else P.by_pkey[r.pkey] = { r } end end
  else P.bad = P.bad + 1 end
end

local function take(ch, stamp, P)   -- one snapshot record (player characters are not included)
  P.seen = P.seen + 1
  local rd = NV.fn or nv_reader()
  if rd then
    local ok, x, z, dead, fid, pkey = pcall(rd, ch)
    if ok and x == false then P.players = P.players + 1; return end
    if ok and type(x) == "number" and type(z) == "number" then
      NV.run = 0
      local r = { ch = ch, _bs = stamp, x = x, z = z, dead = dead and true or false, fid = fid, pkey = type(pkey) == "string" and pkey or "" }   -- ptr: has (a record outlives its frame only through validate: set:has)
      if NV.checked < (G.cfg.snap.native_check or 300) or NV.chk_build ~= SN.builds then
        NV.chk_build = SN.builds
        if not nv_check(ch, r) then return take_lua(ch, stamp, P) end
      end
      NV.used = NV.used + 1
      setmetatable(r, RMT)
      P.n = P.n + 1; P.list[P.n] = r
      if r.pkey ~= "" then local b = P.by_pkey[r.pkey]; if b then b[#b + 1] = r else P.by_pkey[r.pkey] = { r } end end
      return
    end
    NV.faults, NV.run = NV.faults + 1, NV.run + 1
    if NV.run >= 3 then nv_off("snap_read failed 3 times in a row: " .. tostring(x)) end
  end
  return take_lua(ch, stamp, P)
end

local function acc0() return { list = {}, by_pkey = {}, n = 0, bad = 0, seen = 0, players = 0 } end

local function finish(P, stamp, t)
  if P.seen >= 8 and P.bad * 2 > P.seen then error("snapshot: " .. P.bad .. "/" .. P.seen .. " characters unreadable") end
  return { t = t or os.clock(), n = P.n, all = P.list, by_pkey = P.by_pkey, players = P.players, bad = P.bad, stamp = stamp }
end

local function build(stamp)
  local C = G.cfg.snap
  local set = getGameWorld():getCharacterUpdateList()
  local P, maxc = acc0(), C.max_chars or 3000
  for ch in pairs(set) do
    if P.seen >= maxc then break end
    take(ch, stamp, P)
  end
  return finish(P, stamp)
end

-- SLICE: start of a rebuild - pointers from this frame's set (no calls of their methods)
local function slice_start(stamp, now)
  local C = G.cfg.snap
  local set = getGameWorld():getCharacterUpdateList()
  local P, k, maxc = acc0(), 0, C.max_chars or 3000
  P.chs = {}
  for ch in pairs(set) do
    if k >= maxc then break end
    k = k + 1; P.chs[k] = ch
  end
  P.i, P.stamp0, P.t, P.frames, P.gone = 1, stamp, now, 0, 0
  return P
end

-- SLICE: a portion (all = the rest at once); in frames after the first a character is read only if has() finds it in the live set
local function slice_step(P, stamp, all)
  local has, set
  if stamp ~= P.stamp0 then
    set = getGameWorld():getCharacterUpdateList()
    has = set.has
    if type(has) ~= "function" then error("set:has unavailable") end
  end
  local last = all and #P.chs or math.min(#P.chs, P.i + math.max(1, G.cfg.snap.slice or 300) - 1)
  for k = P.i, last do
    local ch = P.chs[k]
    if not has then take(ch, stamp, P)
    else
      local ok, live = pcall(has, set, ch)
      if ok and live then take(ch, stamp, P) else P.gone = P.gone + 1 end
    end
  end
  P.i = last + 1; P.frames = P.frames + 1; P.last = stamp
  SN.slices = SN.slices + 1
  return P.i > #P.chs
end

-- frame view: a new table per frame (consumer caches such as snap.traces_info live one frame), records are shared
local function view(base, stamp, now)
  return { t = base.t, n = base.n, list = base.all, by_pkey = base.by_pkey, players = base.players, bad = base.bad, stamp = stamp, built = base.stamp, vt = now }
end

-- check in a new frame: a record stays only if its character is in the live set (has - hash by pointer, no dereference)
local function validate(base)
  local set = getGameWorld():getCharacterUpdateList()
  local okh, has = pcall(function() return set.has end)
  if not okh or type(has) ~= "function" then
    SN.no_has = true
    dlog(SN, "snapshot", "set:has unavailable (" .. type(has) .. "), one-frame rule")
    return false
  end
  local all, keep, n = base.all, nil, 0
  for i, r in ipairs(all) do
    local ok, live = pcall(has, set, rawget(r, "ch"))
    if ok and live then
      n = n + 1
      if keep then keep[n] = r end
    elseif not keep then
      keep = {}
      for j = 1, i - 1 do keep[j] = all[j] end
    end
  end
  if keep then
    SN.dropped = SN.dropped + (#all - n)
    base.all, base.n, base.by_pkey = keep, n, index_pkey(keep)
  end
  return true
end

function G.snapshot(ttl)
  local t0
  local ok, res = pcall(function()
    local C = G.cfg.snap
    if not C or C.enabled == false then return nil end
    local now = os.clock()
    t0 = (SN.clk or os.clock)()   -- review 23.11: SN.acc is subtracted from the module measurement (fin) - by the same timer
    SN.calls = SN.calls + 1
    if now < SN.pause_until then SN.skipped = SN.skipped + 1; return nil end
    local cur = SN.cur
    if cur and not cur.all then cur, SN.cur, SN.view = nil, nil, nil end   -- a snapshot of the previous Gov version (script reload)
    local age = cur and (now - cur.t)
    local okst, stamp = pcall(function() local gw = getGameWorld(); return gw:getTimeStamp() end)
    if okst and type(stamp) == "number" then
            -- CRASH 2026-11-13 (search of the defeated crystals): the engine deletes a character (death/turning into loot) - a method call on a stale
            -- pointer crashes the game, pcall does not help. So without a check the snapshot is served only in the SAME frame (time stamp), in pause - no
            -- longer than same_frame; in a new frame - only records verified by has(), while the snapshot is not older than ttl_rt; otherwise a rebuild.
      local v = SN.view
      if cur and v and v.stamp == stamp and now - v.vt >= 0 and now - v.vt <= (C.same_frame or 0.25) then SN.hits = SN.hits + 1; return v end
      local lim = math.min(ttl or C.ttl or 2.0, C.ttl_rt or 0.75)
      local function serve_old()   -- the previous snapshot after has() in this frame
        local tv = os.clock()
        local okv, valid = pcall(validate, cur)
        if not (okv and valid) then return nil end
        local dt = os.clock() - tv
        SN.vals = SN.vals + 1; SN.t_val = SN.t_val + dt; if dt > SN.pk_val then SN.pk_val = dt end
        local vo = view(cur, stamp, now); SN.view = vo; SN.vstamp = stamp
        return vo
      end
            -- SLICE: the previous snapshot can be served while its age is not above the consumer's ttl and stale_max
      local keep = cur and not SN.no_has and age >= 0 and age <= math.min(ttl or C.ttl or 2.0, C.stale_max or 4.0)
      local P = SN.pend
      local tb = os.clock()   -- start of the rebuild (set walk) and a portion - counted as the build
      if not P and keep and age > lim and (C.slice or 0) > 0 then
        local okp, np = pcall(slice_start, stamp, now)
        if okp then P = np; SN.pend = P else SN.pend = nil; dlog(SN, "snapshot", "slice start failed: " .. tostring(np)) end
      end
      if P and P.last ~= stamp then
        local oks, done = pcall(slice_step, P, stamp, not keep)
        local dt = os.clock() - tb
        SN.t_build = SN.t_build + dt; if dt > SN.pk_build then SN.pk_build = dt end
        if not oks then
          SN.pend = nil; dlog(SN, "snapshot", "slice failed, full rebuild: " .. tostring(done))
        elseif done then
          SN.pend = nil
          local okf, snap = pcall(finish, P, stamp, P.t)
          if okf then
            if P.frames > 1 then pcall(validate, snap) end   -- records of previous frames: ones deleted by the engine drop out
            SN.dropped = SN.dropped + P.gone
            SN.cur = snap; SN.builds = SN.builds + 1; SN.chars = SN.chars + snap.n
            if P.frames > 1 then SN.sliced = SN.sliced + 1 end
            v = view(snap, stamp, now); SN.view = v; SN.vstamp = stamp
            return v
          end
          dlog(SN, "snapshot", "slice finish failed, full rebuild: " .. tostring(snap))
        elseif keep then
          local vo = serve_old()
          if vo then return vo end
        end
      end
      if cur and age >= 0 and age <= lim and not SN.no_has then
        local vo = serve_old()
        if vo then return vo end
      end
    else
      if cur and SN.view and age >= 0 and age <= (ttl or C.ttl or 2.0) then SN.hits = SN.hits + 1; return SN.view end   -- without a stamp (offline stubs) - the old ttl rule
      stamp = nil
    end
    local tb = os.clock()
    local okb, snap = pcall(build, stamp)
    if not okb then
      SN.fails = SN.fails + 1; SN.cur = nil; SN.view = nil; SN.pause_until = now + (C.fail_pause or 20); SN.last_err = tostring(snap)
      dlog(SN, "snapshot", "disabled for " .. (C.fail_pause or 20) .. " s, modules use their own walk: " .. SN.last_err)
      return nil
    end
    local dt = os.clock() - tb
    SN.t_build = SN.t_build + dt; if dt > SN.pk_build then SN.pk_build = dt end
    SN.cur = snap; SN.builds = SN.builds + 1; SN.chars = SN.chars + snap.n; SN.pend = nil
    local v = view(snap, stamp, now); SN.view = v; SN.vstamp = stamp
    return v
  end)
  pcall(function() if t0 then local d = (SN.clk or os.clock)() - t0; if d > 0 then SN.acc = SN.acc + d end end end)
  if ok then return res end
  return nil
end

function G.snapshot_reset() SN.cur = nil; SN.view = nil; SN.pause_until = -1; SN.no_has = nil; SN.pend = nil end

---------------------------------------------------------------------------------------------- HEALTH: mechanic health registry (2026-11-15)
-- Instead of "off until restart": a mechanic failure -> a pause growing over cfg.health.steps (60, 300, 1800 s; then the last step),
-- after it expires one new attempt (state "retry"); success -> "ok" (line recovered). Permanent ("off") - only h_off: a proven
-- absence of an API (reason "noapi") or the crash guard of a native call (reason "crash"). Runtime only: not written to the save.
-- Read (self-check): rawget(_G, "KMM_Gov").health.mech[key] or KMM_Gov.health_list() - an array of copies of records by key.
-- Record: key "Module.mechanic", mod, state ("ok"|"pause"|"retry"|"off"), reason ("error"|"noapi"|"crash"|nil), err (last error),
--   fails (failures in a row, pause step), total (failures per session), oks, recovered, pause (s), retry_at / t_fail / t_ok (os.clock),
--   at_fail / at_off (os.date), desc. Time - os.clock (as in throttling); G.hclock can be replaced in tests.
-- debug.log: "[KMM_Gov] health <key>: fail #n -> pause Ns: <err>", "retry", "recovered after n fails", "OFF (<reason>): <why>",
--   and in the report_s summary: "[KMM_Gov] health: ok N, pause K [..], off M [..]" (only if there are non-ok records).
G.health = G.health or { v = 1, mech = {} }
G.health.mech = G.health.mech or {}
local function HC()
  local c = G.cfg and G.cfg.health
  return type(c) == "table" and c or { steps = { 60, 300, 1800 } }
end
if G.cfg and G.cfg.health == nil then G.cfg.health = { steps = { 60, 300, 1800 } } end
local function hnow()
  local f = G.hclock
  if type(f) == "function" then local ok, v = pcall(f); if ok and type(v) == "number" then return v end end
  return os.clock()
end
local function hlog(msg)
  pcall(function()
    local fh = io.open((G.cfg and G.cfg.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log"), "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Gov] health ", msg, "\n"); fh:close() end
  end)
end
local function hrec(key)
  local M = G.health.mech
  local r = M[key]
  if not r then
    r = { key = key, mod = (tostring(key):match("^([^%.]+)")) or tostring(key), state = "ok", fails = 0, total = 0, oks = 0, recovered = 0 }
    M[key] = r
  end
  return r
end
local function hstr(e)   -- up to 300 bytes, without splitting a UTF-8 character (the log is read as utf-8)
  local s = tostring(e)
  if #s > 300 then s = s:sub(1, 300):gsub("[\192-\255][\128-\191]*$", "") end
  return s
end
function G.h_reg(key, desc)   -- optional: the mechanic is visible in the registry before the first report
  local ok, r = pcall(function() local r = hrec(key); if desc then r.desc = tostring(desc) end; return r end)
  return ok and r ~= nil
end
function G.h_up(key)   -- may it run now; pause expired -> one attempt (retry)
  local ok, res = pcall(function()
    local r = G.health.mech[key]
    if not r or r.state == "ok" or r.state == "retry" then return true end
    if r.state == "off" then return false end
    if hnow() >= (r.retry_at or 0) then
      r.state = "retry"
      hlog(key .. ": retry after " .. tostring(r.pause) .. " s pause (fail #" .. r.fails .. ")")
      return true
    end
    return false
  end)
  return (not ok) or res
end
function G.h_ok(key)
  pcall(function()
    local r = G.health.mech[key]
    if r and r.state == "ok" then r.oks = r.oks + 1; return end
    r = r or hrec(key)
    r.oks = r.oks + 1
    if r.state == "off" then return end
    if r.state == "pause" or r.state == "retry" then
      r.state = "ok"; r.recovered = r.recovered + 1; r.t_ok = hnow()
      hlog(key .. ": recovered after " .. r.fails .. " fails")
    end
  end)
end
-- refusal: returns the pause in seconds; false - the mechanic is off for good (h_off); nil - the registry itself failed (the caller decides)
function G.h_fail(key, err, desc)
  local ok, res = pcall(function()
    local r = hrec(key)
    if desc then r.desc = tostring(desc) end
    r.total = r.total + 1; r.err = hstr(err); r.t_fail = hnow(); r.at_fail = os.date("%Y-%m-%d %H:%M:%S")
    if r.state == "off" then return false end
    local steps = HC().steps or { 60, 300, 1800 }
    local last = steps[#steps] or 1800
        -- ran long after recovery -> the pause step starts over from the first
    if r.state == "ok" and r.t_ok and r.t_fail - r.t_ok > last then r.fails = 0 end
    r.fails = r.fails + 1
    r.pause = steps[math.min(r.fails, #steps)] or last
    r.state, r.reason = "pause", "error"
    r.retry_at = r.t_fail + r.pause
    hlog(key .. ": fail #" .. r.fails .. " -> pause " .. r.pause .. " s: " .. r.err)
    return r.pause
  end)
  if ok then return res end
  return nil
end
-- permanent: kind "noapi" (no function in the engine, default), "crash" (crash guard), "noeffect" (the call exists but does not act -
-- verdict after several measurements) etc.; for ordinary errors - h_fail
function G.h_off(key, why, kind)
  local ok = pcall(function()
    local r = hrec(key)
    if r.state == "off" then return end
    r.state, r.reason, r.err = "off", (type(kind) == "string" and kind ~= "") and kind or "noapi", hstr(why)
    r.at_off = os.date("%Y-%m-%d %H:%M:%S"); r.t_fail = hnow()
    hlog(key .. ": OFF (" .. r.reason .. "): " .. r.err)
  end)
  return ok
end
function G.h_get(key)
  local ok, c = pcall(function()
    local r = G.health.mech[key]; if not r then return nil end
    local c = {}; for k, v in pairs(r) do c[k] = v end; return c
  end)
  return ok and c or nil
end
function G.health_list()
  local out = {}
  pcall(function()
    local keys = {}
    for k in pairs(G.health.mech) do keys[#keys + 1] = k end
    table.sort(keys)
    for _, k in ipairs(keys) do local c = {}; for a, b in pairs(G.health.mech[k]) do c[a] = b end; out[#out + 1] = c end
  end)
  return out
end
-- wrapper: pause -> nil, "paused"; otherwise pcall(fn, ...) and an ok/fail report. Returns ok, result (as pcall) or nil, "paused"
function G.h_guard(key, fn, ...)
  if not G.h_up(key) then return nil, "paused" end
  local res = { pcall(fn, ...) }
  if res[1] then G.h_ok(key) else G.h_fail(key, res[2]) end
  return unpack(res)
end
function G.health_line()
  local ok, s = pcall(function()
    local n, p, o = 0, {}, {}
    for _, r in ipairs(G.health_list()) do
      if r.state == "off" then o[#o + 1] = r.key .. "(" .. tostring(r.reason) .. ")"
      elseif r.state == "pause" or r.state == "retry" then p[#p + 1] = r.key .. "(#" .. r.fails .. " " .. tostring(r.pause) .. "s)"
      else n = n + 1 end
    end
    if #p == 0 and #o == 0 then return nil end
    return string.format("ok %d, pause %d [%s], off %d [%s]", n, #p, table.concat(p, ", "), #o, table.concat(o, ", "))
  end)
  return ok and s or nil
end

function G.snapshot_stats()
  return { builds = SN.builds, hits = SN.hits, fails = SN.fails, skipped = SN.skipped, chars = SN.chars, last_err = SN.last_err, n = SN.cur and SN.cur.n or 0,
           vals = SN.vals, dropped = SN.dropped, calls = SN.calls, build_ms = SN.t_build * 1000, val_ms = SN.t_val * 1000, total_ms = SN.acc * 1000,
           slices = SN.slices, sliced = SN.sliced, pending = SN.pend and true or false }
end

-- T-003 (review 2 R3): one crash lock for an engine call that is new in game (pcall does not catch a crash). Before the
-- first call of a session state/probe_<x>.lock is written and removed after the call returns; a lock found at the first
-- call = the previous session crashed inside it -> state/probe_<x>.off, the call stays off for good (health "off", one
-- line in debug.log). Same files as the modules' own locks (Traces, Predators, Sync), so an old .off keeps its meaning.
-- G.probe_call(x, fn, ...) -> ok, result | false, "off"; G.probe_ok(x) -> the call is allowed.
local PB = G._pb or {}
G._pb = PB
local function pb_dir() return G.cfg.state_dir or KMM_ROOT("C:/KenshiModMap/state/") end
function G.probe_ok(x)
  local st = PB[x]
  if st == nil then
    st = true
    pcall(function()
      local d = pb_dir()
      local lock, offp = d .. "probe_" .. x .. ".lock", d .. "probe_" .. x .. ".off"
      local f = io.open(offp, "r")
      if f then f:close(); st = false; return end
      f = io.open(lock, "r")
      if f then
        f:close(); st = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(lock)
        dlog({}, "probe", "native call " .. x .. " DISABLED forever: previous session crashed during the call (state/probe_" .. x .. ".off)")
        pcall(G.h_off, "probe." .. x, "previous session crashed in " .. x, "crash")
      end
    end)
    PB[x] = st
  end
  return st
end
function G.probe_call(x, fn, ...)
  if not G.probe_ok(x) then return false, "off" end
  local first = not PB[x .. "#done"]
  local lock = pb_dir() .. "probe_" .. x .. ".lock"
  if first then pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end) end
  local res = (function(...) return { n = select("#", ...), ... } end)(pcall(fn, ...))
  if first then pcall(os.remove, lock); PB[x .. "#done"] = true end
  return unpack(res, 1, res.n)
end

-- R12 (review S5): the ONE reader of what holds a loaded character (dead, in a cage, carried, kidnapped, chained), under ONE
-- crash lock (state/probe_captive.lock). Every module asks here and orders the flags by its own question.
-- G.captive(ch) -> { dead, caged, carried, ridden, kidnapped, chained } | nil = unreadable (the lock is off, or isDead raised).
-- carried = held on someone's shoulders while down; ridden = carried while awake (a rider, never "held"). All
-- flags are read on every call, so the first call of a session covers every read. A flag is true | false, or nil when its
-- read raised (a module that acts on "no" treats nil as unreadable). The first reading goes to debug.log with the raw values.
local function cap_yes(fn) local ok, v = pcall(fn); if ok then return v == true end end
local function cap_read(ch)
  local US = rawget(_G, "UseStuffState")
  local prison = (US and US.IN_PRISON) or 2
  local c = { dead = ch:isDead() == true }
  c.caged = cap_yes(function() return ch.inSomething == prison end)
  c.carried = cap_yes(function() return ch:isBeingCarried() end)
  if c.carried then   -- carried while awake = a rider on a mount (the riding plugin seats people this way), not a captive
    local up = cap_yes(function() return not (ch:isDown() or ch:isUnconcious()) end)
    if up then c.carried, c.ridden = false, true end
  end
  c.kidnapped = cap_yes(function() return ch:isKidnapped() end)
  local field = cap_yes(function() return ch.isChained == true end)
  local mode = cap_yes(function() return ch:isChainedMode() end)
  if field or mode then c.chained = true elseif field == false or mode == false then c.chained = false end
  if not PB.captive_seen then
    PB.captive_seen = true
    local function rd(fn) local ok, r = pcall(fn); return ok and tostring(r) or "ERR" end
    dlog({}, "probe", string.format("captive read (first): dead=%s inSomething=%s(%s, prison %s) carried=%s ridden=%s kidnapped=%s isChained=%s chainedMode=%s",
      tostring(c.dead), rd(function() return ch.inSomething end), rd(function() return type(ch.inSomething) end), tostring(prison),
      rd(function() return ch:isBeingCarried() end), tostring(c.ridden), rd(function() return ch:isKidnapped() end), rd(function() return ch.isChained end),
      rd(function() return ch:isChainedMode() end)))
  end
  return c
end
function G.captive(ch)
  local ok, c = G.probe_call("captive", cap_read, ch)
  if ok then return c end
end

---------------------------------------------------------------------------------------------- MODS: what each module tried and why not (R1)
-- G.tried(name) / G.did(name): an attempt and a success of a module without such counters of its own.
-- G.why(name, cause, who, detail): an attempt stopped at a gate: counted per cause, the last one kept; with `who` (a faction,
--   a battle) the first time of (name, who, cause) also goes to debug.log: «[KMM_Gov] why <name> <who>: <cause> (<detail>)»,
--   at most cfg.why_lines such lines per module and session.
-- G.mod_report: one line per module of MODS from the in-memory counters. Memory only: nothing in the save, no engine call.
-- Causes are short fixed texts; | ; = are replaced.
local MS = G._mods or { m = {}, sig = {}, t = nil }
G._mods = MS
local function mrec(name)
  local r = MS.m[name]
  if not r then r = { why = {}, nwhy = 0, said = {}, nsaid = 0 }; MS.m[name] = r end
  return r
end
local function clean(s, n) return (tostring(s):gsub("[|;=\r\n]", " "):sub(1, n or 60)) end
local function mwrite(lines)
  local fh = io.open(G.cfg.debug_log, "a")
  if not fh then return false end
  local ts = os.date("%Y-%m-%d %H:%M:%S")
  for _, l in ipairs(lines) do fh:write(ts, " [KMM_Gov] ", l, "\n") end
  fh:close()
  return true
end
function G.tried(name) pcall(function() local r = mrec(name); r.tries = (r.tries or 0) + 1; r.ok = r.ok or 0 end) end
function G.did(name) pcall(function() local r = mrec(name); r.ok = (r.ok or 0) + 1 end) end
function G.why(name, cause, who, detail)
  pcall(function()
    local r = mrec(name)
    cause = clean(cause)
    if not r.why[cause] then
      if r.nwhy >= (G.cfg.why_max or 24) then cause = "other" else r.nwhy = r.nwhy + 1 end
    end
    r.why[cause] = (r.why[cause] or 0) + 1
    r.last = cause
    if who == nil or r.nsaid >= (G.cfg.why_lines or 40) then return end
    local k = tostring(who) .. "|" .. cause
    if r.said[k] then return end
    r.said[k] = true; r.nsaid = r.nsaid + 1
    mwrite({ "why " .. name .. " " .. clean(who, 80) .. ": " .. cause .. (detail and (" (" .. clean(detail, 120) .. ")") or "") })
  end)
end

local function call(m, f) local fn = m[f]; if type(fn) == "function" then return fn() end end
local function st_of(f) return function(m) return { stats = call(m, f or "stats") } end end
local function field(f) return function(m) return { stats = m[f] } end end
local function none() return {} end
-- { name, global, Gov.run name (ticks), runtime_off name, reader of the module's own counters -> { tries, ok, why, last, stats } }
local MODS = {
  { "conductor", "KMM_Conductor", "conductor", "conductor", function(m) local W = call(m, "state"); return { stats = W and W.stats } end },
  { "self", "KMM_Self", "self", "self", st_of() },
  { "sheltering", "KMM_Self", nil, "self", function(m)
      local s = call(m, "stats") or {}
      local why, last
      if type(m.skips) == "function" then why, last = m.skips() end
      local ok = s.shelter or 0
      return { tries = ok + (s.shelter_none or 0) + (s.shelter_fail or 0) + (s.shelter_skip or 0), ok = ok, why = why, last = last,
               stats = { no_town = s.shelter_none, failed = s.shelter_fail } }
    end },
  { "deeds", "KMM_Deeds", "deeds", "deeds", st_of() },
  { "traces", "KMM_Traces", "traces", "traces", st_of() },
  { "weapons", "KMM_Traces", nil, "traces", function(m)
      local w = call(m, "weapons")
      if not w then return {} end
      return { tries = w.n.looked, ok = w.n.swapped, why = w.skip, last = w.last,
               stats = { failed = w.n.failed, noroom = w.n.noroom, vetoed = w.n.vetoed, errors = w.errs } }
    end },
  { "cut", "KMM_Cut", "cut", "cut", function(m)
      local s, c = call(m, "stats") or {}, m._M or {}
      return { tries = s.candidates, ok = (s.harvest or 0) + (s.amputate or 0) + (s.treat_ok or 0), why = c.skips, last = c.skip_last, stats = s }
    end },
  { "siege", "KMM_Siege", nil, "siege", function()
      local C = rawget(_G, "KMM_Conductor"); local W = C and C.state and C.state()
      local x = W and W.ext and W.ext.siege
      if not x then return {} end
      local n = 0
      for _ in pairs(x.active or {}) do n = n + 1 end
      return { stats = { active = n, started = x.n, storms = x.storms, lifted = x.lifted } }
    end },
  { "elite", "KMM_Elite", "elite", "elite", st_of() },
  { "veterans", "KMM_Veterans", "veterans", "veterans", field("stats") },
  { "recruitrace", "KMM_RecruitRace", "recruitrace", "recruitrace", field("stats") },
  { "merc", "KMM_RecruitRace", nil, "recruitrace", none },
  { "slaves", "KMM_RecruitRace", nil, "recruitrace", none },
  { "herds", "KMM_Herds", "herds", "herds", st_of() },
  { "relicrace", "KMM_RelicRace", nil, "relicrace", field("stats") },
  { "fates", "KMM_Fates", "fates", "fates", st_of() },
  { "outlaws", "KMM_Outlaws", "outlaws", "outlaws", st_of() },
  { "predators", "KMM_Predators", "predators", "predators", function(m) return { stats = m.sq and m.sq.st } end },
  { "nemesis", "KMM_Nemesis", "nemesis", "nemesis", st_of("counts") },
  { "nemesis_growth", "KMM_Nemesis", nil, "nemesis", none },
  { "limbs", "KMM_Limbs", "limbs", "limbs", field("stats") },
  { "pact", "KMM_Conductor", nil, "conductor", function(m)
      local W = call(m, "state"); local P = W and W.pact
      if type(P) ~= "table" then return {} end
      local n, act = P.n or {}, 0
      for _ in pairs(P.p or {}) do act = act + 1 end
      return { stats = { signed = n.signed, extended = n.extended, active = act, expired = n.expired, broken = n.broken, void = n.void, set = n.set, refused = n.refused } }
    end },
  { "stock", "KMM_Stock", "stock", "stock", st_of() },
  { "town", "KMM_Town", "town", "town", st_of() },
  { "rumors", "KMM_Rumors", "rumors", "rumors", field("vstat") },
  { "tempo", "KMM_Tempo", "tempo", "tempo", function(m) local s = call(m, "status"); return { stats = s and s.stats } end },
  { "diplo", "KMM_Diplo", "diplo", "diplo", function(m) return { stats = { talk = call(m, "stats"), duel = call(m, "duel_stats") } } end },
  { "gangfate", "KMM_GangFate", "gangfate", "gangfate", field("stats") },
  { "turf", "KMM_Conductor", nil, "conductor", function(m)
      local W = call(m, "state"); local T = W and W.turf
      if type(T) ~= "table" then return {} end
      local mk, war = 0, 0
      for _, r in pairs(T.m or {}) do mk = mk + 1; if type(r) == "table" and r.war then war = war + 1 end end
      return { stats = { markets = mk, wars = war } }
    end },
  { "drive", "KMM_Native", nil, "tempo", function(m)
      local s = type(m.drive_stats) == "function" and m.drive_stats() or nil
      if not s then return {} end
      return { tries = s.needy_seen, ok = s.biased, stats = s }
    end },
  { "routine", "KMM_Native", nil, "town", function(m)
      local s = type(m.routine_stats) == "function" and m.routine_stats() or nil
      if not s then return {} end
      return { tries = (s.bed_marked or 0) + (s.up_marked or 0), ok = (s.bed_biased or 0) + (s.up_biased or 0), stats = s }
    end },
  { "bridge_weak", "KMM_Bridge", "bridge", "bridge", st_of() },
  { "bridge_ripple", "KMM_Bridge", nil, "bridge", none },
}

local function num(v) if v == math.floor(v) then return string.format("%.0f", v) end return string.format("%.2f", v) end
local function flat(t)   -- "k=v" of the non zero numbers and true flags, one table level down; bounded
  local out = {}
  local function add(k, v)
    if type(v) == "number" and v == v and v ~= 0 then out[#out + 1] = clean(k, 40) .. "=" .. num(v)
    elseif v == true then out[#out + 1] = clean(k, 40) .. "=yes" end
  end
  for k, v in pairs(t) do
    if type(v) == "table" then for k2, v2 in pairs(v) do add(tostring(k) .. "." .. tostring(k2), v2) end else add(tostring(k), v) end
  end
  table.sort(out)
  while #out > (G.cfg.stat_max or 24) do table.remove(out) end
  return table.concat(out, " ")
end
local function whys(a, b)   -- causes of both counters, most frequent first
  local sum, list = {}, {}
  for _, t in ipairs({ a or {}, b or {} }) do
    for k, v in pairs(t) do if type(v) == "number" then local c = clean(k); sum[c] = (sum[c] or 0) + v end end
  end
  for k, v in pairs(sum) do list[#list + 1] = { k, v } end
  table.sort(list, function(x, y) if x[2] ~= y[2] then return x[2] > y[2] end return x[1] < y[1] end)
  local out = {}
  for i = 1, math.min(#list, G.cfg.why_show or 8) do out[i] = list[i][1] .. "=" .. num(list[i][2]) end
  return table.concat(out, "; ")
end
local function mod_body(e)   -- -> state, "tries T ok K | last .. | why .. | stats .."
  local m = rawget(_G, e[2])
  local mine = MS.m[e[1]] or {}
  local own, state = {}, "on"
  if G.off(e[4]) then state = "off by config" end
  if type(m) ~= "table" then
    state = "not loaded"
  else
    local ok, r = pcall(e[5], m)
    if ok and type(r) == "table" then own = r elseif not ok then state = state .. ", counters unread" end
  end
  local tries, done = own.tries or mine.tries, own.ok or mine.ok
  local parts = { "tries " .. (tries and num(tries) or "-") .. " ok " .. (done and num(done) or "-") }
  local last = own.last or mine.last
  if last then parts[#parts + 1] = "last " .. clean(last) end
  local w = whys(own.why, mine.why)
  if w ~= "" then parts[#parts + 1] = "why " .. w end
  if type(own.stats) == "table" then
    local s = flat(own.stats)
    parts[#parts + 1] = "stats " .. (s ~= "" and s or "all 0")
  end
  return state, table.concat(parts, " | "):sub(1, G.cfg.mod_len or 900)
end
-- one pass over the modules; reason = "timer" (with the load summary) | "save"; a line only for a module whose text changed
function G.mod_report(reason)
  pcall(function()
    local now = os.time()
    if reason == "save" and MS.t and now >= MS.t and now - MS.t < (G.cfg.mod_gap or 30) then return end
    local lines, same, sig = {}, {}, {}
    for _, e in ipairs(MODS) do
      local name = e[1]
      local ok, state, body = pcall(mod_body, e)
      if not ok then state, body = "counters unread", "tries - ok -" end
      local s = state .. " | " .. body
      if MS.sig[name] == s then same[#same + 1] = name
      else
        local run = e[3] and S[e[3]]
        lines[#lines + 1] = "mod " .. name .. ": " .. state .. (run and (", ticks " .. run.runs .. " skipped " .. run.skipped) or "") .. " | " .. body
        sig[name] = s
      end
    end
    if #same > 0 then lines[#lines + 1] = "mods unchanged (" .. tostring(reason) .. "): " .. table.concat(same, ", ") end
    if mwrite(lines) then
      MS.t = now
      for k, v in pairs(sig) do MS.sig[k] = v end
    end
  end)
end

-- HOOKBUS (2026-12-02, G2): one count-only bus for the engine notifications of docs/ideas/engine-capabilities.md A1-A7.
-- Handlers (worker threads for the events CallbacksReference marks "Worker threads: supported") only add 1 to a counter and set a flag:
-- no argument is read or kept (no handle crosses a load), no game change. The main thread drains the counters from G.run (at most once a
-- second, a day edge or a reset at once) and publishes ONE event per key to the Conductor bus (KMM_Conductor.emit, type "hook_<key>",
-- fields n = calls since the last drain, day edge "hook_day"). Subscribers: KMM_Conductor.subscribe("hook_day", fn) or "hook_*".
-- Not registered here: Item::_NV_notifyTheftFrom (KMM_Deeds counts it as w_theft), Building::_NV_hitByMeleeAttack (not in the reference),
-- overrides (getFencingSuccessChance, iBuyStolenGoods ...: they change an answer, so they are not count-only).
-- Log (debug.log, once per game day): "[KMM_Gov] hookbus day: name=n ..."; at load: "hookbus: registered N, skipped M (...)".
-- resetGame at once clears the snapshot cache (G.snapshot_reset) and the world epoch note; initialiseNewGameWorld is only counted.
G.cfg.hookbus = G.cfg.hookbus or {}
do
  local d = { enabled = true, drain_s = 1.0, off = { aid = true, doctor = true, steal_look = true, ap_remove = true, ap_leader = true, b_broken = true, occupant = true } }   -- hot hooks off until the day line shows the rest is cheap
  for k, v in pairs(d) do if G.cfg.hookbus[k] == nil then G.cfg.hookbus[k] = v end end
end
local HB = { n = {}, pend = {}, day = {}, tot = {}, reg = {}, bad = {}, dirty = false, urgent = false, last = 0, days = 0, drains = 0, emitted = 0, noemit = 0 }
G.hookbus = HB
local HB_LIST = {   -- key, event, worker-thread flag (CallbacksReference), area
  { "day", "GameWorld::dailyUpdates", false }, { "reset", "GameWorld::resetGame", false }, { "newgame", "GameWorld::initialiseNewGameWorld", false },
  { "prison", "Character::setPrisonMode", true }, { "slave", "Character::changeSlaveOwner", true }, { "chain", "Character::setChainedMode", false },
  { "pickup", "Character::pickupObject", true }, { "pickedup", "Character::getPickedUp", true },
  { "occupant", "UseableStuff::occupantHandleChangedEvent", false },
  { "ko", "MedicalSystem::knockout", true }, { "amputate", "MedicalSystem::amputate", true },
  { "aid", "MedicalSystem::applyFirstAid", true }, { "doctor", "MedicalSystem::applyDoctoring", true },
  { "plat_new", "Faction::createNewEmptyActivePlatoon", false }, { "plat_gone", "Faction::destroyPlatoon", false },
  { "plat_dead", "Platoon::declareDead", true }, { "plat_undead", "Platoon::undeclareDead", false }, { "plat_done", "Platoon::taskIsComplete", false },
  { "plat_end", "Platoon::_NV_notifyMissionEnded", true }, { "ap_remove", "ActivePlatoon::_NV_removeObject", false },
  { "ap_leader", "ActivePlatoon::setSquadLeader", false },
  { "camp_phase", "CampaignInstance::changePhase", false }, { "camp_win", "CampaignInstance::_NV_victoryEvent", false },
  { "camp_loss", "CampaignInstance::_NV_lossEvent", false }, { "camp_add", "CampaignInstance::_NV_addToCampaign", false },
  { "camp_start", "FactionWarMgr::triggerCampaign", false }, { "camp_end", "FactionWarMgr::endCampaign", false },
  { "b_built", "Building::_NV_notifyConstructionComplete", false }, { "b_owner", "Building::_NV_setFaction", false },
  { "b_broken", "Building::_NV_setBroken", false }, { "b_placed", "PreviewBuilding::_NV_placeFinalPreviewBuilding", false },
  { "research", "Research::completeResearch", false },
  { "steal_look", "Character::_NV_ImStealingDoYouNotice", false }, { "smuggle", "Character::_NV_smugglingTradeCheck", false },
}
local function hb_logf(msg)
  pcall(function()
    local fh = io.open(G.cfg.debug_log, "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Gov] ", msg, "\n"); fh:close() end
  end)
end
-- G3 TRACE DRAIN (docs/ideas/player-warband-actor.md, docs/modules/runtime/gov.md "Trace drain"): the plugin's read-only trace ring
-- (KMM_Native.trace_take, 512 events) is drained here, the only consumer: at most max_per_pass events at most once per drain_s on the
-- main thread while the world is not loading, and once on the load gate (events of the old world are dropped: their ids are stale).
-- Kind 1 (knockout: a = victim, b = attacker or 0, v = 1 melee / 2 ranged) younger than max_age_ms becomes the hook event trace_ko
-- (no journal, no save); KMM_Conductor ACTOR counts the ones by a player character. Other kinds never enter the ring (2.13.1: native counts them, trace_stats no_ring).
G.cfg.trace = G.cfg.trace or {}
local TRC = { taken = 0, ko = 0, old = 0, other = 0, dropped = 0, fail = 0, passes = 0, last = -1e9, day = {} }
G.trace = TRC
function G.trace_drain(discard)
  local cfg = G.cfg.trace
  if cfg.enabled == false then return 0 end
  local nat = rawget(_G, "KMM_Native")
  if not (nat and type(nat.trace_take) == "function") then return 0 end
  local cap = discard and 512 or (tonumber(cfg.max_per_pass) or 20)   -- a world reset drains the whole ring (512 slots), a normal pass at most max_per_pass
  local max_age = tonumber(cfg.max_age_ms) or 60000
  local KCm = rawget(_G, "KMM_Conductor")
  local n, D = 0, TRC.day
  TRC.passes = TRC.passes + 1
  while n < cap do
    local ok, e = pcall(nat.trace_take)
    if not ok then TRC.fail = TRC.fail + 1; break end
    if not TRC.first then TRC.first = os.clock() end   -- first successful read
    if type(e) ~= "table" then break end
    n = n + 1
    TRC.taken = TRC.taken + 1; D.taken = (D.taken or 0) + 1
    local k
    if discard then k = "dropped"
    elseif (tonumber(e.age_ms) or 0) > max_age then k = "old"
    elseif e.kind == 1 then
      k = "ko"
      if KCm and type(KCm.emit) == "function" then
        pcall(KCm.emit, { type = "trace_ko", hook = true, victim = e.a, attacker = e.b, ranged = e.v == 2 })   -- ptr: key (raw id numbers of the trace ring, never dereferenced)
      end
    else k = "other" end
    TRC[k] = TRC[k] + 1; D[k] = (D[k] or 0) + 1
  end
  -- native crash lock (kmm_native 2.13.1): removed after the first successful read and 120 s of play
  if TRC.first and not TRC.lock_done and os.clock() - TRC.first >= 120 then
    TRC.lock_done = true
    pcall(os.remove, KMM_ROOT("C:/KenshiModMap/state/probe_native_traces.lock"))
  end
  return n
end
function G.trace_tick()
  local now = os.clock()
  if now >= TRC.last and now - TRC.last < (tonumber(G.cfg.trace.drain_s) or 1.0) then return end
  TRC.last = now
  if G.busy() then return end
  G.trace_drain(false)
end
local function trace_day_line()
  local D = TRC.day
  if (D.taken or 0) > 0 then
    hb_logf(string.format("trace drain day: taken %d ko %d old %d other %d dropped %d (total ko %d, fail %d)",
      D.taken or 0, D.ko or 0, D.old or 0, D.other or 0, D.dropped or 0, TRC.ko, TRC.fail))
  end
  TRC.day = {}
end
local function hb_count(k)   -- the whole handler body: a number and two flags (worker threads: no table is grown here)
  HB.pend[k] = (HB.pend[k] or 0) + 1
  HB.dirty = true
  if k == "day" or k == "reset" then HB.urgent = true end
end
function G.hookbus_register()
  if HB.registered then return HB end
  HB.registered = true
  local cfg = G.cfg.hookbus
  local E = rawget(_G, "Events")
  if not (cfg.enabled and E and E.on) then HB.skipped_all = true; return HB end
  local skipped = {}
  for _, e in ipairs(HB_LIST) do
    local k, ev, wt = e[1], e[2], e[3]
    if cfg.off[k] then skipped[#skipped + 1] = k .. "(cfg)"
    else
      local ok, err
      if wt then ok, err = pcall(E.on, ev, function() hb_count(k) end, { workerThread = true })
      else ok, err = pcall(E.on, ev, function() hb_count(k) end) end   -- main: the reference does not mark it for worker threads
      if ok then HB.reg[#HB.reg + 1] = k else HB.bad[k] = tostring(err):sub(1, 80); skipped[#skipped + 1] = k .. "(fail)" end
    end
  end
  hb_logf(string.format("hookbus: registered %d, skipped %d%s", #HB.reg, #skipped, #skipped > 0 and (" (" .. table.concat(skipped, ", ") .. ")") or ""))
  return HB
end
local function hb_day_line()
  local parts = {}
  for _, e in ipairs(HB_LIST) do
    local v = HB.day[e[1]]
    if v and v > 0 and e[1] ~= "day" then parts[#parts + 1] = e[1] .. "=" .. v end
  end
  HB.days = HB.days + 1
  trace_day_line()
  hb_logf("hookbus day: " .. (#parts > 0 and table.concat(parts, " ") or "quiet") .. " (days " .. HB.days .. ")")
  HB.day = {}
end
local function hb_drain()
  local cfg = G.cfg.hookbus
  local now = os.clock()
  if not HB.urgent and now - HB.last < (cfg.drain_s or 1.0) then return end
  HB.last = now
  HB.urgent = false
  HB.dirty = false
  HB.drains = HB.drains + 1
  local take, any = {}, false
  for k, v in pairs(HB.pend) do if v > 0 then take[k] = v; any = true end end
  if not any then return end
  for k, v in pairs(take) do HB.pend[k] = HB.pend[k] - v end
  if HB.pend.day and HB.pend.day > 0 then HB.dirty = true end   -- a day edge raised between the copy and now stays for the next drain
  if take.reset then pcall(G.snapshot_reset) end   -- A1: cached handles of the snapshot die with the world
  local KCm = rawget(_G, "KMM_Conductor")
  for _, e in ipairs(HB_LIST) do
    local k = e[1]
    local v = take[k]
    if v then
      HB.n[k] = (HB.n[k] or 0) + v; HB.tot[k] = HB.n[k]; HB.day[k] = (HB.day[k] or 0) + v
      local ok = KCm and type(KCm.emit) == "function" and pcall(KCm.emit, { type = "hook_" .. k, n = v, hook = true })
      if ok then HB.emitted = HB.emitted + 1 else HB.noemit = HB.noemit + 1 end
    end
  end
  if take.day then hb_day_line() end
end
function G.hookbus_stats() return { registered = #HB.reg, n = HB.n, pend = HB.pend, drains = HB.drains, emitted = HB.emitted, noemit = HB.noemit, bad = HB.bad, days = HB.days } end
G._hb_drain = hb_drain   -- offline test only
pcall(G.hookbus_register)

rawset(_G, "KMM_Gov", G)
