-- KMM_RelicRace (2026-11-13): race for relics. Strong factions every few weeks equip an expedition to a relic lair
-- (points and items: relicrace.json <- tools/conductor/gen_relicrace.py). Far world: lasts N days, the chance of success depends on the relic tier and faction strength.
-- LOOT (X4, 2026-11-15; H4/M7 of review batch6): the relic is taken "in the nameless ruins behind the lair", opening also touches the lair itself: if the player
-- comes to it within dug_ttl days and the faction's champion (or its squad at the ruins) is loaded, the best stacks are moved to him (interception = loot).
-- Nothing is destroyed: only a transfer to the recipient; no recipient - the crates are not touched. Crates - only ownerless, not at a player base, only the original loot.
-- Live seekers Q1 (rivals.json <- tools/streams/fix.py) and expedition squads at loaded ruins near the player move the best stacks
-- from the ruin crates into their leader's inventory (removeItemDontDestroy_returnsItem + addItem): kill the leader - take it. Only ruins near the player,
-- limits: site_cap stacks per ruin per ruin_win days, dig_take/live_take per opening/survey, session_max per session; probe "ruinloot probe ok/FAIL", crash guard state/probe_rl_*.
-- Visible: (1) a strong-tier expedition squad near the player (Traces.request, going to/from the lair); (2) after success - the "champion": a squad whose leader
-- has a real relic item in the inventory and worn (createItem+addItem+equipItem, as in Conductor try_gear); kill - take.
-- Limits: <=1 champion per faction, <=4 in the world, <=2 expeditions at a time, cooldowns. State: S.ext.relicrace (small, lazy).
-- All under pcall; an error makes the module disable itself until restart (logs/relicrace.log). Lua 5.1.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = {}
local LOG = KMM_ROOT("C:/KenshiModMap/logs/relicrace.log")
local P = {
  check_s = 15, start_s = 45,
  first_gap = { 4, 12 }, gap = { 14, 28 },            -- days to the first / between expeditions (global)
  max_exp = 2, max_champ = 4, faction_cd = 60, site_cd = 120, relic_cd = 1e9,
  min_power = 60, ref2 = 150, ref3 = 300, speed = 9000, min_days = 5, max_days = 25,
  champ_days = 60, champ_spawn_cd = 3, champ_max_spawns = 3, champ_fail_max = 2,
  champ_reissue_max = 1, champ_reissue_days = 6,   -- relic: 1 issue + at most 1 repeat (the leader reference went stale), not earlier than N days later
  vis_r = 45000, vis_cd = 2, vis_chance = 0.5, loss = 0.04,
    -- X4 RUINLOOT: ruins = sites from relicrace.json; radii in world units (as vis_r)
  loot = true, loot_s = 30, ruin_near = 8000, ruin_r = 2500, ruin_max_obj = 80, ruin_max_bld = 12,
  live_take = 3, live_cd = 0.5, dig_take = 6, site_cap = 12, ruin_win = 30, dug_ttl = 40, session_max = 40, stash_max = 8, loot_give_max = 12,
  fp_box = 12, fp_sid = 8,   -- fingerprint of the original loot: crates per ruin, sids per crate (R.fp)
  sdir = KMM_ROOT("C:/KenshiModMap/state/"),
}
M.P = P
M.off = false
M.rt = { champ = {}, loot = { n = 0, probe = {} } }     -- unsaved references to champion leaders; loot: session counter and X4 probes
M.stats = { launched = 0, won = 0, lost = 0, seen = 0, champ_spawned = 0, champ_slain = 0, errors = 0 }
local D, RV, last_chk, started, last_day

local function log(msg)
  pcall(function() local f = io.open(LOG, "a"); if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_RelicRace] ", tostring(msg), "\n"); f:close() end end)
end
local function C() return rawget(_G, "KMM_Conductor") end
local function T() return rawget(_G, "KMM_Traces") end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_RelicRace.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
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

local function st()   -- S.ext.relicrace, lazily; no world -> nil
  local c = C(); local S = c and c.state and c.state()
  if type(S) ~= "table" then return nil end
  S.ext = S.ext or {}
  local R = S.ext.relicrace
  if not R then
    R = { exp = {}, champ = {}, fcd = {}, scd = {}, taken = {}, n = 0, hist = {} }
    S.ext.relicrace = R
  end
  R.exp, R.champ, R.fcd, R.scd, R.taken, R.hist = R.exp or {}, R.champ or {}, R.fcd or {}, R.scd or {}, R.taken or {}, R.hist or {}
  R.n = R.n or 0
  R.ruin = R.ruin or {}
  return R, S
end
local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
local function rnd(r) return r[1] + math.random() * (r[2] - r[1]) end
local function hist(R, s) R.hist[#R.hist + 1] = s; while #R.hist > 12 do table.remove(R.hist, 1) end end
local function emit(c, R, ev) local ok, e = pcall(c.emit, ev); if not ok then log("emit: " .. tostring(e)) end end
local function dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end

local function data(c)
  if D == nil then
    D = c.read_json("relicrace.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/relicrace.json")) or false
    if D and not (D.sites and D.relics and #D.sites > 0 and #D.relics > 0) then D = false end
    if not D then log("relicrace.json missing/empty - module idle") end
  end
  return D
end

local function relic_by(sid) for _, r in ipairs(D.relics) do if r.sid == sid then return r end end end
local function relic_text(r) return (r.name and r.name ~= "") and ('"' .. r.name .. '"') or "relic gear" end

-- choice of a relic for a lair: from the lair group's pool, not "taken" (recently in a champion's/player's hands); T3 rarer
function M.pick_relic(R, day, site)
  local pool, wsum = {}, 0
  for _, r in ipairs(D.relics) do
    local ok = false
    for _, g in ipairs(r.g or {}) do if g == site.g then ok = true end end
    local tk = R.taken[r.sid]
    if ok and not (tk and day - tk < P.relic_cd) then
      local w = (r.tier >= 3) and 0.4 or 1.0
      pool[#pool + 1] = { r, w }; wsum = wsum + w
    end
  end
  if wsum <= 0 then return nil end
  local x = math.random() * wsum
  for _, e in ipairs(pool) do x = x - e[2]; if x <= 0 then return e[1] end end
  return pool[#pool][1]
end

function M.pick_faction(c, R, S, day)
  local cand = {}
  for fid, f in pairs(S.F) do
    if f.alive and not f.player and fid ~= c.cfg().player_faction and not R.champ[fid] and (R.fcd[fid] or -1) <= day
       and f.mode ~= "mobilized" and not c.low(fid) then
      local hx = c.fpos(fid)
      local busy = false
      for _, e in pairs(R.exp) do if e.fid == fid then busy = true end end
      local pw = c.power(fid)
      if hx and not busy and pw >= P.min_power then cand[#cand + 1] = { fid, pw + (f.wealth or 0) * 0.2, pw } end
    end
  end
  if #cand == 0 then return nil end
  table.sort(cand, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
  local top = math.max(3, math.ceil(#cand / 3)); if top > #cand then top = #cand end
  local sum = 0
  for i = 1, top do sum = sum + cand[i][2] end
  local x = math.random() * sum
  for i = 1, top do x = x - cand[i][2]; if x <= 0 then return cand[i][1], cand[i][3] end end
  return cand[top][1], cand[top][3]
end

function M.gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("relicrace", ...) end end   -- R1: module summary
function M.launch(c, R, S, day)
  M.gov("tried")
  if count(R.exp) >= P.max_exp or count(R.champ) >= P.max_champ then M.gov("why", "expeditions or champions at the limit"); return false end
  local fid, pw = M.pick_faction(c, R, S, day)
  if not fid then M.gov("why", "no faction fit to send an expedition"); return false end
  local hx, hz = c.fpos(fid)
  local near = {}
  for _, s in ipairs(D.sites) do
    if (R.scd[s.sid] or -1) <= day then near[#near + 1] = { s, dist(hx, hz, s.x, s.z) } end
  end
  table.sort(near, function(a, b) return a[2] < b[2] end)
  for i = 1, math.min(#near, 6) do   -- one of the nearest free lairs that has an untaken relic
    local j = math.random(1, math.min(#near, 6))
    near[i], near[j] = near[j], near[i]
  end
  for i = 1, math.min(#near, 6) do
    local site, d = near[i][1], near[i][2]
    local rel = M.pick_relic(R, day, site)
    if rel then
      local days = math.max(P.min_days, math.min(P.max_days, math.ceil(d * 2 / P.speed)))
      local ref = rel.tier >= 3 and P.ref3 or P.ref2
      local p = math.max(0.08, math.min(0.85, 0.2 + 0.5 * math.min(1.2, pw / ref) - (rel.tier - 2) * 0.1))
      R.n = R.n + 1
      local e = { id = R.n, fid = fid, site = site.sid, sname = site.name, sx = site.x, sz = site.z, hx = hx, hz = hz, t0 = day, t1 = day + days,
                  relic = rel.sid, tier = rel.tier, p = p, dug = false, seen = false, lastvis = -99 }
      R.exp[tostring(e.id)] = e
      R.scd[site.sid] = day + P.site_cd
      R.fcd[fid] = day + P.faction_cd
      M.stats.launched = M.stats.launched + 1
      M.gov("did")
      emit(c, R, { type = "relic_expedition", a = fid, text = string.format("Expedition of %s sets out for the ruins at %s in search of a relic (about %d days)", c.name(fid), site.name, days) })
      hist(R, string.format("%.0f launch %s -> %s p=%.2f", day, fid, site.name, p))
      return true
    end
  end
  M.gov("why", "no free site with a free relic")
  return false
end

-- relic -> leader (createItem + addItem + equipItem, as Conductor.try_gear); true on a successful issue
function M.give(leader, rel)
  local ok, err = pcall(function()
    local gw = getGameWorld()
    local gd = gw.gamedata:getData(rel.sid, rel.it)
    if not gd then error("getData nil " .. rel.sid) end
    local item = gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
    if not item then error("createItem nil") end
    local inv = leader:getInventory()
        -- a full inventory destroys the new item (destroyOnFail): equip only the added one, not a destroyed one
    if inv:addItem(item, 1, false, true) then
      pcall(function() inv:equipItem(item) end)   -- could not equip - the relic is in the inventory anyway (drops on death)
    end
  end)
  if not ok then log("give " .. tostring(rel.sid) .. ": " .. tostring(err)) end
  return ok
end

-- exit wave 3: levers for other modules. empty_ruin: the ruin crates are carried off when the cell loads (existing dug/dfid mark of the
-- loot pass, valid dug_ttl days). forge_champion: a faction champion with a relic (given to the leader when his squad loads).
function M.empty_ruin(site_sid, fid, day)
  local c = C(); local R = c and st(); if not (R and site_sid) then return false end
  data(c)
  day = day or c.day()
  local known = false
  for _, s in ipairs(D and D.sites or {}) do if s.sid == site_sid then known = true; break end end
  if not known then M.stats.ruin_empty_nosite = (M.stats.ruin_empty_nosite or 0) + 1; return false end
  local u = M.ruin(R, site_sid, day)
  if u.dug and not u.done and u.dfid and u.dfid ~= fid and day - u.dug <= P.dug_ttl then   -- another faction's live dig is never overwritten
    M.stats.ruin_empty_busy = (M.stats.ruin_empty_busy or 0) + 1; return false
  end
  u.dug, u.dfid, u.done, u.stash = day, fid, nil, nil
  M.stats.ruin_emptied = (M.stats.ruin_emptied or 0) + 1
  log(string.format("acted ruin_empty: %s by %s", tostring(site_sid), tostring(fid)))
  return true
end
function M.forge_champion(fid)
  local c = C(); local R = c and st(); if not (R and fid and c.alive(fid)) then return false end
  data(c)
  if R.champ[fid] or count(R.champ) >= P.max_champ then return false end
  local day = c.day()
  if (R.fcd[fid] or -1) > day then M.stats.forge_cd = (M.stats.forge_cd or 0) + 1; return false end
  local rel
  local sites = D and D.sites or {}
  local n = #sites
  if n > 0 then
    local o = math.random(n)
    for i = 0, n - 1 do rel = M.pick_relic(R, day, sites[(o + i - 1) % n + 1]); if rel then break end end
  end
  if not rel then return false end
  R.champ[fid] = { relic = rel.sid, since = day, untl = day + P.champ_days, spawns = 0, last = -99, fails = 0, site = "a forge", issued = 0 }
  R.taken[rel.sid] = day
  M.stats.forged = (M.stats.forged or 0) + 1
  log(string.format("acted champion: %s forged %s", tostring(fid), tostring(rel.sid)))
  return true
end
function M.finish(c, R, S, day, e)
  R.exp[tostring(e.id)] = nil
  local rel = relic_by(e.relic)
  if rel and count(R.champ) < P.max_champ and not R.champ[e.fid] and c.alive(e.fid) and math.random() < e.p then
    R.champ[e.fid] = { relic = e.relic, since = day, untl = day + P.champ_days, spawns = 0, last = -99, fails = 0, site = e.sname, issued = 0 }
    R.taken[e.relic] = day
    local u = R.ruin[e.site]
    if u and u.stash and u.dfid == e.fid then R.champ[e.fid].loot = u.stash; u.stash = nil end   -- old saves: what the previous version carried out is carried by the champion
    M.stats.won = M.stats.won + 1
    emit(c, R, { type = "relic_found", a = e.fid, text = string.format("The expedition of %s came back with the relic %s from the nameless ruins beyond %s; it is now with their best fighter", c.name(e.fid), relic_text(rel), e.sname) })
    hist(R, string.format("%.0f win %s %s", day, e.fid, e.relic))
    pcall(M.empty_ruin, e.site, e.fid, day)   -- far success: the crates of the ruin are carried off when the player arrives (loot pass, dug_ttl)
  else
    local f = S.F[e.fid]
    if f and f.alive then f.strength = f.strength * (1 - P.loss) end
    M.stats.lost = M.stats.lost + 1
    emit(c, R, { type = "relic_lost", a = e.fid, text = string.format("The expedition of %s to %s never returned; the ruins beyond kept their secrets", c.name(e.fid), e.sname) })
    hist(R, string.format("%.0f lose %s", day, e.fid))
    pcall(M.fail_exit, c, S, e, day)   -- exit: the broken remnant takes to the road
  end
end
-- exit of a lost expedition (ADR 0017): survivors without gear or pay waylay a caravan of the faction they like least
-- (Traces.request tag waylay: visible near the player, a travelling band far away). Sign: "acted relic_fail".
function M.fail_exit(c, S, e, day)
  local tr = T()
  if P.fail_exit == false or not (tr and tr.request) then return false end
  local best, bx, bz, br
  for fid, f in pairs(S.F) do
    if f.alive and fid ~= e.fid and not f.player then
      local vx, vz = c.fpos(fid)
      if vx and vz and math.sqrt((vx - e.hx) ^ 2 + (vz - e.hz) ^ 2) <= (P.fail_reach or 60000) then
        local rl = c.rel(e.fid, fid)
        if rl <= 0 and (not br or rl < br) then best, bx, bz, br = fid, vx, vz, rl end
      end
    end
  end
  if not best then return false end
  local ok, acc = pcall(tr.request, { tag = "waylay", fid = e.fid, to_fid = best, from_x = e.sx, from_z = e.sz, to_x = bx, to_z = bz, why = "relic_fail" })
  if ok and acc then
    M.stats.fail_exit = (M.stats.fail_exit or 0) + 1
    log(string.format("acted relic_fail: the remnant of the %s expedition waylays a %s caravan (rel %d)", tostring(e.fid), tostring(best), br))
    return true
  end
  return false
end

-- point on the expedition's path (there: home -> lair until mid-term; back - the opposite)
local function path_pos(e, day)
  local half = (e.t1 - e.t0) / 2
  local u = (day - e.t0) / math.max(0.01, half)
  if u <= 1 then return e.hx + (e.sx - e.hx) * u, e.hz + (e.sz - e.hz) * u, "out" end
  u = math.min(1, u - 1)
  return e.sx + (e.hx - e.sx) * u, e.sz + (e.hz - e.sz) * u, "back"
end

function M.visible_exp(c, R, day, e)
  local tr = T()
  if not (tr and tr.request and tr.near and tr.tier_pick) then return end
  if day - e.lastvis < P.vis_cd or math.random() > P.vis_chance then return end
  local x, z, ph = path_pos(e, day)
  M.gov("tried")
  if not tr.near(x, z, P.vis_r) then M.gov("why", "expedition far from the player"); return end
  if e.pk and tr.persistent then   -- T-003 review S5: the expedition squad is still in the world (persistent): no second one
    local okp, v = pcall(tr.persistent, e.pk)
    if okp and v == true then M.gov("why", "expedition squad already out"); return end
    e.pk = nil
  end
  local shift
  for _, sh in ipairs({ 2, 1, 0 }) do if tr.tier_pick(e.fid, sh) then shift = sh; break end end
  if not shift then M.gov("why", "no squad tier for the expedition"); return end
  e.lastvis = day
  local tx, tz = e.sx, e.sz
  if ph == "back" then tx, tz = e.hx, e.hz end
  local fx, fz = (ph == "back") and e.sx or e.hx, (ph == "back") and e.sz or e.hz
  local ok = tr.request({ tag = "relic_exp", fid = e.fid, shift = shift, n = 1, size = 4, from_x = fx, from_z = fz, to_fid = e.fid, to_x = tx, to_z = tz, target = "player", persist = true,
                          on_spawn = function(_, _, _, keys) e.pk = keys and keys[1] or nil end })   -- T-003 rule 2: persistent, template package
  if ok then M.gov("did") else M.gov("why", "Traces refused the expedition") end
  if ok and not e.seen then
    e.seen = true; M.stats.seen = M.stats.seen + 1
    emit(c, R, { type = "relic_expedition_seen", a = e.fid, text = string.format("The relic expedition of %s was seen on the road (%s)", c.name(e.fid), ph == "out" and "heading for the ruins" or "heading home") })
  end
end

-- the leader is still in the engine's live set (getCharacterUpdateList:has - without dereference, as Nemesis); nil - nothing to check with
local function live_ref(ch)
  local ok, live = pcall(function() return getGameWorld():getCharacterUpdateList():has(ch) end)
  if ok and type(live) == "boolean" then return live end
end
-- T-017: the champion is kept as a handle { hd, ep = world epoch }. His Character is used only when the handle resolves and
-- the live set has it, and that check comes before any call on him (pcall does not stop an access violation).
function M.champ_ch(rt)
  if not (rt and rt.hd and rt.ep == M.epoch()) then return nil end
  local ok, ch = pcall(function() if rt.hd:isValid() then return rt.hd:getCharacter() end end)
  if ok and ch and live_ref(ch) == true then return ch end
end

function M.visible_champ(c, R, day, fid, ch)
  local tr = T()
  local rt = M.rt.champ[fid]
  if rt then   -- is the already placed leader alive
    local champ = M.champ_ch(rt)
    local ok, dead = pcall(function() return champ:isDead() end)   -- no champion in the live world -> the read fails
    if ok and dead then
      local rel = relic_by(ch.relic)
      R.champ[fid] = nil; M.rt.champ[fid] = nil; R.fcd[fid] = day + P.faction_cd; M.stats.champ_slain = M.stats.champ_slain + 1
      emit(c, R, { type = "relic_champion_slain", a = fid, text = string.format("The champion of %s has fallen%s", c.name(fid), rel and ("; the relic " .. relic_text(rel) .. " went to whoever stood over the body") or "") })
      hist(R, string.format("%.0f slain %s", day, fid))
      return
    elseif ok then return end
    -- not in the live world now (unloaded or gone): the handle stays, the registry and the reissue limits below decide
  end
  if ch.pk and tr and tr.persistent then   -- T-003 review S5: the champion's squad is persistent and still in the world (unloaded or after a load,
    local okp, v = pcall(tr.persistent, ch.pk)   -- the leader ref is gone, the relic is not): no reissue while the key is registered
    if okp and v == true then return end
    -- the squad left the registry (died out of sight, lost or released): the relic went with it; no second copy
    log("relic champion " .. tostring(fid) .. ": squad key " .. tostring(ch.pk) .. " left the registry - champion ends, no reissue")
    R.champ[fid] = nil; M.rt.champ[fid] = nil; R.fcd[fid] = day + P.faction_cd
    return
  end
  if not (tr and tr.request and tr.near and tr.tier_pick) then return end
  if ch.spawns >= P.champ_max_spawns or day - ch.last < P.champ_spawn_cd or math.random() > 0.6 then return end
    -- the relic is issued at the first placement; a repeat (the leader is unloaded without confirmed death, cannot be found alive - no reference) - not more often
    -- than champ_reissue_days after the issue and at most champ_reissue_max times; after that the champion no longer comes out (until the end of the term). A killed one - removed above.
  local issued = ch.issued or ((ch.spawns or 0) > 0 and 1 or 0)   -- old saves: spawns>0 counts as an issue
  M.gov("tried")
  if issued >= 1 + P.champ_reissue_max then M.gov("why", "champion reissue limit"); return end
  if issued >= 1 and day - (ch.iday or ch.last or day) < P.champ_reissue_days then M.gov("why", "champion reissue wait"); return end
  local hx, hz = c.fpos(fid)
  if not (hx and tr.near(hx, hz, P.vis_r)) then M.gov("why", "champion home far from the player"); return end
  local shift
  for _, sh in ipairs({ 3, 2, 1, 0 }) do if tr.tier_pick(fid, sh) then shift = sh; break end end
  if not shift then M.gov("why", "no squad tier for the champion"); return end
  local rel = relic_by(ch.relic)
  if not rel then R.champ[fid] = nil; return end
  local last0, sp0 = ch.last, ch.spawns
  ch.last = day; ch.spawns = ch.spawns + 1   -- we count the request, not the issue: the Traces queue is asynchronous, no relic duplicates beyond the limit
  local okr, acc = pcall(tr.request, { tag = "relic_champ", fid = fid, shift = shift, n = 1, size = 3, from_x = hx, from_z = hz, to_fid = fid, to_x = hx, to_z = hz, target = "player", persist = true,
    on_spawn = function(pls, _, _, keys)
      local pl = pls and pls[1]
      ch.pk = keys and keys[1] or nil   -- review S5: saved with the champion record
      local leader = pl and select(2, pcall(function() return pl:getSquadLeader() end))
      if not (leader and type(leader) ~= "string") then ch.fails = ch.fails + 1; return end
      if M.give(leader, rel) then
        if ch.loot and M.give_loot(leader, ch.loot) > 0 then ch.loot = nil end   -- old saves: what the previous version carried out - once; failed - at the repeat issue
        ch.issued = (ch.issued or 0) + 1; ch.iday = c.day and c.day() or ch.last
        if ch.issued > 1 then log("relic reissued " .. tostring(rel.sid) .. " fid=" .. tostring(fid) .. " (leader ref was lost)"); hist(R, "reissue " .. fid .. " " .. rel.sid) end
        M.stats.champ_spawned = M.stats.champ_spawned + 1
        local okh, hd = pcall(function() return leader:getHandle() end)
        local oks, S = pcall(function() return c.state() end)
        if oks and S then M.sync(S) end   -- the entry belongs to the world the champion was made in
        M.rt.champ[fid] = { hd = okh and hd or nil, ep = M.epoch() }
        if not ch.seen then ch.seen = true; emit(c, R, { type = "relic_champion_seen", a = fid, text = string.format("The champion of %s was seen far from home with the relic %s", c.name(fid), relic_text(rel)) }) end
      else ch.fails = ch.fails + 1 end
      if ch.fails >= P.champ_fail_max then ch.untl = 0 end   -- cannot issue: wind the champion down
    end })
  if okr and acc then M.gov("did") else M.gov("why", "Traces refused the champion") end
  if not (okr and acc) then ch.last, ch.spawns = last0, sp0 end   -- Traces budget/weather refused: the request did not go, the attempt is not spent
end

---------------------------------------------------------------------------------------------- X4 RUINLOOT
function M.ruin(R, sid, day)   -- ruin record: limit window w/n, last live survey lt, opening by an expedition dug/dfid/done/stash
  local u = R.ruin[sid]
  if not u then u = { w = day, n = 0 }; R.ruin[sid] = u end
  if day - (u.w or day) >= P.ruin_win then u.w, u.n, u.told = day, 0, nil end
  return u
end

-- native call crash guard (as RecruitRace): lock for the time of the first call in a session; a lock at start -> .off for good
local function probe_ok(x)
  local L = M.rt.loot
  if L.probe[x] == nil then
    local st0 = true
    pcall(function()
      local offp, lock = P.sdir .. "probe_rl_" .. x .. ".off", P.sdir .. "probe_rl_" .. x .. ".lock"
      local fh = io.open(offp, "r")
      if fh then fh:close(); st0 = false; return end
      fh = io.open(lock, "r")
      if fh then
        fh:close(); st0 = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(lock)
        log("ruinloot " .. x .. " DISABLED forever: previous session crashed during the call")
      end
    end)
    L.probe[x] = st0
  end
  return L.probe[x]
end
local function probe_call(x, fn)
  if not probe_ok(x) then return false, "probe off" end
  local L, lock = M.rt.loot, P.sdir .. "probe_rl_" .. x .. ".lock"
  local first = not L.probe[x .. "#done"]
  if first then pcall(function() local fh = io.open(lock, "w"); if fh then fh:write(tostring(os.time())); fh:close() end end) end
  local ok, a = pcall(fn)
  if first then pcall(os.remove, lock); L.probe[x .. "#done"] = true end
  return ok, a
end
local function verdict(x, ok, what)   -- probe marker: ok once per session; FAIL pauses the ruin survey in the registry (crash guard - for good)
  local L = M.rt.loot
  if ok then
    h_ok("KMM_RelicRace.ruinloot")
    if not L.probe[x .. "#ok"] then L.probe[x .. "#ok"] = true; log("ruinloot probe ok: " .. x .. " " .. tostring(what)) end
  elseif not probe_ok(x) then
    forever(L, "off", "KMM_RelicRace.ruinloot", "crash lock state/probe_rl_" .. x .. ".off", "crash")
    log("ruinloot probe FAIL: " .. x .. " " .. tostring(what) .. " (crash lock: off)")
  else
    local p = down(L, "off", "KMM_RelicRace.ruinloot", x .. " " .. tostring(what))
    log("ruinloot probe FAIL: " .. x .. " " .. tostring(what) .. (p and (" (paused " .. p .. " s)") or ""))
  end
end

local function rivals(c)
  if RV == nil then
    RV = c.read_json("rivals.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/rivals.json")) or false
    if RV and type(RV.prospectors) ~= "table" then RV = false end
    if not RV then log("rivals.json missing - live ruin looting by Q1 prospectors off (expeditions still loot)") end
  end
  return RV
end

local function player_xyz()
  local ok, x, z, y = pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local v = pc:getPosition(); return v.x, v.z, v.y
    end
  end)
  if ok and x and z then return x, z, y or 0 end
end

local BUF
local function raw_building(o) return o:getHandle():getBuilding() end
-- H4: who owns the building at the ruins: "player" (a player base nearby - ruins are not touched at all), true (the building has a faction - not ruins), false (ownerless)
local function bld_owner(b, pf)
  if not b:hasFaction() then return false end
  local f = b:getFaction(); local gd = f and (f.data or f:getData())
  local fid = gd and gd.stringID
  if pf and fid == pf then return "player" end
    -- HEALTH/H4 (2026-11-15): vanilla rule - the settlement the engine assigned the building to (Building:getTown -> TownBase.townType,
    -- BindingsReference/EnumsReference TownType). TOWN_RUINS - ruin loot under any faction of the building; town/village/outpost/slaver
    -- camp/military/prison - foreign property. No settlement (or nest/point of interest) - the conductor model rule below.
  local okt, tt = pcall(function() local t = b:getTown(); return t and t.townType end)
  if okt and type(tt) == "number" then
    local TT = rawget(_G, "TownType")
    local function e(n, d) local v = type(TT) == "table" and TT[n]; return type(v) == "number" and v or d end
    if tt == e("TOWN_RUINS", 4) then return false end
    if tt == e("TOWN_TOWN", 2) or tt == e("TOWN_VILLAGE", 3) or tt == e("TOWN_OUTPOST", 1) or tt == e("TOWN_SLAVE_CAMP", 5)
       or tt == e("TOWN_MILITARY", 6) or tt == e("TOWN_PRISON", 7) then return true end
  end
    -- 2026-11-15 game: "free containers 0, owned buildings 123" - ruin buildings always have a faction (bandits/monsters/ruin).
    -- Foreign property only of a faction that holds towns in the conductor model; the rest is ruin loot.
  local okS, S = pcall(function() return KMM_Conductor.state() end)
  local F = okS and S and S.F and fid and S.F[fid]
  if F and type(F.towns) == "table" and next(F.towns) ~= nil then return true end
  return false
end
M.ruin_rule = bld_owner   -- R10: KMM_Probe ruin_containers asks the same rule: false = ruin loot, true = someone's, "player"
-- ruin crates at a site point: stacks { inv, it, gd, q, v, sid, t, h }, expensive first; number of crates; true - a player building is near (take nothing).
-- H4 "better nothing than to spoil": only ownerless (no faction) non-shop containers are taken; not unique, not worn, not stolen
-- (stolen - a player item or a foreign one); and only what lay in the crate when the crate first entered the scan (fingerprint R.fp[site][hand]:
-- sid -> count, the ruins' original loot): what the player put later - another sid or a stack larger than the fingerprint - is not touched. Only loaded buildings.
-- Crate key - the building's hand:toString() (stability between sessions ?).
function M.ruin_items(c, site, py, R)
  if not BUF then BUF = lektor.new("RootObject*") end   -- one buffer per session (ContainersReference)
  BUF:clear()
  getGameWorld():getObjectsWithinSphere(BUF, { x = site.x, y = py or 0, z = site.z }, P.ruin_r, 0, P.ruin_max_obj, nil)   -- 0 = itemType.BUILDING
  local pf = c.cfg().player_faction
  R.fp = R.fp or {}
  local fpS = R.fp[site.sid] or {}
  R.fp[site.sid] = fpS
  local boxes, owned = {}, 0
  for _, o in ipairs(BUF) do
    local okb, b = pcall(raw_building, o)
    if okb and b then
      local okf, own = pcall(bld_owner, b, pf)
      if okf and own == "player" then return {}, 0, true end
      if okf and own == true then owned = owned + 1 end
      if okf and own == false and #boxes < P.ruin_max_bld then
        local oki, inv = pcall(function()
          if b:isAShop() then return nil end
          local i = b:getInventory()
                    -- T-001 H (22.11: containers=0 on 2424 buildings): Inventory::isAContainer is not true for building crates; a ruin crate is a storage
                    -- (Building:getFunctionStuff -> StorageBuilding). Sign: there is an inventory and (isAContainer or storage).
          if not i then return nil end
          if i:isAContainer() then return i end
          local okf, fs = pcall(function() return b:getFunctionStuff() end)
          if not (okf and fs ~= nil) then return nil end
          local okp, pb = pcall(function() return b:getProductionBuilding() end)   -- workbench/farm - not a crate
          return (okp and pb == nil) and i or nil
        end)
        local okh, h = pcall(function() return o:getHandle():toString() end)
        if oki and inv and okh and type(h) == "string" and h ~= "" then boxes[#boxes + 1] = { inv, h } end
      end
    end
  end
  local out, nfp = {}, 0
  for _ in pairs(fpS) do nfp = nfp + 1 end
  for _, bx in ipairs(boxes) do
    local inv, h = bx[1], bx[2]
    pcall(function()
      local items = {}
      for _, it in ipairs(inv:getAllItems()) do
        if not it.isUnique and not it.isEquipped then
          local gd = it:getGameData()
          local q = tonumber(it.quantity) or 1
          local oks, stolen = pcall(function() return it:isStolen(true) end)
          if gd and q > 0 and oks and stolen == false then
            local okv, v = pcall(function() return it:getValueAll(false) end)
            local okt, t = pcall(function() return it:getClassType() end)
            items[#items + 1] = { inv = inv, it = it, gd = gd, q = q, v = okv and tonumber(v) or 0, sid = gd.stringID, t = (okt and t) or gd.type, h = h }   -- ptr: frame (the crate list of this pass)
          end
        end
      end
      local fp = fpS[h]
      if fp == nil and nfp < P.fp_box then   -- first look at a crate: fingerprint of the original content (expensive sids, no more than fp_sid)
        table.sort(items, function(x, y) return x.v > y.v end)
        fp = {}
        local ns = 0
        for _, e in ipairs(items) do
          if fp[e.sid] then fp[e.sid] = fp[e.sid] + e.q elseif ns < P.fp_sid then fp[e.sid] = e.q; ns = ns + 1 end
        end
        fpS[h] = fp; nfp = nfp + 1
      end
      if fp then for _, e in ipairs(items) do local lim = fp[e.sid]; if lim and e.q <= lim then out[#out + 1] = e end end end
    end)
  end
  local L = M.rt.loot
  L.told = L.told or {}
  if not L.told[site.sid] and #boxes + owned > 0 then
    L.told[site.sid] = true
    log(string.format("ruinloot site %s: free containers %d, owned buildings %d (skipped), takeable stacks %d", tostring(site.name), #boxes, owned, #out))
  end
  table.sort(out, function(a, b) if a.v ~= b.v then return a.v > b.v end return tostring(a.sid) < tostring(b.sid) end)
  return out, #boxes, false
end

local function count_of(inv, gd)   -- count of a sid at the recipient (Inventory:countItems by GameData); nil - not readable
  local ok, n = pcall(function() return inv:countItems(gd) end)
  if ok and type(n) == "number" then return n end
end
-- move the n best stacks into the recipient's Inventory (a seekers'/expedition leader or a champion). Transfer only: removeItemDontDestroy_returnsItem
-- + addItem, no destruction; without a recipient the function is not called. M7: the transfer is checked by the count at the recipient (stacks merge,
-- the object g may vanish after addItem); the check was not readable - the transfer is counted with a note, the survey is not switched off.
function M.take(cands, n, dest, u, fpS)
  local L, k = M.rt.loot, 0
  for i = 1, math.min(n, #cands) do
    if L.off or L.n >= P.session_max then break end
    local e = cands[i]
    local ok, res = probe_call("take", function()
      local okr, room = pcall(function() return dest:hasRoomForItem(e.gd) end)
      if okr and room == false then return "full" end
      local c0 = count_of(dest, e.gd)
      local g = e.inv:removeItemDontDestroy_returnsItem(e.it, e.q, false)
      if not g then error("removeItemDontDestroy_returnsItem nil") end
      if not dest:addItem(g, e.q, false, false) then
        e.inv:addItem(g, e.q, true, false)   -- did not fit the recipient: back into the crate (did not fit there either - onto the ground by the crate, not into the void)
        return "full"
      end
      local c1 = count_of(dest, e.gd)
      if c0 and c1 then
        if c1 - c0 >= e.q then return "ok" end
        if c1 > c0 then return "part" end
      end
      local okh, has = pcall(function() return dest:hasItem(e.gd, 1) end)
      if okh and has == true then return (c0 and c1) and "part" or "ok" end
      if okh and has == false then return "lost" end
      return "unverified"
    end)
    if ok and res == "full" then break end
    if ok and (res == "part" or res == "unverified") then
      log("ruinloot take " .. tostring(e.sid) .. " x" .. e.q .. ": " .. res .. " (count check), kept on")
    else
      verdict("take", ok and res == "ok", tostring(e.sid) .. " x" .. e.q .. (ok and (res == "lost" and " not in recipient inventory after addItem" or "") or (" " .. tostring(res))))
    end
    if L.off then break end
    local f = fpS and fpS[e.h]
    if f and f[e.sid] then f[e.sid] = f[e.sid] - e.q; if f[e.sid] <= 0 then f[e.sid] = nil end end   -- carried off the fingerprint: a returned sid is no longer original loot
    k = k + 1; L.n = L.n + 1; u.n = (u.n or 0) + 1
    log(string.format("ruinloot moved %s x%d (v=%d)", tostring(e.sid), e.q, e.v or 0))
  end
  return k
end

-- old saves: loot already carried out by the previous version (stash/ch.loot) -> the champion (createItem by sid, as M.give; up to loot_give_max pieces)
function M.give_loot(leader, loot)
  local made = 0
  pcall(function()
    local gw, inv = getGameWorld(), leader:getInventory()
    for _, l in ipairs(loot) do
      for _ = 1, l.q or 1 do
        if made >= P.loot_give_max then return end
        local gd = gw.gamedata:getData(l.s, l.t)
        local item = gd and gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
        if item then inv:addItem(item, 1, false, true); made = made + 1 end
      end
    end
  end)
  if made > 0 then log("ruinloot champion carries " .. made .. " items from the lair") end
  return made
end

-- a live robber at the ruins: a Q1 seekers' squad (template from rivals.json) or an expedition squad to these ruins; not in battle and on their feet.
-- only_fid: only the expedition squad of this faction (the recipient of an opened lair)
function M.live_looter(R, site, snap, rv, only_fid)
  for _, r in ipairs(snap.list or {}) do
    if not r.dead and r.x and r.z and dist(r.x, r.z, site.x, site.z) <= P.ruin_r then
      local lab
      local pr = (not only_fid) and rv and r.tsid and rv.prospectors[r.tsid]
      if pr then lab = pr.name or "seekers" end
      if not lab and r.fid and (not only_fid or r.fid == only_fid) then for _, e in pairs(R.exp) do if e.fid == r.fid and e.site == site.sid then lab = "exp" end end end
      if lab and not r.down and not r.combat then
        local pl = r.pl
        local ok, ld, dead = pcall(function() local l = pl and pl:getSquadLeader(); return l, l and l:isDead() end)
        if ok and ld and not dead then return ld, r.fid, lab end
      end
    end
  end
end

-- H4: the recipient of an opened lair - a loaded live champion of the expedition faction or its squad at these ruins; otherwise nil (touch nothing)
function M.dig_dest(R, u, site)
  local rt = u.dfid and M.rt.champ[u.dfid]
  local champ = rt and M.champ_ch(rt)
  if champ then
    local ok, dead, inv = pcall(function() return champ:isDead(), champ:getInventory() end)
    if ok and not dead and inv then return inv, "champ" end
  end
  local g = rawget(_G, "KMM_Gov")
  if not (u.dfid and g and g.snapshot) then return nil end
  local oks, snap = pcall(g.snapshot, 4)
  if not (oks and type(snap) == "table") then return nil end
  local ld = M.live_looter(R, site, snap, nil, u.dfid)
  if not ld then return nil end
  local okd, inv = pcall(function() return ld:getInventory() end)
  if okd and inv then return inv, "exp" end
end

function M.loot_tick(c, R, day)
  local L = M.rt.loot
  local now = os.clock()
  if L.last and now - L.last >= 0 and now - L.last < P.loot_s then return end
  L.last = now
  if L.n >= P.session_max then return end
  local px, pz, py = player_xyz()
  if not px then return end
  local site, sd = nil, P.ruin_near
  for _, s in ipairs(D.sites) do local d = dist(px, pz, s.x, s.z); if d <= sd then site, sd = s, d end end
  if not site then return end
  L.fp = L.fp or {}
  if not L.fp[site.sid] then   -- the player's first approach in a session: crate fingerprint before the player reaches them (we take nothing)
    local _, nb0, pb0 = M.ruin_items(c, site, py, R)
    if nb0 > 0 or pb0 then L.fp[site.sid] = true end
  end
  local u = M.ruin(R, site.sid, day)
  local room = P.site_cap - (u.n or 0)
  if room <= 0 then return end
  local dest, who
  if u.dug and not u.done and day - u.dug <= P.dug_ttl then dest, who = M.dig_dest(R, u, site) end
  if dest then   -- (a) the expedition has already opened the lair: survey once per opening, only with a recipient; no recipient - on to (b)
    local cands, nb, pbase = M.ruin_items(c, site, py, R)
    if pbase then u.done = true; return end
    if nb == 0 then return end   -- ruin crates are not loaded yet: retry in loot_s
    u.done = true
    local k = M.take(cands, math.min(P.dig_take, room), dest, u, R.fp[site.sid])
    if k > 0 then
      M.stats.ruin_dug = (M.stats.ruin_dug or 0) + k
      emit(c, R, { type = "relic_ruins_emptied", a = u.dfid, text = string.format("People of %s got to the ruins at %s before you; %s carried off the best of the crates", c.name(u.dfid), site.name,
        who == "champ" and "their champion" or "their party") })
    end
    return
  end
  if day - (u.lt or -99) < P.live_cd then return end   -- (b) live competitors at the ruins right now
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.snapshot) then return end
  local oks, snap = pcall(g.snapshot, 4)
  if not (oks and type(snap) == "table") then return end
  local ld, fid, lab = M.live_looter(R, site, snap, rivals(c))
  if not ld then return end
  u.lt = day
  local okd, dest = pcall(function() return ld:getInventory() end)
  if not (okd and dest) then return end
  local cands, _, pbase = M.ruin_items(c, site, py, R)
  if pbase then return end
  local k = M.take(cands, math.min(P.live_take, room), dest, u, R.fp[site.sid])
  if k > 0 then
    M.stats.ruin_moved = (M.stats.ruin_moved or 0) + k
    if not u.told then
      u.told = true
      local who = (lab == "exp") and ("the expedition of " .. c.name(fid)) or ("a party of seekers (" .. lab .. ")")
      emit(c, R, { type = "relic_ruins_looting", a = fid, text = string.format("At %s, %s hauls loot out of the ruin crates; it now belongs to their leader", site.name, who) })
    end
  end
end


function M.day_step(c, R, S, day)
  for k, e in pairs(R.exp) do
    if not c.alive(e.fid) then R.exp[k] = nil
    else
      if not e.dug and day >= (e.t0 + e.t1) / 2 then
        e.dug = true
        if P.loot then local u = M.ruin(R, e.site, day); u.dug, u.dfid, u.done, u.stash = day, e.fid, nil, nil end
        emit(c, R, { type = "relic_dig", a = e.fid, text = string.format("People of %s are breaking into the ruins at %s; the best of the crates there will soon be carried off", c.name(e.fid), e.sname) })
      end
      if day >= e.t1 then M.finish(c, R, S, day, e) end
    end
  end
  for fid, ch in pairs(R.champ) do
    if day >= ch.untl or not c.alive(fid) then
      R.champ[fid] = nil; M.rt.champ[fid] = nil; R.fcd[fid] = day + P.faction_cd
      emit(c, R, { type = "relic_champion_gone", a = fid, text = string.format("The champion of %s has laid down arms; the relic went back to the vault", c.name(fid)) })
    end
  end
  local held = {}
  for _, ch in pairs(R.champ) do held[ch.relic] = true end
  for sid, d in pairs(R.taken) do if day - d >= P.relic_cd and not held[sid] then R.taken[sid] = nil end end
  for sid, u in pairs(R.ruin) do   -- X4: a stale opening and empty windows do not pile up in the save
    if u.dug and day - u.dug > P.dug_ttl then u.dug, u.dfid, u.done, u.stash = nil, nil, nil, nil end
    if not u.dug and day - (u.w or day) >= P.ruin_win and day - (u.lt or -1e9) >= P.ruin_win then R.ruin[sid] = nil end
  end
  R.next_launch = R.next_launch or (day + rnd(P.first_gap))
  if day >= R.next_launch then
    if M.launch(c, R, S, day) then R.next_launch = day + rnd(P.gap) else R.next_launch = day + 3 end
  end
end

function M.epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
function M.sync(S)   -- another world (save load; T-017: a new load gate epoch): do not touch the previous world (class H3 batch34)
  local ep = M.epoch()
  if M.rt.S == S and M.rt.E == ep then return end
  if M.rt.E ~= nil and M.rt.E ~= ep then
    local hands = {}
    for _, x in pairs(M.rt.champ) do if x.hd then hands[#hands + 1] = x.hd end end
    pcall(function() rawget(_G, "KMM_Gov").held_report(hands) end)
  end
  M.rt.S, M.rt.E = S, ep; M.rt.champ = {}
end

function M.tick()
  if live(M, "off") then return end
  local now = os.clock()
  if not started then started = now end
  if now - started < P.start_s or (last_chk and now - last_chk < P.check_s) then return end
  last_chk = now
  local c = C()
  if not (c and c.state and c.day) then return end
  local R, S = st()
  if not R or not data(c) then return end
  M.sync(S)
  local day = c.day()
  if type(day) ~= "number" then return end
  if last_day ~= math.floor(day) then last_day = math.floor(day); M.day_step(c, R, S, day) end
  if P.loot and not live(M.rt.loot, "off") then
    local okl, el = pcall(M.loot_tick, c, R, day)
    if not okl then log("ruinloot " .. why_p(down(M.rt.loot, "off", "KMM_RelicRace.ruinloot", el)) .. ": " .. tostring(el)) end
  end
  for _, e in pairs(R.exp) do M.visible_exp(c, R, day, e) end
  for fid, ch in pairs(R.champ) do M.visible_champ(c, R, day, fid, ch) end
end

M.run = function()
  local ok, err = pcall(M.tick)
  if not ok then
    M.stats.errors = M.stats.errors + 1
    log(why_p(down(M, "off", "KMM_RelicRace.module", err)) .. ": " .. tostring(err))
  elseif not M.off then h_ok("KMM_RelicRace.module") end
end

local function guarded(nm, fn) return function(...) local ok, e = pcall(fn, ...); if not ok then log(nm .. " " .. why_p(down(M, "off", "KMM_RelicRace.module", e)) .. ": " .. tostring(e)) end end end
if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function() local GVm = rawget(_G, "KMM_Gov"); if GVm and GVm.busy and GVm.busy() then return end if GVm and GVm.off and GVm.off("relicrace") then return end if GVm and GVm.mark then GVm.mark("relicrace") end M.run(); if GVm and GVm.mark then GVm.mark("-") end end)) end
KMM_RelicRace = M

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_RelicRace ~= nil then rawset(_G, "KMM_RelicRace", KMM_RelicRace) end
