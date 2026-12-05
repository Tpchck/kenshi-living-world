-- KMM_Self - NPC self-preservation near the player (step 1 of the offline build, 2026-11-12)
-- 1) a squad that has lost a share of fighters in battle (down/unconscious/dead) runs away (Blackboard:runAway);
-- 2) the weak avoid the strong: bandits fighting the player flee if the player's gear tier is above theirs by weak_tier_gap
--    (the tier is read from worn items through Inventory:getAllItems -> catalog tiers data/catalog.json);
-- 3) surrender: a broken gang (leader down, losses >= surrender_loss_share) drops the fight and scatters (Blackboard:runAway).
-- Flight thresholds by headcount are in the data - stream BEHAVIOR (FACTION run away ratio). Strength estimate before battle is a job for the C++ plugin.
-- Fail-safe: all in pcall; on the first error a function is disabled until the end of the session, the reason -> logs/debug.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local TAG = "[KMM_Self] "
local DISABLED = {}
local P, TIER, CFG, FLEE, SHT   -- SHT: shelter templates (review 3 B1)
local function log(msg) msg = TAG .. tostring(msg); if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end end
local function dlog(msg)
  local path = (CFG and CFG.params and CFG.params.guard and CFG.params.guard.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log")
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Self] ", tostring(msg), "\n"); f:close() end
  log(msg)
end
-- on_err (Y3, override): on error on_err(err) is called, the handler returns the fn result (nil = the core's vanilla value).
-- Without on_err (notifications) we return nothing: false from a notification silences the neighbouring handlers.
-- HEALTH (2026-11-15): a step refusal -> KMM_Gov core registry (key KMM_Self.<step>): pause 1/5/30 min and retry, not "until restart".
-- DISABLED - permanent only (no Gov: old behaviour). off(nm) - the step does not work now (disabled or paused).
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function off(nm)
  if DISABLED[nm] then return true end
  local g = HG(); if not g then return false end
  local ok, up = pcall(g.h_up, "KMM_Self." .. nm)
  return ok and up == false
end
local function h_ok(nm) local g = HG(); if g then pcall(g.h_ok, "KMM_Self." .. nm) end end
local function h_off(nm, why, kind) DISABLED[nm] = true; local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Self." .. nm, why, kind) end end
local function fail(nm, err)   -- step refusal: pause in the registry (returns seconds), without Gov - until restart (nil)
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Self." .. nm, err); if ok then p = r end end
  if type(p) == "number" then dlog(nm .. " failed, retry in " .. p .. " s: " .. tostring(err)); return p end
  if not DISABLED[nm] then DISABLED[nm] = true; dlog(nm .. " disabled until restart: " .. tostring(err)) end
  return nil
end
-- on_err (knockout window, core override): permanent off - re-registering the override from a tick is not proven (B3 I2/item 2)
local function guarded(nm, fn, on_err)
  return function(...)
    if off(nm) then return end
    local ok, res = pcall(fn, ...)
    if not ok then
      if on_err then
        h_off(nm, res, "override"); dlog(nm .. " disabled until restart: " .. tostring(res))
        pcall(on_err, res)
      else fail(nm, res) end
      return nil
    end
    if not on_err then h_ok(nm) end
    if on_err then return res end
  end
end
local function xz(v) if v then return v.x or v[1], v.z or v[3] end end
-- character key between frames: hand:toString() (BindingsReference "hand", game-verified: hand keys of Stock/Town). tostring(hand) of sol2 gives the address
-- of the userdata, and getHandle() returns a new copy every time - such a key does not match (review batch7 M1). A string - offline stubs.
local function hkey(ch)
  local h = ch:getHandle()
  if type(h) == "string" then return h end
  return h:toString()
end
local function rkey(r)   -- key of a snapshot record, cached in the record (field "hk" - only this meaning); API error -> false
  local v = rawget(r, "hk")
  if v == nil then
    local ok, k = pcall(hkey, r.ch)
    v = (ok and type(k) == "string" and k ~= "") and k or false
    rawset(r, "hk", v)
  end
  return v
end

-- Conductor bus events (PERF phase 1, emit only; subscribers later). A type in the conductor's EPHEMERAL (no journal) must be recorded there too:
--   self_retreat           { a = fid of the squad, b = fid of the enemy (faction_avoid) | nil, squad = platoon key, why = "flee"|"avoid"|"faction_avoid",
--                            n = fighters, down = down, loss = share down, pa/pb = faction strength (faction_avoid), player_tier = mean player tier (avoid), x, z }
--   self_surrender_attempt { a = fid, squad, mode = "runaway", n, down, loss, leader_down = true, x, z }
-- Emit under pcall, cfg.params.self.emit_events = false switches it off.
local function emit_ev(ev)
  if P and P.emit_events == false then return end
  local Cn = KMM_Conductor
  if not (Cn and Cn.emit) then return end
  local ok, err = pcall(Cn.emit, ev)
  if not ok and not off("emit") then fail("emit", err) end
end

-- snapshot of loaded NPCs: KMM_Gov.snapshot(ttl); no Gov / error -> own walk (same record format, cache for ttl)
local function s_core(ch, r)
  local pos = ch:getPosition()
  r.x, r.z = xz(pos)
  if not (r.x and r.z) then error("no pos") end
  r.dead = ch:isDead() and true or false
end
local function s_fac(ch, r)   -- the faction is optional: without it the record stays (fid = nil)
  local f = ch:getFaction(); local gd = f and (f:getData() or f.data)
  r.fid = gd and gd.stringID
end
local function s_plat(ch, r)
  local ap = ch:getPlatoon()
  r.ap = ap; r.pl = ap and ap.me
  local me = ap and (ap.me or ap)
  local k = me and me:getPlatoonStringID()
  r.pkey = (k and k ~= "") and k or ""
end
local S_LAZY = {
  down = function(r) return (r.dead or r.ch:isDown() or r.ch:isUnconcious()) and true or false end,
  unique = function(r) return r.ch:isUnique() and true or false end,
  h = function(r) return hkey(r.ch) end,
  combat = function(r) return r.ch:isInCombatMode(true, true) and true or false end,
}
local S_MT = { __index = function(r, k)
  local fn = S_LAZY[k]
  if not fn then return nil end
  local ok, v = pcall(fn, r)
  if not ok or v == nil then v = false end
  rawset(r, k, v)
  return v
end }
local OWN
local function own_snapshot(ttl)
  local now = os.clock()
    -- crash 2026-11-13: between frames the engine may delete a character - repeat only in the same frame (game time stamp)
  local okst, stamp = pcall(function() return getGameWorld():getTimeStamp() end)
  if okst and type(stamp) == "number" then
    if OWN and OWN.stamp == stamp and now - OWN.t >= 0 and now - OWN.t <= 0.25 then return OWN end
  elseif OWN and now - OWN.t >= 0 and now - OWN.t <= ttl then return OWN end
  local list, n = {}, 0
  for ch in pairs(getGameWorld():getCharacterUpdateList()) do
    local okp, isp = pcall(ch.isPlayerCharacter, ch)
    if okp and not isp then
      local r = { ch = ch }   -- ptr: frame (own snapshot, served again in the same frame only)
      if pcall(s_core, ch, r) then
        pcall(s_fac, ch, r)
        if not pcall(s_plat, ch, r) then r.pkey = "" end
        setmetatable(r, S_MT)
        n = n + 1; list[n] = r
      end
    end
  end
  OWN = { t = now, n = n, list = list, own = true }
  do local ok2, st2 = pcall(function() return getGameWorld():getTimeStamp() end); if ok2 then OWN.stamp = st2 end end
  return OWN
end
local function get_snap(ttl)
  local g = rawget(_G, "KMM_Gov")
  if g and g.snapshot then
    local ok, snap = pcall(g.snapshot, ttl)
    if ok and snap then return snap end
  end
  return own_snapshot(ttl)
end

local function init()
  if P then return true end
  local C = KMM_Conductor
  if not (C and C.cfg) then return false end
  CFG = C.cfg()
  if not (CFG and CFG.params) then return false end
  P = CFG.params.self or { enabled = false }
    -- T-001 E (playtest 22.11): flight threshold - the faction's run away ratio of squad size from the data (flee.json <- tools/streams/behavior.py)
  local okf, fj = pcall(function() return C.read_json and C.read_json("flee.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/flee.json")) end)
  FLEE = (okf and type(fj) == "table" and type(fj.factions) == "table") and fj.factions or {}
  SHT = (okf and type(fj) == "table" and type(fj.shelter) == "table") and fj.shelter or {}   -- review 3 B1: shelter templates (stream behavior)
  local nf = 0; for _ in pairs(FLEE) do nf = nf + 1 end
  log(string.format("loaded: enabled=%s flee_factions=%d (item tiers on first use)", tostring(P.enabled), nf))
  return true
end
-- S5: item tiers (traces.json, ~110 KB) - lazily at the first tier estimate, not in the first tick (startup peak under Gov);
-- if Traces has already parsed the same file - we take its table without a second parse
local function tiers()
  if TIER then return TIER end
  local T = rawget(_G, "KMM_Traces")
  local ok, t = pcall(function() return T and T.item_tiers and T.item_tiers() end)
  if ok and type(t) == "table" then TIER = t
  else
    local C = KMM_Conductor
    local tr = C.read_json("traces.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/traces.json")) or {}
    TIER = tr.item_tiers or {}
  end
  local n = 0; for _ in pairs(TIER) do n = n + 1 end
  log(string.format("item tiers: %d", n))
  return TIER
end

-- "Fearless" (playtest 2026-11-13: monsters retreating shout like humans, Mist Creatures must not flee):
-- runAway is a human order with shouts. We do not give it to animals, robots (skeletons, machines) and monsters/horrors
-- by race or faction name. The decision is cached per squad (platoon key) for the session; any API error -> "afraid" (as before).
-- B6 (2026-11-15): the squad's humans decide, not the first one at hand. A pack animal (Character:isAnimal() -> CharacterAnimal | nil,
-- BindingsReference "Character") is excluded from the decision: in the log "The Holy Nation (animal)" a bull forbade paladins to retreat.
-- A squad is "fearless" if it has no humanoids (a pack) or fearless ones (robot/race) are more than half of the humanoids, or the faction is on the list.
local FEAR = {}
local FEAR_RACE = "mist|crystal|fog|spider|beast|demon|daemon|undead|zombie|ghoul|wraith|horror|abomination|golem|construct|necron|tyranid|beak|leviathan|deadhive|sundemon|wendigo|monster|creature|drone"
local FEAR_FAC = "mist|crystal|fog|demon|daemon|necron|tyranid|undead|horror|creature|monster"
-- is the snapshot record an animal: cache in the record itself (the Gov snapshot is shared, field "animal" - only this meaning); API error -> human
local function is_animal(r)
  local v = rawget(r, "animal")
  if v == nil then
    local ok, a = pcall(function() return r.ch:isAnimal() end)
    v = (ok and a) and true or false
    rawset(r, "animal", v)
  end
  return v
end
local function fear_one(ch)   -- reason a humanoid is fearless (robot / race) or false; API error -> false
  local v = false
  local ok = pcall(function()
    local race = ch:getRace()
    if race and race.robot and not P.robots_flee then v = "robot"; return end
    local rn = race and race.data and race.data.name
    if type(rn) == "string" then
      local lrn = string.lower(rn)
      for w in string.gmatch(P.fearless_race_rx or FEAR_RACE, "[^|]+") do
        if string.find(lrn, w, 1, true) then v = "race:" .. rn; return end
      end
    end
  end)
  return ok and v or false
end
local function fear_fac(ch)
  local v = false
  local ok = pcall(function()
    local f = ch:getFaction()
    local gd = f and (f:getData() or f.data)
    local fn = gd and gd.name
    if type(fn) == "string" then
      for w in string.gmatch(P.fearless_faction_rx or FEAR_FAC, "[^|]+") do
        if string.find(string.lower(fn), w, 1, true) then v = "faction:" .. fn; return end
      end
    end
  end)
  return ok and v or false
end
local function fearless(key, recs)
  local v = FEAR[key]
  if v ~= nil then return v end
  local hum, nf, why, first = 0, 0, nil, nil
  for _, r in ipairs(recs) do
    if not is_animal(r) then
      hum = hum + 1
      first = first or r.ch
      local w = fear_one(r.ch)
      if w then nf = nf + 1; why = why or w end
    end
  end
  if hum == 0 then v = (#recs > 0) and "animal" or false
  elseif nf * 2 > hum then v = string.format("%s, %d/%d", why, nf, hum)
  else v = fear_fac(first) end
  FEAR[key] = v
  if v then dlog("fearless: squad " .. tostring(key) .. " (" .. tostring(v) .. ") - no retreat orders") end
  return v
end

-- mean tier of what is worn: inventory items known to the catalog (no catalog - nil)
local tier_cache = {}
local function char_tier(ch, key)
  local c = tier_cache[key]
  local now = os.clock()
  if c and now - c.t < 30 then return c.v end
  local sum, n = 0, 0
  local TIER = tiers()
  local items = ch:getInventory():getAllItems()
  for _, it in ipairs(items) do
    local okg, sid = pcall(function() return it:getGameData().stringID end)
    local t = okg and sid and TIER[sid]
    if t then sum, n = sum + t, n + 1 end
  end
  local v = (n > 0) and (sum / n) or nil
  tier_cache[key] = { t = now, v = v }
  return v
end

local acted = {}   -- squad key -> time of the last decision
local logged = {}  -- one debug.log line per squad and kind of decision per session
local stats = { flee = 0, avoid = 0, surrender = 0, faction_avoid = 0, ko_hold = 0, ko_release = 0,
                shelter = 0, shelter_none = 0, shelter_fail = 0 }
-- REV2: the weak avoid the strong between factions. A squad in battle whose faction, by the conductor's estimate (KMM_Conductor.power), is weaker than ratio of the strength of
-- a hostile faction from a nearby squad (<= avoid_dist) retreats (runAway) unless it outnumbers the enemy twofold. The strength estimate at the battle place is a plugin job.
local RG = { sq = {}, n = 0, logs = 0 }   -- T-016 regroup watch (sh_world clears it, so it is declared before)
local rg_mark    -- T-016: the regroup watch, defined below the shelter block (faction_avoid calls it too)
local sh_queue   -- review 3 B2: defined in the shelter block below; faction_avoid calls it (a later local function is a nil global here)
local function faction_avoid(groups, now)
  local C = KMM_Conductor
  if P.faction_avoid == false or not (C and C.power and C.rel and C.cfg) then return end
  local pf = C.cfg().player_faction
  local ratio, dmax = P.avoid_ratio or 0.4, P.avoid_dist or 1500
  for key, g in pairs(groups) do
    if g.combat and g.fid and g.fid ~= pf and not g.uniq and #g.standing > 0 and g.x and (not acted[key] or now - acted[key] > (P.cooldown_seconds or 60)) then
      local pg = C.power(g.fid)
      for k2, h in pairs(groups) do
        if k2 ~= key and h.combat and h.fid and h.fid ~= g.fid and h.x and g.n <= 2 * h.n
           and math.sqrt((g.x - h.x) ^ 2 + (g.z - h.z) ^ 2) <= dmax then
          local ph = C.power(h.fid)
          if ph > 0 and pg < ratio * ph and C.rel(g.fid, h.fid) <= -30 then
            acted[key] = now
            rg_mark(key, g, "faction_avoid", now)   -- T-016: before runAway, so the package read is the one the flight interrupts
            g.pl:getBlackboard():runAway()
            stats.faction_avoid = stats.faction_avoid + 1
            sh_queue(key, "faction_avoid")
            emit_ev({ type = "self_retreat", a = g.fid, b = h.fid, squad = key, why = "faction_avoid", n = g.n, down = g.down, loss = g.n > 0 and g.down / g.n or 0, pa = pg, pb = ph, x = g.x, z = g.z })
            logged[key] = logged[key] or {}
            if not logged[key].faction_avoid then logged[key].faction_avoid = true; dlog(string.format("faction_avoid: %s squad %s backs off from %s (power %.0f vs %.0f)", tostring(g.fid), key, tostring(h.fid), pg, ph)) end
            break
          end
        end
      end
    end
  end
end
local g_favoid = guarded("faction_avoid", faction_avoid)

-- T-003 (P1, the hunted world), part 2 step 2: a squad that ran has a place to run to. runAway alone leaves a homeless squad
-- (drifters, caravans of the homeless spawns: 104 of the 110 shelter templates of stream behavior) running nowhere.
-- shelter_delay_s after its runAway (flee / avoid / faction_avoid; a surrender scatters) the squad, found again by its platoon
-- key in a later scan (no pointer kept between scans), gets a shelter town: its own faction's nearest town
-- (FactionWarMgr:getNearestTown), else the nearest town of a non-hostile owner from the conductor model (that owner's
-- getNearestTown at the town position gives the object); type outpost / town / village / ruins (TownBase.townType 1-4), not
-- farther than shelter_max_dist. Then only Blackboard.targetTown = town (review 3 B1: the package is not replaced, a replaced
-- package lives in the saved Blackboard and never ends): the squad's own signal package "KMM Retreat and refresh" (stream
-- behavior, SIG_SQUAD_NOT_INTACT) walks it there by its leader goal "travel to target town slow" after Go Home Town, ends by
-- itself and the squad returns to its own package. Only squads of the shelter templates (flee.json "shelter"), never a
-- persistent squad of Traces (NAT), a Predators hold row or a campaign squad. The fallback town owner must be known to the
-- conductor model as not hostile and not an engine enemy (S1). The town lookup and the targetTown write are new in game: each
-- under the shared crash lock KMM_Gov.probe_call (state/probe_shelter_town, probe_shelter_target). Log: debug.log
-- "shelter: <squad> -> <town> (<type>, <dist>)" and 60-120 s later "shelter walk: <squad> d0 -> d1, package <name>" (S5).
local SH = { pend = {}, logs = 0, walk = {}, nwalk = 0, S = nil, skip = {}, now = nil }   -- now: the current scan's clock (T-016)
local SH_TYPE = { [1] = "outpost", [2] = "town", [3] = "village", [4] = "ruins" }
local function sh_gov() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.probe_call) == "function" then return g end end
local function sh_log(msg) if SH.logs < (P.shelter_log_max or 60) then SH.logs = SH.logs + 1; dlog(msg) end end
local function sh_town_of(fo, x, z)   -- TownBase | nil (inside probe_call)
  return fo and fo.warMgr and fo.warMgr:getNearestTown({ x = x, y = 0, z = z }) or nil
end
local function sh_desc(t, x, z)   -- type name | nil (wrong type), name, distance
  local okt, ty = pcall(function() return t.townType end)
  local tn = okt and tonumber(ty) or nil
  if tn ~= nil and not SH_TYPE[tn] then return nil end
  local okn, nm = pcall(function() return t:getName() end)   -- T-016: the field read gave "?"; getName as Rumors/Traces
  local okp, tx, tz = pcall(function() local p = t:getPosition(); return p.x, p.z end)
  local d = (okp and tx) and math.sqrt((tx - x) ^ 2 + (tz - z) ^ 2) or nil
  return tn and SH_TYPE[tn] or "?", (okn and nm) and tostring(nm) or "?", d, okp and tx or nil, okp and tz or nil
end
-- review 3 S1: a fallback owner must be in the conductor model for this pair (KC.rel gives 0 for unknown pairs) and >= 0,
-- and not an enemy for the engine (FactionRelations:isEnemy, as KMM_Traces prey)
local function sh_friend(C, fid, owner)
  if fid == owner then return true end
  local okS, S = pcall(C.state)
  local rv = okS and S and S.rel and S.rel[fid] and S.rel[fid][owner]
  if type(rv) ~= "number" or rv < 0 then return false end
  local oke, en = pcall(function()
    local fm = getGameWorld().factionMgr
    local a, b = fm:getFactionByStringID(fid), fm:getFactionByStringID(owner)
    return a and b and a.relations and a.relations:isEnemy(b)
  end)
  return not (oke and en == true)
end
local function sh_pick(fid, x, z)   -- town, type, name, dist | nil, why
  local Gv = sh_gov()
  if not Gv then return nil, "no Gov" end
  local maxd = P.shelter_max_dist or 12000
  local ok, t = Gv.probe_call("shelter_town", function()
    return fid and sh_town_of(getGameWorld().factionMgr:getFactionByStringID(fid), x, z) or nil
  end)
  if ok == false and t == "off" then return nil, "lookup off" end
  if ok and t then
    local ty, nm, d, tx, tz = sh_desc(t, x, z)
    if ty and (not d or d <= maxd) then return t, ty, nm, d, tx, tz end
  end
  -- homeless faction: nearest town of an owner not hostile to it (conductor model), the object through that owner's war manager
  local C = KMM_Conductor
  if not (C and C.towns and C.state and C.cfg) then return nil, "no own town" end
  if not fid then return nil, "no faction" end
  local pf = C.cfg().player_faction
  local best, bd
  for _, i in ipairs(C.towns()) do
    if i.owner and i.owner ~= pf and i.x and i.z and sh_friend(C, fid, i.owner) then
      local d = math.sqrt((i.x - x) ^ 2 + (i.z - z) ^ 2)
      if d <= maxd and (not bd or d < bd) then best, bd = i, d end
    end
  end
  if not best then return nil, "no town in reach" end
  local ok2, t2 = Gv.probe_call("shelter_town", function()
    return sh_town_of(getGameWorld().factionMgr:getFactionByStringID(best.owner), best.x, best.z)
  end)
  if not (ok2 and t2) then return nil, "no town object" end
  local ty, nm, d, tx, tz = sh_desc(t2, x, z)
  if not ty then return nil, "wrong town type" end
  return t2, ty, nm, d or bd, tx or best.x, tz or best.z
end
-- review 3 B1 (a): whose squad may be sheltered -> true | false, why
local function sh_ours(key, g)
  local okt, ts = pcall(function() local tp = g.pl.squadTemplate; return tp and tp.stringID end)
  if not (okt and type(ts) == "string" and SHT and SHT[ts]) then return false, "not a shelter template", okt and ts or nil end
  local T = rawget(_G, "KMM_Traces")
  if T and T.persistent then local okn, has = pcall(T.persistent, key); if okn and has then return false, "persistent squad of Traces" end end
  local C = KMM_Conductor
  local okS, S = pcall(function() return C and C.state and C.state() end)
  local rows = okS and S and S.ext and S.ext.pred_sq
  if type(rows) == "table" then for _, r in ipairs(rows) do if type(r) == "table" and r.k == key then return false, "Predators hold" end end end
  local okc, camp = pcall(function() return g.pl:hasCampaign() end)
  if okc and camp ~= nil and camp ~= false then return false, "campaign squad" end
  return true
end
local function shelter(key, g)
  local mine, why, ts = sh_ours(key, g)
  if not mine then
    stats.shelter_skip = (stats.shelter_skip or 0) + 1
    local n = (SH.skip[why] or 0) + 1; SH.skip[why] = n; SH.last = why
    if n == 1 or n == 10 or n == 100 or n == 1000 then   -- sign: skips by reason (all "not a shelter template" = squadTemplate read wrong)
      local parts = {}
      for w, c in pairs(SH.skip) do parts[#parts + 1] = w .. "=" .. c end
      table.sort(parts)
      dlog(string.format("shelter skip: %s (squad %s, template %s); by reason: %s", why, key, tostring(ts), table.concat(parts, ", ")))
    end
    return
  end
  local t, ty, nm, d, tx, tz = sh_pick(g.fid, g.x, g.z)
  if not t then
    stats.shelter_none = stats.shelter_none + 1
    sh_log(string.format("shelter: %s squad %s has none (%s)", tostring(g.fid), key, tostring(ty)))
    return
  end
  local okb, board = pcall(function() return g.pl:getBlackboard() end)
  if not (okb and board) then stats.shelter_fail = stats.shelter_fail + 1; return end
  local okw = sh_gov().probe_call("shelter_target", function() board.targetTown = t end)
  if not okw then
    stats.shelter_fail = stats.shelter_fail + 1
    sh_log(string.format("shelter: %s -> %s failed (targetTown)", key, nm))
    return
  end
  stats.shelter = stats.shelter + 1
  sh_log(string.format("shelter: %s -> %s (%s, %.0f)", key, nm, ty, d or -1))
  if tx and tz and SH.nwalk < (P.shelter_walk_max or 20) then   -- S5: does the squad really walk there
    SH.nwalk = SH.nwalk + 1
    SH.walk[key] = { t = SH.now or os.clock(), d0 = d or -1, x = tx, z = tz, town = nm }   -- T-016: the scan's time, not a later clock
  end
end
local g_shelter = guarded("shelter", shelter)
function sh_queue(key, why)   -- after runAway: the squad gets its shelter in a later scan (the local declared above faction_avoid)
  if P.shelter ~= false and why ~= "surrender" and not SH.pend[key] then SH.pend[key] = SH.now or os.clock() end
end
local function world_epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
local function sh_world()   -- review 3 N1: another world (load without restart; T-017: or a new load-gate epoch): platoon keys are reused, forget pending ones
  local C = KMM_Conductor
  local okS, S = pcall(function() return C and C.state and C.state() end)
  S = okS and S or nil
  local ep = world_epoch()
  if S ~= nil and SH.S ~= nil and (S ~= SH.S or ep ~= SH.E) then SH.pend, SH.walk = {}, {}; RG.sq, RG.n = {}, 0 end
  if S ~= nil then SH.S, SH.E = S, ep end
end
local function sh_walk(groups, now)   -- S5: one line per sheltered squad 60-120 s after the target town was written
  local lo, hi = P.shelter_walk_s or 60, (P.shelter_walk_s or 60) * 2
  for key, w in pairs(SH.walk) do
    if now < w.t or now - w.t > hi then
      SH.walk[key] = nil
      dlog(string.format("shelter walk: %s d0 %.0f -> not in the scan after %.0f s (left the loaded area or gone)", key, w.d0, hi))
    elseif now - w.t >= lo then
      local g = groups[key]
      if g and g.pl and g.x then
        SH.walk[key] = nil
        local okn, pn = pcall(function() return g.pl:getBlackboard():getCurrentAIPackageName() end)
        dlog(string.format("shelter walk: %s d0 %.0f -> %.0f to %s after %.0f s, package %s", key, w.d0,
             math.sqrt((g.x - w.x) ^ 2 + (g.z - w.z) ^ 2), tostring(w.town), now - w.t, okn and tostring(pn) or "?"))
      end
    end
  end
end
local function sh_step(groups, now)
  local delay = P.shelter_delay_s or 8
  for key, t0 in pairs(SH.pend) do
    if now < t0 or now - t0 > delay * 10 then SH.pend[key] = nil   -- clock jump, or the squad stayed out of the scan radius: forget
    elseif now - t0 >= delay then
      local g = groups[key]
      if g and g.pl and g.x then SH.pend[key] = nil; g_shelter(key, g) end
    end
  end
end

-- T-016 (owner 26.11: panic, flight, retreat and regroup must work): the regroup after a flight is the engine's own — runAway
-- ends, the squad's signal package (KMM Retreat and refresh of stream behavior for the shelter templates: home town, medic,
-- pick up the leader) ends by itself and the squad returns to its own package. Nothing is written here; this watches it:
-- a squad that ran (flee / avoid / faction_avoid) and is seen again out of combat with regroup_share of its people on their
-- feet logs "regroup: <squad> ..." with its package at the flight and now; seen no more in regroup_max_s -> one line why.
local function rg_log(msg) if RG.logs < (P.regroup_log_max or 40) then RG.logs = RG.logs + 1; dlog(msg) end end
local function rg_pkg(pl)
  local ok, pn = pcall(function() return pl:getBlackboard():getCurrentAIPackageName() end)
  return ok and pn ~= nil and tostring(pn) or "?"
end
function rg_mark(key, g, why, now)   -- right before runAway; the package read is the one the flight interrupts
  if RG.sq[key] or RG.n >= (P.regroup_watch_max or 40) then return end
  RG.n = RG.n + 1
  RG.sq[key] = { t = now, fid = g.fid, why = why, n = g.n, down = g.down, pkg = rg_pkg(g.pl) }
end
local function rg_step(groups, now)
  local lo, hi, share = P.regroup_min_s or 30, P.regroup_max_s or 600, P.regroup_share or 0.6
  for key, w in pairs(RG.sq) do
    local g = groups[key]
    if now < w.t or now - w.t > hi then
      RG.sq[key] = nil
      if w.last then rg_log(string.format("regroup: %s %s still retreating after %.0f s, package %s (%s)", key, tostring(w.fid), hi, w.last, w.why))
      else rg_log(string.format("regroup: %s %s not seen standing within %.0f s (%s; out of the loaded area, scattered or dead)", key, tostring(w.fid), hi, w.why)) end
    elseif g and not g.combat and g.rg_n and g.rg_n > 0 and now - w.t >= lo and g.rg_up / g.rg_n >= share then
      local pk = rg_pkg(g.pl)   -- review T-016: still on the retreat package = still running, not regrouped
      if pk:find(P.regroup_retreat_rx or "[Rr]etreat") then w.last = pk
      else
        RG.sq[key] = nil
        rg_log(string.format("regroup: %s %s back on its feet %d/%d after %.0f s (ran %s at %d/%d down), package %s -> %s",
          key, tostring(w.fid), g.rg_up, g.rg_n, now - w.t, w.why, w.down, w.n, w.pkg, pk))
      end
    end
  end
end
local g_regroup = guarded("regroup", rg_step)

-- Y3 (package 7): DEFEATED WINDOW. A defeated NPC near the player does not jump up at once: the player has a short window - to bind, search,
-- finish off or leave (release). Who won - the core: field Character.lastGuyWhoDefeatedMe (hand, BindingsReference "Character").
-- We hold only: (a) those defeated by a player character (isPlayerCharacter of the winner); (b) a fight of competitors near the player - the defeated
-- or the winner from a Nemesis rival squad (platoon key o.pk from KMM_Nemesis.rivals()). Candidates - only from squads that were in battle
-- within ko_fight_window_s (a mark in the scan), within ko_hold_r of the player; outsiders without engine calls.
-- Freshness (review batch7 M2): the field keeps the LAST winner, so the winner must be alive and within ko_win_r of the defeated,
-- and the defeated must have been seen standing in this battle (mark KO.up within ko_fight_window_s): one who fell from hunger or a beast near an old
-- winner is not our case.
-- The lever is the override MedicalSystem::canGetUpWakeUp(self, defaultVal) (CallbacksReference, Override): false = "does not get up yet",
-- nil = the vanilla answer. Hot path: the handler is registered ONLY while there are held ones (Events.on at the first, Events.off
-- in the tick after the last); inside - defaultVal=false or an empty table -> nil without engine calls; otherwise me -> getHandle -> toString ->
-- table by key (O(1), 3 engine accesses) and comparison with the fallback real-time limit.
-- Limit (review batch7 H1): no longer than ko_hold_s (<=60) seconds of real time at speed 1x from the moment of taking = game hours
-- (getTimeStamp_inGameHours) x getLengthOfHourInRealSeconds. A game second is many times shorter than a real one: the old limit in game seconds
-- released at the very first scan. Pause does not spend the window, speed-up shortens it in real seconds (the game progress is the same). No hour length -
-- the real clock os.clock; no game time - no window. The scan step is taken with a margin of at most a quarter of the window. The fallback real-time
-- limit ko_hard_real_s is checked by the override itself (if the scan stalled). No more than ko_hold_max at once; a character - no more often than once per 10 min.
-- Release: bound (isChained), dead, player farther than ko_release_r, got up by himself, vanished, timeout, world change.
-- Character keys - hand:toString() (hkey/rkey), not tostring(hand) (M1).
-- B3: one window per character - one window per character.
-- An error in the override or in the window scan -> all released, the handler removed in the next tick, the window off until restart.
-- debug.log markers: "KO hold:" / "KO release:" (asks = how many times the core asked during the hold - a measure of override frequency in game).
-- 23.11 (playtest 22.11: 7 holds, asks=0): the core calls canGetUpWakeUp on a worker thread, and KenshiLua does not let Lua in there and leaves
-- the engine's answer (CallbacksReference, Threading). The hold is answered by the plugin: KMM_Native.ko_hold(medical, seconds) puts the MedicalSystem into a
-- thread-safe set with a deadline, the canGetUpWakeUp hook in KMM_Native answers "does not get up yet" until the deadline; release - ko_release.
-- In "KO release:" native=<hook answers during the hold> (growth of the hook counter; with simultaneous holds - shared). No hook (old DLL,
-- rules/features.json native.ko_hook=false) - the core's fallback lever MedicalSystem:knockoutForceTimer(window) at the moment of taking (ko_force_timer).
-- S1 (2026-11-15): one hold per character per battle - KO.once[hand:toString()] = moment of taking, repeat not earlier than ko_once_s (120) real
-- seconds, whatever happens to the seen record (world change, failure). In the "KO hold:" line - key=<key tail>: namesakes (the "Fogman" horde) are distinguishable.
local KO = { hold = {}, n = 0, seen = {}, fight = {}, up = {}, once = {}, hook = nil, perm = false, off = false, S = nil,
             rpk = nil, rpk_t = -1e9, g_last = nil, g_step = 0, logs = 0, prune_t = -1e9, notime = false, lh = nil }
local function ko_p(k, d) local v = P and P[k]; if v == nil then return d end; return v end
local function ko_log(msg)
  if KO.logs >= ko_p("ko_log_max", 300) then return end
  KO.logs = KO.logs + 1
  dlog(msg)
end
local function ko_override(med, dv)
  KO.calls = (KO.calls or 0) + 1
  if KO.calls == 1 then dlog("KO hold: first canGetUpWakeUp call reached Lua (registered with workerThread)") end   -- 2026-11-15 game: asks=0 in all holds - the call counter tells "the core does not call" from "the character was not recognised"
  if not dv or KO.n == 0 then return nil end
  if KO.loading then return nil end   -- LOAD GATE: vanilla while loading (flag set by ko_maint on the main thread; the override reads no engine gate)
  local me = med.me
  if not me then KO.miss_me = (KO.miss_me or 0) + 1; return nil end
  local e = KO.hold[hkey(me)]
  if not e then KO.miss_key = (KO.miss_key or 0) + 1; return nil end
  if os.clock() > e.hard then return nil end
  e.asks = e.asks + 1
  return false
end
-- window time: seconds of real time at speed 1x (game hours x hour length in real seconds); nil - there is no game time
local function ko_now()
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if not (ok and type(h) == "number") then return nil end
  if KO.lh == nil then
    local okl, lh = pcall(function() return getGameWorld():getLengthOfHourInRealSeconds() end)
    if okl and type(lh) == "number" and lh >= 1 and lh <= 36000 then
      KO.lh = lh; dlog(string.format("KO hold: game hour = %.1f real s at 1x - window on game clock", lh))
    else
      KO.lh = false; dlog("KO hold: getLengthOfHourInRealSeconds unavailable (" .. tostring(lh) .. ") - window on real clock")
    end
  end
  if KO.lh then return h * KO.lh end
  return os.clock()
end
local function ko_nat() local n = rawget(_G, "KMM_Native"); if type(n) == "table" and type(n.ko_hold) == "function" then return n end end
local function ko_nasks()
  local n = ko_nat(); if not n then return nil end
  local ok, st = pcall(n.ko_stats)
  st = ok and type(st) == "table" and st or nil
  return st and st.asks or nil, st
end
local function ko_release(k, e, why, gnow)
  KO.hold[k] = nil; KO.n = KO.n - 1
  KO.seen[k] = { t = os.clock(), n = 0, done = true }
  stats.ko_release = stats.ko_release + 1
  local na, nc, nm, nn = nil, nil, nil, nil
  if e.native then
    local n = ko_nat()
    local okr, ra, rn = false, nil, nil
    if n then local _h; okr, _h, ra, rn = pcall(n.ko_release, e.med) end
    local a1, st1 = ko_nasks()
    -- T-008: asks of this hold come from the plugin entry itself (v2.7.1); an older DLL gives only the global counter, taken as a difference
    if okr and type(ra) == "number" then na = ra elseif a1 and e.na0 then na = a1 - e.na0 end
    if okr and type(rn) == "number" and rn >= 0 then nn = rn end
    local s0 = e.st0
    -- calls/miss of the hook during the hold separate "engine never asked" from "asked about another pointer"; "-" when the DLL lacks the field
    if st1 and s0 and st1.calls and s0.calls then nc = st1.calls - s0.calls end
    if st1 and s0 and st1.miss and s0.miss then nm = st1.miss - s0.miss end
    -- T-015 L2 review: the plugin hold counts as proven only after its hook really answered (asks > 0) in this session; until then the core lever stays on
    if na and na > 0 and not KO.native_ok then KO.native_ok = true; ko_log(string.format("KO native hold confirmed: the hook answered %d asks, the core timer lever is off now", na)) end
  end
  -- the label names the path that really answered: asks=0 means the plugin held nothing, no number means it is unknown
  local via = "lua"
  if e.native then
    via = (na == nil) and "native?" or (na == 0 and "native-idle" or "native")
    if e.timer then via = via .. "+timer" end
  elseif e.timer then via = "timer" end
  ko_log(string.format("KO release: %s why=%s held=%.0fs asks=%d native=%s via=%s hook_calls=%s hook_miss=%s near=%s (override calls=%d miss_me=%d miss_key=%d) hook_total=%s", tostring(e.nm), why,
    (gnow and gnow >= e.g0) and (gnow - e.g0) or -1, e.asks + (na or 0), na and tostring(na) or "-", via,
    nc and tostring(nc) or "-", nm and tostring(nm) or "-", nn and tostring(nn) or "-", KO.calls or 0, KO.miss_me or 0, KO.miss_key or 0,
    (st1 and st1.calls) and tostring(st1.calls) or "-"))   -- R6: all calls of the plugin hook since launch; 0 = the hooked address is never run
end
local function ko_reset(why, gnow)
  for k, e in pairs(KO.hold) do ko_release(k, e, why, gnow) end
  KO.hold = {}; KO.n = 0
  local n = ko_nat(); if n then pcall(n.ko_release) end
end
local function ko_shutdown(reason)
  if KO.off then return end
  KO.off = true
  pcall(ko_reset, "off")
  KO.hold = {}; KO.n = 0
  dlog("KO hold disabled until restart: " .. tostring(reason))
end
local function ko_fail(err) ko_shutdown("override: " .. tostring(err)) end
local function ko_hook_on()
  if KO.hook or KO.perm then return true end
  if not (Events and Events.on) then ko_shutdown("no Events.on"); return false end
  local ok, id = pcall(function() return Events.on("MedicalSystem::canGetUpWakeUp", guarded("ko_override", ko_override, ko_fail), { workerThread = true }) end)
  if not ok then ko_shutdown("Events.on: " .. tostring(id)); return false end
  if id == nil then KO.perm = true; dlog("KO hold: override handler id missing - stays registered (idle cost: one table check)")
  else KO.hook = id end
  return true
end
-- tick: remove the handler when there is nobody to hold or the window is off (not from the override itself: there the core walks the handler list)
local function ko_maint()
  do local GVb = rawget(_G, "KMM_Gov"); KO.loading = (GVb and GVb.busy and GVb.busy()) and true or false end
  if KO.n > 0 then
    if ko_p("ko_hold", true) == false then pcall(ko_reset, "off")
    elseif DISABLED.scan or DISABLED.ko_hold then ko_shutdown("scan stopped")
    elseif off("scan") then pcall(ko_reset, "scan paused") end   -- HEALTH: scan paused - release the held ones, the window is alive
  end
  if KO.hook and (KO.off or (KO.n == 0 and not KO.boot)) and Events and Events.off then   -- registration at load (KO.boot) is removed only when the window is switched off
    local id = KO.hook; KO.hook = nil
    pcall(Events.off, id)
  end
end
local function ko_rivals(now)
  if now - KO.rpk_t < 30 and now >= KO.rpk_t then return KO.rpk end
  KO.rpk_t = now; KO.rpk = nil
  local NM = rawget(_G, "KMM_Nemesis")
  local ok, list = pcall(function() return NM and NM.rivals and NM.rivals() end)
  if ok and type(list) == "table" then
    local s, n = {}, 0
    for _, o in ipairs(list) do
      if type(o) == "table" and type(o.pk) == "string" and o.pk ~= "" and o.pk ~= "?" then s[o.pk] = true; n = n + 1 end
    end
    if n > 0 then KO.rpk = s end
  end
  return KO.rpk
end
-- who won: only the core; the winner is alive and near the defeated (the field keeps the last winner); nil - not our case
local function ko_judge(r, rpk)
  local hd = r.ch.lastGuyWhoDefeatedMe
  local w = hd and hd:getCharacter()
  if not w or w:isDead() then return nil end
  local wx, wz = xz(w:getPosition())
  local wr = ko_p("ko_win_r", ko_p("ko_hold_r", 2500))
  if not (wx and wz) or (wx - r.x) ^ 2 + (wz - r.z) ^ 2 > wr * wr then return nil end
  if w:isPlayerCharacter() then return "player", w end
  if rpk then
    if r.pkey ~= "" and rpk[r.pkey] then return "rival_down", w end
    local ap = w:getPlatoon()
    local me = ap and (ap.me or ap)
    local k = me and me:getPlatoonStringID()
    if k and rpk[k] then return "rival_win", w end
  end
  return nil
end
local function ko_prune(now)
  if now - KO.prune_t < 60 and now >= KO.prune_t then return end
  KO.prune_t = now
  for k, v in pairs(KO.seen) do if now - v.t > 600 or now < v.t then KO.seen[k] = nil end end
  for k, t in pairs(KO.fight) do if now - t > 120 or now < t then KO.fight[k] = nil end end
  for k, t in pairs(KO.up) do if now - t > 120 or now < t then KO.up[k] = nil end end
  local og = math.max(120, ko_p("ko_once_s", 120))
  for k, t in pairs(KO.once) do if now - t > og or now < t then KO.once[k] = nil end end
end
-- kc: snapshot records of squads that were in battle recently, within ko_hold_r of the player (collected by scan)
local function captive_of(ch)   -- R12: the one reader (KMM_Gov.captive); nil = unreadable
  local g = rawget(_G, "KMM_Gov")
  if type(g) == "table" and type(g.captive) == "function" then return g.captive(ch) end
end

local function ko_step(kc, px, pz, now)
  if KO.off then return end
  if ko_p("ko_hold", true) == false then if KO.n > 0 then ko_reset("off") end; return end
  ko_prune(now)
    -- world change (another save without restart): handles of the previous world are not kept
  local C = KMM_Conductor
  local okS, S = pcall(function() return C and C.state and C.state() end)
  S = okS and S or nil
  if S ~= nil then
    local ep = world_epoch()
    if KO.S ~= nil and (S ~= KO.S or ep ~= KO.E) then
      if ep ~= KO.E and KO.n > 0 then
        local hands = {}
        for _, e in pairs(KO.hold) do hands[#hands + 1] = e.hd end
        pcall(function() rawget(_G, "KMM_Gov").held_report(hands) end)
      end
      if KO.n > 0 then ko_reset("world") end
      KO.seen, KO.fight, KO.up, KO.once, KO.g_last, KO.g_step, KO.lh = {}, {}, {}, {}, nil, 0, nil
    end
    KO.S, KO.E = S, ep
  end
  local lim = math.min(ko_p("ko_hold_s", 30), 60)
  local gnow
  if KO.n > 0 then
    gnow = ko_now()
    if gnow and KO.g_last then local d = gnow - KO.g_last; if d >= 0 and d < 120 then KO.g_step = d end end
    KO.g_last = gnow
    local pad = math.min(KO.g_step, lim * 0.25)   -- scan step with a margin: the hold will not step over the limit and will not be cut by more than a quarter
    local rr2 = ko_p("ko_release_r", 4000) ^ 2
    for k, e in pairs(KO.hold) do
      local why
      if not gnow then why = "no_time"
      elseif gnow < e.g0 or gnow - e.g0 + pad >= lim then why = "timeout"
      else
        local okc, ch = pcall(function() return e.hd:getCharacter() end)
        if not okc or not ch then why = "gone"
        else
          local okv, w2 = pcall(function()
            if ch:isDead() then return "dead" end
            local cp = captive_of(ch)
            if cp and cp.chained then return "tied" end
            local x, z = xz(ch:getPosition())
            if not x or (x - px) ^ 2 + (z - pz) ^ 2 > rr2 then return "left" end
            if not (ch:isDown() or ch:isUnconcious()) then return "up" end
            return nil
          end)
          if okv then why = w2 else why = "err" end
        end
      end
      if why then ko_release(k, e, why, gnow) end
    end
  end
  if #kc == 0 then return end
  local pf = CFG and CFG.player_faction
  local kwin = ko_p("ko_fight_window_s", 30)
    -- M2: who stood in this battle - mark KO.up (key hand:toString, no more than ko_up_max calls per scan)
  local ub = ko_p("ko_up_max", 24)
  for _, r in ipairs(kc) do
    if ub <= 0 then break end
    if not r.dead and (pf == nil or r.fid ~= pf) and not r.down then
      ub = ub - 1
      local k = rkey(r)
      if k then KO.up[k] = now end
    end
  end
  local maxn = ko_p("ko_hold_max", 6)
  if KO.n >= maxn then return end
  local budget = ko_p("ko_judge_max", 12)
  local rpk
  for _, r in ipairs(kc) do
    if KO.n >= maxn or budget <= 0 then break end
    if not r.dead and (pf == nil or r.fid ~= pf) and r.down then
      local k = rkey(r)
      local up = k and KO.up[k]
      if k and not KO.hold[k] and up and now - up <= kwin and now >= up then
        local sn, o1 = KO.seen[k], KO.once[k]
        local skip = (o1 and now - o1 < math.max(120, ko_p("ko_once_s", 120)) and now >= o1)
          or (sn and now >= sn.t and ((sn.done and now - sn.t < 600) or (not sn.done and sn.n >= 3 and now - sn.t < 120)))
        if not skip and not is_animal(r) then
          budget = budget - 1
          if not gnow then
            gnow = ko_now()
            if not gnow then
              if not KO.notime then KO.notime = true; dlog("KO hold: no game time (getTimeStamp_inGameHours) - no window") end
              return
            end
          end
          if rpk == nil then rpk = ko_rivals(now) or false end
          local okj, why, w = pcall(ko_judge, r, rpk or nil)
          local okh, hd = pcall(function() return r.ch:getHandle() end)
          local okp, isp = pcall(function() return r.ch:isPlayerCharacter() end)
          if okj and why and okh and hd and okp and not isp then
            if not ko_hook_on() then return end
            local _, nm = pcall(function() return r.ch:getName() end)
            local _, wn = pcall(function() return w:getName() end)
            local e = { hd = hd, g0 = gnow, hard = now + math.max(ko_p("ko_hard_real_s", 90), lim + 15), asks = 0, why = why, nm = nm or k }
                        -- the plugin holds on the worker thread (window in real seconds at 1x - limit lim, the same as in the scan); no hook - the core timer
            local okm, med = pcall(function() return r.ch:getMedical() end)
            local nat = okm and med and ko_nat()
            if nat and ko_p("ko_native", true) ~= false then
              local okh2, held = pcall(nat.ko_hold, med, lim)
              if okh2 and held then
                e.native, e.med, e.via = true, med, "native"
                local a0, st0 = ko_nasks(); e.na0, e.st0 = a0, st0
              end
            end
            -- T-015 L2: the core's own lever (knockoutForceTimer) is the fallback: it is pulled when the plugin did not take the hold, and while the plugin hook
            -- has not answered a single ask in this session (KO.native_ok; the only sample so far was "asks=0 native=0"), and only when the core timer is
            -- shorter than the window (knockoutTimer unit: [?] docs/engine/lua-and-native.md); before->after is logged
            local tb, ta = nil, nil
            if okm and med and not (e.native and KO.native_ok) and ko_p("ko_force_timer", true) ~= false then
              local okt, cur = pcall(function() return med.knockoutTimer end)
              tb = okt and type(cur) == "number" and cur or nil
              if tb == nil or tb < lim then
                if pcall(function() med:knockoutForceTimer(lim) end) then
                  local oka, aft = pcall(function() return med.knockoutTimer end)
                  ta = oka and type(aft) == "number" and aft or nil
                  if ta ~= nil and ta >= lim then e.timer = true end
                end
              else ta = tb end
            end
            e.via = e.native and (e.timer and "native+timer" or "native") or (e.timer and "timer" or "lua")
            local tl = (tb ~= nil or ta ~= nil) and string.format(" timer=%s->%s", tb and string.format("%.1f", tb) or "?", ta and string.format("%.1f", ta) or "?") or ""
            KO.hold[k] = e
            KO.n = KO.n + 1; KO.once[k] = now
            if KO.g_last == nil or KO.n == 1 then KO.g_last = gnow end   -- the scan step is measured from the taking, not from the previous window
            stats.ko_hold = stats.ko_hold + 1
            ko_log(string.format("KO hold: %s (%s) by %s why=%s limit=%ds via=%s%s key=%s", tostring(nm or k), tostring(r.fid), tostring(wn or "?"), why, lim,
                                 e.via, tl, tostring(k):sub(-24)))
          else
            KO.seen[k] = { t = now, n = (sn and not sn.done and sn.n or 0) + 1 }
          end
        end
      end
    end
  end
end
local g_ko = guarded("ko_hold", ko_step, function(err) ko_shutdown("ko_hold: " .. tostring(err)) end)

-- ADR 0009 "warbands differ by what they do to the beaten", v1 (observation only, nothing is written to any squad):
-- an NPC squad that fought in the last rout_window_s with people on their feet and now has none standing is routed.
-- The winner is the engine's own Character.lastGuyWhoDefeatedMe of up to rout_judge downed members, fresh as in ko_judge:
-- alive, not farther than rout_win_r from the downed, not of the routed squad; the most named winner squad wins the vote.
-- Its class (slaver / cannibal / hunter / bandit) comes from its squad template, else from its current AI package
-- (params.self.rout_classes, derived offline from the goals of the vanilla packages: Capture Slaves / Carry wounded
-- slaves -> slaver, Dead guys go in the pot / Find and kidnap -> cannibal, Looting corpses -> bandit, the Bounty hunters
-- template -> hunter); a player character is class "player", anything else "other".
-- debug.log "rout: ..." and model event "rout"; rout_fate_s later the members are found again by hand:toString() in the
-- snapshot (no pointer kept between scans) -> "fate: ... -> dead|carried|kidnapped|caged|free|unknown" and event "rout_fate".
-- Every read new in game runs first under the shared crash lock KMM_Gov.probe_call (one key per call: rout_defeater,
-- rout_template, rout_pkg, fate_state). Memory only (no save field); a new world or load-gate epoch forgets it.
local RT = { pend = {}, n = 0, done = {}, stand = {}, logs = 0, S = nil, E = nil }
local RT_DEF = {   -- vanilla data (gamedata.base, Newwworld.mod) 27.11; params.self.rout_classes overrides it
  tpl = { ["1161-gamedata.base"] = "slaver", ["18919-gamedata.base"] = "slaver", ["2206-gamedata.base"] = "slaver", ["3330-gamedata.base"] = "slaver",
          ["3387-gamedata.base"] = "slaver", ["3950-gamedata.base"] = "slaver", ["5006-squad.mod"] = "slaver", ["5220-gamedata.base"] = "slaver",
          ["5233-gamedata.base"] = "slaver", ["5239-gamedata.base"] = "slaver", ["5502-gamedata.base"] = "slaver", ["96802-Newwworld.mod"] = "slaver",
          ["2605-gamedata.base"] = "cannibal", ["2609-gamedata.base"] = "cannibal", ["16856-gamedata.base"] = "other",
          ["5337-gamedata.base"] = "hunter",
          ["1302-gamedata.base"] = "bandit", ["1307-gamedata.base"] = "bandit", ["1308-gamedata.base"] = "bandit", ["16844-gamedata.base"] = "bandit",
          ["16865-gamedata.base"] = "bandit", ["2852-gamedata.base"] = "bandit", ["3372-gamedata.base"] = "bandit" },
  pkg = { ["18916-gamedata.base"] = "slaver", ["2675-gamedata.base"] = "slaver", ["3396-gamedata.base"] = "slaver", ["5221-gamedata.base"] = "slaver",
          ["5235-gamedata.base"] = "slaver", ["5260-gamedata.base"] = "slaver", ["5461-gamedata.base"] = "slaver",
          ["18944-gamedata.base"] = "cannibal", ["2663-gamedata.base"] = "cannibal", ["2670-gamedata.base"] = "cannibal", ["2674-gamedata.base"] = "cannibal",
          ["2677-gamedata.base"] = "cannibal",
          ["5201-gamedata.base"] = "bandit", ["3382-gamedata.base"] = "bandit", ["5485-gamedata.base"] = "bandit" },
}
local RT_ORDER = { "caged", "kidnapped", "carried", "dead", "free", "unknown", "gone" }   -- the squad's fate: the first one met in this order
local function rt_log(msg) if RT.logs < ko_p("rout_log_max", 80) then RT.logs = RT.logs + 1; dlog(msg) end end
local function rt_probe(x, fn)   -- ok, value; without Gov (offline) a plain pcall
  local g = sh_gov()
  if g then local ok, v = g.probe_call(x, fn); if ok then return true, v end; return false end
  return pcall(fn)
end
local function rt_class(tpl, pkg)
  local c = type(P.rout_classes) == "table" and P.rout_classes or RT_DEF
  return (tpl and c.tpl and c.tpl[tpl]) or (pkg and c.pkg and c.pkg[pkg]) or "other"
end
local function rt_world()
  local C = KMM_Conductor
  local okS, S = pcall(function() return C and C.state and C.state() end)
  S = okS and S or nil
  local ep = world_epoch()
  if S ~= nil and RT.S ~= nil and (S ~= RT.S or ep ~= RT.E) then RT.pend, RT.n, RT.done, RT.stand = {}, 0, {}, {} end
  if S ~= nil then RT.S, RT.E = S, ep end
end
-- the winner named by one downed member -> table of strings and numbers | nil, why (the pointers stay inside this call)
local function rt_winner(r, key, wr)
  local okw, w = rt_probe("rout_defeater", function() local hd = r.ch.lastGuyWhoDefeatedMe; return hd and hd:getCharacter() or nil end)
  if not okw then return nil, "read failed" end
  if not w then return nil, "none" end
  local okv, v = pcall(function()
    if w:isDead() then return "dead" end
    local wx, wz = xz(w:getPosition())
    if not (wx and wz) or (wx - r.x) ^ 2 + (wz - r.z) ^ 2 > wr * wr then return "far" end
    local o = { player = w:isPlayerCharacter() and true or false }
    pcall(function() o.name = tostring(w:getName()) end)
    pcall(function() local f = w:getFaction(); local d = f and (f:getData() or f.data); o.fid = d and d.stringID end)
    local ap = w:getPlatoon()
    local me = ap and (ap.me or ap)
    local okk, k = pcall(function() return me and me:getPlatoonStringID() end)
    o.key = (okk and type(k) == "string" and k ~= "") and k or nil
    if o.key and o.key == key then return "own squad" end
    if me and not o.player then
      local okt, ts = rt_probe("rout_template", function() local tp = me.squadTemplate; return tp and tp.stringID end)
      if okt and type(ts) == "string" and ts ~= "" then o.tpl = ts end
      local okp, ps = rt_probe("rout_pkg", function() return me:getBlackboard():getCurrentPackage().packageData.stringID end)
      if okp and type(ps) == "string" and ps ~= "" then o.pkg = ps end
    end
    return o
  end)
  if not okv then return nil, "error" end
  if type(v) == "string" then return nil, v end
  return v
end
-- scan: this squad fought in the window; people standing -> stamp; none standing after a stamp -> candidate (no engine call but the lazy down/animal reads)
local function rt_mark(key, g, cand, now, pf)
  if RT.done[key] or RT.pend[key] or (pf ~= nil and g.fid == pf) then return end
  local n, d = 0, 0
  for _, r in ipairs(g.recs) do if not is_animal(r) then n = n + 1; if r.down then d = d + 1 end end end
  if n == 0 then return end
  if d < n then RT.stand[key] = now; return end
  local st, win = RT.stand[key], ko_p("rout_window_s", 60)
  if st and now >= st and now - st <= win then cand[#cand + 1] = { key = key, g = g, recs = g.recs, n = n } end
end
-- cand: { key, g, recs } of this scan; one rout row per squad
local function rt_open(c, now)
  local key, g = c.key, c.g
  local wr = ko_p("rout_win_r", ko_p("ko_win_r", ko_p("ko_hold_r", 2500)))
  local votes, best, why = {}, nil, "none"
  local left = ko_p("rout_judge", 3)
  local hk = {}
  for _, r in ipairs(c.recs) do
    if not is_animal(r) then
      local k = rkey(r)
      if k and #hk < ko_p("rout_members_max", 8) then hk[#hk + 1] = k end
      if left > 0 then
        left = left - 1
        local w, wy = rt_winner(r, key, wr)
        if w then
          local vk = w.player and "player" or (w.key or "?")
          local e = votes[vk]; if not e then e = { n = 0, w = w }; votes[vk] = e end
          e.n = e.n + 1
          if not best or e.n > votes[best].n then best = vk end
        else why = wy end
      end
    end
  end
  RT.done[key] = now
  local w = best and votes[best].w or nil
  local cls = w and (w.player and "player" or rt_class(w.tpl, w.pkg)) or "none"
  stats.rout = (stats.rout or 0) + 1
  if RT.n < ko_p("rout_max", 8) then
    RT.n = RT.n + 1
    RT.pend[key] = { t = now, fid = g.fid, n = c.n, x = g.x, z = g.z, hk = hk, cls = cls, wkey = w and (w.player and "player" or w.key) or nil,
                     wfid = w and w.fid or nil, wname = w and w.name or nil }
  end
  rt_log(string.format("rout: %s squad %s (%d down) by %s squad %s (%s) class=%s template=%s package=%s%s", tostring(g.fid), key, c.n,
    w and tostring(w.name or "?") or "nobody", w and tostring(w.player and "player" or w.key or "?") or "-", w and tostring(w.fid or "?") or "-", cls,
    w and tostring(w.tpl or "-") or "-", w and tostring(w.pkg or "-") or "-", w and "" or (" (" .. tostring(why) .. ")")))
  emit_ev({ type = "rout", a = w and w.fid or nil, b = g.fid, squad = key, winner = w and (w.player and "player" or w.key) or nil, class = cls,
            n = c.n, player = w and w.player or false, x = g.x, z = g.z })
end
local function rt_state(ch)   -- the member's fate now
  local c = captive_of(ch)
  if not c then return "unknown" end   -- a switched-off or failed probe says so, never "free"
  if c.dead then return "dead" end
  if c.caged then return "caged" end
  if c.carried then return "carried" end
  if c.kidnapped or c.chained then return "kidnapped" end
  return "free"
end
local function rt_fate(snap, now)
  local due, lim = ko_p("rout_fate_s", 120), ko_p("rout_fate_max", 3)
  local fr2 = ko_p("rout_fate_r", 4000) ^ 2
  for key, e in pairs(RT.pend) do
    if lim <= 0 then break end
    if now < e.t then RT.pend[key] = nil; RT.n = RT.n - 1
    elseif now - e.t >= due then
      lim = lim - 1
      RT.pend[key] = nil; RT.n = RT.n - 1
      local want, cnt = {}, { caged = 0, kidnapped = 0, carried = 0, dead = 0, free = 0, unknown = 0, gone = 0 }
      for _, k in ipairs(e.hk) do want[k] = true end
      local seen = {}
      for _, r in ipairs(snap.list) do
        if r.x and e.x and (r.x - e.x) ^ 2 + (r.z - e.z) ^ 2 <= fr2 then
          local k = rkey(r)
          if k and want[k] and not seen[k] then seen[k] = true; local f = r.dead and "dead" or rt_state(r.ch); cnt[f] = (cnt[f] or 0) + 1 end
        end
      end
      for _, k in ipairs(e.hk) do if not seen[k] then cnt.gone = cnt.gone + 1 end end
      local fate = "gone"
      for _, f in ipairs(RT_ORDER) do if cnt[f] > 0 then fate = f; break end end
      stats.rout_fate = (stats.rout_fate or 0) + 1
      rt_log(string.format("fate: %s squad %s class=%s winner %s -> %s (caged %d, kidnapped %d, carried %d, dead %d, free %d, gone %d%s) after %.0f s",
        tostring(e.fid), key, e.cls, tostring(e.wkey or "-"), fate, cnt.caged, cnt.kidnapped, cnt.carried, cnt.dead, cnt.free, cnt.gone,
        cnt.unknown > 0 and (", unknown " .. cnt.unknown) or "", now - e.t))
      emit_ev({ type = "rout_fate", a = e.wfid, b = e.fid, squad = key, winner = e.wkey, class = e.cls, fate = fate, n = #e.hk,
                caged = cnt.caged, kidnapped = cnt.kidnapped, carried = cnt.carried, dead = cnt.dead, free = cnt.free, unknown = cnt.unknown, gone = cnt.gone,
                x = e.x, z = e.z })
    end
  end
  for k, t in pairs(RT.done) do if now - t > 600 or now < t then RT.done[k] = nil end end
  for k, t in pairs(RT.stand) do if now - t > 600 or now < t then RT.stand[k] = nil end end
end
local g_rout = guarded("rout", function(cand, snap, now)
  for i = 1, math.min(#cand, ko_p("rout_new_max", 2)) do rt_open(cand[i], now) end
  if next(RT.pend) or next(RT.done) or next(RT.stand) then rt_fate(snap, now) end
end)


-- T-001 E / N5: flight by faction data - the only source of the threshold. squad > 0: the squad flees when less than this share remains
-- (loss >= 1 - squad, as in the core); never (tier fanatic of stream BEHAVIOR) and a faction with no value in the data - hold to the end.
-- Self has no number of its own. Returns "flee_data" and a source label for debug.log, or false.
local function flee_by_data(fid, loss)
  local d = FLEE and fid and FLEE[fid]
  if d and d.never then return false end
  local r = d and tonumber(d.squad)
  if r and r > 0 and r < 1 and loss >= 1 - r then return "flee_data", string.format("data %.2f", r) end
  return false
end
local function scan()
  local pcs = getPlayerInterface():getAllPlayerCharacters()
  local px, pz = nil, nil
  for _, pc in pairs(pcs) do
    local x, z = xz(pc:getPosition())
    if x then px, pz = x, z; break end
  end
  if not px then return end
    -- S5: mean player tier - lazily (inventories of all player characters are needed only by the "avoid" decision and the log line), once per scan
  local ptier, pn, pt_done = nil, 0, false
  local function player_tier()
    if pt_done then return ptier, pn end
    pt_done = true
    local sum = 0
    for _, pc in pairs(pcs) do
      local okh, h = pcall(hkey, pc)
      local t = char_tier(pc, (okh and type(h) == "string") and h or tostring(pn))
      if t then sum, pn = sum + t, pn + 1 end
    end
    ptier = (pn > 0) and (sum / pn) or nil
    return ptier, pn
  end
  local groups = {}
  local snap = get_snap(P.snap_ttl or 3.5)
  local rad = P.radius or 6000
    -- PERF2: pass 1 - only grouping and the combat flag (cheap, r.combat is cached and cut off after the first fighting member of the squad);
    -- pass 2 - only for fighting squads: down/uniques/chief (decisions are taken only at g.combat, the rest was wasted).
  local rad2 = rad * rad
  for _, r in ipairs(snap.list) do
    local key = r.pkey
    if key ~= "" and r.pl and (r.x - px) ^ 2 + (r.z - pz) ^ 2 <= rad2 then
      local g = groups[key]
      if not g then
        local fdata = r.fid and CFG.factions[r.fid]
        g = { pl = r.pl, fid = r.fid, ftype = fdata and fdata.ftype, n = 0, down = 0, combat = false, standing = {}, leader_down = false, uniq = false, recs = {} }   -- ptr: frame (this scan's groups)
        groups[key] = g
      end
      g.n = g.n + 1
      g.x, g.z = r.x, r.z
      g.recs[g.n] = r
      if not g.combat and r.combat then g.combat = true end
    end
  end
  local now = os.clock()
    -- Y3: squad combat mark (before "fearless") and candidates of the defeated window - records of recently fighting squads near the player (no engine calls)
  local kc, kon = {}, not KO.off and ko_p("ko_hold", true) ~= false
  local kwin, khr2 = ko_p("ko_fight_window_s", 30), ko_p("ko_hold_r", 2500) ^ 2
  local rton, rcand, rwin, rpf = P.rout ~= false and not off("rout"), {}, ko_p("rout_window_s", 60), CFG and CFG.player_faction
  if rton then pcall(rt_world) end
  for key, g in pairs(groups) do
    if g.combat then KO.fight[key] = now end
    local rft = rton and KO.fight[key]
    if rft and now >= rft and now - rft <= rwin then local okm, em = pcall(rt_mark, key, g, rcand, now, rpf); if not okm then fail("rout", em); rton = false end end
    if g.combat and g.recs[1] and fearless(key, g.recs) then g.combat = false end   -- fearless: we take no decisions
    if g.combat then
      local lead_h   -- chief handle: one call per fighting platoon, and only if someone is down
      g.n = 0        -- B6: the battle is judged by the squad's humans - pack animals count neither as fighters nor as losses nor as "standing"
      for _, r in ipairs(g.recs) do
        if is_animal(r) then -- skip
        elseif r.down then
          g.n = g.n + 1; g.down = g.down + 1
          if lead_h == nil then
            local okl, lh = pcall(function() local lead = r.pl:getSquadLeader(); return lead ~= nil and hkey(lead) or false end)
            lead_h = okl and lh or false
          end
          if lead_h and rkey(r) == lead_h then g.leader_down = true end
        else g.n = g.n + 1; g.standing[#g.standing + 1] = r.ch end
        if not g.uniq and not r.animal and r.unique then g.uniq = true end
      end
    end
    local ft = kon and KO.fight[key]
    if ft and now - ft <= kwin and now >= ft then
      for _, r in ipairs(g.recs) do if (r.x - px) ^ 2 + (r.z - pz) ^ 2 <= khr2 then kc[#kc + 1] = r end end
    end
    if RG.sq[key] then   -- T-016 regroup watch: people (not pack animals) standing now
      local up, n = 0, 0
      for _, r in ipairs(g.recs) do if not is_animal(r) then n = n + 1; if not r.down then up = up + 1 end end end
      g.rg_up, g.rg_n = up, n
    end
    g.recs = nil
  end
  sh_world()
  SH.now = now   -- T-016: shelter stamps use the scan's time; the walk check runs before a new walk is written
  if next(SH.walk) then sh_walk(groups, now) end
  if next(SH.pend) then sh_step(groups, now) end
  if next(RG.sq) then g_regroup(groups, now) end
  g_favoid(groups, now)
  local weak = {}
  for _, t in ipairs(P.surrender_factions_ftype or { 8 }) do weak[t] = true end
  for key, g in pairs(groups) do
    if g.combat and g.n >= 2 and #g.standing > 0 and (not acted[key] or now - acted[key] > (P.cooldown_seconds or 60)) then
      local loss = g.down / g.n
      local action
      local fl, fsrc = flee_by_data(g.fid, loss)
      if weak[g.ftype] and not g.uniq and g.leader_down and loss >= (P.surrender_loss_share or 0.75) then action = "surrender"
      elseif fl then action = "flee"; stats[fl] = (stats[fl] or 0) + 1
      elseif weak[g.ftype] and #g.standing > 0 and player_tier() then
        local okt, mt = pcall(char_tier, g.standing[1], key .. "#1")
        if okt and mt and ptier - mt >= (P.weak_tier_gap or 1.5) and g.n <= 2 * math.max(1, pn) then action = "avoid" end
      end
      if action then
        acted[key] = now
        local ev = { a = g.fid, squad = key, n = g.n, down = g.down, loss = loss, x = g.x, z = g.z }
        if action == "surrender" then   -- by default: a broken gang without a chief drops the fight and scatters
          g.pl:getBlackboard():runAway()
          stats.surrender = stats.surrender + 1
          ev.type, ev.mode, ev.leader_down = "self_surrender_attempt", "runaway", true
        else
          rg_mark(key, g, action, now)   -- T-016: before runAway (the package the flight interrupts)
          -- N5 (playtest 01.12): the data ratio (faction "run away ratio of squad size") is the engine's own flee trigger; at that
          -- threshold Self only reads the flight (counter, shelter, regroup) and issues no second runAway. A faction with no
          -- ratio in data holds; avoid and faction_avoid are not vanilla duplicates.
          if action == "flee" and fl == "flee_data" then stats.flee_read = (stats.flee_read or 0) + 1
          else g.pl:getBlackboard():runAway() end
          stats[action] = stats[action] + 1
          sh_queue(key, action)
          ev.type, ev.why = "self_retreat", action
          if action == "avoid" then ev.player_tier = ptier end
        end
        emit_ev(ev)
        logged[key] = logged[key] or {}
        if not logged[key][action] then logged[key][action] = true; player_tier(); dlog(string.format("%s: %s squad %s (%d/%d down%s%s)", action, tostring(g.fid), key, g.down, g.n, ptier and string.format(", player tier %.1f", ptier) or "", (action == "flee" and fsrc) and (", by " .. fsrc) or "")) end
      end
    end
  end
  if rton and (#rcand > 0 or next(RT.pend) or next(RT.done)) then g_rout(rcand, snap, now) end   -- ADR 0009 v1: routs and their fates
  if kon or KO.n > 0 then g_ko(kc, px, pz, now) end
end

local t_scan, t_beat = 0, nil
local g_scan = guarded("scan", scan)
-- S5: snapshot scan - only in the first frame of the shared tick floor(os.clock() / SNAP_BEAT) (like Traces/Stock): in game the Gov snapshot lives one frame,
-- and three modules in one frame share one rebuild. scan_seconds 3 = every tick (the period is as before).
local SNAP_BEAT = 3
local STAMP, stamp_t = nil, -1e9
local function stamp_mode()   -- true: there is a frame stamp getTimeStamp (game); an offline stub without it - the old schedule (check once per 10 s)
  if STAMP then return true end
  local now = os.clock()
  if now - stamp_t < 10 and now >= stamp_t then return false end
  stamp_t = now
  local ok, v = pcall(function() return getGameWorld():getTimeStamp() end)
  STAMP = (ok and type(v) == "number") or nil
  return STAMP == true
end
local function tick()
  if not init() or not P.enabled then return end
  if KO.hook or KO.n > 0 then ko_maint() end
  local now = os.clock()
  if not stamp_mode() then   -- offline without a frame stamp: the old schedule
    if now - t_scan < (P.scan_seconds or 3) then return end
    t_scan = now
    return g_scan()
  end
  local beat = math.floor(now / SNAP_BEAT)
  if beat == t_beat then return end
  t_beat = beat
  local n = math.max(1, math.ceil(((P.scan_seconds or 3) - 0.5) / SNAP_BEAT))   -- period in ticks (rounded up), ticks multiple of n - as in Traces
  if beat % n ~= 0 then return end
  t_scan = now
  g_scan()
end
-- 2026-11-15 game: an override registered in the middle of the game was not called by the core (asks=0); dialogue interception registered at
-- load works (DIPLO_COND hook live). We register the override once here and do not remove it: without holds it costs one comparison.
pcall(function() if ko_hook_on() then KO.boot = true; dlog("KO hold: override registered at load") end end)
if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function(...) if _G.KMM_Gov then return KMM_Gov.run("self", tick, ...) else return tick(...) end end)) end

KMM_Self = { skips = function() return SH.skip, SH.last end,   -- R1: shelter skips by reason for the KMM_Gov module summary
             stats = function() return stats end, disabled = function() return DISABLED end, _tick = function() tick() end,
             ko = function() return KO end, rout = function() return RT end,
             classify = function(tpl, pkg) if init() then return rt_class(tpl, pkg) end end }   -- the winner's trade, for KMM_Cut

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Self ~= nil then rawset(_G, "KMM_Self", KMM_Self) end
