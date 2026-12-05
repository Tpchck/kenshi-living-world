-- KMM_Herds: far-world ecology. Herds migrate over 4 points per cycle of ~30 game days; predators follow them with a delay, hunters later still.
-- The far world lives in KMM_Conductor.state().ext.herds (~1-2 KB, old saves create it lazily). Visible to the player:
--   * near the route: herd / straggling predators / hunters materialize through KMM_Traces.request (limit <= 3 live groups, cooldowns);
--   * the model alone tells nothing and moves no price (wave C row 5, K3): its days are only counted (stats.silent);
--   * herd_move / herd_pred / herd_hunt (cat = kind) go out when Traces has spawned that group as a persistent platoon (on_spawn),
--     with the platoon key in ev.squad, so each journal line pairs with a squad in the save;
--   * food/lux shelves of a town rise (meat and hides cheaper, herd_glut) only when such a herd or hunter group is still in the
--     persistent registry of Traces as the model route reaches the waypoint it walked to (e.bands); lost or released before: silent.
-- Data: herds.json (tools/conductor/gen_herds.py). All under pcall; an error switches the module off until restart, one line in logs/herds.log.
-- Limit: Traces.request aims at a TOWN (to_fid = faction owning the nearest town), not at an arbitrary point; ruin points / neutral holdings
-- have no target, so the herd simply appears from the right side (from_x/from_z) and follows its own patrol AI.
-- Herds and hunters are our own spawn: vanilla biome spawns have no migration route.
-- T-003 (pillar P2, outside the walls is dangerous for everyone; returned from a4f55e1^): every squad the module brings is persistent
-- (KMM_Traces.request persist=true) and runs vanilla AI: the herd keeps its template package and no longer aims at the player; hunters
-- follow with theirs. Predators follow the herd again, without smell (addSmell is forbidden): a pack of the herd's predator species goes
-- after the weakest loaded NPC squad near the trail (KMM_Traces.prey: at most pred_prey_n standing or half down; the player's squad is
-- never the prey here) with the vanilla package "Assault target squad"; no weak squad near the trail -> no pack. Data herds.json is a
-- build stage (tools/conductor/gen_herds.py). Switch: runtime_off "herds". Log: logs/herds.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local LOG = KMM_ROOT("C:/KenshiModMap/logs/herds.log")
local DATA = KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/herds.json")

local H = { disabled = false, D = nil, last = -1e9, stats = { days = 0, ev = 0, glut = 0, req = 0, pred = 0, no_prey = 0, silent = 0, shown = 0 },
            towns = nil, towns_day = nil }

local function log(msg)
  pcall(function() local f = io.open(LOG, "a"); if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Herds] ", tostring(msg), "\n"); f:close() end end)
end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_Herds.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
-- Permanent only when the engine has no API (noapi) or the crash guard fired (crash). Without Gov: old behaviour (until restart).
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function h_up(k) local g = HG(); if not g then return true end; local ok, r = pcall(g.h_up, k); return (not ok) or r ~= false end
local function h_ok(k) local g = HG(); if g then pcall(g.h_ok, k) end end
local function h_off(k, why, kind) local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, k, why, kind) end end
-- refusal: t[f] = true; registry pause -> t[f .. "_p"] = key, returns seconds; without Gov -> nil (until restart)
local function down(t, f, key, err)
  t[f] = true
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, key, err); if ok then p = r end end
  if type(p) == "number" then t[f .. "_p"] = key; return p end
  t[f .. "_p"] = nil
  return nil
end
-- true = off now; pause expired -> flag cleared (one attempt)
local function live(t, f)
  if not t[f] then return false end
  local key = t[f .. "_p"]
  if key and h_up(key) then t[f], t[f .. "_p"] = false, nil; return false end
  return true
end
local function forever(t, f, key, why, kind) t[f], t[f .. "_p"] = true, nil; h_off(key, why, kind) end
local function why_p(p) return p and ("failed, retry in " .. p .. " s") or "disabled until restart" end
local function fail(where, err)
  local p = down(H, "disabled", "KMM_Herds.module", err)
  log((p and ("failed, retry in " .. p .. " s") or "disabled until restart") .. " (" .. where .. "): " .. tostring(err))
end

H.P_DEF = { cycle_days = 30, stay = 0.4, pred_delay = 4, hunt_delay = 9, near_r = 45000, max_live = 3, live_days = 1.0, cooldown_days = 3.0,
            global_cd_days = 0.5, tick_sec = 25, aim_town = true, herd_size = { 8, 14 }, hunter_size = 4, max_events_day = 3, max_bands = 8,
            pred_size = { 3, 6 }, pred_prey_r = 9000, pred_prey_n = 2,   -- T-003: a pack follows the herd's trail to a weak NPC squad
            glut = { herd = { food = 0.08, lux = 0.03 }, hunt = { food = 0.2, lux = 0.1 }, cap = 1.6, range = 35000 } }

H.load = function()
  if H.D then return H.D end
  local C = rawget(_G, "KMM_Conductor")
  if not (C and C.read_json and C.state) then return nil end
  local d = C.read_json("herds.json", DATA)
  if type(d) ~= "table" or type(d.herds) ~= "table" or type(d.species) ~= "table" then error("herds.json missing/invalid") end
  local P = {}
  for k, v in pairs(H.P_DEF) do P[k] = v end
  for k, v in pairs(d.params or {}) do if type(v) ~= "string" then P[k] = v end end
  if type(P.glut) ~= "table" or not P.glut.herd then P.glut = H.P_DEF.glut end
  d.P = P
  local ns = 0; for _ in pairs(d.species) do ns = ns + 1 end
  log(string.format("data: %d herds, %d species, %d hunter factions", #d.herds, ns, type(d.hunters) == "table" and #d.hunters or 0))
  H.D = d
  return d
end

H.slot = function()
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state and C.state()
  if not S then return nil end
  S.ext = S.ext or {}
  local e = S.ext.herds
  if type(e) ~= "table" then e = { v = 1, h = {}, live = {}, gcd = -1e9, evd = -1, evn = 0 }; S.ext.herds = e end
  e.h = e.h or {}; e.live = e.live or {}; e.bands = e.bands or {}
  return e
end

---------------------------------------------------------------------------------------------- route geometry
-- absolute segment number a and fraction f: stands at point a%N until fraction stay, then walks to the next one
H.seg = function(h, day)
  local P, N = H.D.P, #h.route
  local t = (day + (h.off or 0)) / P.cycle_days * N
  local a = math.floor(t)
  return a, t - a
end
H.pos = function(h, day)
  local P, N = H.D.P, #h.route
  local a, f = H.seg(h, day)
  local w0 = h.route[(a % N) + 1]
  if f < P.stay then return w0.x, w0.z, w0, w0 end
  local w1 = h.route[((a + 1) % N) + 1]
  local g = (f - P.stay) / (1 - P.stay)
  return w0.x + (w1.x - w0.x) * g, w0.z + (w1.z - w0.z) * g, w0, w1
end
-- a place name inside a sentence; an unreadable or empty one reads as "a town"
local function place(n) local ok, c = pcall(function() return rawget(_G, "KMM_Conductor").clean_name(n) end); return ok and c or "a town" end

local function dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end

H.town_list = function(day)
  local C = rawget(_G, "KMM_Conductor")
  local dk = math.floor(day)
  if H.towns_day ~= dk or not H.towns then H.towns = C.towns() or {}; H.towns_day = dk end
  return H.towns
end
H.nearest_town = function(x, z, day, only_stock)
  local best, bd
  for _, t in ipairs(H.town_list(day)) do
    if t.x and t.z and (not only_stock or t.lv) then
      local d = dist(x, z, t.x, t.z)
      if not bd or d < bd then best, bd = t, d end
    end
  end
  return best, bd
end

---------------------------------------------------------------------------------------------- events and consequences
H.gov = function(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("herds", ...) end end   -- R1: module summary
H.emit = function(e, typ, cat, x, z, day, text, squad)
  local C = rawget(_G, "KMM_Conductor")
  local dk = math.floor(day)
  if e.evd ~= dk then e.evd, e.evn = dk, 0 end
  if e.evn >= H.D.P.max_events_day then return end
  e.evn = e.evn + 1
  local t = H.nearest_town(x, z, day)
  C.emit({ type = typ, cat = cat, town_sid = t and t.sid, town_name = t and t.name, text = text, squad = squad })
  if squad then log(string.format("news %s squad %s: %s", typ, tostring(squad), text)) end
  H.stats.ev = H.stats.ev + 1
end

H.glut = function(x, z, day, kind)   -- meat and hides at the nearest town with a store; through shelf lv the price is computed by Conductor.price_mult_town
  local C = rawget(_G, "KMM_Conductor")
  local G = H.D.P.glut
  local t, d = H.nearest_town(x, z, day, true)
  if not t or d > G.range then return nil end
  local stock = C.stock_state and C.stock_state()
  local s = stock and stock.towns and stock.towns[t.sid]
  if not (s and s.q and s.tn) then return nil end
  local sh = G[kind] or G.herd
  s.lv = s.lv or {}
  for cat, share in pairs(sh) do
    local tn = s.tn[cat]
    if tn and tn > 0 and s.q[cat] then
      local top = G.cap * tn
      if s.q[cat] < top then   -- C1: the write goes through KMM_Stock (its cap, its level refresh)
        local K = rawget(_G, "KMM_Stock")
        if type(K) == "table" and type(K.add) == "function" then pcall(K.add, t.sid, cat, math.min(top - s.q[cat], share * tn)) end
      end
    end
  end
  H.stats.glut = H.stats.glut + 1
  return t
end

-- the model day: only the route marks move. What the route does with no squad behind it is not news (counted in stats.silent)
H.daily = function(day)
  local e = H.slot()
  if not e then return end
  local D = H.D
  local P = D.P
  e.day = math.floor(day)
  H.stats.days = H.stats.days + 1
  local function mark(st, key, a, fresh)
    if st[key] == a then return end
    if not fresh and st[key] ~= nil then H.stats.silent = H.stats.silent + 1 end
    st[key] = a
  end
  for _, h in ipairs(D.herds) do
    if D.species[h.species] then
      local st = e.h[h.id]
      local fresh = (st == nil)
      if fresh then st = {}; e.h[h.id] = st end
      local a, f = H.seg(h, day)
      mark(st, f >= P.stay and "dep" or "arr", a, fresh)
      if h.pred and D.species[h.pred] then
        local pa, pf = H.seg(h, day - P.pred_delay)
        if pf >= P.stay then mark(st, "pdep", pa, fresh) end
      end
      if D.hunters and #D.hunters > 0 then
        local ha, hf = H.seg(h, day - P.hunt_delay)
        mark(st, hf >= P.stay and "hdep" or "harr", ha, fresh)
      end
    end
  end
  H.settle(e, day)
    -- clear live groups by age
  local keep = {}
  for _, l in ipairs(e.live) do if l.d > day then keep[#keep + 1] = l end end
  e.live = keep
end

---------------------------------------------------------------------------------------------- real groups: news and glut
local function lag_of(role) local P = H.D.P; return role == "pred" and P.pred_delay or (role == "hunt" and P.hunt_delay or 0) end
local function alive(k)
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.persistent) then return false end
  local ok, v = pcall(T.persistent, k)
  return ok and v == true
end
-- a herd or hunter platoon on its way to a waypoint: the route reached it and the platoon is still in the registry -> glut and its
-- line; gone from the registry (dead, lost or released) -> dropped, no price and no news
H.settle = function(e, day)
  local D = H.D
  local keep = {}
  for _, b in ipairs(e.bands or {}) do
    local h
    for _, x in ipairs(D.herds) do if x.id == b.id then h = x end end
    if h and not alive(b.k) then
      H.stats.silent = H.stats.silent + 1
    elseif h then
      local a, f = H.seg(h, day - lag_of(b.r))
      if a > b.a or (a == b.a and f < D.P.stay) then
        local w = h.route[(b.a % #h.route) + 1]
        local t = H.glut(w.x, w.z, day, b.r == "hunt" and "hunt" or "herd")
        local sp = D.species[h.species]
        if t and sp then
          local fmt = b.r == "hunt" and "Hunters brought meat and hides of %s to %s: prices fell." or "Herds of %s passed near %s: game meat and hides are cheaper."
          H.emit(e, "herd_glut", h.species, w.x, w.z, day, string.format(fmt, sp.label, place(t.name)), b.k)
        end
      else
        keep[#keep + 1] = b
      end
    end
  end
  e.bands = keep
end

-- Traces spawned the requested group: only now there is something to tell
H.spawned = function(role, h, x, z, keys, pls)
  local C = rawget(_G, "KMM_Conductor")
  local e = H.slot()
  if not (e and H.D and C and C.day) then return end
  local day = C.day()
  local k
  for i = 1, 3 do if not k and keys and keys[i] and (not pls or pls[i]) then k = keys[i] end end
  if not k then   -- a temporary squad leaves nothing in the save
    H.stats.silent = H.stats.silent + 1
    H.gov("why", "group not persistent: no news")
    return
  end
  local D, N = H.D, #h.route
  local sp = D.species[h.species]
  local a, f = H.seg(h, day - lag_of(role))
  local moving = f >= D.P.stay
  local goal = a + (moving and 1 or 0)
  local w0, w1 = h.route[(a % N) + 1], h.route[(goal % N) + 1]
  local typ, cat, text = "herd_move", h.species, nil
  if role == "pred" then
    local ps = D.species[h.pred]
    typ, cat = "herd_pred", h.pred
    text = string.format("%s trail the herds of %s toward %s.", ps.label, sp.label, place(w1.name))
  elseif role == "hunt" then
    typ = "herd_hunt"
    text = string.format("Hunters follow the herds of %s toward %s.", sp.label, place(w1.name))
  elseif moving then
    text = string.format("Herds of %s are moving from %s toward %s.", sp.label, place(w0.name), place(w1.name))
  else
    text = string.format("Herds of %s are grazing near %s.", sp.label, place(w1.name))
  end
  H.stats.shown = H.stats.shown + 1
  H.emit(e, typ, cat, x, z, day, text, k)
  if role ~= "pred" then
    e.bands[#e.bands + 1] = { id = h.id, r = role, k = k, a = goal }
    while #e.bands > D.P.max_bands do table.remove(e.bands, 1) end
    H.settle(e, day)   -- spawned at the waypoint itself: it is already there
  end
end

---------------------------------------------------------------------------------------------- materialization near the player
H.pick_sq = function(sp, lo, hi)
  local lst = sp.squads
  if not lst or #lst == 0 then return nil end
  local q = lst[math.random(math.min(#lst, 6))]
  local n = math.random(lo, hi)
  if q.max and q.max > 0 then n = math.max(q.min or 1, math.min(n, q.max)) end
  return q.sid, n
end

H.request = function(e, day, tag, h, fid, sid, size, x, z, role, prey_h)
  local T = rawget(_G, "KMM_Traces")
  local P = H.D.P
  local N = #h.route
  local lag = role == "pred" and P.pred_delay or (role == "hunt" and P.hunt_delay or 0)
  local fx, fz = H.pos(h, day - 1.5 - lag)
  local a, f = H.seg(h, day - lag)
  local nx = h.route[((a + (f >= P.stay and 1 or 0)) % N) + 1]
  local to_fid
  if P.aim_town and role == "herd" then
    local t = H.nearest_town(nx.x, nx.z, day)
    if t and t.owner and dist(t.x, t.z, nx.x, nx.z) < 20000 then to_fid = t.owner end
  end
  -- T-003 rule 2: persistent, vanilla AI; nobody aims at the player (the herd roams, hunters hunt, the pack goes after its prey)
  local job = { tag = tag, fid = fid, sid = sid, shift = role == "hunt" and 0 or nil, n = 1, size = size, from_x = fx, from_z = fz,
                to_fid = to_fid, to_x = nx.x, to_z = nx.z, persist = true }
  job.on_spawn = function(pls, bx, bz, keys)
    local oks, err = pcall(H.spawned, role, h, bx or x, bz or z, keys, pls)
    if not oks then log("on_spawn failed: " .. tostring(err)) end
  end
  local ok, pinfo, noprey
  if role == "pred" then
    -- C6: the pack-after-prey sequence lives in Predators (beast_pack); no weak prey near the trail -> no request
    local PR = rawget(_G, "KMM_Predators")
    if not (PR and PR.beast_pack) then H.gov("why", "no Predators module"); return false, nil, true end
    local okr, ph
    okr, ph, pinfo = PR.beast_pack({ x = x, z = z, r = P.pred_prey_r, n = P.pred_prey_n, skip = { [fid or ""] = true }, job = job, need_prey = true })
    if not ph then return false, nil, true end
    ok = okr
  else ok = T.request(job) end
  H.asked = true
  if not ok then H.gov("why", "Traces refused the request") end
  if ok then
    H.gov("did")
    e.live[#e.live + 1] = { d = day + H.D.P.live_days, id = h.id, r = role }
    local cdk = "cd_" .. role
    e.h[h.id] = e.h[h.id] or {}
    e.h[h.id][cdk] = day
    e.gcd = day
    H.stats.req = H.stats.req + 1
    log(string.format("%s of %s requested: %s, size %d, persistent (vanilla AI)", role, tostring(h.id), tostring(fid), size or 0))
  end
  return ok, pinfo
end

H.materialize = function(day)
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.request and T.near) then H.gov("why", "no Traces module"); return end
  local e = H.slot()
  if not e then return end
  local D = H.D
  local P = D.P
  H.gov("tried")
  if #e.live >= P.max_live then H.gov("why", "live groups at the limit"); return end
  if day - (e.gcd or -1e9) < P.global_cd_days then H.gov("why", "cooldown after a group"); return end
  H.asked = false
  for _, h in ipairs(D.herds) do
    local sp = D.species[h.species]
    local st = e.h[h.id]
    if sp and st then
            -- herd
      local x, z = H.pos(h, day)
      if day - (st.cd_herd or -1e9) >= P.cooldown_days and T.near(x, z, P.near_r) then
        local sid, n = H.pick_sq(sp, P.herd_size[1], P.herd_size[2])
        if sid and H.request(e, day, "herd", h, sp.fid, sid, n, x, z, "herd") then return end
      end
            -- predators on the herd's trail (T-003): the pack goes for a weak NPC squad near the trail; no weak one - no pack
      local ps = h.pred and D.species[h.pred]
      if ps and T.prey then
        local px, pz = H.pos(h, day - P.pred_delay)
        if day - (st.cd_pred or -1e9) >= P.cooldown_days and T.near(px, pz, P.near_r) then
          local sid, n = H.pick_sq(ps, P.pred_size[1], P.pred_size[2])
          local okq, info, noprey = false, nil, false
          if sid then okq, info, noprey = H.request(e, day, "herd_pred", h, ps.fid, sid, n, px, pz, "pred") end
          if okq then
            H.stats.pred = H.stats.pred + 1
            log(string.format("pred pack %s after %s squad %s (%d/%d standing, %d from the trail of %s)", tostring(h.pred), tostring(info and info.fid),
              tostring(info and info.pkey), info and info.standing or -1, info and info.n or -1, info and info.d or -1, tostring(h.id)))
            return
          elseif noprey then
            st.cd_pred = day - P.cooldown_days + 0.5   -- no weak one: check again in half a day
            H.stats.no_prey = H.stats.no_prey + 1
            H.gov("why", "no weak prey by the herd trail")
          end
        end
      end
            -- hunters
      if D.hunters and #D.hunters > 0 then
        local hx, hz = H.pos(h, day - P.hunt_delay)
        if day - (st.cd_hunt or -1e9) >= P.cooldown_days and T.near(hx, hz, P.near_r) then
          local fid = D.hunters[math.random(#D.hunters)]
          if H.request(e, day, "herd_hunt", h, fid, nil, P.hunter_size, hx, hz, "hunt") then return end
        end
      end
    end
  end
  if not H.asked then H.gov("why", "no herd point due near the player") end
end

---------------------------------------------------------------------------------------------- tick
H.tick = function()
  if live(H, "disabled") then return end
  local now = os.clock()
  local P = (H.D and H.D.P) or H.P_DEF
  if now - H.last < P.tick_sec then return end
  H.last = now
  local ok, err = pcall(function()
    local C = rawget(_G, "KMM_Conductor")
    if not (C and C.day and C.state and C.state()) then return end   -- conductor not up yet: lazy start
    if not H.load() then return end
    local day = C.day()
    if type(day) ~= "number" or day < 0 then return end
    local e = H.slot()
    if not e then return end
    if e.day ~= math.floor(day) then H.daily(day) end
    H.materialize(day)
  end)
  if not ok then fail("tick", err) else h_ok("KMM_Herds.module") end
end

local function guarded(nm, fn)
  return function(...)
    if live(H, "disabled") then return end
    local ok, err = pcall(fn, ...)
    if not ok then fail(nm, err) end
  end
end
if Events and Events.on then pcall(Events.on, "GameWorld::charsUpdate", guarded("tick", function()
  local G = rawget(_G, "KMM_Gov")
  if G and G.run then return G.run("herds", H.tick) end
  H.tick()
end)) end

KMM_Herds = {
  tick = function() H.tick() end,
  _daily = function(day) local ok, err = pcall(function() H.load(); H.daily(day) end); if not ok then fail("daily", err) end end,
  _materialize = function(day) local ok, err = pcall(function() H.load(); H.materialize(day) end); if not ok then fail("mat", err) end end,
  pos = function(id, day) if not H.D then return nil end for _, h in ipairs(H.D.herds) do if h.id == id then return H.pos(h, day) end end end,
  data = function() return H.D end,
  stats = function() return H.stats end,
  disabled = function() return H.disabled end,
  reset = function() H.D, H.towns, H.disabled, H.last = nil, nil, false, -1e9 end,
}

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Herds ~= nil then rawset(_G, "KMM_Herds", KMM_Herds) end
