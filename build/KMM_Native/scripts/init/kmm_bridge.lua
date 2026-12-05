-- KMM_Bridge (course 19.11, R-bridge): reserved KMM world states answered from the live core.
-- Data (rules/living.json, row bridge; generated scripts/kmm_bridge_data.lua) holds WORLD_EVENT_STATE records that vanilla
-- never finds true; this script turns them on through the KMM_Native ws_set hook from what the engine reports right now:
--   weak    a gang whose dead platoons reach ratio of all its platoons (KMM_Native.getFactionForce, read only) is weak:
--           its homeless squads stop spawning and marauders take its biomes (both by data, gated by the state).
--   ripple  the player harms a big faction (engine callback FactionRelations::affectRelations): its allies get the same
--           engine call with a smaller multiplier (a delta, never an absolute relation). The callback only queues the
--           ripple; the next tick calls the engine (never from inside its own notification), the first call under the
--           shared crash lock KMM_Gov.probe_call("ripple_affect"). The log keeps the relation before and after.
--   help    a deed that raises a big faction with anyone (a help event, or points: a hand-in, a reward) lowers the sworn enemies
--           of that faction toward the doer by a small share of the rise (relation of the faction toward the doer is read in
--           the callback and again at the tick; help events also need a blow record). The doer is anyone the engine reports,
--           the player or not. The call is the ripple's own affectRelations(doer, event, mult); whatever it did is measured and
--           corrected by setRelation, and caps (per deed, per pair, a floor) keep a relation from running to the bottom.
-- Nothing is stored in the save; overrides live in the plugin's memory and are recomputed after every load.
-- Self-check on the first tick of a world: "ws bridge ok" (probe state set and read back) or "ws bridge fail" (then the
-- bridge stays silent and every state keeps its vanilla answer).
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Bridge] "
local B = { ok = nil, gen = 0, checked = -1, t_weak = -1e9,   -- times: os.time() (wall seconds), not os.clock() (CPU time)
            weak = {}, cool = {}, busy = false, q = {},
            stats = { weak_on = 0, weak_off = 0, ripple = 0, ripple_fail = 0, help = 0, help_fix = 0 },
            hcool = {}, hdrop = {} }
local D = nil

local function dlog(msg)   -- KenshiLua.log and logs/debug.log
  msg = TAG .. tostring(msg)
  if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end
  local ok, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/debug.log"), "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", msg, "\n"); f:close() end
end

local function load_data()
  local ok, d = pcall(require, "kmm_bridge_data")
  if ok and type(d) == "table" then return d end
  for _, p in ipairs({ "C:/Program Files (x86)/Steam/steamapps/common/Kenshi/mods/KMM_Native/scripts/kmm_bridge_data.lua",
                       KMM_ROOT("C:/KenshiModMap/build/KMM_Native/scripts/kmm_bridge_data.lua") }) do
    local f = loadfile(p)
    if f then local ok2, d2 = pcall(f); if ok2 and type(d2) == "table" then return d2 end end
  end
  return nil
end

local function N() local n = rawget(_G, "KMM_Native"); if type(n) == "table" then return n end end

local function self_check()
  local n = N()
  local ok, res = pcall(function()
    if not (n and n.available) then return "native module or hook missing" end
    if not n.is_own_ws(D.probe) then return "probe sid refused" end
    if not n.ws_set(D.probe, true) then return "ws_set refused" end
    if n.ws_get(D.probe) ~= true then return "probe not read back" end
    return true
  end)
  if ok and res == true then
    B.ok = true
    dlog("ws bridge ok (probe " .. tostring(D.probe) .. ")")
    -- the force read is a native read of engine fields: trusted only if it sees the player's own squads
    local okf, ff = pcall(n.getFactionForce, D.player_faction)
    B.force_ok = okf and type(ff) == "table" and (tonumber(ff.squads) or 0) >= 1
    dlog(B.force_ok and string.format("bridge force read ok (player platoons %d, chars %d)", ff.squads, ff.chars or 0)
        or "bridge force read fail: weak states stay vanilla")
  else
    B.ok = false
    dlog("ws bridge fail: " .. tostring(ok and res or res))
  end
end

local function gov(fn, name, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn](name, ...) end end   -- R1: module summary

local function weak_step()
  local P = D.weak_params or {}
  gov("tried", "bridge_weak")
  if not (P.enabled and B.force_ok) then gov("why", "bridge_weak", P.enabled and "faction force read not proven" or "off by data"); return end
  local n = N()
  local changed = false
  for fid, w in pairs(D.weak or {}) do
    local okf, ff = pcall(n.getFactionForce, fid)
    if not (okf and type(ff) == "table") then gov("why", "bridge_weak", "faction force unread") end
    if okf and type(ff) == "table" then
      local alive, dead = tonumber(ff.squads) or 0, tonumber(ff.dead_squads) or 0
      local total = alive + dead
      local is_weak = total >= (P.min_total or 4) and dead >= (P.ratio or 0.5) * total
      if B.weak[fid] ~= is_weak then
        local oks, set = pcall(n.ws_set, w.ws, is_weak)
        if oks and set then
          if B.weak[fid] ~= nil or is_weak then
            dlog(string.format("bridge weak %s = %s (platoons alive %d, dead %d)", w.name, tostring(is_weak), alive, dead))
          end
          B.weak[fid] = is_weak
          changed = true; gov("did", "bridge_weak")
          if is_weak then B.stats.weak_on = B.stats.weak_on + 1 else B.stats.weak_off = B.stats.weak_off + 1 end
        else changed = true; gov("why", "bridge_weak", "plugin refused the state") end
      end
    end
  end
  if not changed then gov("why", "bridge_weak", "no faction changed its weak state") end
end

local function fid_of(f)
  if not f then return nil end
  local gd = f:getData() or f.data
  return gd and gd.stringID
end

function B.world()   -- the bridge's load counter plus the Gov load-gate epoch
  local G = rawget(_G, "KMM_Gov")
  local ok, ep = pcall(function() return G and G.epoch and G.epoch() end)
  return tostring(B.gen) .. "/" .. tostring(ok and ep or "-")
end

local function on_rel(rels, other, et, mult)
  local R = D and D.ripple
  if not (B.ok and R and R.enabled) or B.busy then return end
  local harm = false
  for _, e in ipairs(R.harm_events or {}) do if e == et then harm = true; break end end
  if not harm then return end
  local okb, me = pcall(function() return rels.me end)
  if not okb or not me then return end
  local victim, actor = fid_of(me), fid_of(other)
  if actor ~= D.player_faction or not (victim and R.factions[victim]) then return end
  -- the same event also fires for the amount overload (et = points, not a FactionEvent): ripple only after a real hit
  local DD = rawget(_G, "KMM_Deeds")
  gov("tried", "bridge_ripple")
  if not (DD and DD.fought and DD.fought(actor, victim, os.clock() - (R.hit_s or 120))) then gov("why", "bridge_ripple", "no recent blow behind the event"); return end
  local now = os.time()
  if (B.cool[victim] or -1e9) + (R.cooldown_s or 20) > now then gov("why", "bridge_ripple", "cooldown"); return end
  if #B.q >= 8 then gov("why", "bridge_ripple", "queue full"); return end
  B.cool[victim] = now
  -- the allies' relation to the actor now (e.pre, as help does): the engine's own witness hit comes after this read, so the tick can count it
  local pre
  pcall(function()
    local fm = getGameWorld().factionMgr
    local vf, af2 = fm:getFactionByStringID(victim), fm:getFactionByStringID(actor)
    if not (vf and af2) then return end
    pre = {}
    for afid in pairs(R.factions) do
      if afid ~= victim then
        local af = fm:getFactionByStringID(afid)
        if af and vf.relations:getFactionRelation(af) >= (R.ally_min or 50) then pre[afid] = tonumber(af.relations:getFactionRelation(af2)) end
      end
    end
  end)
  B.q[#B.q + 1] = { victim = victim, actor = actor, et = et, mult = tonumber(mult) or 1, pre = pre, world = B.world() }   -- ptr: key (victim and actor are faction string ids)
end

local function help_event(H, et)   -- "event" (a help FactionEvent id), "points" (not 0..6/12: harm ids, an id cannot be told from points there) or false
  local n = tonumber(et)
  if not n or n <= 0 then return false end
  for _, e in ipairs(H.help_events or {}) do if e == n then return "event" end end
  for _, e in ipairs((D.ripple.harm_events) or {}) do if e == n then return false end end
  return "points"
end
local function on_help(rels, other, et, mult)
  local R = D and D.ripple
  local H = R and R.help
  if not (B.ok and H and H.enabled) or B.busy then return end
  local kind = help_event(H, et)
  if not kind then return end
  local okb, me = pcall(function() return rels.me end)
  if not okb or not me then return end
  local power, actor = fid_of(me), fid_of(other)
  if not (power and actor and power ~= actor and R.factions[power]) then return end
  if actor ~= D.player_faction then return end   -- the ripple is for the player's deeds only: relations between NPC factions are the conductor's model
  gov("tried", "bridge_help")
  local now = os.time()
  local pair = power .. ">" .. actor
  if (B.hcool[pair] or -1e9) + (H.cooldown_s or 300) > now then gov("why", "bridge_help", "cooldown"); return end
  if #B.q >= 8 then gov("why", "bridge_help", "queue full"); return end
  local backed = false
  if kind == "event" then
    local DD = rawget(_G, "KMM_Deeds")
    local c = os.clock()
    backed = DD and DD.fought and (DD.fought(actor, nil, c - (H.hit_s or 120)) or DD.fought(nil, power, c - (H.late_s or 600))) or false
  end
  -- the relation now: if the engine tells us before it applies the change the tick sees the rise; first read under the crash lock
  local pre
  local G = rawget(_G, "KMM_Gov")
  local fn = function() return rels:getFactionRelation(other) end
  if type(G) == "table" and type(G.probe_call) == "function" then
    local ran, ok, v = G.probe_call("help_rel_read", function() return pcall(fn) end)
    if ran == true and ok == true then pre = tonumber(v) end
  else
    local ok, v = pcall(fn); if ok then pre = tonumber(v) end
  end
  B.hcool[pair] = now
  B.q[#B.q + 1] = { kind = "help", victim = power, actor = actor, et = et, mult = tonumber(mult) or 1, pre = pre, backed = backed and true or false,   -- ptr: key (power and actor are faction string ids)
                    by = kind, world = B.world() }
end

-- the per-pair drop cap lives in the saved conductor state (ext.bridge_hdrop, one window of cap_days game days), so a reload cannot
-- reset it; no conductor state yet -> the memory table of this session
local function hdrop_tab(H)
  local C = rawget(_G, "KMM_Conductor")
  local ok, W = pcall(function() return C and C.state and C.state() end)
  if ok and type(W) == "table" then
    W.ext = type(W.ext) == "table" and W.ext or {}
    local w = math.floor((tonumber(W.last_day) or 0) / math.max(1, tonumber(H.cap_days) or 3))
    local t = W.ext.bridge_hdrop
    if type(t) ~= "table" or t.w ~= w or type(t.p) ~= "table" then t = { w = w, p = {} }; W.ext.bridge_hdrop = t end
    return t.p
  end
  return B.hdrop
end

local function guarded_call(fn)   -- (ran, error): the first call of the session under the shared crash lock when KMM_Gov is there
  local G = rawget(_G, "KMM_Gov")
  if type(G) == "table" and type(G.probe_call) == "function" then return G.probe_call("ripple_affect", fn) end
  return pcall(fn)
end

-- one queued help deed: the sworn enemies of the helped power turn a little colder toward the doer
local function help_step(e)
  local R = D and D.ripple
  local H = R and R.help
  if not (H and H.enabled) then return end
  local fm = getGameWorld().factionMgr
  local P, A = fm:getFactionByStringID(e.victim), fm:getFactionByStringID(e.actor)
  if not (P and A) then gov("why", "bridge_help", "faction object missing"); return end
  local cur = tonumber(P.relations:getFactionRelation(A))
  local rise = (cur and e.pre) and (cur - e.pre) or 0
  local how = "seen"
  if rise < (H.min_rise or 1) then
    if e.backed then rise, how = H.nominal or 3, "nominal (help event with a blow record, no rise seen)"
    else gov("why", "bridge_help", "no rise in the relation of the helped power (" .. tostring(e.pre) .. " -> " .. tostring(cur) .. ")"); return end
  end
  local drop = math.min(H.cap_deed or 4, math.max(H.min_drop or 1, rise * (H.share or 0.25)))
  local told = false
  local hd = hdrop_tab(H)
  for efid, ename in pairs(R.factions) do
    if efid ~= e.victim and efid ~= e.actor then
      local E = fm:getFactionByStringID(efid)
      local pe = E and tonumber(P.relations:getFactionRelation(E))
      if pe and pe <= (H.enemy_max or -50) then
        local pair = efid .. ">" .. e.actor
        local before = tonumber(E.relations:getFactionRelation(A))
        local left = (H.cap_pair or 12) - (hd[pair] or 0)
        local room = before and (before - (H.floor or -75)) or 0
        local want = math.min(drop, left, room)
        if before and want >= 0.5 then
          -- the drop is written once by setRelation (no event-0 affectRelations: its size and side were not trusted); the result is read back
          local KCo = rawget(_G, "KMM_C_INT")   -- C8: one write path (Conductor Sync); the direct call stays only when it is absent or declines
          local viaK = false
          if type(KCo) == "table" and type(KCo.rel_delta) == "function" then
            local okk, took = pcall(KCo.rel_delta, efid, e.actor, -want, "bridge_help", true)
            viaK = okk and took == true
          end
          if not viaK then
            local ran, why = guarded_call(function() E.relations:setRelation(A, before - want) end)
            if not ran then error(tostring(why), 0) end
          end
          local after = tonumber(E.relations:getFactionRelation(A))
          local fixed = (after and after < before) and "" or " -> setRelation had no effect"
          hd[pair] = (hd[pair] or 0) + math.max(0, before - (after or before))
          B.stats.help = B.stats.help + 1
          told = true; gov("did", "bridge_help")
          dlog(string.format("bridge help: %s turns colder to %s for helping %s (rise %s %s, drop cap %s): setRelation, relation %s -> %s%s",
               ename, tostring(e.actor), R.factions[e.victim] or e.victim, tostring(rise), how, tostring(want),
               tostring(before), tostring(after), fixed))
        end
      end
    end
  end
  if not told then gov("why", "bridge_help", "no sworn enemy to cool (none, at the floor or at the cap)") end
end

local function ripple_step()
  local R = D and D.ripple
  local e = table.remove(B.q, 1)
  if not (e and R and R.enabled) or e.world ~= B.world() then return end
  if e.kind == "help" then
    B.busy = true   -- our own engine calls come back through the callbacks
    local okh, errh = pcall(help_step, e)
    B.busy = false
    if not okh then
      B.stats.ripple_fail = B.stats.ripple_fail + 1
      if R.help then R.help.enabled = false end
      B.q = {}
      dlog((tostring(errh) == "off" and "bridge help off: crash lock of an earlier session" or ("bridge help fail, help off for this session: " .. tostring(errh))))
    end
    return
  end
  B.busy = true   -- our own engine calls come back through this callback
  local ok, err = pcall(function()
    local fm = getGameWorld().factionMgr
    local vf, actor = fm:getFactionByStringID(e.victim), fm:getFactionByStringID(e.actor)
    if not (vf and actor) then gov("why", "bridge_ripple", "faction object missing"); return end
    local told = false
    for afid, aname in pairs(R.factions) do
      if afid ~= e.victim then
        local af = fm:getFactionByStringID(afid)
        if af and vf.relations:getFactionRelation(af) >= (R.ally_min or 50) then
          local before = af.relations:getFactionRelation(actor)
          -- one window per pair: the first ripple notes the relation, every later drop (the engine's own witness hit, an earlier ripple) counts
          -- against cap_pair; an ally already cut that far by the engine is not hit again
          local rd = hdrop_tab(R.help or R)
          local rk = "r:" .. afid .. ">" .. e.actor
          local start = tonumber(rd[rk])
          local pre0 = e.pre and tonumber(e.pre[afid])
          if not start then start = pre0 or tonumber(before); rd[rk] = start end
          local spent = (start and tonumber(before)) and (start - before) or 0
          local cap = R.cap_pair or 12
          local rmult = e.mult * (R.mult or 0.5)
          -- one ripple is about the engine's own hit times the ripple share: scale it down so the pair does not pass the cap
          local est = (pre0 and tonumber(before)) and (pre0 - before) * (R.mult or 0.5) or 0
          if est > 0 and spent + est > cap and spent < cap then rmult = rmult * (cap - spent) / est; B.stats.ripple_clamped = (B.stats.ripple_clamped or 0) + 1 end
          if spent >= cap then
            B.stats.ripple_capped = (B.stats.ripple_capped or 0) + 1
            gov("why", "bridge_ripple", "ally already cut by the engine and earlier ripples (cap_pair)")
          else
          local KCo = rawget(_G, "KMM_C_INT")   -- C8: the engine's own formula, its measured result is absorbed by Sync (no rs.vneg)
          local viaK = false
          if type(KCo) == "table" and type(KCo.rel_delta) == "function" then
            local okk, took, _, kerr = pcall(KCo.rel_delta, afid, e.actor, 0, "bridge_ripple", true, function() af.relations:affectRelations(actor, e.et, rmult) end)
            if okk and took == true then viaK = true
            elseif okk and kerr then error(tostring(kerr), 0) end
          end
          if not viaK then
            local ran, why = guarded_call(function() af.relations:affectRelations(actor, e.et, rmult) end)
            if not ran then error(tostring(why), 0) end
          end
          B.stats.ripple = B.stats.ripple + 1
          told = true; gov("did", "bridge_ripple")
          dlog(string.format("bridge ripple: %s heard of the attack on %s (event %s, mult %s, relation %s -> %s)", aname, R.factions[e.victim],
               tostring(e.et), tostring(rmult), tostring(before), tostring(af.relations:getFactionRelation(actor))))
          end
        end
      end
    end
    if not told then gov("why", "bridge_ripple", "no ally close enough to the victim") end
  end)
  B.busy = false
  if not ok then
    B.stats.ripple_fail = B.stats.ripple_fail + 1
    R.enabled = false
    B.q = {}
    dlog((tostring(err) == "off" and "bridge ripple off: crash lock of an earlier session" or ("bridge ripple fail, ripple off for this session: " .. tostring(err))))
  end
end

local function tick()
  if not D then D = load_data(); if not D then return end end
  if B.checked ~= B.gen then B.checked = B.gen; self_check() end
  if not B.ok then return end
  ripple_step()   -- one queued ripple per tick
  local now = os.time()
  if now - B.t_weak >= ((D.weak_params or {}).period_s or 30) then B.t_weak = now; weak_step() end
end

local function gated(fn)
  return function(...)
    local G = rawget(_G, "KMM_Gov")
    if G and G.busy and G.busy() then return end   -- LOAD GATE: vanilla while loading
    if G and G.run then return G.run("bridge", fn, ...) end
    return fn(...)
  end
end

if Events and Events.on then
  pcall(Events.on, "GameWorld::charsUpdate", gated(function() local ok, e = pcall(tick); if not ok then B.ok = false; dlog("bridge tick error, bridge off: " .. tostring(e)) end end))
  pcall(Events.on, "FactionRelations::affectRelations", function(rels, other, et, mult)
    local G = rawget(_G, "KMM_Gov")
    if G and G.busy and G.busy() then return end
    if G and G.off and G.off("bridge") then return end
    local ok, e = pcall(on_rel, rels, other, et, mult)
    if not ok then B.busy = false; dlog("bridge ripple error: " .. tostring(e)) end
    local okh, eh = pcall(on_help, rels, other, et, mult)
    if not okh then dlog("bridge help error: " .. tostring(eh)) end
  end)
  local function world_loaded()   -- a loaded world: check again, recompute every state
    B.gen = B.gen + 1; B.weak = {}; B.cool = {}; B.hcool = {}; B.hdrop = {}; B.q = {}; B.t_weak = -1e9
  end
  pcall(Events.on, "PlayerInterface::loadFromSerialise", function()
    world_loaded(); pcall(function() rawget(_G, "KMM_Gov").world_loaded_by_event("bridge") end)
  end)
  local WLs = rawget(_G, "KMM_WorldLoaded") or { subs = {}, ev = {}, n = 0 }; rawset(_G, "KMM_WorldLoaded", WLs)   -- R1: KMM_Gov calls the list once per world epoch
  WLs.subs[#WLs.subs + 1] = { name = "bridge", fn = world_loaded }
end

rawset(_G, "KMM_Bridge", { stats = function() return B.stats end, ok = function() return B.ok end, weak = function() return B.weak end,
                           busy = function() return B.busy == true end,   -- T-010 (7): true while the ripple makes its own affectRelations calls (KMM_Deeds skips them)
                           _tick = tick, _on_rel = on_rel, _on_help = on_help, _set_data = function(d) D = d end })
