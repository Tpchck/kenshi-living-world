-- KMM_Traces - visible traces of conductor events near the player (step 1 of the offline build, 2026-11-12)
-- Every conductor event within the player's radius leaves a material trace: refugees from a fallen/hungry/captured town,
-- war columns, plundered caravans (bodies on the road), reinforced garrisons, squad packs at the faction's wealth tier,
-- prices at the nearest traders. The first hour of a new game - a few traces from the starting (seed) state of the world.
-- Squad templates - the data stream KMM_Traces (tools/streams/traces.py) -> traces.json.
-- Fail-safe: each function in pcall; on the first error it is disabled until the end of the session, the reason -> logs/debug.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local TAG = "[KMM_Traces] "
local SQUAD_TYPE = 52   -- itemType.SQUAD_TEMPLATE
local TIERS = { "T0", "T1", "T2", "T3" }
local TIDX = { T0 = 1, T1 = 2, T2 = 3, T3 = 4 }

local C, CFG, P, TR, DEAD      -- KMM_Conductor API, its config, params.traces, traces.json
local DISABLED = {}
local function log(msg) msg = TAG .. tostring(msg); if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end end
local function dlog(msg)
  local path = (CFG and CFG.params and CFG.params.guard and CFG.params.guard.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log")
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Traces] ", tostring(msg), "\n"); f:close() end
  log(msg)
end
-- HEALTH: refusals go into the KMM_Gov registry (keys KMM_Traces.<mechanic>): pause 60/300/1800 s and retry; without Gov - until restart.
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local DISABLED_P, RETRY = {}, {}
local function h_off(k, why, kind) local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, k, why, kind) end end
local function is_down(nm)
  if not DISABLED[nm] then return false end
  local key = DISABLED_P[nm]
  local g = HG()
  if key and g then
    local ok, up = pcall(g.h_up, key)
    if (not ok) or up ~= false then DISABLED[nm], DISABLED_P[nm], RETRY[nm] = nil, nil, true; return false end
  end
  return true
end
local function go_down(nm, err)
  DISABLED[nm], DISABLED_P[nm], RETRY[nm] = true, nil, nil
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Traces." .. nm, err); if ok and type(r) == "number" then p = r end end
  if p then DISABLED_P[nm] = "KMM_Traces." .. nm end
  dlog(nm .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err))
end
local function go_ok(nm) if RETRY[nm] then RETRY[nm] = nil; local g = HG(); if g then pcall(g.h_ok, "KMM_Traces." .. nm) end end end
local SLOW = {}   -- R9: part -> os.clock of its last "slow part" line (at most one per part in 5 min; os.clock steps 1 ms)
local function guarded(nm, fn)
  return function(...)
    if is_down(nm) then return end
    local t0 = os.clock()
    local ok, err, r2, r3 = pcall(fn, ...)
    local now = os.clock()
    if now - t0 >= 0.008 and now - (SLOW[nm] or -1e9) >= 300 then SLOW[nm] = now; dlog(string.format("slow part %s %.0f ms", nm, (now - t0) * 1000)) end
    if not ok then go_down(nm, err); return end
    go_ok(nm)
    return err, r2, r3
  end
end

local function xz(v) if v then return v.x or v[1], v.z or v[3], v.y or v[2] or 0 end end
local function player_char()
  local ok, pc = pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do return c end
  end)
  return ok and pc or nil
end
local function player_pos()
  local pc = player_char()
  if not pc then return nil end
  local ok, x, z, y = pcall(function() return xz(pc:getPosition()) end)
  if ok and x then return x, z, y, pc end
end
local function dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end

---------------------------------------------------------------------------------------------- snapshot of loaded NPCs (PERF phase 1)
-- Source - KMM_Gov.snapshot(ttl) (one walk per window for all modules). No Gov / snapshot error -> own walk own_snapshot (same record format,
-- cache for ttl seconds): the lost/amb/br/loot/prices/dead scans share one walk instead of each walking the whole list.
-- rec: ch, x, z, fid, dead, ap, pl, pkey ("" = no platoon); lazily: trader, tsid, down, unique, h. Players are not in the snapshot.
local function o_core(ch, r)
  local pos = ch:getPosition()
  r.x, r.z = pos.x or pos[1], pos.z or pos[3]
  if not (r.x and r.z) then error("no pos") end
  r.dead = ch:isDead() and true or false
end
local function o_fac(ch, r)   -- the faction is optional: without it the record stays (fid = nil)
  local f = ch:getFaction(); local gd = f and (f:getData() or f.data)
  r.fid = gd and gd.stringID
end
local function o_plat(ch, r)
  local ap = ch:getPlatoon()
  r.ap = ap; r.pl = ap and ap.me
  local me = ap and (ap.me or ap)
  local k = me and me:getPlatoonStringID()
  r.pkey = (k and k ~= "") and k or ""
end
local O_LAZY = {
  trader = function(r) return (r.ap and r.ap:getIsTrader()) and true or false end,
  tsid = function(r) local t = r.pl and r.pl.squadTemplate; return t and t.stringID end,
  down = function(r) return (r.dead or r.ch:isDown() or r.ch:isUnconcious()) and true or false end,
  unique = function(r) return r.ch:isUnique() and true or false end,
  h = function(r) local h = r.ch:getHandle(); local ok, s = pcall(function() return h:toString() end); if ok and type(s) == "string" then return s end; return tostring(h) end,   -- hand:toString(): tostring(hand) is a new address on every call
}
local O_MT = { __index = function(r, k)
  local fn = O_LAZY[k]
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
  local list, by_pkey, n = {}, {}, 0
  for ch in pairs(getGameWorld():getCharacterUpdateList()) do
    local okp, isp = pcall(ch.isPlayerCharacter, ch)
    if okp and not isp then
      local r = { ch = ch }   -- ptr: frame (own snapshot, served again in the same frame only)
      if pcall(o_core, ch, r) then
        pcall(o_fac, ch, r)
        if not pcall(o_plat, ch, r) then r.pkey = "" end
        setmetatable(r, O_MT)
        n = n + 1; list[n] = r
        if r.pkey ~= "" then local b = by_pkey[r.pkey]; if b then b[#b + 1] = r else by_pkey[r.pkey] = { r } end end
      end
    end
  end
  OWN = { t = now, n = n, list = list, by_pkey = by_pkey, own = true }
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
local function snap_ttl() return (P and P.snap_ttl) or 4 end   -- snapshot staleness for trace scans, s
-- T-003 (P2: outside the walls is dangerous for everyone): the weakest loaded NPC squad near (x, z) for a hunter squad to go after.
-- Weak = at most maxn members still standing, or half of the squad down. Players are not in the snapshot (the player squad is never
-- prey here); squads of the factions in skip (the hunter's own) are left alone. -> handle of a standing member (or of any member),
-- info {fid, pkey, n, standing, d}; nil when no weak squad is near. Used in the same frame as the snapshot (pointers stay valid).
-- Review 2 R5: animals are never prey (Character:isAnimal, [game]), and only a squad hostile to the hunter faction hfid (default:
-- the one faction in skip) is: conductor relation < 0 or the engine FactionRelations:isEnemy. Checked only for a squad that would
-- become the best, so the engine is asked a few times per call. No hunter faction known -> any weak human squad (as before).
local function prey_hostile(hf, fid)
  if not (hf and fid) then return true end
  if hf == fid then return false end
  local okr, rv = pcall(function() return C.rel(hf, fid) end)
  if okr and type(rv) == "number" and rv < 0 then return true end
  local oke, en = pcall(function()
    local fm = getGameWorld().factionMgr
    local a, b = fm:getFactionByStringID(hf), fm:getFactionByStringID(fid)
    return a and b and a.relations and a.relations:isEnemy(b)
  end)
  return oke and en == true
end
local function prey_animal(rc)
  local ok, an = pcall(function() return rc.ch:isAnimal() end)
  return ok and an ~= nil and an ~= false   -- isAnimal() gives the animal object (nil for people), never plain true
end
-- T8 (aftermath, 02.12): a refugee column, a caravan or a wanderer group that Traces itself put on the road (TRV list, same platoon key as the
-- snapshot) is prey even when it stands whole: it carries no fight, so a predator pack or an ambush may go after it ("every fall leaves a hungry
-- gap that someone fills"). SLOW.trv.of is set where the TRV list lives. Travellers are preferred (distance weighted by trav_w).
-- (the hook table lives in SLOW.trv: the chunk is at the 200-local limit)
SLOW.trv = { kinds = { refugees = true, caravan = true, wanderer = true }, of = function() return nil end, hit = function() end }
local function prey(x, z, r, maxn, skip, hfid)
  if not hfid and skip then local only; for k in pairs(skip) do if only then only = false; break end; only = k end; if only then hfid = only end end
  local snap = get_snap(snap_ttl())
  if not (snap and snap.by_pkey) then return nil end
  local best, bi, r2 = nil, nil, (r or 8000) ^ 2
  maxn = maxn or 2
  for pk, recs in pairs(snap.by_pkey) do
    local n, up, fid, cx, cz, hrec = 0, 0, nil, nil, nil, nil
    for _, rc in ipairs(recs) do
      if not rc.dead then
        n = n + 1; fid = fid or rc.fid; cx, cz = cx or rc.x, cz or rc.z
        if not rc.down then up = up + 1; hrec = hrec or rc end
      end
    end
    local trav = (n > 0 and up > 0 and (P or {}).trav_prey ~= false) and SLOW.trv.of(pk) or nil
    if n > 0 and cx and not (skip and fid and skip[fid]) and (up <= maxn or up * 2 <= n or trav) then
      local d2 = (cx - x) ^ 2 + (cz - z) ^ 2
      local rk = trav and d2 * ((P or {}).trav_w or 0.25) or d2   -- ranking key: travellers count nearer; the radius test uses the real distance
      local rec = hrec or recs[1]
      if d2 <= r2 and (not bi or rk < bi.rk) and not prey_animal(rec) and prey_hostile(hfid, fid) then
        bi = { fid = fid, pkey = pk, n = n, standing = up, d2 = d2, rk = rk, rec = rec, trav = trav }
      end
    end
  end
  if not bi then return nil end
  local okh, h = pcall(function() return bi.rec.ch:getHandle() end)
  if not (okh and h) then return nil end
  best = { fid = bi.fid, pkey = bi.pkey, n = bi.n, standing = bi.standing, d = math.floor(math.sqrt(bi.d2)), trav = bi.trav }
  if bi.trav then
    local nh = SLOW.trv.hit()   -- counts prey_trav in the stats (stats is declared further down)
    if nh and nh <= 20 then dlog(string.format("prey: %s %s column is the pick (%d standing)", tostring(bi.fid), tostring(bi.trav), bi.standing)) end
  end
  return h, best
end
-- S5 (2026-11-15): in game the Gov snapshot lives one frame (stamp getTimeStamp), and each call in a new frame is a full rebuild (~5 API calls
-- per NPC), which Gov.run charges to the calling module. Scans by snapshot of Traces/Self/Stock go only in the first frame of the shared "beat"
-- floor(os.clock() / SNAP_BEAT): all three modules call the snapshot in one frame and share one rebuild (before: each scan in its own frame).
-- The scan period is rounded up to a whole number of beats n, the scan goes in beats with a number multiple of n: Traces/Self/Stock multiple
-- beats coincide instead of drifting apart in phase (lost 5 s -> 6 s, dead 4 -> 6, loot 6, prices 20 -> 21; Self 3 -> every beat).
local SNAP_BEAT = 3
-- The beat is needed only in game: there the snapshot lives a frame. An offline stub without getTimeStamp - the snapshot lives ttl, nothing to share, the schedule as before.
local STAMP, stamp_t = nil, -1e9
local function stamp_mode()   -- true: there is a frame stamp (game); no - a recheck no more often than once per 10 s
  if STAMP then return true end
  local now = os.clock()
  if now - stamp_t < 10 and now >= stamp_t then return false end
  stamp_t = now
  local ok, v = pcall(function() return getGameWorld():getTimeStamp() end)
  STAMP = (ok and type(v) == "number") or nil
  return STAMP == true
end
local function beat_due(beat, period, phase)
  local n = math.max(1, math.ceil(((period or SNAP_BEAT) - 0.5) / SNAP_BEAT))
  return beat % n == (phase or 0) % n
end
-- Whether a squad is a trading one and its template are properties of the platoon, not the character: a cache by platoon key per session instead of getIsTrader/squadTemplate
-- on every NPC in every scan. The value is also put into the snapshot record (rawset): other modules in the same frame do not call the API again.
local PKC, npkc = {}, 0
local function pkf(r, f)
  local v = rawget(r, f)
  if v ~= nil then return v end
  local k = r.pkey
  local e = (k and k ~= "") and PKC[k] or nil
  if e and e[f] ~= nil then rawset(r, f, e[f]); return e[f] end
  v = r[f]   -- a lazy record field: one API call, error -> false
  if k and k ~= "" then
    if not e then
      if npkc >= 2000 then PKC, npkc = {}, 0 end
      e = {}; PKC[k] = e; npkc = npkc + 1
    end
    e[f] = v
  end
  return v
end

---------------------------------------------------------------------------------------------- spawn only out of the player's sight
-- A point is valid if the distance to EVERY player character is >= unseen_min (outside the view) and to the nearest <= unseen_max (the area is loaded).
-- Up to unseen_tries candidates; no valid one -> nil (the caller defers rather than spawns closer). There is no check in KenshiLua whether a point is loaded
-- (isLoaded/getHeight are methods of objects, not of points), so only distance.
local function pc_xz()
  local out = {}
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local x, z = xz(c:getPosition()); if x then out[#out + 1] = { x, z } end
    end
  end)
  return out
end
local function unseen_ok(x, z, pcs)
  if not (x and z) or #pcs == 0 then return false end
  local mn, mx = (P and P.unseen_min) or 3500, (P and P.unseen_max) or 6000
  local near
  for _, p in ipairs(pcs) do
    local d = dist(x, z, p[1], p[2])
    if d < mn then return false end
    if not near or d < near then near = d end
  end
  return near <= mx
end
local function pick_unseen(pcs, gen)   -- gen(i) -> x, z of a candidate
  for i = 1, (P and P.unseen_tries) or 8 do
    local x, z = gen(i)
    if x and unseen_ok(x, z, pcs) then return x, z end
  end
end
-- Land mask baked from the heightmap (traces.json "land": cell size, origin, n, rows of hex, 4 cells a digit). No engine call.
-- Without the table every point counts as land. A point off the grid is sea.
local ring_gen, line_gen   -- (a do-block keeps on_land out of the main chunk's 200 locals)
do
local function on_land(x, z)
  local L = TR and TR.land
  if not (L and L.rows and L.cell and L.n) then return true end
  local c, r = math.floor((x - L.origin) / L.cell), math.floor((z - L.origin) / L.cell)
  if c < 0 or r < 0 or c >= L.n or r >= L.n then return false end
  local row = L.rows[r + 1]
  local d = row and tonumber(string.sub(row, math.floor(c / 4) + 1, math.floor(c / 4) + 1), 16)
  if not d then return true end
  return math.floor(d / 2 ^ (3 - c % 4)) % 2 == 1
end
local LAND_TRIES = 6   -- angles tried for one candidate before the candidate is left to the next try of pick_unseen
ring_gen = function(pcs, cx, cz, lo, hi)   -- a ring around the player characters (in a circle); only land points. B2: cx,cz,lo,hi = ring lo..hi around a site instead
  local mn, mx = (P and P.unseen_min) or 3500, (P and P.unseen_max) or 6000
  if cx and cz then mn, mx = (lo or 300) - 150, (hi or 900) + 150 end   -- the ring formula below keeps r in lo..hi
  return function(i)
    local p = cx and { cx, cz } or pcs[((i - 1) % #pcs) + 1]
    for _ = 1, LAND_TRIES do
      local a, r = math.random() * 2 * math.pi, mn + 150 + math.random() * math.max(1, mx - mn - 300)
      local x, z = p[1] + r * math.cos(a), p[2] + r * math.sin(a)
      if on_land(x, z) then return x, z end
    end
  end
end
line_gen = function(pcs, tx, tz)   -- along the direction from the player to the target (tx,tz), a fan of +-50 degrees
  local mn, mx = (P and P.unseen_min) or 3500, (P and P.unseen_max) or 6000
  return function(i)
    local p = pcs[((i - 1) % #pcs) + 1]
    for _ = 1, LAND_TRIES do
      local base = math.atan2(tz - p[2], tx - p[1]) + (math.random() - 0.5) * 1.7
      local r = mn + 150 + math.random() * math.max(1, mx - mn - 300)
      local x, z = p[1] + r * math.cos(base), p[2] + r * math.sin(base)
      if on_land(x, z) then return x, z end
    end
  end
end
end
local function pick_any(pcs) return pick_unseen(pcs, ring_gen(pcs)) end
local function jit(x, z, j, pcs)   -- shift +-j if the point stays valid, otherwise without a shift
  local nx, nz = x + math.random(-j, j), z + math.random(-j, j)
  if unseen_ok(nx, nz, pcs) then return nx, nz end
  return x, z
end

---------------------------------------------------------------------------------------------- initialization
local function init()
  if TR then return true end
  C = KMM_Conductor
  if not (C and C.cfg) then return false end
  CFG = C.cfg()
  if not (CFG and CFG.params) then return false end
  P = CFG.params.traces or {}
  TR = C.read_json("traces.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/traces.json")) or { factions = {}, caravans = {}, dead_caravan_sids = {} }
  DEAD = {}   -- own set: the decoded table is shared through the load memo and stays read-only
  for _, sid in ipairs(TR.dead_caravan_sids or {}) do
    DEAD[sid] = true
    local cv = TR.place_cap and TR.place_cap.templates and TR.place_cap.templates[sid]   -- T-013: the capped clone of a dead caravan is dead too
    if cv then DEAD[cv] = true end
  end
  local n = 0; for _ in pairs(TR.factions or {}) do n = n + 1 end
  log(string.format("loaded: %d factions with trace squads, %d caravan templates, enabled=%s", n, #(TR.dead_caravan_sids or {}), tostring(P.enabled)))
  return true
end

---------------------------------------------------------------------------------------------- tiers and squad choice
local tier_stats = { picks = 0, know_up = 0, gear_down = 0 }
local function know_bonus(fid)   -- high faction knowledge: a step higher (if such a template exists)
  local ok, k = pcall(function() return C.know and C.know(fid) end)
  return (ok and (k or 0) >= (P.know_tier_hi or 1.5)) and 1 or 0
end
-- shift == nil: the conductor's shift (wealth, rust, armour/weapon deficit gear_shift -1) + knowledge.
-- shift given and adj: the given shift + knowledge + gear deficit (gear_shift < 0); without adj - as is (-9 = the poorest tier).
local function tier_sid(fid, shift, adj)
  local e = TR.factions[fid]
  if not e then return nil end
  local sh, gear = shift, 0
  if sh == nil then sh = C.tier_shift(fid) or 0
  elseif adj then
    local okg, g = pcall(function() return (C.state().F[fid].gear_shift or 0) end)
    gear = (okg and g < 0) and -1 or 0; sh = sh + gear
  end
  local kb = (shift == nil or adj) and know_bonus(fid) or 0
  local base = TIDX[e.base_tier or "T0"]
  local want0 = math.max(1, math.min(4, base + sh))
  local want = want0
  if kb > 0 then
    local w1 = math.max(1, math.min(4, base + sh + kb))
    if w1 ~= want0 and e.tiers[TIERS[w1]] then want = w1 end
  end
  tier_stats.picks = tier_stats.picks + 1
  if want ~= want0 then tier_stats.know_up = tier_stats.know_up + 1 end
  if gear < 0 then tier_stats.gear_down = tier_stats.gear_down + 1 end
  for d = 0, 3 do   -- the nearest existing tier, downward first
    for _, k in ipairs({ want - d, want + d }) do
      if TIERS[k] and e.tiers[TIERS[k]] then return e.tiers[TIERS[k]], TIERS[k] end
    end
  end
  return nil
end

local stats = { spawned = 0, by_kind = {} }
-- T-001 H (one loop - one executor, ARCH 22.11): a hunt on the player already run by a vanilla campaign of this faction (synergy:
-- revenge for a boss, "... manhunt", the ladder; the engine - FactionWarMgr.activeCampaigns with enemy = the player's faction) is not spawned as a second copy.
-- Engine read only; a per-faction cache of 30 s; a read error -> "no campaign" (the old behaviour). Counter stats.vanilla_hunt.
-- Only hunts on the player are suppressed (review 23.11: RelicRace expeditions and champions also go with target="player"): the list of tags VH_TAGS
-- (a Nemesis rival through Outlaws) and the bounty hunters' pass (BNT.step).
local VH, VH_TAGS = {}, { nemesis = true }
local function vanilla_hunt(fid)
  if not fid then return false end
  local now = os.clock()
  local e = VH[fid]
  if e and now - e.t < 30 and now >= e.t then return e.v end
  local pf = C and C.cfg and C.cfg().player_faction
  local ok, v = pcall(function()
    local fo = getGameWorld().factionMgr:getFactionByStringID(fid)
    local l = fo and fo.warMgr and fo.warMgr.activeCampaigns
    if not (l and pf) then return false end
    for i = 1, #l do
      local en = l[i] and l[i].enemy
      local es = en and ((en.data and en.data.stringID) or en.id)
      if es == pf then return true end
    end
    return false
  end)
  v = ok and v == true
  VH[fid] = { t = now, v = v }
  return v
end
local function null_hand()   -- in game createRandomSquad requires a hand (nil -> "KenshiLua.hand expected", log 2026-11-12); there is no constructor.
    -- getCarryingObject/getMySlaveOwner return the hand BY VALUE (a copy) - it can be zeroed. getHandle() returns const& - do not touch it.
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    for _, m in ipairs({ "getCarryingObject", "getMySlaveOwner" }) do
      local ok, h = pcall(function() return c[m](c) end)
      if ok and h then pcall(function() h:setNull() end); return h end
    end
  end
  return nil
end
-- no squad template (sid empty or not found in gamedata) -> nil without an engine call: createRandomSquad with nil as the 6th argument gives in game
-- "bad argument #6" and switches off all spawning until restart. The caller sees nil (do_job: "notemplate", the task is removed without counting a spawn).
local NAT   -- declared before spawn(): a later `local NAT` left spawn() reading the global NAT (nil) and switched all spawns off; assigned in the U1 section
local function spawn(fid, squad_sid, x, y, z, maxnum, target_handle, target_town, variant_sid)
  local skip
  squad_sid, target_town, skip = NAT.GEAR.pick(squad_sid, x, z, target_handle, target_town, variant_sid)   -- T-013: capped variant in a civilised town; off-world squads keep out of it
  if skip then   -- off-world template keeps out of a civilised town: no squad, the caller learns why (NAT.GEAR.why_skip)
    stats.offworld_skip = (stats.offworld_skip or 0) + 1
    NAT.GEAR.last_skip = skip
    return nil, target_town, skip
  end
  local gw = getGameWorld()
  local gd = squad_sid and gw.gamedata:getData(squad_sid, SQUAD_TYPE) or nil
  if gd == nil then
    stats.no_template = (stats.no_template or 0) + 1
    if stats.no_template <= 20 then dlog(string.format("spawn skipped: no squad template for %s (sid %s)", tostring(fid), tostring(squad_sid))) end
    return nil, target_town
  end
  if target_handle == nil then target_handle = null_hand(); if target_handle == nil then error("no null hand") end end
  local fobj = gw.factionMgr:getFactionByStringID(fid)
  if not fobj then error("no faction object " .. tostring(fid)) end
  stats.spawn_calls = (stats.spawn_calls or 0) + 1
  local pl = gw.theFactory:createRandomSquad(fobj, { x = x, y = y, z = z }, nil, maxnum or 5, nil, gd, nil, nil, nil, false,
                                             target_handle, target_town, 1.0, 2, false)
  if pl then stats.platoons = (stats.platoons or 0) + 1; NAT.WALLET.give(pl, fid, squad_sid, gd, maxnum) end
  return pl, target_town   -- the effective target town: nil when an off-world squad lost it (callers must settle/travel with this one)
end


-- NATIVE2 (2026-11-13): native call crash guard (pcall does not catch a crash): lock before the first call, removed after success; a lock at start = the previous session crashed -> .off for good.
local PROBE = {}
local function probe_call(x, fn, every)   -- every: a lock around EVERY call (calls for different towns, T-007), otherwise only around the first of the session
  local sd = KMM_ROOT("C:/KenshiModMap/state/")
  local lock, offp = sd .. "probe_" .. x .. ".lock", sd .. "probe_" .. x .. ".off"
  if PROBE[x] == nil then
    PROBE[x] = true
    pcall(function()
      local f = io.open(offp, "r")
      if f then f:close(); PROBE[x] = false; return end
      f = io.open(lock, "r")
      if f then
        f:close(); PROBE[x] = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(lock)
        dlog("native method " .. x .. " DISABLED forever: previous session crashed during the call (state/probe_" .. x .. ".off)")
        h_off("KMM_Traces.native_" .. x, "previous session crashed in " .. x, "crash")
      end
    end)
  end
  if not PROBE[x] then return false end
  local first = every or not PROBE[x .. "#done"]
  if first then pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end) end
  local ok = pcall(fn)
  if first then pcall(os.remove, lock); PROBE[x .. "#done"] = true end
  return ok
end
-- native home for refugees: Ownerships:setHomeTown(destination town, SQ_RESIDENT) - the engine itself leads and settles the squad
local function settle(pl, tt)
  if not (pl and tt) then return false end
  local R = (P and P.refugee_home)
  if R == false then return false end
  local sq = rawget(_G, "SquadType"); sq = sq and sq.SQ_RESIDENT
  if sq == nil then return false end
  return probe_call("setHomeTown", function() pl:getOwnerships():setHomeTown(tt, sq) end)
end

local function town_of(fid, x, z)   -- the faction's town nearest to a point (the march target); nil - without a target
  local ok, t = pcall(function()
    local f = getGameWorld().factionMgr:getFactionByStringID(fid)
    return f and f.warMgr and f.warMgr:getNearestTown({ x = x, y = 0, z = z })
  end)
  return ok and t or nil
end

---------------------------------------------------------------------------------------------- trace queue
local Q, recent = {}, {}
local last_spawn, day_key, day_count = -1000, -1, 0
local EXTB = { day = -1, n = 0, tag = {} }   -- EXT budget of external modules
local function day_roll()   -- the daily limit is shared by traces, visible events and ambushes: reset at any day change
  local dk = math.floor(C.state().last_day or 0)
  if dk ~= day_key then day_key, day_count = dk, 0 end
end
local function enqueue(job)
  if #Q >= (P.max_queue or 12) then table.remove(Q, 1) end
  job.qt = job.qt or os.clock()
  Q[#Q + 1] = job
end

-- PACE (2026-11-14, after a playtest on proportions): a single rhythm of the visible near the player. The queue picks not "who is first" but the best by
-- score = class priority + "long unseen" (days since the previous spawn of this tag) + waiting in the queue. Hostile meetings are spaced by
-- the pause hostile_gap_seconds (critical ones - base raid, assault - without a pause). A drought (no spawns for drought_seconds) loosens the EXT limit.
local PACE = { seen = {}, last_host = -1e9, n = { critical = 0, story = 0, hostile = 0, ambient = 0 }, waited_host = 0, drought = 0 }
PACE.CLASS = { base_raid = "critical", siege_storm = "critical", siege_defenders = "critical", siege_besiegers = "story",
  outlaw = "story", fate = "story", relic_champ = "story", relic_exp = "story", manhunt = "story", veteran = "story", bounty_hunters = "story",
  slave_caravan = "story", elite = "story", predator_ambush = "hostile", herd_pred = "hostile", ambush = "hostile", waylay = "hostile",
  nemesis = "story", bounty = "story", bounty_hunt = "story", assassin = "story", rescue = "story",   -- PACE2: the player's rival and the bounty hunt are story (hostile, a pause between meetings)
  debt = "critical" }   -- PACE2: a debtor runs to help in an ongoing fight - without queue and pause
PACE.PRIO = { critical = 100, story = 30, hostile = 15, ambient = 10 }
function PACE.tag(job) return job.tag or job.why or job.kind or "?" end
function PACE.class(job) return PACE.CLASS[PACE.tag(job)] or PACE.CLASS[job.kind or ""] or "ambient" end
PACE.HOSTILE_TAG = { outlaw = true, nemesis = true, bounty = true, bounty_hunt = true, rescue = true }
function PACE.hostile(job) if PACE.tag(job) == "ally_dispatch" then return false end; local c = PACE.class(job); return c == "hostile" or job.target == "player" or PACE.HOSTILE_TAG[PACE.tag(job)] == true end
-- docs/decisions/0014: a vanished gang sends nothing, a gang without a chief nothing hostile (columns and raids count)
function PACE.fate_refuses(job)
  local G = rawget(_G, "KMM_GangFate")
  if not (type(job) == "table" and job.fid and type(G) == "table" and type(G.refuses) == "function") then return false end
  local war = PACE.hostile(job) or job.kind == "base_raid" or job.kind == "column" or job.kind == "band"
  local ok, v = pcall(G.refuses, job.fid, war and true or false)
  return ok and v == true
end
enqueue = (function(put) return function(job)
  if PACE.fate_refuses(job) then return end
  if job.kind == "garrison" then   -- one queued garrison per faction: bursts of sources do not flood the queue
    for _, q in ipairs(Q) do if q.kind == "garrison" and q.fid == job.fid then stats.garrison_dup = (stats.garrison_dup or 0) + 1; return end end
  end
  if #Q >= (P.max_queue or 12) then   -- a full queue gives up the lowest class first (ambient before story), the oldest of that class
    local wi, wp
    for i, q in ipairs(Q) do local pr = PACE.PRIO[PACE.class(q)] or 0; if not wp or pr < wp then wi, wp = i, pr end end
    if wi then table.remove(Q, wi); stats.evicted_low = (stats.evicted_low or 0) + 1 end
  end
  return put(job)
end end)(enqueue)
function PACE.stale(tag)   -- game days since the tag's previous spawn (none - 3)
  local d = (C.state() and C.state().last_day) or 0
  local t = PACE.seen[tag]
  return t and math.max(0, d - t) or 3
end
function PACE.score(job, now)
  local c = PACE.class(job)
  return PACE.PRIO[c] + math.min(40, PACE.stale(PACE.tag(job)) * 10) + math.min(10, (now - (job.qt or now)) / 30)
end
-- Strength and wealth gate (a general rule, not a start type): a task with poor_gate waits while the player's squad is poor and weak
-- (KMM_Nemesis.poor: money, item price, core bounty, nickname, headcount, skill - vanilla numbers). No Nemesis -> does not wait.
function PACE.poor()
  local NM = rawget(_G, "KMM_Nemesis")
  if not (NM and NM.poor) then return false end
  local ok, v = pcall(NM.poor)
  return ok and v == true
end
-- a player's own is down (vanilla isDown/isUnconcious): mark ko_t; a hostile meeting no earlier than hostile_after_ko_seconds after
-- the last time a downed one was seen (a knockout longer than hostile_gap - without a chain of knockouts)
function PACE.ko_step(now)
  local down = false
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local ok, d = pcall(function() return c:isDown() or c:isUnconcious() end)
      if ok and d == true then down = true; break end
    end
  end)
  if down then
    if not PACE.ko_t or now - PACE.ko_t > (P.hostile_after_ko_seconds or 300) then dlog("PACE: player squad down - hostile encounters wait") end
    PACE.ko_t = now
  end
  return down
end
function PACE.blocked(job, now)   -- a hostile meeting too soon after the previous one (or while the player's squad is poor and weak - for poor_gate)
  if job.poor_gate and PACE.poor() then PACE.waited_poor = (PACE.waited_poor or 0) + 1; return true end
  if PACE.class(job) == "critical" or not PACE.hostile(job) then return false end
  if PACE.ko_t and now >= PACE.ko_t and now - PACE.ko_t < (P.hostile_after_ko_seconds or 300) then PACE.waited_ko = (PACE.waited_ko or 0) + 1; return true end
  return now - PACE.last_host < (P.hostile_gap_seconds or 600)
end
-- LABEL AND HERALD (B1 V1): a trace squad is labelled by its essence (ActivePlatoon:setName - a label on the map and over heads), the leader of refugees,
-- a column, a courier, a caravan, a patrol, the freed says one line about his business (Character:say) once when the player comes within herald_r.
-- The leader is kept as a pointer no longer than herald_ttl_seconds and touched only while he is in the engine's live set
-- (getCharacterUpdateList():has - without dereference); nothing to check with -> heralds off, labels stay.
PACE.HER = {}
function PACE.epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
function PACE.world()   -- T-017: heralds queued in another world are forgotten
  local ep = PACE.epoch()
  if PACE.her_E ~= ep then PACE.HER, PACE.her_E = {}, ep end
end
function PACE.clean(n) if type(n) == "string" and n ~= "" and not n:find("[\128-\255%(%)%d]") then return n end end
function PACE.fname(fid) local ok, n = pcall(C.name_known or C.name, fid); return (ok and PACE.clean(n)) or nil end
function PACE.tname(sid, fallback)
  local I = sid and CFG.town_info and CFG.town_info[sid]
  return (I and PACE.clean(I.name)) or PACE.clean(fallback)
end
PACE.LINES = {
  refugees = { "We left with what we could carry.", "%s is lost to us. We carry what we could.", "Do not go towards %s. There is nothing left there.", "We had homes near %s. Now we have this road." },
  column = { "We march on %s. Stay off the road.", "War with %s. Keep clear, stranger." },
  courier = { "Word for the garrisons. Out of my way.", "Urgent news for %s. Move." },
  caravan = { "Goods for the market. Keep your hands to yourself.", "Long road, thin margins. Don't make it longer." },
  garrison = { "Trouble in town. Move along.", "Orders from %s. Nobody loiters here." },
  freed = { "We were in chains until yesterday.", "Free. Thanks to %s. Never again." },
}
function PACE.label(pl, kind, fid, ex)   -- squad label + herald; ex: { town = name, enemy = fid, ev = id }
  if not pl or P.trace_names == false then return end
  ex = ex or {}
  local fn = PACE.fname(fid) or "Travelling"
  local nm, lk, arg
  if kind == "refugees" then nm = ex.town and ("Refugees from " .. ex.town) or (fn .. " refugees"); lk, arg = "refugees", ex.town
  elseif kind == "column" then local en = ex.enemy and PACE.fname(ex.enemy); en = en and C.mid(en); nm = en and (fn .. " column against " .. en) or (fn .. " war column"); lk, arg = en and "column", en
  elseif kind == "garrison" then nm = fn .. " patrol"; lk, arg = "garrison", fn
  elseif kind == "band" then nm = fn .. " band"
  elseif kind == "slave_caravan" then nm = fn .. " slave caravan"
  elseif kind == "bounty_hunt" then nm = fn .. " bounty hunters"
  elseif kind == "assassin" then nm = fn .. " assassins"
  elseif kind == "courier" then nm = fn .. " courier"; lk, arg = "courier", ex.town or fn
  elseif kind == "caravan" then nm = fn .. " caravan"; lk = "caravan"
  elseif kind == "wanderer" then nm = fn .. " wanderers"
  elseif kind == "freed" then nm = fn .. " and the freed"; lk, arg = "freed", fn
  elseif kind == "expedition" then nm = fn .. " expedition"
  elseif kind == "smugglers" then nm = fn .. " smugglers"
  end
  if not nm then return end
  local okn = pcall(function() pl:getActivePlatoon():setName(nm) end)
  stats.named = (stats.named or 0) + (okn and 1 or 0)
  if not okn then stats.name_fail = (stats.name_fail or 0) + 1 end
  PACE.world()
  if lk and PACE.LINES[lk] and P.heralds ~= false and not PACE.her_off and #PACE.HER < (P.herald_max or 6) then
    local okl, leader = pcall(function() return pl:getSquadLeader() end)
    if okl and leader then
      local fmt = PACE.LINES[lk][math.random(#PACE.LINES[lk])]
      if fmt:find("%s", 1, true) and not arg then fmt = PACE.LINES[lk][1]; if fmt:find("%s", 1, true) then fmt = nil end end
      if fmt then
        PACE.HER[#PACE.HER + 1] = { ch = leader, line = C.tidy(fmt:find("%s", 1, true) and string.format(fmt, arg) or fmt), kind = kind, ev = ex.ev,   -- ptr: has (herald_step asks set:has before any call; dropped on a new epoch)
                                    t1 = os.clock() + (P.herald_ttl_seconds or 900), nm = nm }
      end
    end
  end
end
function PACE.herald_step(px, pz, now)
  PACE.world()
  if #PACE.HER == 0 or PACE.her_off then return end
  local okS, set = pcall(function() return getGameWorld():getCharacterUpdateList() end)
  local keep = {}
  for _, h in ipairs(PACE.HER) do
    if now < h.t1 and now >= h.t1 - (P.herald_ttl_seconds or 900) - 1 then
      local okh, live = false, nil
      if okS and set then okh, live = pcall(function() return set:has(h.ch) end) end
      if not okh or type(live) ~= "boolean" then
        PACE.her_off = true; PACE.HER = {}
        dlog("herald off until restart: no liveness check (getCharacterUpdateList has unavailable) - names stay, lines off")
        return
      end
      if live then
        local okp, x, z = pcall(function() local p = h.ch:getPosition(); return p.x, p.z end)
        local okd, gone = pcall(function() return h.ch:isDead() or h.ch:isDown() end)
        if okp and x and okd and not gone then
          if dist(px, pz, x, z) <= (P.herald_r or 700) then
            local oks = pcall(function() h.ch:say(h.line) end)
            if not oks then oks = pcall(function() h.ch:sayALine(h.line, true) end) end
            stats.herald = (stats.herald or 0) + (oks and 1 or 0)
            dlog(string.format("herald said: kind=%s event=%s squad=%s ok=%s line=%s", h.kind, tostring(h.ev), h.nm, tostring(oks), h.line))
          else keep[#keep + 1] = h end
        end
      end
    end
  end
  PACE.HER = keep
end
function PACE.took(job, now)
  local tag = PACE.tag(job)
  PACE.seen[tag] = (C.state() and C.state().last_day) or 0
  local c = PACE.class(job)
  PACE.n[c] = (PACE.n[c] or 0) + 1
  if PACE.hostile(job) then PACE.last_host = now end
end

local function event_xz(ev)
  local I = ev.town_sid and CFG.town_info and CFG.town_info[ev.town_sid]
  if I and I.x then return I.x, I.z end
  if ev.town_sid then for _, st in ipairs(CFG.sites or {}) do if st.sid == ev.town_sid then return st.x, st.z end end end   -- 2026-11-13: without town_sid nil==nil caught the first site without sid
  for _, k in ipairs({ "b", "a", "fid" }) do   -- 2026-11-13: ipairs over {ev.b, ev.a} broke at the first nil (an event without b lost a)
    local fid = ev[k]
    if fid then local x, z = C.fpos(fid); if x then return x, z end end
  end
end

local function plat_key(pl) local ok, k = pcall(function() return pl:getPlatoonStringID() end); return ok and k or nil end

---------------------------------------------------------------------------------------------- U1: native engine squads
-- After createRandomSquad the squad gets a vanilla AI_PACKAGE for its kind (Blackboard:replaceAIPackage): the core leads it to the target (targetTown/AItarget
-- of the factory), out of screen - by the package's UnloadedPlatoonJob. A temporary squad after arrival is still quietly removed out of
-- sight, and live temporary ones near the player are counted by the snapshot (nat_live_max); the ambush attackTarget stays (the package creates no hostility).
-- Made permanent (Platoon:setPersistentSquad) are only travellers who must live out of sight: a caravan with cargo by the road
-- plan and refugees to a new town, no more than nat_persist_max records; after nat_persist_days game days the squad is released (temporary again,
-- the core removes it at unload). The registry - platoon keys (getPlatoonStringID) in C.state().ext.traces_nat, no pointers between ticks.
-- Key not read -> the squad is not made permanent; "lost" - only after nat_lost_miss misses and the term nat_orph_days (an orphan
-- stays in the limit until forgotten). Any step failure -> the old behaviour (a temporary squad, the template package, own despawn/order).
NAT = { n = { pkg = 0, pkg_fail = 0, persist = 0, persist_fail = 0, released = 0, dropped = 0, arrive = 0 }, t = -1e9 }
NAT.PKG = {
  travel = "14545-gamedata.base",    -- "base- travel to target town (slow)": goal travel to target town, out of screen UPJOB_TRAVEL_TARGET_FAST
  refugee = "16849-gamedata.base",   -- "disband / refugee": SIG_REFUGEE_DISBAND, travel to mission target, out of screen TRAVEL_TARGET_FAST
  wander = "2675-gamedata.base",     -- «Wandering from town to town»: wandering trader, SIG_WANDERING_TOWN_TO_TOWN, UPJOB_TRAVEL_TARGET
  assault = "2957-gamedata.base",    -- "Assault target squad": SIG_DEFEAT_SQUAD, target = AItarget of the factory
  patrol = "5201-gamedata.base",     -- T-007: "Patrol map (short range) LOOTING": patrol + attack enemies + protect allies, signal 6, out of screen PATROL_SHORTRANGE; no target needed
}
NAT.EXT = { waylay = "travel", siege_besiegers = "patrol", siege_storm = "travel", siege_defenders = "travel" }   -- T.request jobs: package by tag (otherwise job.pkg)
-- T-007 (ADR 0004): hostile squads of our modules stand at the walls, not in the centre. A point at the gate: TownBase:hasGates() ->
-- getPositionOutsideTownGates(d) (never called in game, the meaning of d from the KenshiLua docs: distance outward from the gate [?]);
-- without gates or on failure - a point on the town radius (getRadius(), otherwise the radius by town type) + gate_margin on the line from the centre to the attacker.
-- The engine is called only for a town in the loaded area (the centre closer than unseen_max + radius + 1000 to a player character) and under the
-- crash guard probe_call "town_gate" with a lock around EVERY call; the town's result is cached per session (NAT.GATE by town name),
-- one line in debug.log per town. The radius goes into the town_info record (one value for the walls: KC.town_walls_r).
NAT.GATE = {}
-- Wallet by tier (economy map 4.4, runtime part): a squad this module spawns gets cats on its Ownerships (the squad's purse) by its faction's
-- TIER_SHIFT. Records only, never traced in game: the first call runs under probe_call "wallet" (lock file, .off after a crash), one WALLET line
-- reports the first gives; params.traces.wallet.enabled = false switches it off. Numbers sit under the place floors of rules/streams/economy.json
-- (money_by_role.place): per head `head` x wild 0.6 (rich 1.0 for caravan and slaver templates) x the tier step.
NAT.WALLET = { n = 0, cats = 0, fail = 0, logged = 0, off = false }
function NAT.WALLET.give(pl, fid, squad_sid, gd, maxnum)
  local W = P and P.wallet
  if type(W) ~= "table" or W.enabled == false or NAT.WALLET.off then return end
  if squad_sid ~= nil and TR and TR.purse then   -- a data purse (vendor money of the template) is the one owner of the cats
    if not NAT.WALLET.purse then NAT.WALLET.purse = {}; for _, sid in ipairs(TR.purse) do NAT.WALLET.purse[sid] = true end end
    if NAT.WALLET.purse[squad_sid] then stats.wallet_skipped = (stats.wallet_skipped or 0) + 1; return end
  end
  local ok, err = pcall(function()
    local sh = (C and C.tier_shift and C.tier_shift(fid)) or 0
    local step = (W.tier_mult or {})[tostring(math.max(-2, math.min(1, math.floor(sh + 0.5))))] or 1
    local rich = squad_sid ~= nil and TR and TR.caravans and TR.caravans[fid] == squad_sid
    if not rich then
      local okn, nm = pcall(function() return gd.name end)
      if okn and type(nm) == "string" and string.find(string.lower(nm), W.rich_rx or "caravan", 1, true) then rich = true end
    end
    local place = rich and (W.rich or 1.0) or (W.wild or 0.6)
    local n = math.floor((W.head or 300) * place * step * math.max(1, tonumber(maxnum) or 1) + 0.5)
    n = math.min(n, W.cap or 6000)
    if n <= 0 then return end
    local done = false
    local okp = probe_call("wallet", function()
      pl:getOwnerships():addMoney(n); done = true
    end)
    if not okp or not done then error("addMoney not applied") end
    NAT.WALLET.n = NAT.WALLET.n + 1; NAT.WALLET.cats = NAT.WALLET.cats + n
    if NAT.WALLET.logged < (W.probe_log or 3) then
      NAT.WALLET.logged = NAT.WALLET.logged + 1
      dlog(string.format("WALLET give %s +%d (tier %+d%s)", tostring(fid), n, sh, rich and ", rich" or ""))
    end
  end)
  if not ok then
    NAT.WALLET.fail = NAT.WALLET.fail + 1
    dlog("WALLET fail " .. tostring(err))
    if NAT.WALLET.fail >= 3 and NAT.WALLET.n == 0 then NAT.WALLET.off = true; dlog("WALLET off: no give applied in 3 tries") end
  end
end
function NAT.walls_r(info) local KC = rawget(_G, "KMM_C_INT"); local ok, r = pcall(function() return KC.town_walls_r(info) end); return ok and r or 1500 end
function NAT.in_window(cx, cz, r, pcs)   -- the town centre is in the loaded area of at least one player character
  local lim = (P.unseen_max or 6000) + (r or 1500) + 1000
  for _, p in ipairs(pcs or {}) do if dist(p[1], p[2], cx, cz) <= lim then return true end end
  return false
end
-- T-015 L2: the walled-town list is built once (centre, squared radius + 100) and refreshed rarely or when a gate read changes a radius
-- (NAT.walled_dirty); a lookup is a plain loop over it, no engine call and no pcall (it was ~300 pcalls x up to 24 tries per spawn attempt).
NAT.WL, NAT.WL_src, NAT.WL_t = nil, nil, -1e9
function NAT.walled_dirty() NAT.WL = nil end
function NAT.walled_list()
  local src = CFG and CFG.town_info
  local now = os.clock()
  if NAT.WL and NAT.WL_src == src and now - NAT.WL_t < (P.walled_refresh_seconds or 600) then return NAT.WL end
  local list, n = {}, 0
  local okb = pcall(function()
    for _, t in pairs(src or {}) do
      local ty = t.type
      if t.x and (ty == nil or ty == 1 or ty == 2 or ty == 3 or ty == 5 or ty == 6 or ty == 7) then
        local r = NAT.walls_r(t) + 100
        n = n + 1; list[n] = { t.x, t.z, r * r }
      end
    end
  end)
  if not okb then list = {} end
  NAT.WL, NAT.WL_src, NAT.WL_t = list, src, now
  return list
end
function NAT.walled(x, z)   -- a point inside the walls of some town (by town_info and radius)
  local L = NAT.walled_list()
  for i = 1, #L do
    local e = L[i]
    local dx, dz = x - e[1], z - e[2]
    if dx * dx + dz * dz <= e[3] then return true end
  end
  return false
end
function NAT.info_near(x, z, lim)   -- a town_info record closer than lim to a point
  local best, bd
  for _, t in pairs((CFG and CFG.town_info) or {}) do
    if t.x then local d = dist(t.x, t.z, x, z); if (not bd or d < bd) and d <= lim then bd, best = d, t end end
  end
  return best
end
-- -> a town record g { name, info, cx, cz, r, gx, gz, done } | nil (centre unknown). The centre is taken from the town ITSELF (tt), not from the request hint.
function NAT.town_ref(tt, hx, hz, pcs)
  if not tt then return nil end
  local nm
  probe_call("town_name", function() nm = tt:getName() end, false)   -- T-015 L2: own key, lock around the first call only (town_gate keeps the per-call lock)
  if type(nm) ~= "string" or nm == "" then nm = "@" .. tostring(math.floor(hx or 0)) .. "," .. tostring(math.floor(hz or 0)) end
  local g = NAT.GATE[nm]
  if g then return g end
  g = { name = nm }
  local bd   -- there are several towns of the same name: we take the one nearest to the request hint (without a hint - the first by sid, deterministic)
  for sid, t in pairs((CFG and CFG.town_info) or {}) do
    if t.name == nm and t.x then
      local d = hx and dist(t.x, t.z, hx, hz) or 0
      if not bd or d < bd or (d == bd and sid < g.sid) then bd, g.info, g.cx, g.cz, g.sid = d, t, t.x, t.z, sid end
    end
  end
  if not g.cx and hx then g.cx, g.cz = hx, hz; g.hint = true end   -- a rough hint: enough for the window, the exact centre comes from the engine
  if not g.cx then return nil end
  NAT.GATE[nm] = g
  return g
end
function NAT.gate_point(tt, hx, hz, fx, fz, pcs)   -- -> g, x, z, how ("gate"|"radius"); nil - the town centre is unknown
  local g = NAT.town_ref(tt, hx, hz, pcs)
  if not g then return nil end
  if not g.done and NAT.in_window(g.cx, g.cz, g.r or NAT.walls_r(g.info), pcs or pc_xz()) then
    g.done = true
    local why
    local ran = probe_call("town_gate", function()
      local okp, v = pcall(function() return tt:getPosition() end)
      if okp then local x, z = xz(v); if type(x) == "number" and type(z) == "number" and x == x and z == z then g.cx, g.cz, g.hint = x, z, nil end end
      if not NAT.in_window(g.cx, g.cz, g.r or NAT.walls_r(g.info), pcs or pc_xz()) then g.done = false; why = "far"; return end   -- the real centre is outside the loaded area: we call neither hasGates nor the gate
      local okr, rad = pcall(function() return tt:getRadius() end)
      if okr and type(rad) == "number" and rad > 0 and rad < 20000 then g.r = rad end
      local okh, hg = pcall(function() return tt:hasGates() end)
      if not okh then why = "hasGates call failed"; return end
      if hg ~= true then why = "no gates"; return end
      local okq, v2 = pcall(function() return tt:getPositionOutsideTownGates(P.gate_dist or 600) end)
      if not okq then why = "getPositionOutsideTownGates call failed"; return end
      local x, z = xz(v2)
      if not (type(x) == "number" and type(z) == "number" and x == x and z == z) then why = "bad vector"; return end
      local r0, d0 = g.r or NAT.walls_r(g.info), dist(x, z, g.cx, g.cz)
      if d0 < 0.5 * r0 or d0 > r0 + 3000 then why = string.format("bad vector (d=%.0f, radius %.0f)", d0, r0); return end   -- S7
      g.gx, g.gz = x, z
    end, true)
    if why == "far" then
      g.done = false   -- the probe is repeated when the player comes; now - a point by radius without a log line
    else
    if not ran then why = why or "probe_call refused (crash lock or error)" end
    if g.r and g.info then g.info.r = g.r; NAT.walled_dirty() end   -- the wall radius into the shared record (KC.town_walls_r)
    if not g.info then g.info = NAT.info_near(g.cx, g.cz, 1500) end
    if g.gx then
      dlog(string.format("gate %s ok d=%.0f radius=%s", g.name, dist(g.gx, g.gz, g.cx, g.cz), g.r and string.format("%.0f", g.r) or "?"))
    else
      dlog(string.format("gate %s FAIL %s; radius point r=%.0f%s", g.name, tostring(why), g.r or NAT.walls_r(g.info), g.r and "" or " (not read)"))
    end
    end
  end
  if g.gx then return g, g.gx, g.gz, "gate" end
  local r = g.r or NAT.walls_r(g.info)
  local dx, dz = (fx or g.cx) - g.cx, (fz or g.cz) - g.cz
  local n = math.sqrt(dx * dx + dz * dz)
  if n < 1 then dx, dz, n = 1, 0, 1 end
  local m = r + (P.gate_margin or 300)
  return g, g.cx + dx / n * m, g.cz + dz / n * m, "radius"
end
-- a spawn point at the walls: odd attempts - a ring lo..hi around the gate point, even - a belt r+300..unseen_max around the centre at any
-- angle (the player may stand in the town itself: everything is visible at the gate); a point outside the walls of any town, valid by the unseen_ok rules
function NAT.wall_pick(pcs, g, gx, gz, lo, hi)
  local tries = P.gate_tries or 24
  local r = g.r or NAT.walls_r(g.info)
  local band_lo, band_hi = r + 300, (P.unseen_max or 6000)
  for i = 1, tries do
    local x, z
    if i % 2 == 1 or band_hi <= band_lo then
      local a, d = math.random() * 2 * math.pi, lo + math.random() * math.max(1, hi - lo)
      x, z = gx + d * math.cos(a), gz + d * math.sin(a)
    else
      local a, d = math.random() * 2 * math.pi, band_lo + math.random() * (band_hi - band_lo)
      x, z = g.cx + d * math.cos(a), g.cz + d * math.sin(a)
    end
    if unseen_ok(x, z, pcs) and not NAT.walled(x, z) then return x, z end
  end
end
-- B2: a squad of a world event stands at the event's own site (its town, 300..900 off the point), not on a ring around the player. Only inside the
-- window that is proven (unseen_ok: out of sight, within unseen_max of a player character; the engine loads that area); a site outside it
-- returns nil and the caller keeps the old ring point. Vanilla AI carries the squad from there.
function NAT.site_pick(pcs, tx, tz)
  if not (tx and tz and P) or P.site_spawn == false then return end
  -- the ring starts outside the town's own walls (NAT.walled rejects walls_r+100 around every typed town), so a ring of 300..900 never landed
  local info = NAT.info_near(tx, tz, 1500)
  local wr = info and NAT.walls_r(info) or 0
  local gen = ring_gen(pcs, tx, tz, math.max(300, wr + 150), math.max(900, wr + 700))
  return pick_unseen(pcs, function(i) local x, z = gen(i); if x and not NAT.walled(x, z) then return x, z end end)
end
NAT.SITE_KIND = { refugees = true, garrison = true, slave_caravan = true, caravan = true }
function NAT.line_pick(pcs, gx, gz)   -- a column outside the window: from the player toward the gate, not inside the walls
  local gen = line_gen(pcs, gx, gz)
  for i = 1, (P.gate_tries or 24) do
    local x, z = gen(i)
    if x and unseen_ok(x, z, pcs) and not NAT.walled(x, z) then return x, z end
  end
end
function NAT.drop_note(job, name, pcs)   -- the reason of the last failure at the walls for the line "dropped"
  local dmin
  for _, p in ipairs(pcs or {}) do local d = dist(p[1], p[2], job.gx or p[1], job.gz or p[2]); if not dmin or d < dmin then dmin = d end end
  job.gname, job.gd = name, dmin
end

function NAT.cfg(k, d) local v = P and P["nat_" .. k]; if v == nil then return d end; return v end
function NAT.reg()
  local S = C.state()
  S.ext = S.ext or {}
  local R = S.ext.traces_nat
  if type(R) ~= "table" then R = { L = {} }; S.ext.traces_nat = R end
  R.L = R.L or {}
  return R
end
function NAT.day() local ok, d = pcall(function() return C.state().last_day or 0 end); return ok and tonumber(d) or 0 end
function NAT.pkg(pl, sid)   -- true, the name of the current package | false, reason
  local gd, board
  pcall(function() gd = getGameWorld().gamedata:getData(sid, (rawget(_G, "itemType") and itemType.AI_PACKAGE) or 72) end)
  if not gd then return false, "no AI_PACKAGE data" end
  local okb, b = pcall(function() return pl:getBlackboard() end)
  if okb then board = b end
  if not board then return false, "no blackboard" end
  if not probe_call("ai_package", function() board:replaceAIPackage(gd) end) then return false, "replaceAIPackage failed" end
  local okn, nm = pcall(function() return board:getCurrentAIPackageName() end)
  return true, tostring(okn and nm or "?")
end
-- T-003 (concept rule 2): squads other modules order (T.request persist/keep) are persistent too. Three pools with their own caps:
-- own travellers (persist_max), module squads for their task (ext_persist_max, released after persist_days like travellers),
-- kept squads (keep_max: Fates heroes; no release by age, the slot frees when the squad dies or is lost).
function NAT.pool_of(kind, keep, pool) if pool and NAT.CAP[pool] then return pool end; if keep then return "keep" end; if tostring(kind):sub(1, 4) == "col:" then return "col" end; if tostring(kind):sub(1, 4) == "ext:" then return "ext" end; return "own" end
-- T-004: module pools (outlaws, nemesis, recruit) live in the same registry: they behave as keep (no release by age), the owner releases by key
-- (NAT.release), the cap is the module's former cap; nat_<pool>_max in conductor params.traces overrides it
NAT.CAP = { own = { "persist_max", 4 }, ext = { "ext_persist_max", 12 }, keep = { "keep_max", 16 }, col = { "column_persist_max", 6 },
            outlaws = { "outlaws_max", 12 }, nemesis = { "nemesis_max", 6 }, recruit = { "recruit_max", 6 } }
NAT.MOD = { outlaws = true, nemesis = true, recruit = true }   -- col: war columns at the walls (T-007), their own ceiling: Siege/Herds/Nemesis/ally_dispatch do not starve
function NAT.used(pool)   -- records of the pool in the registry, the pool limit
  -- T-015 L2: released and due entries count too: until setPersistentSquad(false) has really run the squad is still persistent in the engine and
  -- still lives in the save; freeing the slot at the owner's release let off-screen outlaws/nemeses pile up past the caps. NAT.due_pass finishes
  -- them (or gives them up after due_days) so they do not block the pool for ever.
  local used = 0
  for _, x in ipairs(NAT.reg().L) do if (x.pool or "own") == pool then used = used + 1 end end
  return used, NAT.cfg(NAT.CAP[pool][1], NAT.CAP[pool][2])
end
-- T-003 review S6: the engine reuses platoon keys "<Faction>_<N>" (Yabuta Outlaws_0 was two squads, 16 and 17.11): the entry keeps the
-- squad template sid, NAT.find takes a platoon under that key only with the same template
function NAT.plat_tsid(pl) local ok, s = pcall(function() local tp = pl.squadTemplate; return tp and tp.stringID end); return ok and type(s) == "string" and s ~= "" and s or nil end
function NAT.leader_name(pl) local ok, n = pcall(function() local l = pl:getSquadLeader(); return l and l:getName() end); return ok and type(n) == "string" and n ~= "" and n or nil end   -- loaded squads only
function NAT.persist(pl, fid, kind, keep, pool0)   -- platoon key | nil, reason
  local R = NAT.reg()
  local pool = NAT.pool_of(kind, keep, pool0)
  local k = plat_key(pl)
  if not (type(k) == "string" and k ~= "") then return nil, "no platoon key (could not find it again)" end
  local stored_pool = pool ~= "own" and pool or nil
  local x0, i0, R0 = NAT.entry(k)
  if x0 then
    if NAT.key_matches(x0, pl, fid, stored_pool) then return k end
    table.remove(R0.L, i0)
    NAT.gone(x0, "lost")
  end
  local used, cap = NAT.used(pool)
  if used >= cap then return nil, "cap " .. (pool == "own" and "" or (pool .. " ")) .. used end
  if not probe_call("persist", function() pl:setPersistentSquad(true) end) then return nil, "setPersistentSquad failed" end
  local okv, v = pcall(function() return pl:isPersistentSquad() end)
  if not (okv and v == true) then
    pcall(function() pl:setPersistentSquad(false) end)   -- do not leave a half-permanent one
    return nil, "isPersistentSquad " .. tostring(v)
  end
  R.L[#R.L + 1] = { k = k, f = fid, kind = kind, d = NAT.day(), pool = stored_pool, keep = keep and true or nil, t = NAT.plat_tsid(pl), ln = NAT.leader_name(pl) }
  return k
end
-- pl: the platoon from spawn; pk: key of NAT.PKG or the package sid (nil - the template package); persist: ask for a permanent squad.
-- -> true if the core leads the squad (the package is set or the squad is permanent); the second value - the key of the permanent squad.
function NAT.aged(x) return not x.keep and not NAT.MOD[x.pool or "own"] end   -- the age limit (persist_days) applies to own/ext/col only
function NAT.apply0(pl, kind, fid, pk, persist, keep, pool0)
  if not pl or NAT.cfg("enabled", true) == false then return false end
  local parts, led, key = {}, false, nil
  local sid = pk and (NAT.PKG[pk] or pk)
  if sid and NAT.cfg("pkg", true) ~= false then
    local ok, why = NAT.pkg(pl, sid)
    if ok then led = true; NAT.n.pkg = NAT.n.pkg + 1; parts[#parts + 1] = "pkg ok " .. sid .. " (current " .. why .. ")"
    else NAT.n.pkg_fail = NAT.n.pkg_fail + 1; parts[#parts + 1] = "pkg FAIL " .. sid .. ": " .. why .. " - template package as before" end
  end
  if persist and NAT.cfg("persist", true) ~= false then
    local k, why = NAT.persist(pl, fid, kind, keep, pool0)
    if k then
      led, key = true, k; NAT.n.persist = NAT.n.persist + 1
      local pool = NAT.pool_of(kind, keep, pool0)
      local used, cap = NAT.used(pool)
      parts[#parts + 1] = string.format("persistent ok key %s (%s%d/%d%s): engine keeps the squad off-screen", k, pool == "own" and "" or (pool .. " "),
        used, cap, (keep or NAT.MOD[pool]) and ", kept until it dies or its owner releases it" or "")
    else NAT.n.persist_fail = NAT.n.persist_fail + 1; parts[#parts + 1] = "persistent FAIL " .. tostring(why) .. " - temporary squad as before" end
  end
  if led and not key then NAT.track(pl) end   -- temporary under a core package: counted among the live near the player
  if #parts > 0 then dlog(string.format("native %s %s: %s", kind, tostring(fid), table.concat(parts, "; "))) end
  return led, key
end
function NAT.hungry(pl)   -- famine refugees leave hungry (Tempo owns the hunger write): beggar packages plead from a starving speaker
  local k = pl and plat_key(pl)
  local T = rawget(_G, "KMM_Tempo")
  if k and type(T) == "table" and type(T.start_hungry) == "function" then
    local ok, r = pcall(T.start_hungry, k)
    if ok and r then stats.refugees_hungry = (stats.refugees_hungry or 0) + 1 end
  end
end
function NAT.apply(...)   -- a step error does not break the spawn: the squad stays temporary with the template package
  local ok, led, key = pcall(NAT.apply0, ...)
  if ok then return led, key end
  NAT.n.pkg_fail = NAT.n.pkg_fail + 1; dlog("native error: " .. tostring(led) .. " - temporary squad as before")
  return false
end
-- T-015 L2 review: one index per faction for a whole step ({key -> candidates}, plus the loaded list for the rekey look): every lookup of the step
-- (due_pass, the head entry, the leader-name pass) reads the faction lists once instead of walking up to scan platoons per entry.
function NAT.index(fid, cache)
  local I = cache and cache[fid]
  if I then return I end
  I = { byk = {}, act = {}, listed = false, fo = false }
  local fo
  pcall(function() fo = getGameWorld().factionMgr:getFactionByStringID(fid) end)
  if fo then
    I.fo = fo
    local cap = NAT.cfg("scan", 1500)
    for _, m in ipairs({ "getActivePlatoons", "getUnloadedPlatoons" }) do
      local ok, lst = pcall(function() return fo[m](fo) end)
      local n = 0
      if ok and lst then I.listed = true; pcall(function() n = #lst end) end
      for i = 1, math.min(n, cap) do
        local p = lst[i]
        local k = p and plat_key(p)
        if type(k) == "string" and k ~= "" then
          local loaded = m == "getActivePlatoons"
          local c = I.byk[k]; if not c then c = {}; I.byk[k] = c end
          c[#c + 1] = { p = p, loaded = loaded }
          if loaded then I.act[#I.act + 1] = { p = p, k = k } end
        end
      end
    end
  end
  if cache then cache[fid] = I end
  return I
end
-- the platoon under x.k is ours only with the same template (the engine reuses keys)
local function nat_mine(x, p)
  local ts = x.t and NAT.plat_tsid(p)
  if not (ts and ts ~= x.t) then return true end
  if not x.reused then x.reused = true; dlog(string.format("native %s key %s reused by the engine for another squad (template %s, ours %s): not ours, counted as a miss", tostring(x.kind), x.k, ts, x.t)) end
  return false
end
function NAT.find(x, cache)   -- platoon, loaded?, faction found? (nil, nil, true - the faction exists, the key is in no list); cache: step index
  if cache then
    local I = NAT.index(x.f, cache)
    if not I.fo then return nil, nil, false end
    for _, c in ipairs(I.byk[x.k] or {}) do
      if nat_mine(x, c.p) then return c.p, c.loaded, true end
    end
    if I.listed then local rp = NAT.rekey_scan(x, I.fo, false, I); if rp then return rp, true, true end end
    return nil, nil, I.listed
  end
  local fo
  pcall(function() fo = getGameWorld().factionMgr:getFactionByStringID(x.f) end)
  if not fo then return nil, nil, false end
  local cap = NAT.cfg("scan", 1500)
  local listed = false
  for _, m in ipairs({ "getActivePlatoons", "getUnloadedPlatoons" }) do
    local ok, lst = pcall(function() return fo[m](fo) end)
    local n = 0
    if ok and lst then listed = true; pcall(function() n = #lst end) end
    for i = 1, math.min(n, cap) do
      local p = lst[i]
      if p and plat_key(p) == x.k then
        if nat_mine(x, p) then return p, m == "getActivePlatoons", true end
      end
    end
  end
  if listed then local rp = NAT.rekey_scan(x, fo); if rp then return rp, true, true end end
  return nil, nil, listed
end
-- T-015 L2: the engine renumbers platoon keys ("native lost ext:herd ... slot freed" minutes after a spawn): a missing key is looked for by the entry's
-- template + leader name among the faction's loaded platoons (unloaded ones have no characters); found -> the entry follows the new key (the old
-- one stays as an alias for the owner that holds it). Throttled per entry (runtime stamp NAT.RK, never saved: os.clock restarts with the process);
-- a squad under another entry's key is never taken, and a candidate must be persistent (a vanilla herd of the same template and leader name nearby is not).
NAT.RK = setmetatable({}, { __mode = "k" })
function NAT.rekey_scan(x, fo, force, idx)
  if not (x and x.t and x.ln and (fo or idx)) then return nil end
  x.rk = nil   -- an older save carried the os.clock stamp in the entry
  local now = os.clock()
  local last = NAT.RK[x]
  if not force and last and now >= last and now - last < NAT.cfg("rekey_seconds", 20) then return nil end
  NAT.RK[x] = now
  local function cand(p, k)
    if type(k) == "string" and k ~= "" and k ~= x.k and NAT.plat_tsid(p) == x.t and not NAT.entry(k) and NAT.leader_name(p) == x.ln then
      local okp, pers = pcall(function() return p:isPersistentSquad() end)
      if okp and pers == true then NAT.rekey_apply(x, k, true); return true end
    end
    return false
  end
  if idx then
    for _, c in ipairs(idx.act) do if cand(c.p, c.k) then return c.p end end
    return nil
  end
  local ok, lst = pcall(function() return fo:getActivePlatoons() end)
  local n = 0
  if ok and lst then pcall(function() n = #lst end) end
  for i = 1, math.min(n, NAT.cfg("scan", 1500)) do
    local p = lst[i]
    if p and cand(p, plat_key(p)) then return p end
  end
  return nil
end
function NAT.unkeep(k)   -- T-003 review S2: keep -> ext (the term counts anew); true if the key was in the registry
  if not k then return false end
  for _, x in ipairs(NAT.reg().L) do
    if x.k == k then
      if x.keep then x.keep, x.pool, x.d = nil, "ext", NAT.day(); dlog(string.format("native unkeep %s key %s: owner gone, the squad ages out (ext pool)", tostring(x.kind), k)) end
      return true
    end
  end
  return false
end
-- T-010 (16): a squad with ANY member in a cage/prison, in shackles or kidnapped (a player cage keeps him) stays persistent. Platoon-level
-- flags first (they cover non-leader members and a free squadmate promoted to leader), then the leader as a fallback. The engine reads have no
-- in-game trace yet: the first call logs every raw reading once (NAT.held_seen), later positive answers log the reason where the caller does.
function NAT.held_read(p)
  local function yes(fn) local ok, r = pcall(fn); return ok and r == true end
  local why
  if yes(function() return p.imprisoned end) then why = "prison (squad flag)" end
  if not why and yes(function() return p:getActivePlatoon():isAnyoneCaptured() end) then why = "a member is captured" end
  local okl, ch = pcall(function() return p:getSquadLeader() end)
  local c
  if okl and ch then
    local g = rawget(_G, "KMM_Gov")
    if g and g.captive then c = g.captive(ch) end   -- R12: the one reader
  end
  if not why and c then
    if c.caged then why = "prison"
    elseif c.chained then why = "chained"
    elseif c.kidnapped then why = "kidnapped" end
  end
  if not NAT.held_seen then
    NAT.held_seen = true
    local function rd(fn) local ok, r = pcall(fn); return ok and tostring(r) or "ERR" end
    dlog(string.format("native held read (first): imprisoned=%s anyCaptured=%s leader=%s caged=%s chained=%s kidnapped=%s -> %s",
      rd(function() return p.imprisoned end), rd(function() return p:getActivePlatoon():isAnyoneCaptured() end), tostring(okl and ch ~= nil),
      tostring(c and c.caged), tostring(c and c.chained), tostring(c and c.kidnapped), tostring(why)))
  end
  return why
end
-- T-015 L2: the reads above (Platoon.imprisoned, isAnyoneCaptured, isKidnapped, Character.inSomething) have no first-call trace in the game: the first
-- call of the session runs under a crash lock (state/probe_held.lock; a lock found at start = the previous session crashed there -> .off, no hold reading).
function NAT.held(p)
  local why
  local ran = probe_call("held", function() why = NAT.held_read(p) end, false)
  if not ran then return nil end
  return why
end
-- an UNLOADED platoon has no characters: only the squad-level flag is read (own first-call lock, apart from the loaded reads above)
function NAT.held_unloaded(p)
  local why
  local ran = probe_call("held_unloaded", function() local ok, r = pcall(function() return p.imprisoned end); if ok and r == true then why = "prison (squad flag)" end end, false)
  if not ran then return nil end
  return why
end
function NAT.has(k)   -- the key is a permanent squad from the U1 registry
  if not k then return false end
  local ok, R = pcall(NAT.reg)
  if not ok then return false end
  for _, x in ipairs(R.L) do if x.k == k then return true end end
  return NAT.entry(k, true) ~= nil
end
-- T-004: why a registry entry left (dead | lost), kept for owners that ask by key (NAT.pfind): short list in the registry, newest last
function NAT.gone(x, why)
  local R = NAT.reg()
  R.G = R.G or {}; R.GL = R.GL or {}
  if R.G[x.k] == nil then R.GL[#R.GL + 1] = x.k; if #R.GL > 48 then R.G[table.remove(R.GL, 1)] = nil end end
  R.G[x.k] = why
end
-- the squad is released: temporary again (the engine removes it on unload) and the slot is free; false = held (a member in a cage), asked again
function NAT.free_entry(x, p, loaded, why)
  local held = loaded and NAT.held(p)
  if held then   -- T-010 (16): never release a squad with a member in a cage; asked again on the next pass
    x.d = NAT.day()   -- a caged prisoner is not "not seen": the orphan age counts from the last sighting
    if not x.held then x.held = true; dlog(string.format("native release %s key %s held: %s", tostring(x.kind), x.k, held)) end
    return false
  end
  x.held = nil
  local ok = probe_call("persist", function() p:setPersistentSquad(false) end)
  NAT.n.released = NAT.n.released + 1
  dlog(string.format("native release %s key %s %s: %s", tostring(x.kind), x.k, why, ok and "ok (temporary again)" or "FAIL"))
  return true
end
function NAT.entry(k, alias)   -- alias: owner lookups also accept an old key of a rekeyed entry (never the spawn/claim paths: the engine reuses keys)
  if not k then return nil end
  local ok, R = pcall(NAT.reg)
  if not ok then return nil end
  for i, x in ipairs(R.L) do if x.k == k then return x, i, R end end
  if alias then for i, x in ipairs(R.L) do   -- T-015 L2: an old key of a rekeyed entry still finds it (the owner holds the old one)
    if x.al then for _, a in ipairs(x.al) do if a == k then return x, i, R end end end
  end end
  return nil
end
function NAT.key_matches(x, pl, fid, pool)
  if x.rel or x.reused or x.f ~= fid or x.pool ~= pool then return false end
  local ts = NAT.plat_tsid(pl)
  if not ts or x.t ~= ts then return false end
  local ok, persistent = pcall(function() return pl:isPersistentSquad() end)
  return ok and persistent == true
end
-- owner API (T-004): claim an existing platoon into a module pool -> key | nil, why ("cap ..." when the pool is full: no temporary squad instead)
function NAT.claim(pl, fid, kind, pool)
  if not (pool and NAT.MOD[pool]) then return nil, "unknown module pool " .. tostring(pool) end
  if NAT.cfg("enabled", true) == false or NAT.cfg("persist", true) == false then return nil, "persistence off (nat_enabled/nat_persist)" end
  local k0 = pl and plat_key(pl)
  local x0, i0, R0
  if k0 then x0, i0, R0 = NAT.entry(k0) end
  if x0 then
    if NAT.key_matches(x0, pl, fid, pool) then return k0 end
    table.remove(R0.L, i0)
    NAT.gone(x0, "lost")
  end
  local k, why = NAT.persist(pl, fid, kind, nil, pool)
  if k then
    NAT.n.persist = NAT.n.persist + 1
    local used, cap = NAT.used(pool)
    dlog(string.format("native %s %s: persistent ok key %s (%s %d/%d): kept until it dies or its owner releases it", tostring(kind), tostring(fid), k, pool, used, cap))
  else
    NAT.n.persist_fail = NAT.n.persist_fail + 1
    dlog(string.format("native %s %s: persistent FAIL %s - temporary squad as before", tostring(kind), tostring(fid), tostring(why)))
  end
  return k, why
end
-- owner API: release now when loaded (and not held), else the entry is due and NAT.step releases it when it loads -> true when the key is in the registry
function NAT.release(k)
  local x = NAT.entry(k, true)
  if not x then return false end
  if not x.rel then x.rel_d = NAT.day() end
  x.rel = true
  local p, loaded = NAT.find(x)
  if p and loaded and NAT.free_entry(x, p, loaded, "(owner asked)") then
    local _, i, R = NAT.entry(k)
    if i then table.remove(R.L, i) end
  end
  return true
end
-- owner API: platoon, loaded, state ("ok" | "miss" - in the registry, not in the lists now | "dead" | "lost" - left the registry | "gone" - never or long ago)
function NAT.pfind(k)
  local x = NAT.entry(k, true)
  if not x then local ok, R = pcall(NAT.reg); return nil, nil, (ok and R.G and R.G[k]) or "gone" end
  local p, loaded = NAT.find(x)
  if p then return p, loaded, "ok" end
  return nil, nil, "miss"
end
function NAT.rekey_apply(x, new, auto)   -- the entry x (possibly taken out of the list by NAT.step) follows the new key
  local was = x.k
  if auto then x.al = x.al or {}; x.al[#x.al + 1] = was; if #x.al > 4 then table.remove(x.al, 1) end end
  x.k, x.miss, x.reused = new, nil, nil
  dlog(string.format("native rekey %s: %s -> %s%s", tostring(x.kind), was, new, auto and " (by template + leader name)" or ""))
  return true
end
function NAT.rekey(old, new)   -- the engine renumbered the platoon key and the owner knows it: the entry follows
  if not (old and new and type(new) == "string" and new ~= "") then return false end
  local x = NAT.entry(old, true)
  if not x or NAT.entry(new) then return false end
  return NAT.rekey_apply(x, new, false)
end
function NAT.free(pl)   -- a platoon that is not in the registry (a failed hand-over): temporary again; a registered one is released through its entry
  local k = pl and plat_key(pl)
  if k and NAT.entry(k) then return NAT.release(k) end
  return probe_call("persist", function() pl:setPersistentSquad(false) end) and true or false
end
function NAT.pool_free(pool)   -- used, cap
  if not NAT.CAP[pool] then return 0, 0 end
  return NAT.used(pool)
end
function NAT.pool_log()   -- one line per pool when its fill changes (debug.log: "pool <name> used/cap")
  NAT.plast = NAT.plast or {}
  for _, name in ipairs({ "own", "ext", "col", "keep", "outlaws", "nemesis", "recruit" }) do
    local used, cap = NAT.used(name)
    if NAT.plast[name] ~= used then
      NAT.plast[name] = used
      dlog(string.format("pool %s %d/%d", name, used, cap))
    end
  end
end
-- T-015 L2: every step up to due_max released (rel) and due entries (round-robin, the registry is small) are looked up through the step's faction index:
-- a squad that is loaded now gets setPersistentSquad(false) and leaves the registry; dead or gone ones free their slot; one that stays unloaded for
-- due_days game days is given up (unless a member is held in a cage): one last setPersistentSquad(false) on the unloaded handle under its own
-- first-call probe, then the slot is freed either way.
function NAT.due_pass(cache)
  cache = cache or {}
  local R = NAT.reg()
  local lm = NAT.cfg("lost_miss", 3)
  local d = NAT.day()
  local ds = {}
  for _, x in ipairs(R.L) do
    if x.rel or x.due then
      if x.rel and not x.rel_d then x.rel_d = d end   -- an older save has no day stamps: the clock starts now, the entry is not kept for ever
      if x.due and not x.due_d then x.due_d = d end
      ds[#ds + 1] = x
    end
  end
  local n = #ds
  if n == 0 then return end
  local left = math.min(NAT.cfg("due_max", 3), n)
  local start = (NAT.due_rr or 0) % n
  NAT.due_rr = (NAT.due_rr or 0) + left
  local function drop(x) for i, y in ipairs(R.L) do if y == x then table.remove(R.L, i); return end end end
  for j = 0, left - 1 do
    local x = ds[(start + j) % n + 1]
    local p, loaded, fac = NAT.find(x, cache)
    local since = d - (x.rel_d or x.due_d or d)
    if p then
      x.miss = nil
      local okd, dead = pcall(function() return p.isDead end)
      if okd and dead == true then
        drop(x); NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "dead")
        dlog(string.format("native release %s key %s: squad is dead - slot freed", tostring(x.kind), x.k))
      elseif loaded then
        if NAT.free_entry(x, p, loaded, x.rel and "(owner asked)" or string.format("after %.1f days", d - (x.d or d))) then drop(x) end
      elseif since >= NAT.cfg("due_days", 20) then
        local held = NAT.held_unloaded(p)
        if held then   -- T-010 (16): a squad with a caged member stays persistent; the waiting clock starts again
          if x.rel_d then x.rel_d = d end
          if x.due_d then x.due_d = d end
          if not x.held then x.held = true; dlog(string.format("native release %s key %s held while unloaded: %s", tostring(x.kind), x.k, held)) end
        else
          drop(x); NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "lost")
          local ok = probe_call("persist_unloaded", function() p:setPersistentSquad(false) end, false)   -- own first-call lock: this is the first call on an unloaded handle
          dlog(string.format("native release %s key %s given up: still unloaded after %.0f days, setPersistentSquad(false) %s, slot freed", tostring(x.kind), x.k, since, ok and "called" or "FAILED"))
        end
      end
    else
      x.miss = (x.miss or 0) + 1
      if fac and x.miss >= lm then
        drop(x); NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "lost")
        dlog(string.format("native lost %s key %s: not in faction lists %d times - slot freed (%s)", tostring(x.kind), x.k, x.miss, NAT.lost_note(x, cache)))
      end
    end
  end
end
-- T-018 5: a lost squad names what is known (the engine gives no cause for a squad that left the faction lists): how long it was kept,
-- how many squads the faction lists still hold, whether any of them carries our template (renumbered) -> "destroyed or renumbered unseen".
function NAT.lost_note(x, cache)
  local n, same = 0, 0
  pcall(function()
    local I = NAT.index(x.f, cache)
    for _, cs in pairs(I.byk) do n = n + #cs end
    for _, c in ipairs(I.act) do   -- loaded squads only: no new read on an unloaded handle; template and leader name, as rekey_scan does
      if x.t and NAT.plat_tsid(c.p) == x.t and (not x.ln or NAT.leader_name(c.p) == x.ln) then same = same + 1 end
    end
  end)
  return string.format("kept %.1f days since its last registration, faction lists hold %d squads, %d loaded with template %s%s: destroyed (no member left) or renumbered without a trace",
    NAT.day() - (x.d or NAT.day()), n, same, tostring(x.t), x.ln and (" and leader " .. tostring(x.ln)) or "")
end
-- T-015 L2 review: the leader's name is read for every entry that lacks it as soon as the squad is found loaded by its key (a herd renumbered minutes
-- after the spawn has no name yet, and the rekey look needs it); one index per faction per step, only for entries that still lack the name.
function NAT.ln_pass(cache)
  for _, x in ipairs(NAT.reg().L) do
    if x.t and not x.ln and x.k then
      local I = NAT.index(x.f, cache)
      for _, c in ipairs(I.byk[x.k] or {}) do
        if c.loaded and NAT.plat_tsid(c.p) == x.t then x.ln = NAT.leader_name(c.p); break end
      end
    end
  end
end
-- once per nat_step_seconds one registry record (in a circle): died/vanished -> the limit slot is free at once; term expired or the owner asked (rel) -> release,
-- but only a loaded platoon (the core checks permanence at unload); an unloaded one waits for loading with the mark due
function NAT.step()
  local now = os.clock()
  if now - NAT.t < NAT.cfg("step_seconds", 60) then return end
  NAT.t = now
  pcall(NAT.pool_log)
  local R = NAT.reg()
  local cache = {}   -- faction lists read once per step (NAT.index)
  pcall(NAT.due_pass, cache)
  pcall(NAT.ln_pass, cache)
  local x
  for _ = 1, #R.L do   -- the head entry is the first one that is neither released nor due (due_pass handles those): bounded by the registry size
    local h = table.remove(R.L, 1)
    if not h then return end
    if h.rel or h.due then R.L[#R.L + 1] = h else x = h; break end
  end
  if not x then return end
  local d = NAT.day()
  local age = d - (x.d or d)
  local p, loaded, fac = NAT.find(x, cache)
  if p then
    x.miss = nil
    if loaded and not x.ln then x.ln = NAT.leader_name(p) end   -- T-015 L2: the leader's name is read once a squad is loaded (NAT.ln_pass does it for the rest)
    local okd, dead = pcall(function() return p.isDead end)   -- an unloaded platoon has no characters: we trust only the isDead flag
    if okd and dead == true then
      NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "dead")
      dlog(string.format("native release %s key %s: squad is dead - slot freed", tostring(x.kind), x.k)); return
    end
    if x.rel or (age >= NAT.cfg("persist_days", 3) and NAT.aged(x)) then
      if loaded then
        if NAT.free_entry(x, p, loaded, x.rel and "(owner asked)" or string.format("after %.1f days", age)) then return end
      elseif not x.due then x.due = true; x.due_d = d; dlog(string.format("native release %s key %s deferred: squad unloaded, released when it loads", tostring(x.kind), x.k)) end
    end
    R.L[#R.L + 1] = x
    return
  end
  x.miss = (x.miss or 0) + 1   -- one miss is not a loss (transition active<->unloaded)
  if fac and x.miss >= NAT.cfg("lost_miss", 3) then   -- the faction gave lists, no key lost_miss times in a row: the squad is destroyed
    -- T-015 L2: before the slot is freed one unthrottled look for the squad under a renumbered key (template + leader name): found -> it is ours, keep it.
    -- A squad that cannot be found has no handle to call setPersistentSquad(false) on: the engine drops what nobody holds on unload.
    local I0 = NAT.index(x.f, cache)
    if I0.fo and NAT.rekey_scan(x, I0.fo, true, I0) then R.L[#R.L + 1] = x; return end
    NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "lost")
    dlog(string.format("native lost %s key %s: not in faction lists %d times - slot freed (%s)", tostring(x.kind), x.k, x.miss, NAT.lost_note(x, cache)))
  elseif not fac and x.miss >= NAT.cfg("lost_miss", 3) and age >= NAT.cfg("persist_days", 3) + NAT.cfg("orph_days", 30) then
    NAT.n.dropped = NAT.n.dropped + 1; NAT.gone(x, "lost")
    dlog(string.format("native orphan dropped %s key %s: faction not found %d times in %.0f days", tostring(x.kind), x.k, x.miss, age))
  else R.L[#R.L + 1] = x end   -- to the end: the following records are checked too
end
-- temporary squads under a core package near the player: live ones are counted by the snapshot (platoon key), limit nat_live_max - until it there are no new spawns
NAT.tmp, NAT.alive = {}, 0
function NAT.track(pl)
  local k = plat_key(pl)
  if not (type(k) == "string" and k ~= "") then return end
  if #NAT.tmp >= 40 then table.remove(NAT.tmp, 1) end
  NAT.tmp[#NAT.tmp + 1] = { k = k, t = os.clock() }
end
function NAT.count(info)   -- info: kinfo(snap); not seen in the snapshot for nat_gone_seconds - the core unloaded/removed it
  local now, n = os.clock(), 0
  for i = #NAT.tmp, 1, -1 do
    local e = NAT.tmp[i]
    local x = info[e.k]
    if x and x.alive > 0 then e.seen = now; n = n + 1
    elseif now - (e.seen or e.t) > NAT.cfg("gone_seconds", 120) then table.remove(NAT.tmp, i) end
  end
  NAT.alive = n
  return n
end
function NAT.full() return NAT.alive >= NAT.cfg("live_max", 8) end

---------------------------------------------------------------------------------------------- ROADS: travellers with a goal (from where, to where, why)
-- The route plan is given by the conductor (C.road_plan): refugees - to the nearest well-fed town, a caravan - to a town with a cargo deficit, wanderers - to a rich town's bar,
-- couriers - between faction towns. Spawn only through the shared queue (Traces limits) and pick_unseen. Arrival/leaving the loaded zone: a quiet despawn
-- out of sight and crediting the numbers in the conductor (C.road_arrive); death on the way - the cargo is lost (C.road_lost).
local function RP() return (CFG and CFG.params and CFG.params.roads) or {} end
local function roads_on(k) local R = RP(); return R.enabled ~= false and (k == nil or R[k] ~= false) and C ~= nil and C.road_plan ~= nil end
local TRV = {}   -- live travellers: { kind, fid, key, sx, sz, tx, tz, from, to, id, t0, d0, seen, lx, lz, ls }
local function dest_xz(to) local I = to and CFG.town_info and CFG.town_info[to]; if I and I.x then return I.x, I.z end end
local function dest_town(plan, fid)   -- the destination town object for createRandomSquad (nil - without a target)
  if not plan then return nil end
  local x, z = dest_xz(plan.to)
  if not x then return nil end
  return town_of(plan.owner or fid, x, z) or town_of(fid, x, z)
end
SLOW.trv.hit = function() stats.prey_trav = (stats.prey_trav or 0) + 1; return stats.prey_trav end
SLOW.trv.of = function(pk)   -- T8: the kind of a registered refugee, caravan or wanderer group of this platoon key, else nil
  if not pk then return nil end
  for i = 1, #TRV do local t = TRV[i]; if t.key == pk and SLOW.trv.kinds[t.kind] then return t.kind end end
  return nil
end
local function trv_register(kind, fid, pl, sx, sz, plan, id, tx, tz, nat)   -- nat: the squad is led by the core (U1) - without own despawn
  if pl == nil then return end   -- there was no spawn (no template): we do not start a traveller without a squad
  if #TRV >= (RP().max_live or 6) then table.remove(TRV, 1) end
  if not tx then tx, tz = dest_xz(plan and plan.to) end
  TRV[#TRV + 1] = { kind = kind, fid = fid, key = pl and plat_key(pl) or nil, sx = sx, sz = sz, tx = tx, tz = tz, from = plan and plan.from, to = plan and plan.to,
                    id = id, t0 = os.clock(), d0 = tx and dist(sx, sz, tx, tz) or nil, nat = nat or nil }
end
NAT.WAR_SQUAD = { column = true, base_raid = true, garrison = true, courier = true, ext = true }   -- squads of the side the event names
function NAT.war_mark(id)   -- the war event now has a platoon in the save: it may be told
  if type(id) == "number" and id > 0 and C.war_mark then pcall(C.war_mark, id, "squad") end
end
local GARRISON_OF = { town_captured = "a", revolt = "a", town_rejoined = "a", stronghold_hire = "a", recruited = "a", settlement_founded = "a", goal_milestone = "a", goal_done = "a" }   -- EXIT1: recruits, a founded camp and a seen-through goal put a patrol in the world   -- GOALS: a stronghold hired guards at a threat   -- REV2: a new town owner (capture, revolt back to the former one, a free town returned) sets a garrison
local REFUGEE_FROM = { town_captured = "b", revolt = "b", famine = "a", famine_refugees = "a", faction_fell = "a", mine_exhausted = "a", succession_crisis = "a",
                       slave_raid = "b", chaos_cult = "b" }
local COLUMN_OF = { raid = "a", attack_repelled = "a", town_captured = "a", mobilized = "a", warlord_rose = "a", faction_split = "a",
                    siege_sortie = "b", betrayal = "a", ally_help = "a", base_raid = "a", joint_raid = "a", ruin_expedition = "a", chaos_cult = "a", elite_hunger = "a" }
NAT.SIEGE_TYPES = { raid = true, attack_repelled = true, town_captured = true }   -- T-010 (11)
local CARAVAN_OF = { raid = "b", theft = "b", slave_raid = "b", black_market = "b" }   -- VASSALS: the buyer's caravan at a black market

-- T-010 (11): one raid, one war picture. While KMM_Siege holds the town (or the pair) its besiegers and storm stand at the walls; a Traces
-- war column for the same raid, or for the capture that ends the siege, would be a second army. Garrison and refugees stay.
function NAT.siege_owns(ev)
  if not (NAT.SIEGE_TYPES[ev.type] and ev.a) then return false end
  if ev.type == "town_captured" and ev.siege == true then return true end
  local SG = rawget(_G, "KMM_Siege")
  if type(SG) ~= "table" or not SG.holds then return false end
  local ok, r = pcall(SG.holds, ev.town_sid, ev.a, ev.b)
  return ok and r == true
end
local function on_event(ev, px, pz)
  if ev.native == true and ev.type ~= "base_raid" then stats.native_skip = (stats.native_skip or 0) + 1; return end   -- CAMPAIGN: the attack is run by the engine's native campaign - our own column/refugees are not needed for this pair
  local ex, ez
  if ev.type == "base_raid" then
    local S = C.state()
    local B = S and S.base
    local ox, oz = tonumber(ev.ox), tonumber(ev.oz)
    if ev.why == "ore" and ox and oz and ox == ox and oz == oz and not NAT.walled(ox, oz) then
      ex, ez = ox, oz
    else
      if not (B and B.known and B.x and B.z) then return end
      ex, ez = B.x, B.z
      if NAT.walled(ex, ez) then return end
    end
  else
    ex, ez = event_xz(ev)
  end
  if not ex and ev.type == "mobilized" and ev.a then   -- ROADS: the faction has no centre - we take any of its towns
    for _, t in ipairs(C.towns()) do if t.owner == ev.a and t.x then ex, ez = t.x, t.z; break end end
  end
  if not ex then return end
  local d = dist(px, pz, ex, ez)
  local R = P.radius or 70000
  if ev.type == "base_raid" then d = 0 end   -- a raid on the player's base always materializes at him
  if d > R then return end
  local function ducked(f)   -- EXIT1: a faction that lies low sends no column, patrol or pilgrim
    local okl, low = pcall(function() return C.low and C.low(f) end)
    if okl and low then stats.skipped_low = (stats.skipped_low or 0) + 1; return true end
    return false
  end
  local rf = REFUGEE_FROM[ev.type] and ev[REFUGEE_FROM[ev.type]]
  if rf and TR.factions[rf] and TR.factions[rf].refugees then
    enqueue({ kind = "refugees", fid = rf, ev = ev.id, tx = ex, tz = ez, why = ev.type, sid = ev.town_sid })
  end
  local cf = COLUMN_OF[ev.type] and ev[COLUMN_OF[ev.type]]
  if cf and NAT.siege_owns(ev) then stats.siege_owned = (stats.siege_owned or 0) + 1; cf = nil end
  if cf and ducked(cf) then cf = nil end
  if cf and TR.factions[cf] then
    local target = (ev.type == "base_raid") and "player" or ev.b
    local why = (ev.type == "base_raid" and ev.why) or ev.type
    enqueue({ kind = (ev.type == "base_raid") and "base_raid" or "column", fid = cf, enemy = target, ev = ev.id, tx = ex, tz = ez, why = why, day = ev.day })
  end
  if ev.type == "mobilized" and ev.a and TR.factions[ev.a] and roads_on("couriers") then   -- ROADS: before a big war - couriers between the faction's towns
    local dup = false
    for _, j in ipairs(Q) do if j.kind == "courier" and j.fid == ev.a then dup = true end end
    if not dup then enqueue({ kind = "courier", fid = ev.a, ev = ev.id, why = "mobilized" }) end
  end
  if ev.type == "slave_caravan" then   -- SLAVES (Tempo): the slaves died of hunger -> slavers bring new ones to the owner
    local sf = (ev.fid and TR.factions[ev.fid] and TR.caravans[ev.fid]) and ev.fid or (P.slaver_fid or "1084-gamedata.base")
    if TR.caravans[sf] then enqueue({ kind = "slave_caravan", fid = sf, owner = ev.fid, ev = ev.id, tx = ex, tz = ez, why = ev.type }) end
  end
  local vf = CARAVAN_OF[ev.type] and ev[CARAVAN_OF[ev.type]]
  if vf and TR.caravans[vf] then enqueue({ kind = "caravan", fid = vf, ev = ev.id, tx = ex, tz = ez, why = ev.type }) end
  if ev.type == "chaos_incursion" and TR.daemons and TR.daemons.faction and #(TR.daemons.squads or {}) > 0 then
    enqueue({ kind = "daemons", ev = ev.id, fid = TR.daemons.faction, why = ev.type, squad = ev.squad })   -- LINKS2: god by cause
  end
  if ev.type == "town_alarm" and ev.town_sid and C.town_mood then   -- LINKS2: unrest in a town -> the owner's patrol near the player
    local okm, m = pcall(C.town_mood, ev.town_sid)
    local of = okm and m and m.owner
    if of and TR.factions[of] and d < R * 0.5 then enqueue({ kind = "garrison", fid = of, ev = ev.id, tx = ex, tz = ez, why = ev.type }) end
  end
  if ev.type == "pilgrimage" and ev.a and ev.b and TR.factions[ev.a] and roads_on("couriers") and not ducked(ev.a) then   -- EXIT1: the pilgrims walk to the stronghold
    enqueue({ kind = "courier", fid = ev.a, b = ev.b, ev = ev.id, why = "pilgrimage", town = ev.town_name })
  end
  if ev.type == "demobilized" and ev.a and TR.factions[ev.a] and roads_on("couriers") and not ducked(ev.a) then   -- EXIT1: the mobilised column walks home
    enqueue({ kind = "courier", fid = ev.a, ev = ev.id, why = "demobilized" })
  end
  local gf = GARRISON_OF[ev.type] and ev[GARRISON_OF[ev.type]]
  if gf and TR.factions[gf] and d < R * 0.5 and not ducked(gf) then
    enqueue({ kind = "garrison", fid = gf, ev = ev.id, tx = ex, tz = ez, why = ev.type })
  end
end

-- a pack at the wealth tier: the tier of the faction of the town nearest to the player changed -> its squads nearby are at once in the new tier
local last_tier = {}
local function tier_watch(px, pz)
  local best, bd
  for t, I in pairs(CFG.town_info or {}) do
    if I.x then local d = dist(px, pz, I.x, I.z); if not bd or d < bd then best, bd = t, d end end
  end
  if not best or bd > (P.radius or 70000) then return end
  local S = C.state()
  local owner
  for fid, f in pairs(S.F) do if f.alive and f.towns[best] then owner = fid; break end end
  if not owner or not TR.factions[owner] then return end
  local sid, tier = tier_sid(owner)
  if not sid then return end
  if last_tier[owner] and last_tier[owner] ~= tier then
    enqueue({ kind = "band", fid = owner, why = "tier " .. last_tier[owner] .. "->" .. tier, n = 2 })
  end
  last_tier[owner] = tier
end

---------------------------------------------------------------------------------------------- execution of a trace
local dead_watch = {}   -- {until, x, z} - kill a plundered caravan after the spawn
local BR = {}   -- REV2: live raid squads on the player's base { fid, keys, t0, x, z, seen }
-- BOUNTY (2026-11-13): the vanilla bounty on the player's head -> hunters of the client faction. We read Character.crimes (BountyManager):
-- _getHighestBountyFaction() -> Faction, getActualBounty(Faction) -> integer. Once per check_hours game hours, without walking the world.
local BNT = { on = true, last_chk = nil, last_hunt = nil, act = {}, n = 0 }
local function BP() local b = P and P.bounty; if type(b) ~= "table" then b = {}; if P then P.bounty = b end end; return b end
function BNT.read()   -- { [fid] = sum of bounties over the player's squad members }
  local out = {}
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    local ok = pcall(function()
      local bm = c.crimes
      if not bm then return end
      local hf = bm:_getHighestBountyFaction()
      if not hf then return end
      local gd = hf:getData() or hf.data
      local fid = gd and gd.stringID
      if not fid then return end
      local amt = tonumber(bm:getActualBounty(hf)) or 0
      if amt > 0 then out[fid] = (out[fid] or 0) + amt end
    end)
    if not ok then BNT.errs = (BNT.errs or 0) + 1 end
  end
  return out
end
function BNT.law_of(fid)   -- the client's police faction: f.myLawEnforcementFaction -> stringID; nil/itself/not in traces.json -> fid
  if BP().law_enforcement == false then return fid end
  local ok, r = pcall(function()
    local f = getGameWorld().factionMgr:getFactionByStringID(fid)
    local lf = f and f.myLawEnforcementFaction
    if not lf then return nil end
    local gd = lf:getData() or lf.data
    return gd and gd.stringID
  end)
  if ok and type(r) == "string" and r ~= fid and TR.factions[r] and not (C.alive and C.alive(r) == false) then return r end
  return fid
end
function BNT.tier(amt)   -- 1..4 (T0..T3) by the bounty amount
  local B = BP()
  if amt >= (B.t3 or 60000) then return 4 elseif amt >= (B.t2 or 20000) then return 3 elseif amt >= (B.t1 or 8000) then return 2 end
  return 1
end
-- T-010 (1): Traces is the one owner of bounty hunters on the player. Before its own hunt it counts the living hunters already near the
-- player (vanilla row "bounty hunters" in homeless spawns, living law row): loaded squads within hunters_near_r whose current vanilla
-- squad template is a bounty-hunter one (traces.bounty.hunter_templates) or the package is the manhunter patrol (hunter_packages). Read only.
function BNT.living_near()
  local B = BP()
  local r = B.hunters_near_r or 8000
  local HT, HP = {}, {}
  for _, t in ipairs(B.hunter_templates or { "5337-gamedata.base" }) do HT[t] = true end
  for _, t in ipairs(B.hunter_packages or { "manhunters patrol" }) do HP[t] = true end
  local pcs = pc_xz()
  if #pcs == 0 then return 0 end
  local okS, snap = pcall(get_snap, snap_ttl())
  if not (okS and type(snap) == "table" and type(snap.list) == "table") then return 0 end
  local seen, n, cnt = {}, 0, 0
  for _, rr in ipairs(snap.list) do
    local k = rr.pkey
    if k and k ~= "" and not seen[k] and rr.x and not rr.dead and n < 60 then
      local near = false
      for _, p in ipairs(pcs) do if dist(rr.x, rr.z, p[1], p[2]) <= r then near = true; break end end
      if near then
        seen[k] = true; n = n + 1
        local ts = rr.tsid
        if not ts and rr.pl then
          local okt, sid = pcall(function() return rr.pl.squadTemplate.stringID end)
          if okt and type(sid) == "string" then ts = sid end
        end
        local hit = type(ts) == "string" and HT[ts] == true
        if not hit and rr.pl then
          local ok, nm = pcall(function() return rr.pl:getBlackboard():getCurrentAIPackageName() end)
          hit = ok and HP[tostring(nm)] == true
        end
        if hit then cnt = cnt + 1 end
      end
    end
  end
  return cnt
end
function BNT.step()
  local B = BP()
  if B.enabled == false or not BNT.on then return end
  local d = C.state().last_day or 0
  if BNT.last_chk and d - BNT.last_chk < (B.check_hours or 4) / 24 then return end
  BNT.last_chk = d
  if BNT.last_hunt and d - BNT.last_hunt < (B.cooldown_hours or 36) / 24 then return end
  local now = os.clock()
  local n = 0
  for i = #BNT.act, 1, -1 do if now - BNT.act[i] > (B.active_seconds or 900) then table.remove(BNT.act, i) else n = n + 1 end end
  for _, j in ipairs(Q) do if j.kind == "bounty_hunt" then n = n + 1 end end
  if n >= (B.max_active or 2) then return end
  local rew = BNT.read()
  local pf = C.cfg().player_faction
  local bf, ba
  for fid, amt in pairs(rew) do
    if fid ~= pf and TR.factions[fid] and amt >= (B.threshold or 5000) and (not ba or amt > ba) then bf, ba = fid, amt end
  end
  if not bf then return end
  local okl, low = pcall(function() return C.alive and C.alive(bf) == false end)
  if okl and low then return end
  if math.random() >= (B.chance or 0.5) then return end
  if vanilla_hunt(bf) then stats.vanilla_hunt = (stats.vanilla_hunt or 0) + 1; return end   -- T-001 H: the faction is already going by a vanilla campaign
  local nh = BNT.living_near()   -- T-010 (1): live hunters nearby (the vanilla law row) - we do not add a second squad
  if nh >= (B.hunters_near_max or 1) then
    stats.hunters_near_skip = (stats.hunters_near_skip or 0) + 1
    if stats.hunters_near_skip <= 20 then dlog(string.format("bounty hunt of %s skipped: %d living hunter squads already near the player", tostring(bf), nh)) end
    return
  end
  BNT.last_hunt = d
  enqueue({ kind = "bounty_hunt", fid = bf, amount = ba, why = "bounty", ev = 0 })
end

-- ROAD (E6 rest) and ASN (L16 rest): docs/ideas/roads-and-assassins.md. Road hazard memory (cells with weight from beast packs seen and from lost
-- travellers), a caravan waits or goes with an escort; assassin orders (avenge, bounty, rival) send a named-target squad. State: S.ext.traces_road.
local RD = { scan_t = -1e9, afid = {}, hfid = {}, bt = {}, lt = {}, ASN = { last_chk = nil, probe = nil, t = -1e9 } }
function RD.RC(sec, k, d) local t = P and P[sec]; local v; if type(t) == "table" then v = t[k] end; if v == nil then return d end; return v end
function RD.RS()
  local ok, r = pcall(function()
    local S = C.state(); if not S then return nil end
    S.ext = S.ext or {}
    local r = S.ext.traces_road
    if type(r) ~= "table" then r = { v = 1 }; S.ext.traces_road = r end
    if type(r.hz) ~= "table" then r.hz = {} end
    if type(r.loss) ~= "table" then r.loss = {} end
    if type(r.asn) ~= "table" then r.asn = {} end
    return r
  end)
  return ok and r or nil
end
function RD.seg_d(px, pz, ax, az, bx, bz)
  local dx, dz = bx - ax, bz - az
  local l2 = dx * dx + dz * dz
  if l2 <= 0 then return dist(px, pz, ax, az) end
  local t = math.max(0, math.min(1, ((px - ax) * dx + (pz - az) * dz) / l2))
  return dist(px, pz, ax + t * dx, az + t * dz)
end
function RD.add(x, z, w, why)
  if RD.RC("road_hazard", "enabled", true) == false then return end
  local r = RD.RS(); if not r then return end
  local d = NAT.day()
  local cs = RD.RC("road_hazard", "cell", 5000)
  local cx, cz = math.floor(x / cs), math.floor(z / cs)
  local hit
  for _, c in ipairs(r.hz) do if c.cx == cx and c.cz == cz then hit = c; break end end
  if not hit then
    if #r.hz >= RD.RC("road_hazard", "max_cells", 40) then table.remove(r.hz, 1) end
    hit = { cx = cx, cz = cz, w = 0 }; r.hz[#r.hz + 1] = hit
  end
  hit.w = math.min(RD.RC("road_hazard", "cap", 6), (hit.w or 0) + w); hit.d = d; hit.x, hit.z = math.floor(x), math.floor(z)
  stats.hazard_add = (stats.hazard_add or 0) + 1
  if stats.hazard_add <= 30 then dlog(string.format("hazard cell +%s (%s) at %d %d, weight %s", tostring(w), tostring(why), hit.x, hit.z, tostring(hit.w))) end
end
function RD.loss(fid, x, z)
  if not (fid and x and z) then return end
  local now = os.clock()
  local k = tostring(fid) .. ":" .. math.floor(x / 5000) .. ":" .. math.floor(z / 5000)
  if RD.lt[k] and now - RD.lt[k] < 90 then return end   -- one wreck is seen by two scans
  RD.lt[k] = now
  RD.add(x, z, 2, "loss")
  local r = RD.RS(); if not r then return end
  local l = r.loss[fid]; if type(l) ~= "table" then l = {}; r.loss[fid] = l end
  l[#l + 1] = NAT.day(); while #l > 6 do table.remove(l, 1) end
end
function RD.losses(fid)
  local r = RD.RS(); local l = r and r.loss[fid]; if type(l) ~= "table" then return 0 end
  local n, d0 = 0, NAT.day() - RD.RC("road_hazard", "loss_days", 8)
  for _, d in ipairs(l) do if d >= d0 then n = n + 1 end end
  return n
end
function RD.weight(ax, az, bx, bz)
  local r = RD.RS(); if not r then return 0 end
  local old, w = NAT.day() - RD.RC("road_hazard", "hazard_days", 6), 0
  for i = #r.hz, 1, -1 do
    local c = r.hz[i]
    if (c.d or 0) < old then table.remove(r.hz, i)
    elseif c.x and RD.seg_d(c.x, c.z, ax, az, bx, bz) <= RD.RC("road_hazard", "line_r", 3500) then w = w + (c.w or 0) end
  end
  return w
end
function RD.gate(kind, fid, sx, sz, plan, job)   -- "go" | "wait" | "escort", weight
  if kind ~= "caravan" or RD.RC("road_hazard", "enabled", true) == false then return "go", 0 end
  local tx, tz = dest_xz(plan and plan.to)
  if not tx then return "go", 0 end
  local w = RD.weight(sx, sz, tx, tz)
  if w >= RD.RC("road_hazard", "close_at", 4) then
    if job and (job.hz or 0) < RD.RC("road_hazard", "max_waits", 2) then
      job.hz = (job.hz or 0) + 1; stats.caravan_wait = (stats.caravan_wait or 0) + 1
      dlog(string.format("caravan wait: %s road weight %s (wait %d)", tostring(fid), tostring(w), job.hz))
      if job.hz == 1 then pcall(function() local to = plan and plan.to; C.emit({ type = "road_wait", a = fid, town_sid = to, town_name = to and PACE.tname(to) or nil, x = sx, z = sz }) end) end   -- news: once per job
      return "wait", w
    end
    return "escort", w
  end
  if w >= RD.RC("road_hazard", "escort_at", 2) or RD.losses(fid) >= RD.RC("road_hazard", "escort_losses", 2) then return "escort", w end
  return "go", w
end
function RD.escort(fid, sx, sz, py, tt)
  local es = tier_sid(fid, 0, true)
  if not es then stats.escort_none = (stats.escort_none or 0) + 1; return end
  local epl, ett = spawn(fid, es, sx + 60, py, sz + 60, RD.RC("road_hazard", "escort_size", 2), nil, tt)
  if epl and ett then
    NAT.apply(epl, "escort", fid, "travel", false)
    stats.caravan_escort = (stats.caravan_escort or 0) + 1
    dlog(string.format("caravan escort: %s sends guards beside the caravan (losses %d)", tostring(fid), RD.losses(fid)))
    pcall(C.emit, { type = "road_escort", a = fid, x = sx, z = sz })   -- news
  end
end
function RD.beast_fid(fid, rec, pf)   -- cached per faction: an animal faction hostile to the player faction
  local a = RD.afid[fid]
  if a == nil then a = prey_animal(rec); RD.afid[fid] = a end
  if not a then return false end
  local h = RD.hfid[fid]
  if h == nil then h = prey_hostile(pf, fid); RD.hfid[fid] = h end
  return h
end
function RD.scan(snap)
  if RD.RC("road_hazard", "enabled", true) == false then return end
  local now = os.clock()
  if now - RD.scan_t < RD.RC("road_hazard", "scan_seconds", 30) then return end
  RD.scan_t = now
  local pf = CFG.player_faction
  if not (snap and snap.by_pkey and pf) then return end
  local n = 0
  for _, recs in pairs(snap.by_pkey) do
    if n >= RD.RC("road_hazard", "scan_max", 80) then break end
    local up, rec = 0, nil
    for _, rc in ipairs(recs) do if not rc.dead then up = up + 1; rec = rec or rc end end
    if up >= 2 and rec.fid and rec.fid ~= pf then
      n = n + 1
      if RD.beast_fid(rec.fid, rec, pf) then
        local ck = math.floor(rec.x / 5000) .. ":" .. math.floor(rec.z / 5000)
        if not RD.bt[ck] or now - RD.bt[ck] >= 120 then RD.bt[ck] = now; RD.add(rec.x, rec.z, 1, "beasts") end
      end
    end
  end
end
-- ASN: orders and sending
function RD.ASN.add(kind, fid, tfid, who)
  local r = RD.RS(); if not r or not fid then return end
  for _, o in ipairs(r.asn) do if o.fid == fid and o.kind == kind and o.tfid == tfid then o.d = NAT.day(); return end end
  if #r.asn >= 12 then table.remove(r.asn, 1) end
  r.asn[#r.asn + 1] = { kind = kind, fid = fid, tfid = tfid, who = who, d = NAT.day(), n = 0, last = -99 }
  stats.assassin_orders = (stats.assassin_orders or 0) + 1
  dlog(string.format("assassin order: %s (%s)%s", tostring(fid), kind, tfid and (" against " .. tostring(tfid)) or ""))
end
function RD.ASN.on_ev(ev)
  if RD.RC("assassin", "enabled", true) == false then return end
  local pf = CFG.player_faction
  if ev.type == "leader_killed" and ev.by_player and ev.b and ev.b ~= pf and TR.factions[ev.b] then RD.ASN.add("avenge", ev.b, nil, ev.leader_name)
  elseif ev.type == "town_captured" and ev.a and ev.b and ev.a ~= pf and ev.b ~= pf and TR.factions[ev.b] and TR.factions[ev.a] then RD.ASN.add("rival", ev.b, ev.a, nil)
  elseif ev.type == "actor_rival" and ev.a and ev.a ~= pf and TR.factions[ev.a] then RD.ASN.add("rival_squad", ev.a, nil, nil) end   -- ACTOR: a faction marked the player's warband (docs/ideas/player-warband-actor.md); aimed at the player
end
function RD.ASN.pick_player(fid, pc)   -- the player character with the highest bounty to the faction (else the given one): char, name
  local best, ba, bn = nil, -1, nil
  pcall(function()
    local fo = getGameWorld().factionMgr:getFactionByStringID(fid)
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local ok = pcall(function()
        if c:isDead() then return end
        local amt = (fo and c.crimes) and tonumber(c.crimes:getActualBounty(fo)) or 0
        if amt > ba then best, ba = c, amt; bn = c:getName() end
      end)
      if not ok then stats.assassin_read_err = (stats.assassin_read_err or 0) + 1 end
    end
  end)
  if best then return best, bn end
  local okn, nm = pcall(function() return pc:getName() end)
  return pc, okn and nm or nil
end
function RD.ASN.find_npc(tfid, px, pz)   -- named (unique) loaded character of the faction nearest to the player: handle, name
  local snap = get_snap(snap_ttl())
  if not (snap and snap.by_pkey) then return nil end
  local R, best, bd = RD.RC("assassin", "npc_r", 12000), nil, nil
  local seen = 0
  for _, recs in pairs(snap.by_pkey) do
    for _, rc in ipairs(recs) do
      if rc.fid == tfid and not rc.dead and seen < 60 then
        seen = seen + 1
        local d = dist(px, pz, rc.x, rc.z)
        if d <= R and (not bd or d < bd) and rc.unique then best, bd = rc, d end
      end
    end
  end
  if not best then return nil end
  local okh, h = pcall(function() return best.ch:getHandle() end)
  if not (okh and h) then return nil end
  local okn, nm = pcall(function() return best.ch:getName() end)
  return h, okn and nm or nil
end
function RD.ASN.queued() for _, j in ipairs(Q) do if j.kind == "assassin" then return true end end return false end
function RD.ASN.send(o, d)
  o.last = d
  enqueue({ kind = "assassin", fid = o.fid, tfid = o.tfid, target = (o.kind == "rival") and "npc" or "player", why = o.kind, tag = "assassin", ord = o, ev = 0 })
end
function RD.ASN.step()
  if RD.RC("assassin", "enabled", true) == false or not CFG then return end
  local d = NAT.day()
  if RD.ASN.last_chk and d - RD.ASN.last_chk < RD.RC("assassin", "check_hours", 6) / 24 then return end
  RD.ASN.last_chk = d
  local r = RD.RS(); if not r then return end
  local pf = CFG.player_faction
  for i = #r.asn, 1, -1 do local o = r.asn[i]; if d - (o.d or d) > RD.RC("assassin", "order_days", 15) or (o.n or 0) >= RD.RC("assassin", "max_sends", 3) then table.remove(r.asn, i) end end
  local okr, rew = pcall(BNT.read)
  if okr and type(rew) == "table" then
    for fid, amt in pairs(rew) do
      if fid ~= pf and TR.factions[fid] and amt >= RD.RC("assassin", "bounty_min", (BP().t2 or 20000)) then RD.ASN.add("bounty", fid, nil, nil) end
    end
  end
  if RD.ASN.queued() or RD.ASN.probe or os.clock() - RD.ASN.t < (BP().active_seconds or 900) then return end
  if math.random() >= RD.RC("assassin", "chance", 0.15) then return end
  for _, o in ipairs(r.asn) do
    if d - (o.last or -99) >= RD.RC("assassin", "cool_days", 3) and C.alive and C.alive(o.fid) ~= false and not (C.low and C.low(o.fid)) then
      if o.kind == "rival" then
        if C.alive(o.tfid) ~= false then RD.ASN.probe = o; return end
      elseif not vanilla_hunt(o.fid) then RD.ASN.send(o, d); return end
    end
  end
end
function RD.ASN.probe_step(snap, px, pz)   -- a rival order is sent only when its named target is loaded near the player
  local o = RD.ASN.probe
  if not o then return end
  RD.ASN.probe = nil
  if RD.ASN.queued() then return end
  local h = RD.ASN.find_npc(o.tfid, px, pz)
  if h then RD.ASN.send(o, NAT.day()) else stats.assassin_notarget = (stats.assassin_notarget or 0) + 1 end
end

local function do_job(job, px, pz, py, pc)
    -- 2026-11-15 playtest: a Mongrel patrol (Foggy Isles) appeared at Stoat - a "first hour" trace is planned at the start place, but fires
    -- ~20 min later where the player has gone. A task with a planning point (ox/oz): the player moved farther than first_hour_drift -> the trace is cancelled.
  if job.ox and px and dist(px, pz, job.ox, job.oz) > (P.first_hour_drift or 20000) then
    stats.skipped_drift = (stats.skipped_drift or 0) + 1
    dlog(string.format("trace %s dropped: %s - player moved %.0f from where it was planned", job.kind, tostring(job.why), dist(px, pz, job.ox, job.oz)))
    return false, "drift"
  end
    -- 2026-11-17: a hostile "first hour" trace does not appear at a town's walls: on 16.11 at the gate of Heng such a squad drew the guards
    -- into a general fight with bounties for dozens of NPCs. The player closer than first_hour_town_r to a town -> wait until he moves away (as "no point").
  if job.ox and (job.kind == "column" or job.kind == "band") and px then
    local okt, list = pcall(function() return C.towns() end)
    local only   -- T-007: a column at the walls looks only at the target town (it will stand at its walls, other towns do not interfere)
    if job.kind == "column" and job.enemy and P.column_at_gate ~= false then
      local tt0 = town_of(job.enemy, job.tx or px, job.tz or pz)
      local g0 = tt0 and NAT.town_ref(tt0, job.tx or px, job.tz or pz)
      if g0 then only = g0 end
    elseif job.kind == "band" and P.column_at_gate ~= false and not job.nogate then
      -- T-015 L2: the first-hour band takes the same target-town check and gate-ring spawn: its own faction's nearest town (it will patrol at its
      -- walls), not every town on the map (near dense towns the player was never 8000 from all of them and the band never came)
      local tt0 = town_of(job.fid, job.tx or px, job.tz or pz)
      local g0 = tt0 and NAT.town_ref(tt0, job.tx or px, job.tz or pz)
      if g0 and not g0.hint then only = g0 end   -- a town the data does not know has no centre yet: the old every-town check stays
    end
    if only then
      if dist(px, pz, only.cx, only.cz) < (P.first_hour_town_r or 8000) then
        stats.first_hour_town_wait = (stats.first_hour_town_wait or 0) + 1
        job.gname = string.format("player stayed within %d of %s", P.first_hour_town_r or 8000, tostring(only.name))
        return false, "townwait"
      end
    elseif okt and type(list) == "table" then
      for _, t in ipairs(list) do
        if t.x and dist(px, pz, t.x, t.z) < (P.first_hour_town_r or 8000) then
          stats.first_hour_town_wait = (stats.first_hour_town_wait or 0) + 1
          job.gname = string.format("player stayed within %d of a town", P.first_hour_town_r or 8000)
          return false, "townwait"
        end
      end
    end
  end
  if job.kind == "column" or job.kind == "band" or job.kind == "garrison" or job.kind == "base_raid" or job.kind == "courier" or job.kind == "bounty_hunt" or job.kind == "assassin" then   -- REV2: the fallen do not come out, the lying-low send no columns
    local oka, alive = pcall(function() return C.alive and C.alive(job.fid) end)
    if oka and alive == false then stats.skipped_dead = (stats.skipped_dead or 0) + 1; return false, "dead" end
    if job.kind == "column" or job.kind == "band" or job.kind == "garrison" or job.kind == "courier" then
      local okl, low = pcall(function() return C.low and C.low(job.fid) end)
      if okl and low then stats.skipped_low = (stats.skipped_low or 0) + 1; return false, "low" end
    end
  end
  local pcs = pc_xz()
  local sx, sz = pick_any(pcs)
  if NAT.SITE_KIND[job.kind] then   -- B2: at the event's site when it lies in the proven window
    local qx, qz = NAT.site_pick(pcs, job.tx, job.tz)
    if qx then sx, sz = qx, qz; stats.site_spawn = (stats.site_spawn or 0) + 1 else stats.site_ring = (stats.site_ring or 0) + 1 end
  end
  if not sx then return false, "nopoint" end
  local nt0, sc0, os0 = stats.no_template or 0, stats.spawn_calls or 0, stats.offworld_skip or 0
  local pl0 = stats.platoons or 0
  local r = dist(px, pz, sx, sz)
  local name = (job.kind == "daemons") and "Chaos daemons" or C.name(job.fid)
  if job.kind == "refugees" then
        -- they go to the nearest town of their own, away from the trouble (or just away along the road)
    local plan
    if roads_on("refugees") then   -- ROADS: the numbers are already written off at the source (conductor) - the group carries them to the nearest well-fed town
      plan = job.sid and C.road_claim("refugees", job.fid, job.sid) or nil
      if not plan then plan = C.road_plan("refugees", job.fid, { from = job.sid, x = job.tx, z = job.tz }) end
    end
    local tt = dest_town(plan, job.fid) or town_of(job.fid, px + (px - (job.tx or px)), pz + (pz - (job.tz or pz)))
    local pl
    pl, tt = spawn(job.fid, TR.factions[job.fid] and TR.factions[job.fid].refugees, sx, py, sz, P.refugee_size or 4, nil, tt)
    settle(pl, tt)
    PACE.label(pl, "refugees", job.fid, { town = PACE.tname(job.sid), ev = job.ev })
    if job.why == "famine_refugees" or job.why == "famine" then NAT.hungry(pl) end
    local led = tt and NAT.apply(pl, "refugees", job.fid, "refugee", plan ~= nil)   -- U1: vanilla refugees go to the new town by themselves
    if plan and tt then trv_register("refugees", job.fid, pl, sx, sz, plan, plan.id, nil, nil, led) end
  elseif job.kind == "column" or job.kind == "band" or job.kind == "garrison" then
    local sid = tier_sid(job.fid)
    if not sid then return false end
    local tt
    if job.kind == "column" and job.enemy then tt = town_of(job.enemy, job.tx or px, job.tz or pz)
    elseif job.kind == "garrison" then tt = town_of(job.fid, job.tx or px, job.tz or pz) end
    local n = (job.kind == "band") and (job.n or 2) or ((job.kind == "column") and 2 or 1)
    local wplan = (job.kind == "band") and roads_on("wanderers") and C.road_wanderer(job.fid) and C.road_plan("wanderer", job.fid) or nil   -- mercenaries/wanderers go to a rich town's bar
    if wplan then tt = dest_town(wplan, job.fid) or tt
    elseif job.kind == "band" and job.ox and P.column_at_gate ~= false and not job.nogate then tt = town_of(job.fid, job.tx or px, job.tz or pz) end   -- T-015 L2: first-hour band: gate ring of its own town
        -- T-007: a war column stands at the walls of the target town and patrols there (package 5201, without targetTown); it enters the town only by fighting.
        -- Window (the player in the town's loaded area): a ring at the gate and a belt around the walls; out of the window - on the line from the player to the gate. We do not abandon the column.
    local gate = false
    if (job.kind == "column" or (job.kind == "band" and job.ox and not wplan and not job.nogate)) and tt and P.column_at_gate ~= false then
      local ax, az = C.fpos(job.fid)
      local g, gx, gz, how = NAT.gate_point(tt, job.tx or px, job.tz or pz, ax, az, pcs)
      if g then
        local bx, bz = NAT.wall_pick(pcs, g, gx, gz, 300, 900)
        if not bx then bx, bz = NAT.line_pick(pcs, gx, gz) end
        if not bx and not NAT.walled(sx, sz) then bx, bz = sx, sz end
        if not bx then job.gx, job.gz = gx, gz; NAT.drop_note(job, g.name, pcs); stats.gate_wait = (stats.gate_wait or 0) + 1; return false, "nopoint" end
        sx, sz, tt, gate = bx, bz, nil, how
      end
    end
    if gate and NAT.cfg("enabled", true) ~= false and NAT.cfg("persist", true) ~= false then   -- S2: own pool of columns, wait for a place rather than make a temporary squad
      local used, cap = NAT.used("col")
      if used + n > cap then   -- we wait in game days (not in 20-second repeats); the final drop prints a line with the reason
        stats.pool_full = (stats.pool_full or 0) + 1
        job.gname, job.gd = string.format("col pool full (%d/%d)", used, cap), nil
        return false, "colpool"
      end
    end
    for i = 1, n do
      local jx, jz = jit(sx, sz, 200, pcs)
      local pl, tte = spawn(job.fid, sid, jx, py, jz, P.tier_squad_size or 5, nil, tt)
      if i == 1 then PACE.label(pl, job.kind, job.fid, { enemy = job.enemy, ev = job.ev }) end
      if gate then NAT.apply(pl, "col:" .. job.kind, job.fid, "patrol", true) end   -- T-003 rule 2: a permanent squad, a vanilla patrol around the spawn point
      local led = tte and NAT.apply(pl, job.kind, job.fid, wplan and "wander" or (job.kind ~= "band" and "travel" or nil), false)   -- U1: column/garrison - to the target town, wanderers - through the towns
      if wplan and tte and i == 1 then trv_register("wanderer", job.fid, pl, jx, jz, wplan, C.road_depart(wplan), nil, nil, led) end
    end
  elseif job.kind == "base_raid" then
    local sid = tier_sid(job.fid)
    if not sid or not pc then return false end
    local h = pc:getHandle()
    local bx, bz = sx, sz   -- REV2: raiders come from the side of their faction (the same function of choosing a point out of sight)
    local fx, fz = C.fpos(job.fid)
    if fx then local lx, lz = pick_unseen(pcs, line_gen(pcs, fx, fz)); if lx then bx, bz = lx, lz end end
    -- review 2 R6 (concept rule 2): this is only the fallback of the vanilla campaign (KC.L2.camp.base_try: the ore raid goes to the
    -- mine as a FACTION_CAMPAIGN); its two squads are persistent in the module pool (ext), not temporary. Pool full -> no raid.
    local want = NAT.cfg("enabled", true) ~= false and NAT.cfg("persist", true) ~= false
    if want then
      local used, cap = NAT.used("ext")
      if used + 2 > cap then
        stats.pool_full = (stats.pool_full or 0) + 1
        dlog(string.format("base_raid %s dropped at spawn: persistent pool ext full (%d/%d), no temporary squads instead", tostring(job.fid), used, cap))
        return false, "pool"
      end
    end
    local keys = {}
    for _ = 1, 2 do
      local pl = spawn(job.fid, sid, bx, py, bz, P.tier_squad_size or 5, h, nil); local k = pl and plat_key(pl); if k then keys[#keys + 1] = k end
      NAT.apply(pl, "ext:base_raid", job.fid, "assault", want)   -- U1: the assault on the target (AItarget = the player character) is led by the core; R6: a permanent squad
    end
    if #keys == 0 and (stats.spawn_calls or 0) == sc0 then return false, NAT.GEAR.why_skip(os0) or "notemplate" end
    BR[#BR + 1] = { fid = job.fid, keys = keys, t0 = os.clock(), x = bx, z = bz }
    while #BR > 4 do table.remove(BR, 1) end
  elseif job.kind == "ext" then   -- EXT API (2026-11-13): a request of an external module (KMM_Fates/Relic race/Siege/Herds) through the shared queue and limits
    local sid = job.sid or (job.fid and tier_sid(job.fid, job.shift))
    if not sid or not job.fid then return false end
    local bx, bz = sx, sz
    local tt = job.to_fid and town_of(job.to_fid, job.to_x or px, job.to_z or pz) or nil
    local at_gate = false
    if job.gate and tt and P.siege_at_gate ~= false then   -- T-007: besiegers stand at the walls (a ring at the gate and a belt), without targetTown
      local g, gx, gz = NAT.gate_point(tt, job.to_x or px, job.to_z or pz, job.from_x, job.from_z, pcs)
      if g then
        local lx, lz = NAT.wall_pick(pcs, g, gx, gz, 300, 900)
        if not lx then job.gx, job.gz = gx, gz; NAT.drop_note(job, g.name, pcs); stats.gate_wait = (stats.gate_wait or 0) + 1; return false, "nopoint" end
        bx, bz, tt, at_gate = lx, lz, nil, true
      end
    end
    local ring = type(job.ring) == "table" and job.ring or nil
    if ring and ring.x and ring.z then   -- T-007: the client set a point at the town (a racket gang outside the walls)
      local g = { cx = ring.cx or ring.x, cz = ring.cz or ring.z, r = ring.r, name = tostring(job.tag) }
      local lx, lz = NAT.wall_pick(pcs, g, ring.x, ring.z, ring.min or 0, ring.max or 500)
      if not lx then job.gx, job.gz = ring.x, ring.z; NAT.drop_note(job, ring.name or g.name, pcs); stats.gate_wait = (stats.gate_wait or 0) + 1; return false, "nopoint" end
      bx, bz = lx, lz
    elseif not at_gate and job.from_x then   -- B2: the origin site first (the squad walks from where it belongs), the line toward it only when the site is outside the window
      local lx, lz = NAT.site_pick(pcs, job.from_x, job.from_z)
      if lx then stats.site_spawn = (stats.site_spawn or 0) + 1 else stats.site_ring = (stats.site_ring or 0) + 1; lx, lz = pick_unseen(pcs, line_gen(pcs, job.from_x, job.from_z)) end
      if lx then bx, bz = lx, lz end
    end
    local h = (job.target == "player" and pc) and pc:getHandle() or job.target_handle or nil   -- T-003: the client may give an NPC target (T.prey)
    if (job.persist or job.keep or job.pool) and NAT.cfg("enabled", true) ~= false and NAT.cfg("persist", true) ~= false then   -- review S3: the pool may have filled while the request waited
      local pn = NAT.pool_of("ext:", job.keep, job.pool)
      local used, cap = NAT.used(pn)
      if used + math.max(1, math.min(job.n or 1, 3)) > cap then
        stats.pool_full = (stats.pool_full or 0) + 1
        dlog(string.format("ext %s dropped at spawn: persistent pool %s full (%d/%d), no temporary squad instead", tostring(job.tag), pn, used, cap))
        return false, "pool"
      end
    end
    local pls, tte = {}, tt
    for _ = 1, math.max(1, math.min(job.n or 1, 3)) do
      local jx, jz = jit(bx, bz, 150, pcs)
      local pl, te = spawn(job.fid, sid, jx, py, jz, job.size or P.tier_squad_size or 5, h, tt)
      pls[#pls + 1] = pl
      if pl then tte = te end
    end
    if #pls == 0 then return false, NAT.GEAR.why_skip(os0) or "notemplate" end   -- we do not give the client an empty list
    tt = tte   -- an off-world squad lost its town target: no travel package toward it
    local xpk = job.pkg or NAT.EXT[job.tag or ""]   -- U1: the package by tag/request before on_spawn (the client module may set its own on top)
    if at_gate then xpk = "patrol" end   -- T-007: at the walls - a patrol around the spawn point, no target needed
    if xpk and not (xpk == "patrol" or (xpk == "assault" and h) or (xpk ~= "assault" and xpk ~= "patrol" and tt)) then xpk = nil end   -- the package needs a target
    local want = (job.persist or job.keep or job.pool) and true or false   -- T-003 rule 2: the client asks for a permanent squad (keep, a module pool - without a term)
    local keys = {}
    if xpk or want then for i, pl in ipairs(pls) do local _, k = NAT.apply(pl, "ext:" .. tostring(job.tag), job.fid, xpk, want, job.keep, job.pool); keys[i] = k end end
    if job.on_spawn then local okc, e = pcall(job.on_spawn, pls, bx, bz, keys); if not okc then dlog("ext on_spawn error (" .. tostring(job.tag) .. "): " .. tostring(e)) end end
    stats.by_tag = stats.by_tag or {}; stats.by_tag[job.tag or "?"] = (stats.by_tag[job.tag or "?"] or 0) + 1
  elseif job.kind == "slave_caravan" then   -- SLAVES: a caravan (live template) + a guard of the faction's tier, the target - the slave owner's town
    if not TR.caravans[job.fid] then stats.no_template = (stats.no_template or 0) + 1; return false, "notemplate" end
    local tt = (job.owner and getGameWorld().factionMgr:getFactionByStringID(job.owner) and town_of(job.owner, job.tx or px, job.tz or pz)) or town_of(job.fid, job.tx or px, job.tz or pz)
    PACE.label(spawn(job.fid, TR.caravans[job.fid], sx, py, sz, P.caravan_size or 4, nil, tt), "slave_caravan", job.fid, { ev = job.ev })
    local gs = tier_sid(job.fid)
    if gs then local jx, jz = jit(sx, sz, 150, pcs); spawn(job.fid, gs, jx, py, jz, P.tier_squad_size or 5, nil, tt) end
  elseif job.kind == "bounty_hunt" then   -- BOUNTY: bounty hunters go for the player's squad; strength grows with the bounty
    local hfid = BNT.law_of(job.fid)   -- NATIVE2: hunters from the client's law enforcement faction (Faction.myLawEnforcementFaction), otherwise from the client itself
    local e = TR.factions[hfid]
    if not (e and pc) then hfid = job.fid; e = TR.factions[hfid] end
    if not (e and pc) then return false end
    local NM = rawget(_G, "KMM_Nemesis")   -- a named hunter: one beaten by the player comes a tier stronger
    local hb = 0
    if NM and NM.hunt_bonus then local okb, bv = pcall(NM.hunt_bonus, hfid); if okb and tonumber(bv) then hb = bv end end
    local ti = math.min(4, BNT.tier(job.amount or 0) + hb)
    local sid = tier_sid(hfid, ti - TIDX[e.base_tier or "T0"])
    if not sid and hb > 0 then ti = ti - hb; sid = tier_sid(hfid, ti - TIDX[e.base_tier or "T0"]) end
    if not sid then return false end
    local h = pc:getHandle()
    local k = (ti >= 3) and 2 or 1
    local got, nmf = 0, nil
    for i = 1, k do
      local jx, jz = jit(sx, sz, 150, pcs)
      local hpl = spawn(hfid, sid, jx, py, jz, P.tier_squad_size or 5, h, nil)
      if hpl then
        got = got + 1
        PACE.label(hpl, "bounty_hunt", hfid)
        NAT.apply(hpl, "bounty_hunt", hfid, "assault", false)   -- U1: the hunt for the player's squad (AItarget) is led by the core
        if got == 1 and NM and NM.on_hunt then local okn, nf = pcall(NM.on_hunt, hpl, hfid, job.fid, job.amount); if okn and type(nf) == "table" then nmf = nf end end   -- T-010 (1): name and line join this one event
      end
    end
    if got == 0 then return false, NAT.GEAR.why_skip(os0) or "notemplate" end   -- without a squad there is neither a hunt count nor news
    BNT.act[#BNT.act + 1] = os.clock(); BNT.n = BNT.n + 1
    if hfid ~= job.fid then name = C.name(hfid) .. " (for " .. C.name(job.fid) .. ")" end
    local hev = { type = "bounty_hunters", a = job.fid, fid = job.fid, amount = job.amount, tier = TIERS[ti],
                  text = string.format("%s hunters are after the Nameless for a bounty of %d.", name, job.amount or 0) }
    if nmf then   -- T-010 (1): named hunter (Nemesis) adds fields to this event, no second event
      hev.leader_name = nmf.leader_name; hev.met = nmf.met; hev.wins = nmf.wins
      if nmf.text then hev.text = nmf.text .. string.format(" The bounty is %d.", job.amount or 0) end
    end
    C.emit(hev)
  elseif job.kind == "assassin" then   -- L16: a squad with a named target (the player's character or a named NPC of a rival faction)
    local hfid = job.fid
    if not (TR.factions[hfid] and pc) then return false end
    local h, tname
    if job.target == "npc" then
      h, tname = RD.ASN.find_npc(job.tfid, px, pz)
      if not h then return false, "notarget" end
    else
      local tc; tc, tname = RD.ASN.pick_player(hfid, pc)
      local okh; okh, h = pcall(function() return tc:getHandle() end)
      if not (okh and h) then return false end
    end
    local sid = tier_sid(hfid, (job.why == "bounty") and 1 or 0, true)
    if not sid then return false end
    local want = NAT.cfg("enabled", true) ~= false and NAT.cfg("persist", true) ~= false
    if want then
      local used, cap = NAT.used("ext")
      if used + 1 > cap then stats.pool_full = (stats.pool_full or 0) + 1; return false, "pool" end
    end
    local jx, jz = jit(sx, sz, 150, pcs)
    local pl = spawn(hfid, sid, jx, py, jz, RD.RC("assassin", "size", 3), h, nil)
    if not pl then return false, NAT.GEAR.why_skip(os0) or "notemplate" end
    PACE.label(pl, "assassin", hfid)
    NAT.apply(pl, "ext:assassin", hfid, "assault", want)
    if job.ord then job.ord.n = (job.ord.n or 0) + 1 end
    RD.ASN.t = os.clock(); stats.assassin = (stats.assassin or 0) + 1
    dlog(string.format("assassin sent: %s for %s, target %s (%s)", tostring(hfid), tostring(job.why), tostring(tname or "?"), job.target == "npc" and tostring(job.tfid) or "player"))
    pcall(C.emit, { type = "assassin_" .. tostring(job.why), a = hfid, b = (job.target == "npc") and job.tfid or nil, x = sx, z = sz })   -- news: no target name
    pcall(RD.ASN.follow_add, plat_key(pl), hfid, job, tname, sx, sz)   -- outcome: followed by the platoon key, the target by name (no handle is kept)
    name = C.name(hfid)
  elseif job.kind == "trader" then   -- ROADS: a caravan from a town with a surplus to a town with a cargo deficit
    local plan = C.road_plan("caravan", nil, { x = px, z = pz, fids = TR.live_caravans })
    local csid = plan and TR.live_caravans and TR.live_caravans[plan.fid]
    if not csid then return false, "noplan" end
    local ctt = dest_town(plan, plan.fid)
    local hzv = RD.gate("caravan", plan.fid, sx, sz, plan, job)   -- E6: a road with beasts or wrecks: wait, or go with an escort
    if hzv == "wait" then return false, "hzwait" end
    local pl
    pl, ctt = spawn(plan.fid, csid, sx, py, sz, 3, nil, ctt)
    PACE.label(pl, "caravan", plan.fid)
    local led = ctt and NAT.apply(pl, "caravan", plan.fid, nil, true)   -- U1: a live caravan template (its own vanilla trader package) + a permanent squad
    if ctt then trv_register("caravan", plan.fid, pl, sx, sz, plan, C.road_depart(plan), nil, nil, led) end
    if hzv == "escort" and pl and ctt then pcall(RD.escort, plan.fid, sx, sz, py, ctt) end
    name = C.name(plan.fid)
  elseif job.kind == "wanderer" then
    local plan = C.road_plan("wanderer", job.fid, {})
    local wsid = plan and tier_sid(plan.fid, -9)
    if not wsid then return false, "noplan" end
    local wtt = dest_town(plan, plan.fid)
    local pl
    pl, wtt = spawn(plan.fid, wsid, sx, py, sz, 2, nil, wtt)
    PACE.label(pl, "wanderer", plan.fid)
    local led = wtt and NAT.apply(pl, "wanderer", plan.fid, "wander", false)
    if wtt then trv_register("wanderer", plan.fid, pl, sx, sz, plan, C.road_depart(plan), nil, nil, led) end
    name = C.name(plan.fid)
  elseif job.kind == "courier" then
    local plan = C.road_plan("courier", job.fid, { b = job.b, x = px, z = pz, why = job.why })
    local csid = plan and tier_sid(job.fid, -9)
    if not csid then return false, "noplan" end
    local ctt = dest_town(plan, job.fid)
    local pl
    pl, ctt = spawn(job.fid, csid, sx, py, sz, 2, nil, ctt)
    if not pl then return false, NAT.GEAR.why_skip(os0) or "notemplate" end   -- no courier - and no news of him
    PACE.label(pl, "courier", job.fid, { town = PACE.tname(plan.to, plan.to), ev = job.ev })
    local led = ctt and NAT.apply(pl, "courier", job.fid, "travel", false)
    if ctt then trv_register("courier", job.fid, pl, sx, sz, plan, nil, nil, nil, led) end
    C.emit({ type = "courier", a = job.fid, from = plan.from, to = plan.to, why = job.why })
    if job.why == "pilgrimage" or job.why == "demobilized" then dlog(string.format("goal %s: acted courier -> %s (%s)", tostring(name), tostring(job.town or plan.to), job.why)); stats.exit_courier = (stats.exit_courier or 0) + 1 end
  elseif job.kind == "daemons" then
    local list = TR.daemons.squads
    local sq = list[math.random(#list)]
    if job.squad then for _, x in ipairs(list) do if tostring(x) == tostring(job.squad) then sq = x; break end end end
    spawn(TR.daemons.faction, sq, sx, py, sz, 4, nil, nil)
  elseif job.kind == "caravan" then
    local cs = TR.caravans[job.fid]   -- the template of a "dead" caravan (its characters are laid down as bodies by kill_dead_caravans); a live one does not fit in its place
    if not cs then
      stats.no_template = (stats.no_template or 0) + 1
      dlog(string.format("trace caravan skipped: %s has no dead-caravan template", tostring(job.fid)))
      return false, "notemplate"
    end
    if spawn(job.fid, cs, sx, py, sz, P.caravan_dead or 3, nil, nil) then dead_watch[#dead_watch + 1] = { until_t = os.clock() + 20, x = sx, z = sz } end
  else
    return false
  end
  if (stats.spawn_calls or 0) == sc0 and (stats.offworld_skip or 0) > os0 then   -- not a single squad: an off-world template is not let into a town
    local why = NAT.GEAR.why_skip(os0)
    dlog(string.format("trace %s skipped: %s (%s) - off-world template, %s", job.kind, tostring(name), tostring(job.why), why == "nopoint" and "spawn point inside the walls, another point next time" or "town target"))
    return false, why
  end
  if (stats.spawn_calls or 0) == sc0 and (stats.no_template or 0) > nt0 then   -- not a single squad: no template was found
    dlog(string.format("trace %s skipped: %s (%s) - no squad template", job.kind, tostring(name), tostring(job.why)))
    return false, "notemplate"
  end
  stats.spawned = stats.spawned + 1
  stats.by_kind[job.kind] = (stats.by_kind[job.kind] or 0) + 1
  if (NAT.WAR_SQUAD[job.kind] or (job.kind == "refugees" and job.why == "slave_raid")) and (stats.platoons or 0) > pl0 then NAT.war_mark(job.ev) end   -- L14: the victims of a slave raid walking away are its chain
  dlog(string.format("trace %s: %s (%s) at %.0f from player", job.kind, name, tostring(job.why), r))
  if job.kind == "garrison" and (job.why == "recruited" or job.why == "settlement_founded" or job.why == "goal_milestone" or job.why == "goal_done") then
    stats.exit_garrison = (stats.exit_garrison or 0) + 1
    dlog(string.format("goal %s: acted garrison -> %s", tostring(name), tostring(job.why)))
  end
  return true
end

-- a plundered caravan: characters of our "dead" template near the spawn point are killed (bodies and cargo on the road)
local function kill_dead_caravans()
  if #dead_watch == 0 then return end
  local now = os.clock()
  for _, r in ipairs(get_snap(snap_ttl()).list) do
    local sid = pkf(r, "tsid")
    if sid and DEAD[sid] and not r.dead and not r.unique then
      local ch = r.ch
      local okd, dead = pcall(ch.isDead, ch)   -- the snapshot may be stale: whether he is really alive - at the moment of action
      if okd and not dead then ch:declareDead() end
    end
  end
  for i = #dead_watch, 1, -1 do if dead_watch[i].until_t < now then table.remove(dead_watch, i) end end
end

---------------------------------------------------------------------------------------------- lost caravans (near the player)
-- Trading squads (platoon getIsTrader) within lost_radius: we remember live and dead members. All seen members are dead
-- and no live ones are left in the squad -> caravan_lost (once per squad). by="player" if the player was nearby at the moment of death.
local CAR, ncar, LOST = {}, 0, {}
local AMB, AQ = {}, {}   -- visible ambushes: active pairs and the queue for materialization
local PXZ, probe_set = {}, false
local function nearest_town_of(fid, x, z)
  local best, bd
  local ok, list = pcall(function() return C.towns() end)
  if not (ok and type(list) == "table") then return nil end
  for _, t in ipairs(list) do
    if t.owner == fid and t.x then local d = dist(x, z, t.x, t.z); if not bd or d < bd then best, bd = t.sid, d end end
  end
  return best
end
local function pick_killer(others, victim, pf, x, z, R)   -- the nearest live NPC of a foreign (not the victim's and not the player's) faction within R
  local best, bd
  for _, o in ipairs(others or {}) do
    if o[1] ~= victim and o[1] ~= pf then
      local d = dist(x, z, o[2], o[3])
      if d <= R and (not bd or d < bd) then best, bd = o[1], d end
    end
  end
  return best, bd
end
local function lost_scan(px, pz, snap)
  if not P.lost_enabled and P.lost_enabled ~= nil then return end
  snap = snap or get_snap(snap_ttl())
  local R = P.lost_radius or 6500   -- >= unseen_max: caravans out of sight are counted too
  local pf = CFG.player_faction
  local now = os.clock()
  local alive, dead, others = {}, {}, {}   -- others: live non-caravaners (killer candidates)
  local lim = R + (P.lost_killer_radius or 1500)   -- farther - neither a victim nor the victim's killer
  for _, r in ipairs(snap.list) do
    local x, z = r.x, r.z
    local d0 = dist(px, pz, x, z)
    if d0 <= lim then
      if pkf(r, "trader") then
        local key, fid = r.pkey, r.fid
        local tsid = pkf(r, "tsid")
        if key ~= "" and fid and fid ~= pf and d0 <= R and not (tsid and DEAD[tsid]) then   -- our plundered caravans are not a loss
          local e = CAR[key]
          if not e then
            if ncar > 300 then CAR, ncar = {}, 0 end
            e = { fid = fid, seen = 0, dead = 0 }; CAR[key] = e; ncar = ncar + 1
          end
          e.x, e.z, e.t = x, z, now
          if r.dead then dead[key] = (dead[key] or 0) + 1 else alive[key] = (alive[key] or 0) + 1; e.seen = math.max(e.seen, alive[key]) end
          e.pdist = e.pdist and math.min(e.pdist, d0) or d0
        end
      elseif #others < 400 and not r.dead and r.fid then
        others[#others + 1] = { r.fid, x, z }
      end
    end
  end
  for key, nd in pairs(dead) do
    local e = CAR[key]
    if e and not alive[key] and not LOST[key] and (e.seen > 0 or nd > 0) then
      LOST[key] = true
      local by = (dist(px, pz, e.x, e.z) <= (P.lost_by_radius or 1500)) and "player" or "other"
      local ts = nearest_town_of(e.fid, e.x, e.z)
      local killer, kd = pick_killer(others, e.fid, pf, e.x, e.z, P.lost_killer_radius or 1500)
      local amid
      for id, am in pairs(AMB) do   -- the caravan of a visible ambush died: the killer is the robber squad
        if not am.done and am.b == e.fid and (key == am.ckey or dist(e.x, e.z, am.x, am.z) <= (P.ambush_match_radius or 3000)) then
          am.done = true; killer = am.a; amid = id; break
        end
      end
      if by == "player" and not amid then killer = nil end   -- the player was at the wreck and no ambush: nobody else is accused (rumour and grudge)
      pcall(RD.loss, e.fid, e.x, e.z)
      C.emit({ type = "caravan_lost", a = e.fid, town_sid = ts, by = by, killer = killer, ambush = amid, x = e.x, z = e.z })   -- x,z: the wreck place (a Nemesis squad line)
      dlog(string.format("caravan lost: %s by=%s near %s killer=%s", tostring(e.fid), by, tostring(ts), tostring(killer)))
    end
  end
end

---------------------------------------------------------------------------------------------- prices at traders
local PO_DAY = { d = -1, seen = {} }   -- day of the last cleaning of S.tgm.po
local price_orig = {}   -- the original multiplier by the squad string ID (userdata from sets are new every time - they cannot be a key)
-- TGM (2026-11-14): a READ-ONLY probe of the town's native price table (Town.tradeGoodsMults, ogre_unordered_map<GameData*, float>) - once per session,
-- at the first trader nearby: is it available from Lua and what is in it. The goal is to move our prices from priceMultWhenITrade to the native map (seen in the trade window).
-- B5 (2026-11-15): Ownerships._homeTown is a TownBase, the field tradeGoodsMults exists only in Town (BindingsReference: Town / TownBase).
-- The cast is the native virtual TownBase:isTown() -> Town (nil for a nest). The town sources in turn: the squad's home, the town where the
-- squad stands (Platoon:getCurrentTownLocation), where the trader stands (Character:getCurrentTownLocation). The probe - up to P.tgm_tries traders.
local TGM = { done = false, tries = 0, ok = false, tried = {} }
function TGM.town_of(pl, ch)
  local why = {}
  for _, s in ipairs({ { "home", function() return pl:getOwnerships()._homeTown end },
                       { "platoon_here", function() return pl:getCurrentTownLocation() end },
                       { "char_here", function() return ch and ch:getCurrentTownLocation() end } }) do
    local ok, tb = pcall(s[2])
    if ok and tb then
      local ok2, t = pcall(function() return tb:isTown() end)
      if ok2 and t then return t, s[1] end
      why[#why + 1] = s[1] .. ":" .. (ok2 and "not a Town" or ("isTown err " .. tostring(t)))
    else
      why[#why + 1] = s[1] .. ":" .. (ok and "nil" or ("err " .. tostring(tb)))
    end
  end
  return nil, table.concat(why, "; ")
end
function TGM.name(t)
  local ok, nm = pcall(function() local gd = t:getGameData(); return gd and (gd.name or gd.stringID) end)
  return tostring(ok and nm or "?")
end
-- reading the native map: n records, up to 3 examples, the container type (userdata/table - the way to write depends on it)
function TGM.read(t)
  local m = t.tradeGoodsMults
  if m == nil then return nil, "tradeGoodsMults = nil" end
  local n, ex = 0, {}
  local okp, perr = pcall(function()
    for k, v in pairs(m) do
      n = n + 1
      if n <= 3 then local okk, kn = pcall(function() return k.name or k.stringID end); ex[#ex + 1] = tostring(okk and kn or k) .. "=" .. tostring(v) end
    end
  end)
  local mt = (type(m) == "userdata" or type(m) == "table") and getmetatable(m)
  local caps = type(mt) == "table" and string.format("idx=%s newidx=%s", tostring(mt.__index ~= nil), tostring(mt.__newindex ~= nil)) or "mt=none"
  if not okp then return nil, string.format("tradeGoodsMults %s (%s), pairs failed: %s", type(m), caps, tostring(perr)) end
  return n, string.format("tradeGoodsMults %s (%s) entries=%d %s", type(m), caps, n, table.concat(ex, ", "))
end
-- R1: a write is allowed after "TGM probe OK" in this session, until the check of the first write failed; P.tgm_write = false - off
function TGM.can_write() return P.tgm_write ~= false and TGM.ok and TGM.wok ~= false end
-- writing a good's multiplier (gd = the item's GameData); m - the already read map (the caller returns the copy-table to the field itself)
function TGM.set(t, gd, v, m)
  if not (TGM.can_write() and t and gd and type(v) == "number") then return false end
  return (pcall(function()
    local mm = m or t.tradeGoodsMults
    mm[gd] = v
    if not m and type(mm) == "table" then t.tradeGoodsMults = mm end   -- the binding gave a copy: put it back whole
  end))
end
function TGM.probe(pl, ch)
  TGM.tries = TGM.tries + 1
  local res, okr, away = "error before read", false, false
  probe_call("tgm_read", function()
    local t, src = TGM.town_of(pl, ch)
    if not t then res, away = "no Town (" .. tostring(src) .. ")", true; return end
    local okq, n, info = pcall(TGM.read, t)
    if not okq then n, info = nil, "read error " .. tostring(n) end
    res = string.format("src=%s town %s: %s", src, TGM.name(t), tostring(info))
    okr = n ~= nil
  end)
  -- 30.11: a trader on the road has no town; that is no read failure, so it does not spend a try (playtest 30.11: six
  -- road traders after a load ended the probe, and the session ran with no local prices)
  if away then
    TGM.tries = TGM.tries - 1
    TGM.away = (TGM.away or 0) + 1
    if TGM.away >= (P.tgm_away_max or 200) then
      TGM.done = true
      dlog(string.format("TGM probe gave up: %d traders seen, none in a town: %s", TGM.away, res))
    end
    return false, res
  end
  if okr then
    TGM.done, TGM.ok = true, true
    dlog("TGM probe OK: " .. res)
  elseif TGM.tries >= (P.tgm_tries or 6) then
    TGM.done = true
    dlog(string.format("TGM probe FAIL after %d traders: %s", TGM.tries, res))
  end
  return okr, res
end
-- R1 (2026-11-15): town store -> native good prices. After "TGM probe OK" in this session and the check of the first write (read back,
-- crash guard tgm_write) the town at traders near the player gets Town.tradeGoodsMults[item] = the native multiplier x the category price:
-- KMM_Stock.price_x (level to norm, siege; contraband - by item from cat_items) x C.price_mult(owner: war, hunger, wealth), limits tgm_min..tgm_max.
-- Recount once per tgm_hours game hours with step tgm_smooth toward the target; a new store basket (deficit/surplus/siege) and the first visit - at once.
-- A town with TGM: its traders' priceMultWhenITrade is the original (no double count); otherwise the old shared multiplier (fallback).
-- Native values (not 1) - in S.tgm.o[tsid][sid] at the first visit, later taken from there: if the engine saves our prices, they will not accumulate.
-- Limit: items of a town's new owner (a culture change) are counted with the native multiplier 1.
TGM.T, TGM.GD, TGM.st = {}, {}, { towns = 0, writes = 0, updates = 0, events = 0 }
function TGM.hours()
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if ok and type(h) == "number" then return h end
  local ok2, d = pcall(function() return C.state().last_day or 0 end)
  return (ok2 and tonumber(d) or 0) * 24
end
function TGM.town_for(pl, ch, tsid)   -- the Town of exactly this town (as KMM_Stock.town_of): the trader / squad / home here
  for _, f in ipairs({ function() return ch and ch:getCurrentTownLocation() end, function() return pl:getCurrentTownLocation() end,
                       function() return pl:getOwnerships()._homeTown end }) do
    local ok, t = pcall(function()
      local tb = f(); local tt = tb and tb:isTown(); local gd = tt and tt:getGameData()
      return gd and gd.stringID == tsid and tt
    end)
    if ok and t then return t end
  end
end
function TGM.gd(sid, ty)
  local k = sid .. "#" .. tostring(ty)
  local g = TGM.GD[k]
  if g == nil then
    local ok, v = pcall(function() return getGameWorld().gamedata:getData(sid, ty) end)
    g = (ok and v) or false; TGM.GD[k] = g
  end
  return g or nil
end
function TGM.verify(twn, gd, sid, v)   -- the first write of the session under the crash guard: read back and the native getLocalTradePriceMult
  local okw, rb, lm = false, nil, nil
  local ran = probe_call("tgm_write", function()
    okw = TGM.set(twn, gd, v)
    local okr, r = pcall(function() return twn.tradeGoodsMults[gd] end); rb = okr and r or nil
    local okl, l = pcall(function() return twn:getLocalTradePriceMult(gd) end); lm = okl and l or nil
  end)
  TGM.wok = (ran and okw and tonumber(rb) ~= nil and math.abs(rb - v) < 1e-3) and true or false
  dlog(string.format("TGM write %s: town %s item %s set %.3f read %s local_mult %s%s", TGM.wok and "OK" or "FAIL", TGM.name(twn), tostring(sid), v,
    tostring(rb), tostring(lm), ran and "" or " (crash guard: tgm_write off)"))
  return TGM.wok
end
-- the native multiplier of an item in a town: from S.tgm.o (the town is already surveyed) or from the live map at the first visit (not 1 - remember)
function TGM.orig(rec, PS, tsid, sid, gd, m, t)
  local o = rec.o[sid]
  if o then return o end
  if PS.w[tsid] then
    o = (PS.o[tsid] or {})[sid] or 1
    local smp = PS.s[tsid]
    if not TGM.persist_told and smp and smp[1] == sid then   -- once per session: does the engine save our prices in the save
      TGM.persist_told = true
      local okv, v = pcall(function() return m[gd] end)
      local kept = okv and tonumber(v) and math.abs(v - smp[2]) < 1e-3 and math.abs(smp[2] - o) > 1e-3
      dlog(string.format("TGM persist: town %s engine %s our prices (live %s, ours %.3f)", TGM.name(t), kept and "kept" or "reset", tostring(okv and v), smp[2]))
    end
  else
    local okv, v = pcall(function() return m[gd] end)
    o = (okv and tonumber(v)) or 1
    if math.abs(o - 1) > 1e-4 then PS.o[tsid] = PS.o[tsid] or {}; PS.o[tsid][sid] = o end
  end
  rec.o[sid] = o
  return o
end
-- ORE4: raw copper (Copper, 42158) is not in the store's shop lists, but its price is the ore price: added to category metal
TGM.ORE_ADD = {}
function TGM.with_ore(items)
  local c = TGM.ORE_ADD[items]
  if c then return c end
  c = {}
  local seen = {}
  for _, it in ipairs(items) do c[#c + 1] = it; seen[it[1]] = true end
  for _, sid in ipairs(P.tgm_ore_items or { "1866-gamedata.base", "42158-gamedata.base" }) do
    if not seen[sid] then c[#c + 1] = { sid, 4 }; seen[sid] = true end   -- 4 = itemType ITEM (kmm_stock_items.type)
  end
  TGM.ORE_ADD[items] = c
  return c
end
function TGM.apply(tsid, pl, ch, fid)   -- true: the prices of this town are run by the native map (the trader needs no shared multiplier)
  if not TGM.can_write() then return false end
  local K = rawget(_G, "KMM_Stock")
  local S = C.state()
  if not (K and K.price_x and K.cat_items and S) then return false end
  if TGM.S ~= S or TGM.E ~= PACE.epoch() then TGM.S, TGM.E, TGM.T = S, PACE.epoch(), {} end   -- another save/world loaded: session records are not carried over
  local rec = TGM.T[tsid]
  local h = TGM.hours()
  local px = K.price_x(tsid)
  if not (px and px.x) then return rec and rec.live or false end
  if rec and rec.sig == px.sig and h >= rec.h and h - rec.h < (P.tgm_hours or 1) then return rec.live end
  local t = TGM.town_for(pl, ch, tsid)
  local okm, m = pcall(function() return t and t.tradeGoodsMults end)
  if not (okm and m) then return rec and rec.live or false end
  if not rec then rec = { f = {}, o = {}, live = false }; TGM.T[tsid] = rec; TGM.st.towns = TGM.st.towns + 1 end
  local snap = rec.sig == nil or rec.sig ~= px.sig   -- the first visit or a store event: at once to the target
  if rec.sig ~= nil and rec.sig ~= px.sig then TGM.st.events = TGM.st.events + 1 end
  S.tgm = type(S.tgm) == "table" and S.tgm or {}
  local PS = S.tgm
  PS.o, PS.w, PS.s = PS.o or {}, PS.w or {}, PS.s or {}
  local owner = (K.stock(tsid) or {}).owner or fid
  if rec.own ~= owner then rec.own, rec.f = owner, {} end   -- another law, other contraband items: write every category again
  local fac = 1
  do local okf, v = pcall(C.price_mult, owner); if okf and tonumber(v) then fac = v end end
  local lo, hi, ops, nw, done = P.tgm_min or 0.6, P.tgm_max or 1.8, P.tgm_ops or 240, 0, true
  local mm = 1   -- ORE4: ore and ingots (category metal) - by the world's metal price and the owner's shortage (C.metal_mult), up to tgm_metal_max
  do local okq, v = pcall(C.metal_mult, owner); if okq and tonumber(v) then mm = v end end
  local parts = {}
  for _, c in ipairs(K.CATS or {}) do
    local x = px.x[c]
    if x then
      local cm = (c == "metal") and mm or 1
      local top = (c == "metal") and math.max(hi, P.tgm_metal_max or 2.5) or hi
      local want = math.max(lo, math.min(top, x * fac * cm))
      local cur = rec.f[c]
      local nf = (snap or not cur) and want or (cur + (want - cur) * (P.tgm_smooth or 0.5))
      if math.abs(want - nf) < 0.02 then nf = want end
      if not cur or math.abs(nf - cur) >= 0.01 then
        local items = K.cat_items(tsid, c) or {}
        if c == "metal" then items = TGM.with_ore(items) end
        if nw > 0 and nw + #items > ops then done = false; break end   -- the pass budget: the rest of the categories - in the next one
        for _, it in ipairs(items) do
          local sid = it[1]
          local gd = TGM.gd(sid, it[2])
          if gd then
            local law = tonumber(it[3]) or 1   -- contraband under the owner's law: this item only, inside the same limits
            local mx = (law == 1) and nf or math.max(lo, math.min(top, nf * law))
            local val = TGM.orig(rec, PS, tsid, sid, gd, m, t) * mx
            if TGM.wok == nil and not TGM.verify(t, gd, sid, val) then return false end
            if not TGM.set(t, gd, val, m) then
              TGM.wok = false
              stats.price_write_failed = (stats.price_write_failed or 0) + 1
              dlog(string.format("TGM write FAIL: town %s item %s (fallback priceMultWhenITrade)", TGM.name(t), tostring(sid)))
              return false
            end
            nw = nw + 1; stats.price_writes = (stats.price_writes or 0) + 1
            local smp = PS.s[tsid]   -- a sample for "TGM persist": the item with the most noticeable shift
            if not smp or smp[1] == sid or math.abs(mx - 1) > math.abs((smp[3] or 1) - 1) then PS.s[tsid] = { sid, val, mx } end
          end
        end
        rec.f[c] = nf
      end
      parts[#parts + 1] = string.format("%s=%.2f", c, rec.f[c] or nf)
    end
  end
  if type(m) == "table" then pcall(function() t.tradeGoodsMults = m end) end   -- the binding gave a copy: put it back whole
  TGM.st.writes = TGM.st.writes + nw
  rec.live = true
  if done then
    PS.w[tsid] = true
    if snap then
      dlog(string.format("TGM town %s (%s) %s: %s fac=%.2f writes=%d", TGM.name(t), tsid, rec.sig and "stock changed" or "first",
        table.concat(parts, " "), fac, nw))
    end
    rec.sig, rec.h = px.sig, h
    TGM.st.updates = TGM.st.updates + 1
  end
  return true
end
local function prices(px, pz, snap)
  if not P.price_enabled then return end
  snap = snap or get_snap(snap_ttl())
  local seen = {}   -- the multiplier is a property of the platoon: once per platoon per pass
  local rad = P.price_radius or 9000
  for _, r in ipairs(snap.list) do
    local key, pl, fid = r.pkey, r.pl, r.fid
    if key ~= "" and pl and fid and not seen[key] and dist(px, pz, r.x, r.z) <= rad then
      seen[key] = true
            -- the trader's original multiplier lives in the save (S.tgm.po[key] = {v, d}): if the engine saved our write, a new session will not take it for the original and will not multiply again.
            -- Traders only; a record not seen for 30 days is removed (once per day).
      local trd = pkf(r, "trader")
      local day = NAT.day()
      if price_orig[key] == nil or (trd and PO_DAY.seen[key] ~= day) then
        local okp, saved = false, nil
        if trd then okp, saved = pcall(function() local S = C.state(); S.tgm = type(S.tgm) == "table" and S.tgm or {}; S.tgm.po = S.tgm.po or {}; return S.tgm.po end) end
        if okp and PO_DAY.d ~= day then
          PO_DAY.d = day
          for k2, e2 in pairs(saved) do if type(e2) ~= "table" or day - (tonumber(e2.d) or 0) > 30 then saved[k2] = nil end end
        end
        if okp then
          local e = saved[key]
          if type(e) ~= "table" or e.v == nil then e = { v = pl.priceMultWhenITrade or 1 }; saved[key] = e end
          e.d = day
          PO_DAY.seen[key] = day
          if price_orig[key] == nil then price_orig[key] = e.v end
        elseif price_orig[key] == nil then
          price_orig[key] = pl.priceMultWhenITrade or 1
        end
      end
      if not TGM.done and not TGM.tried[key] then TGM.tried[key] = true; TGM.probe(pl, r.ch) end   -- different traders, not the same one
      local mult = C.price_mult(fid)   -- the shelf of its own town (store): a deficit costs more, a surplus less
      if C.price_mult_town and _G.KMM_Stock and KMM_Stock.town_of then
        local tsid = KMM_Stock.town_of(r.ch)
        local oka, act = false, false
        if tsid and TGM.can_write() then
          oka, act = pcall(TGM.apply, tsid, pl, r.ch, fid)
          if not oka then TGM.wok = false; dlog("TGM write FAIL: apply error " .. tostring(act) .. " (fallback priceMultWhenITrade)"); act = false end
        end
        if act then mult = 1   -- R1: town prices on the native map - without the shared multiplier
        elseif tsid then mult = C.price_mult_town(fid, tsid) or mult end
      end
      local want = price_orig[key] * mult
      if math.abs((pl.priceMultWhenITrade or 1) - want) > 0.01 then pl.priceMultWhenITrade = want end
    end
  end
end

---------------------------------------------------------------------------------------------- the player's base (for motivated raids)
local function base_track()
  local pc = player_char()
  if not pc then return end
  local ap = pc:getPlatoon()
  local pl = ap and ap.me
  local own = pl and pl:getOwnerships()
  local town = own and own._homeTown
  if not town then return end
  local x, z = xz(town:getPosition())
  if not x then return end
  local money = own:getMoney() or 0
  local nchars = 0
  pcall(function() for _ in pairs(getPlayerInterface():getAllPlayerCharacters()) do nchars = nchars + 1 end end)
  local ov = 0   -- ORE4: a working mine makes an outpost richer for bandits (C.base_ore: recent/4 + 10 x auto drills, with decay)
  pcall(function() local O = C.base_ore and C.base_ore(); if O and tonumber(O.value) then ov = O.value end end)
  if NAT.walled(x, z) then
    local S = C.state()
    if S and S.base then S.base.known = false end
    return
  end
  C.set_base(x, z, 40 + money / 200 + nchars * 4 + ov, 10 + nchars * 6)
end

---------------------------------------------------------------------------------------------- the first hour of a new game
local first_hour_done = false
local function first_hour(px, pz)
  if first_hour_done then return end
  first_hour_done = true
  local S = C.state()
  if (S.last_day or 0) > 3 then return end   -- a loaded old world: only ordinary traces
  local near = {}
  for fid, e in pairs(TR.factions) do
    local x, z = C.fpos(fid)
    local f = S.F[fid]
    if x and f and f.alive and dist(px, pz, x, z) <= (P.radius or 70000) * 1.5 then near[#near + 1] = { fid = fid, d = dist(px, pz, x, z), x = x, z = z } end
  end
  table.sort(near, function(a, b) return a.d < b.d end)
  local jobs = {}
    -- order: first what gives a chance (a plundered caravan - loot; refugees - news), then war, the faction squad - last and behind the gates
    -- of strength and wealth (poor_gate: waits while the player's squad is poor and weak, no longer than first_hour_poor_seconds, then cancelled)
  for _, a in ipairs(near) do if TR.caravans[a.fid] then jobs[#jobs + 1] = { kind = "caravan", fid = a.fid, why = "first hour: road ambush" }; break end end   -- 1)
  local poor, pw   -- 2) refugees from the poorest neighbour
  for _, a in ipairs(near) do local w = S.F[a.fid].wealth / math.max(1, S.F[a.fid].wealth0); if TR.factions[a.fid].refugees and (not pw or w < pw) then poor, pw = a, w end end
  if poor then jobs[#jobs + 1] = { kind = "refugees", fid = poor.fid, tx = poor.x, tz = poor.z, why = "first hour: hardship" } end
  local col
  for _, a in ipairs(near) do   -- 3) a war column: the nearest pair in deadly enmity
    for _, b in ipairs(near) do
      if not col and a.fid ~= b.fid and C.rel(a.fid, b.fid) <= -50 then col = { kind = "column", fid = a.fid, enemy = b.fid, tx = b.x, tz = b.z, why = "first hour: war" } end
    end
    if col then break end
  end
  if col then jobs[#jobs + 1] = col end
  if near[1] then jobs[#jobs + 1] = { kind = "band", fid = near[1].fid, n = 1, why = "first hour: patrol in wealth tier", poor_gate = true,
                                      pg_until = os.clock() + (P.first_hour_poor_seconds or 5400) } end           -- 4)
  local gap = P.first_hour_gap_seconds or 420
  for i = 1, math.min(#jobs, P.first_hour_traces or 4) do jobs[i].at = os.clock() + 60 + (i - 1) * gap; jobs[i].ox, jobs[i].oz = px, pz; enqueue(jobs[i]) end
  dlog(string.format("first hour: %d traces scheduled near player (order:%s; player poor now=%s)", math.min(#jobs, P.first_hour_traces or 4),
       (function() local t = {}; for i = 1, math.min(#jobs, P.first_hour_traces or 4) do t[#t + 1] = " " .. jobs[i].kind end; return table.concat(t) end)(),
       tostring(PACE.poor())))
end

---------------------------------------------------------------------------------------------- visible events (bus -> a squad near the player)
-- trade_for/treaty trade -> a live trading squad of the faction between the player and the town; refugees -> refugees; relic_salvage -> a squad at the ruins/town;
-- smuggle_run -> a small T0 squad of the faction at the town. A subscription to the bus, the queue <= 16, events older than 10 game days are thrown out.
-- Limits: <= 1 spawn per 60 s, <= 4 live of ours (TTL), the shared Traces min_gap/max_per_day. No live caravan template/characters -> the type is skipped.
local VQ, VSEEN, VLIVE, vsub = {}, {}, {}, nil
local vlast = -1000
local VKIND = { trade_route = "vcaravan", trade_for = "vcaravan", refugees = "vrefugees", relic_salvage = "vexpedition", smuggle_run = "vsmuggle", slaves_freed = "vfreed" }
local function vday() local ok, d = pcall(function() return C.state().last_day or 0 end); return ok and d or 0 end
local ALQ = {}   -- town_alarm is ephemeral (not in S.events): we accumulate from the subscription, sort out in the event tick
local function visible_push(ev)
  if ev.type == "town_alarm" or ev.type == "recruited" or ev.type == "pilgrimage" or ev.type == "goal_done" then   -- separate caps: alarms never starve the bus-only exit events
    local n, cap = 0, (ev.type == "town_alarm") and 4 or 8
    for _, q in ipairs(ALQ) do if (q.type == "town_alarm") == (ev.type == "town_alarm") then n = n + 1 end end
    if n < cap then ALQ[#ALQ + 1] = ev end
    return
  end   -- EXIT1: bus-only events reach on_event here
  local kind = VKIND[ev.type]
  if kind == nil and ev.type == "treaty_signed" and (ev.kind == "trade" or ev.treaty == "trade" or ev.treaty_type == "trade") then kind = "vcaravan" end
  if not kind or not ev.a then return end
  local key = kind .. "|" .. tostring(ev.a) .. "|" .. tostring(ev.town_sid or ev.town_name or "")
  if ev.id and VSEEN["id" .. tostring(ev.id)] then return end
  if ev.id then VSEEN["id" .. tostring(ev.id)] = true end
  for _, q in ipairs(VQ) do if q.key == key then return end end   -- duplicate
  local d = vday()
  if VSEEN[key] and d - VSEEN[key] < 10 then return end
  for i = #VQ, 1, -1 do if d - VQ[i].day > 10 then table.remove(VQ, i) end end
  VQ[#VQ + 1] = { kind = kind, key = key, ev = ev, day = ev.day or d }
  while #VQ > 16 do table.remove(VQ, 1) end
end
local g_vpush = guarded("visible_subscribe", visible_push)
local function visible_sub()
  if vsub or is_down("visible_subscribe_init") then return end
  if not C.subscribe then return end
  local ok, id = pcall(C.subscribe, "*", function(ev) g_vpush(ev) end)
  if ok then vsub = id; go_ok("visible_subscribe_init") else go_down("visible_subscribe_init", id) end
end

local function ruin_near(px, pz)
  local best, bd
  for _, st in ipairs(CFG.sites or {}) do
    if st.kind == "ruins" and st.x then local d = dist(px, pz, st.x, st.z); if not bd or d < bd then best, bd = st, d end end
  end
  if best and bd <= (P.visible_radius or 6000) then return best.x, best.z end
end

local function visible_materialize(px, pz, py)
  if #VQ == 0 or NAT.full() then return end
  local now = os.clock()
  if now - vlast < (P.visible_gap_seconds or 60) or now - last_spawn < (P.min_gap_seconds or 75) then return end
  day_roll()
  if day_count >= (P.max_per_day or 8) then return end
  local live = 0
  for i = #VLIVE, 1, -1 do if now > VLIVE[i] then table.remove(VLIVE, i) else live = live + 1 end end
  if live >= (P.visible_max_live or 4) then return end
  local d0, R = vday(), (P.visible_radius or 6000)
  for i = #VQ, 1, -1 do if d0 - VQ[i].day > 10 then table.remove(VQ, i) end end
  for i, q in ipairs(VQ) do
    local ev = q.ev
    local ex, ez = event_xz(ev)
    if q.kind == "vexpedition" then
      local rx, rz = ruin_near(px, pz)
      if rx then ex, ez = rx, rz end
    end
    if ex and dist(px, pz, ex, ez) <= R then
      local fid, ok = ev.a, false
      local pcs = pc_xz()
      local function at_event(j)   -- at the event place if it is out of sight; otherwise any valid point (the squad will come itself)
        local x, z = pick_unseen(pcs, function() return ex + math.random(-j, j), ez + math.random(-j, j) end)
        if x then return x, z end
        return pick_any(pcs)
      end
      local nopoint = false
      if q.kind == "vcaravan" then
        local sid = TR.live_caravans and TR.live_caravans[fid]
        if sid then   -- on the road to the source town: the direction from the player to the town
          local sx, sz = pick_unseen(pcs, line_gen(pcs, ex, ez))
          if not sx then sx, sz = pick_any(pcs) end
          if sx then
            local plan = roads_on("caravans") and C.road_plan("caravan", fid, { x = ex, z = ez, fids = TR.live_caravans }) or nil   -- ROADS: cargo from a surplus to a deficit
            local ctt = dest_town(plan, fid) or town_of(fid, ex, ez)
            local pl, sk
            pl, ctt, sk = spawn(fid, sid, sx, py, sz, 3, nil, ctt)
            PACE.label(pl, "caravan", fid, { ev = ev.id })
            local led = plan and ctt and NAT.apply(pl, "caravan", fid, nil, true)   -- U1: a caravan with cargo - a permanent core squad
            if plan and ctt then trv_register("caravan", fid, pl, sx, sz, plan, C.road_depart(plan), nil, nil, led) end
            if plan and ctt and pl then local hzv = RD.gate("caravan", fid, sx, sz, plan, nil); if hzv ~= "go" then pcall(RD.escort, fid, sx, sz, py, ctt) end end
            ok = pl ~= nil
            if sk == "spawn" then nopoint = true end
          else nopoint = true end
        end
      elseif q.kind == "vrefugees" then
        local rs = TR.factions[fid] and TR.factions[fid].refugees
        if rs then
          local sx, sz = at_event(300)
          if sx then
            local plan
            if roads_on("refugees") then plan = (ev.town_sid and C.road_claim("refugees", fid, ev.town_sid)) or C.road_plan("refugees", fid, { from = ev.town_sid, x = ex, z = ez }) end
            local rtt = dest_town(plan, fid) or town_of(fid, px + (px - ex), pz + (pz - ez))
            local pl, sk
            pl, rtt, sk = spawn(fid, rs, sx, py, sz, P.refugee_size or 4, nil, rtt)
            settle(pl, rtt)
            PACE.label(pl, "refugees", fid, { town = PACE.tname(ev.town_sid, ev.town_name), ev = ev.id })
            if ev.type == "famine_refugees" or ev.type == "famine" then NAT.hungry(pl) end
            local led = rtt and NAT.apply(pl, "refugees", fid, "refugee", plan ~= nil)
            if plan and rtt then trv_register("refugees", fid, pl, sx, sz, plan, plan.id, nil, nil, led) end
            ok = pl ~= nil
            if sk == "spawn" then nopoint = true end
          else nopoint = true end
        end
      elseif q.kind == "vfreed" then   -- liberators lead rescued captives to their town: a column + a small escort
        local rs = TR.factions[fid] and TR.factions[fid].refugees
        local es = tier_sid(fid, 0, true)
        if rs then
          local sx, sz = at_event(300)
          if sx then
            local rtt = town_of(fid, ex, ez)
            local pl, sk
            pl, rtt, sk = spawn(fid, rs, sx, py, sz, P.refugee_size or 4, nil, rtt)
            settle(pl, rtt)
            PACE.label(pl, "freed", fid, { ev = ev.id })
            if rtt then NAT.apply(pl, "freed", fid, "refugee", false) end
            if es and pl then local epl, ett = spawn(fid, es, sx + 60, py, sz + 60, 2, nil, rtt); if ett then NAT.apply(epl, "escort", fid, "travel", false) end end
            ok = pl ~= nil
            if sk == "spawn" then nopoint = true end
          else nopoint = true end
        end
      elseif q.kind == "vexpedition" then
        local sid = tier_sid(fid, 0, true)
        if sid then
          local sx, sz = at_event(300)
          if sx then local epl, _, sk = spawn(fid, sid, sx, py, sz, 3, nil, nil); PACE.label(epl, "expedition", fid, { ev = ev.id }); ok = epl ~= nil; if sk == "spawn" then nopoint = true end else nopoint = true end
        end
      elseif q.kind == "vsmuggle" then
        local sid = tier_sid(fid, -9)   -- the faction's poorest tier: a small squad without shine
        if sid then
          local sx, sz = at_event(400)
          if sx then local spl, _, sk = spawn(fid, sid, sx, py, sz, 2, nil, nil); PACE.label(spl, "smugglers", fid, { ev = ev.id }); ok = spl ~= nil; if sk == "spawn" then nopoint = true end else nopoint = true end
        end
      end
      if nopoint then return end   -- no valid point: stays in the queue, retry in the next tick (not closer)
      table.remove(VQ, i)
      if ok then
        VSEEN[q.key] = vday(); vlast = now; last_spawn = now; day_count = day_count + 1; PACE.took({ tag = q.kind }, now)
        VLIVE[#VLIVE + 1] = now + (P.visible_ttl_seconds or 900)
        if q.kind == "vfreed" then NAT.war_mark(ev.id) end
        stats.spawned = stats.spawned + 1; stats.by_kind[q.kind] = (stats.by_kind[q.kind] or 0) + 1
        dlog(string.format("visible %s: %s (%s) near %s", q.kind, C.name(fid), tostring(ev.type), tostring(ev.town_name)))
      end
      return
    end
  end
end

---------------------------------------------------------------------------------------------- VISIBLE AMBUSH
-- The conductor (waylay) asks probe: the player is near the victim's town -> a pair (the victim's caravan + a poor robber squad) on the road to the town.
-- The robbers are given a target - the caravan leader (AItarget / Character:attackTarget), the fight is decided by Kenshi. Result: caravan death -> caravan_lost
-- (killer = the robber, in lost_scan); the robbers died/fled with the caravan alive -> waylay_repelled. No result - the conductor by timeout.
local function amb_probe(a, b, tsid, id)
  if not (TR and P.enabled) or P.ambush_enabled == false then return false end
  local px, pz = PXZ[1], PXZ[2]
  local I = CFG.town_info and CFG.town_info[tsid]
  if not (px and I and I.x) or dist(px, pz, I.x, I.z) > (P.ambush_radius or P.visible_radius or 6000) then return false end
  if not (TR.live_caravans and TR.live_caravans[b]) or not tier_sid(a, -1, true) then return false end
  local now = os.clock()
  if #AQ >= 1 or now - vlast < (P.visible_gap_seconds or 60) or now - last_spawn < (P.min_gap_seconds or 75) then return false end
  day_roll()
  if day_count >= (P.max_per_day or 8) then return false end
  local live = 0
  for i = #VLIVE, 1, -1 do if now > VLIVE[i] then table.remove(VLIVE, i) else live = live + 1 end end
  if live + 2 > (P.visible_max_live or 4) then return false end
  AQ[1] = { id = id, a = a, b = b, tsid = tsid, ex = I.x, ez = I.z, t = now }
  return true
end
-- Ambush planning. Caravan route: the victim's town (ex,ez) -> another town of its faction (dest). Modes:
--  "wait"  - an ambush in advance: the robbers stand at a valid point on the route (30-70%), the caravan also starts out of sight on the same route
--            closer to the town and goes through this point to the destination (the meeting happens by itself);
--  "track" - tracking: no valid point on the route -> the caravan at a valid point (on the way to the town or around the player),
--            the robbers at another valid point and get the caravan leader as the target.
local function amb_plan(job, pcs)
  local dx, dz, dtown
  local okt, list = pcall(function() return C.towns() end)
  local cands = {}
  if okt and type(list) == "table" then
    for _, t in ipairs(list) do
      if t.owner == job.b and t.x and t.sid ~= job.tsid then
        local d = dist(job.ex, job.ez, t.x, t.z)
        if d > 1500 then cands[#cands + 1] = { t.x, t.z, d } end
      end
    end
    table.sort(cands, function(p, q) return p[3] < q[3] end)
  end
  local nearest = cands[1]
  dx, dz = nearest and nearest[1], nearest and nearest[2]
    -- ROADS: the player's road memory - the ambush chooses a route passing through the player's frequent cells; if he changed the path - the ambushes lag behind
  local R = RP()
  local heat_on = roads_on("grid") and C.road_route_heat and #(C.road_grid() or {}) > 0
  if heat_on and nearest then
    local bh, bi = -1, 1
    for i = 1, math.min(4, #cands) do
      local h = C.road_route_heat(job.ex, job.ez, cands[i][1], cands[i][2])
      if h > bh + 1e-9 then bh, bi = h, i end
    end
    if bh > 0 then dx, dz = cands[bi][1], cands[bi][2] end
    local total = 0
    for _, g in ipairs(C.road_grid()) do total = total + g.w end
    if total >= (R.grid_mature or 4) and math.max(0, bh) < (R.cold or 0.3) and math.random() > (R.cold_accept or 0.4) then dx = nil end   -- a cold route: tracking instead of an ambush in advance
  end
  if dx then
    dtown = town_of(job.b, dx, dz)
    local L = dist(job.ex, job.ez, dx, dz)
    local ux, uz = (dx - job.ex) / L, (dz - job.ez) / L
    local back = P.ambush_lead or 700
    local best
    for _ = 1, (P.unseen_tries or 8) do
      local f = 0.3 + math.random() * 0.4
      local mx, mz = job.ex + (dx - job.ex) * f, job.ez + (dz - job.ez) * f
      local cx, cz = mx - ux * back, mz - uz * back   -- the caravan starts behind the ambush point
      if unseen_ok(mx, mz, pcs) and unseen_ok(cx, cz, pcs) then
        local h = heat_on and C.road_heat(mx, mz) or 0
        if not best or h > best[5] then best = { cx, cz, mx, mz, h } end
        if not heat_on then break end
      end
    end
    if best then return "wait", best[1], best[2], best[3], best[4], dtown end
  end
  local cx, cz = pick_unseen(pcs, line_gen(pcs, job.ex, job.ez))
  if not cx then cx, cz = pick_any(pcs) end
  if not cx then return nil end
  local off = P.ambush_offset or 300
  local rx, rz = pick_unseen(pcs, function() local a = math.random() * 2 * math.pi; return cx + off * math.cos(a), cz + off * math.sin(a) end)
  if not rx then rx, rz = cx, cz end
  return "track", cx, cz, rx, rz, nil
end
local function amb_materialize(px, pz, py)
  local job = AQ[1]
  if not job or NAT.full() then return end
  local now = os.clock()
  if now - job.t > (P.ambush_queue_seconds or 120) or dist(px, pz, job.ex, job.ez) > (P.ambush_radius or P.visible_radius or 6000) then table.remove(AQ, 1); return end
  if now - vlast < (P.visible_gap_seconds or 60) or now - last_spawn < (P.min_gap_seconds or 75) then return end
  if PACE.blocked({ tag = "ambush" }, now) then return end   -- PACE: an ambush not right after another hostile meeting (waits in AQ up to ambush_queue_seconds)
  local live = 0
  for i = #VLIVE, 1, -1 do if now > VLIVE[i] then table.remove(VLIVE, i) else live = live + 1 end end
  if live + 2 > (P.visible_max_live or 4) then return end
  local csid, rsid = TR.live_caravans[job.b], tier_sid(job.a, -1, true)
  if not (csid and rsid) then table.remove(AQ, 1); return end
  local pcs = pc_xz()
  local mode, cx, cz, rx, rz, dtown = amb_plan(job, pcs)
  if not mode then return end   -- no valid point out of sight: we do not spawn closer, we wait (the queue lives ambush_queue_seconds)
  table.remove(AQ, 1)
  local cp = spawn(job.b, csid, cx, py, cz, 3, nil, dtown or town_of(job.b, job.ex, job.ez))
  local h = nil
  if mode == "track" then pcall(function() h = cp:getSquadLeader():getHandle() end) end   -- tracking: the target is the caravan leader
  local rp = spawn(job.a, rsid, rx, py, rz, P.ambush_size or 3, h, nil)                   -- an ambush in advance: they stand still
  if not (cp and rp) then dlog(string.format("visible ambush skipped: %s / %s - no squad template", C.name(job.a), C.name(job.b))); return end
  local led = h and NAT.apply(rp, "ambush", job.a, "assault", false)   -- U1: tracking - the core leads them to the caravan squad
  AMB[job.id] = { id = job.id, a = job.a, b = job.b, x = rx, z = rz, t0 = now, mode = mode, ckey = cp and plat_key(cp), rkey = rp and plat_key(rp),
                  nat = led or nil }   -- attackTarget stays on top of the package: the package creates no hostility
  vlast = now; last_spawn = now; day_count = day_count + 1; PACE.took({ tag = "ambush" }, now)
  VLIVE[#VLIVE + 1] = now + (P.visible_ttl_seconds or 900); VLIVE[#VLIVE + 1] = now + (P.visible_ttl_seconds or 900)
  stats.spawned = stats.spawned + 2; stats.by_kind.vambush = (stats.by_kind.vambush or 0) + 1
  dlog(string.format("visible ambush: %s waylay %s near %s", C.name(job.a), C.name(job.b), tostring(job.tsid)))
end
---------------------------------------------------------------------------------------------- TOWNLIFE: arrival in a town
-- For the first arrive_days game days after the start/entering a new area (the player's nearest town changed): to the player's nearest town
-- in turn come wanderers (T0 of the faction, sell junk), traders and a caravan (a live caravan template). We do not spawn guards/owners.
-- Shared limits: min_gap, max_per_day, <= visible_max_live (4) live; beyond that - arrive_max squads per area, pause arrive_gap_seconds.
---------------------------------------------------------------------------------------------- WEATHER (2026-11-13)
-- API: Character:getCurrentWeatherAffectStatus() -> WeatherAffecting (1 dust storm, 2 acid rain, 3 fire, 4 gas, 5 rain; 0 none),
-- :getCurrentWeatherAffectStrength() -> number. Read at the player's character (once per wx_check_seconds). Bad = a type from wx_bad and strength >= wx_min_strength.
-- Bad weather: travellers come to the nearest town more often (arrive_gap x wx_gap_mult, +wx_arrive_bonus squads, the arrive_days window is lifted),
-- ambient/ext on the road are cut (wx_road_skip / wx_ext_reject). After a storm - an exit wave of wx_wave_seconds with the same speed-ups.
local WX = { bad = false, str = 0, t = -1000, wave = -1000, was = false, n_bad = 0, n_wave = 0 }
local function weather_check()
  if P.wx_enabled == false then WX.bad = false; return WX end
  local now = os.clock()
  if now - WX.t < (P.wx_check_seconds or 5) then return WX end
  WX.t = now
  local pc = player_char()
  if not pc then return WX end
  local ok, w, s = pcall(function() return pc:getCurrentWeatherAffectStatus(), pc:getCurrentWeatherAffectStrength() end)
  if not ok or type(w) ~= "number" then return WX end   -- no API/error: the weather is not taken into account
  s = tonumber(s) or 0
  local bad = false
  for _, b in ipairs(P.wx_bad or { 1, 2, 3, 4 }) do if b == w then bad = true end end
  bad = bad and s >= (P.wx_min_strength or 0.3)
  if bad and not WX.was then WX.n_bad = WX.n_bad + 1 end
  if WX.was and not bad then WX.wave = now; WX.n_wave = WX.n_wave + 1 end   -- the storm ended: a wave
  WX.was, WX.bad, WX.str = bad, bad, s
  return WX
end
local function weather_rush()   -- true: a storm or the wave after it
  local w = weather_check()
  return w.bad or (os.clock() - w.wave) < (P.wx_wave_seconds or 240)
end
local ARR = { town = nil, day0 = nil, n = 0, last = -1000, chk = -1000 }
local ARR_SEQ = { "vagrant", "trader", "vagrant", "caravan", "trader", "vagrant" }
local function arrive_materialize(px, pz, py)
  if P.arrive_enabled == false or NAT.full() then return end
  local now = os.clock()
  if now - ARR.chk >= (P.arrive_check_seconds or 30) then   -- area change: the town nearest to the player (kind=city, no farther than arrive_radius)
    ARR.chk = now
    local best, bd
    for _, t in ipairs(C.towns() or {}) do
      if t.kind == "city" and t.x then local d = dist(px, pz, t.x, t.z); if not bd or d < bd then best, bd = t, d end end
    end
    if best and bd <= (P.arrive_radius or 9000) then
      if best.sid ~= ARR.town then ARR.town, ARR.day0, ARR.n = best.sid, vday(), 0 end
    else ARR.town = nil end
  end
  if not ARR.town then return end
  local rush = weather_rush()
  if not rush and (vday() - (ARR.day0 or 0) > (P.arrive_days or 3)) then return end
  if ARR.n >= (P.arrive_max or 6) + (rush and (P.wx_arrive_bonus or 3) or 0) then return end
  if now - ARR.last < (P.arrive_gap_seconds or 240) * (rush and (P.wx_gap_mult or 0.4) or 1) or now - last_spawn < (P.min_gap_seconds or 75) then return end
  day_roll()
  if day_count >= (P.max_per_day or 8) or #Q > 0 then return end
  local live = 0
  for i = #VLIVE, 1, -1 do if now > VLIVE[i] then table.remove(VLIVE, i) else live = live + 1 end end
  if live >= (P.visible_max_live or 4) then return end
  local town
  for _, t in ipairs(C.towns() or {}) do if t.sid == ARR.town then town = t; break end end
  local fid = town and town.owner
  if not (fid and TR.factions[fid] and C.alive(fid)) then ARR.last = now; return end   -- a free/fallen town: the next poll later
  local kind = ARR_SEQ[(ARR.n % #ARR_SEQ) + 1]
  local sid, size = nil, 2
  if kind == "vagrant" then sid = tier_sid(fid, -9)
  else sid = TR.live_caravans and TR.live_caravans[fid]; size = (kind == "caravan") and 3 or 2 end
  if not sid then kind = "vagrant"; sid, size = tier_sid(fid, -9), 2 end
  if not sid then ARR.last = now; return end
  local pcs0 = pc_xz()
  local sx, sz = pick_any(pcs0)
  local qx, qz = NAT.site_pick(pcs0, town.x, town.z)   -- B2: the arrival starts at its own town when that lies in the window
  if qx then sx, sz = qx, qz end
  if not sx then return end   -- no valid point out of sight: retry at the next poll
  local att = town_of(fid, town.x, town.z)
  local apl
  apl, att = spawn(fid, sid, sx, py, sz, size, nil, att)
  if not apl then ARR.last = now; return end   -- no template: without counting the arrival, retry after the usual pause
  if kind == "vagrant" and att then NAT.apply(apl, "arrive_vagrant", fid, "travel", false) end   -- U1: a poor squad goes to the town by itself (traders - the template package)
  ARR.n, ARR.last, last_spawn, day_count = ARR.n + 1, now, now, day_count + 1
  VLIVE[#VLIVE + 1] = now + (P.visible_ttl_seconds or 900)
  stats.spawned = stats.spawned + 1
  stats.by_kind["arrive_" .. kind] = (stats.by_kind["arrive_" .. kind] or 0) + 1
  dlog(string.format("arrival %s: %s -> %s (%d of %d)", kind, C.name(fid), tostring(town.name or town.sid), ARR.n, P.arrive_max or 6))
end
-- platoon information (shared by amb_scan and br_scan): live/dead, faction, trader or not, first position, position of the last live one, live characters
local function kinfo(snap)
  local I = snap.traces_info
  if I then return I end
  I = {}
  for _, r in ipairs(snap.list) do
    local k = r.pkey
    if k ~= "" then
      local e = I[k]
      if not e then e = { alive = 0, dead = 0, fid = r.fid, trader = pkf(r, "trader"), x = r.x, z = r.z, chars = {} }; I[k] = e end
      if r.dead then e.dead = e.dead + 1 else e.alive = e.alive + 1; e.ax, e.az = r.x, r.z; e.chars[#e.chars + 1] = r.ch end
    end
  end
  snap.traces_info = I
  return I
end
-- L16 outcome: a sent assassin squad is followed by its platoon key (session list, at most 4, dropped on a world change) and ends as
-- killed / down (the target, read by name every 6 s: dead or down by the character, never a leader change), wiped (no living member left) or gave_up (time).
RD.ASN.live = {}
function RD.ASN.follow_add(key, fid, job, tname, x, z)
  if not key then return end
  local L = RD.ASN.live
  if #L >= 4 then table.remove(L, 1) end
  L[#L + 1] = { key = key, fid = fid, why = job.why, tkind = job.target, tfid = job.tfid, tname = tname, t0 = os.clock(), x = x, z = z, E = PACE.epoch(), chk = 0 }
end
function RD.ASN.target_state(t, snap)   -- "dead" | "down" | nil (target not found or fine)
  if not t.tname then return nil end
  local res
  if t.tkind == "npc" then
    local seen = 0
    for _, recs in pairs(snap.by_pkey or {}) do
      for _, rc in ipairs(recs) do
        if rc.fid == t.tfid and rc.unique and seen < 60 then
          seen = seen + 1
          local okn, nm = pcall(function() return rc.ch:getName() end)
          if okn and nm == t.tname then
            if rc.dead then return "dead" end
            local okd, dn = pcall(function() return rc.ch:isDown() or rc.ch:isUnconcious() end)
            return (okd and dn) and "down" or nil
          end
        end
      end
    end
    return nil
  end
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if c:getName() == t.tname then
        if c:isDead() then res = "dead"
        elseif c:isDown() or c:isUnconcious() then res = "down" end
        return
      end
    end
  end)
  return res
end
function RD.ASN.follow(snap)
  local L = RD.ASN.live
  if #L == 0 then return end
  local now, ep = os.clock(), PACE.epoch()
  local info = kinfo(snap)
  for i = #L, 1, -1 do
    local t = L[i]
    if t.E ~= ep then table.remove(L, i)
    elseif now - t.chk >= 6 then
      t.chk = now
      local e = info[t.key]
      if e and e.alive > 0 then t.seen = true; t.x, t.z = e.ax, e.az end
      local res
      if t.seen then
        local ts = RD.ASN.target_state(t, snap)
        if ts == "dead" then res = "killed" elseif ts == "down" then res = "down"
        elseif e and e.alive == 0 and e.dead > 0 then res = "wiped"
        elseif now - t.t0 > RD.RC("assassin", "outcome_seconds", 1500) then res = "gave_up" end
      elseif now - t.t0 > 180 then table.remove(L, i) end   -- never seen loaded: no story to tell
      if res then
        table.remove(L, i)
        stats["assassin_" .. res] = (stats["assassin_" .. res] or 0) + 1
        dlog(string.format("assassin outcome: %s %s", tostring(t.why), res))
        pcall(C.emit, { type = "assassin_done", a = t.fid, b = (t.tkind == "npc") and t.tfid or nil, result = res, why = t.why,
                        leader_name = (t.tkind == "npc" and (res == "killed" or res == "down")) and t.tname or nil, x = t.x, z = t.z })
      end
    end
  end
end
local function amb_scan(px, pz, snap)
  if next(AMB) == nil then return end
  local now = os.clock()
  local info = kinfo(snap or get_snap(snap_ttl()))   -- platoon key -> { alive, dead, ax, az, fid, trader, chars }
  for id, am in pairs(AMB) do
    if am.done or now - am.t0 > (P.ambush_ttl_seconds or 1200) then AMB[id] = nil
    else
      for _, w in ipairs({ { "ckey", am.b, true }, { "rkey", am.a, false } }) do   -- the platoon key did not come back from spawn - look near the ambush point
        if not am[w[1]] then
          for k, e in pairs(info) do
            if e.fid == w[2] and e.ax and dist(e.ax, e.az, am.x, am.z) <= 1500 and e.trader == w[3] then am[w[1]] = k; break end
          end
        end
      end
      local c, rr = am.ckey and info[am.ckey], am.rkey and info[am.rkey]
      if c and c.alive > 0 then am.cseen = true end
      if rr and rr.alive > 0 then am.rseen = true end
      local engage = am.mode ~= "wait" or (c and rr and c.ax and rr.ax and dist(c.ax, c.az, rr.ax, rr.az) <= (P.ambush_engage or 1500))
      if c and c.alive > 0 and rr and rr.alive > 0 and not am.ordered and c.chars[1] and engage then   -- a target for the robbers: we set hostility explicitly
        am.ordered = true
        for _, ch in ipairs(rr.chars) do pcall(function() ch:attackTarget(c.chars[1]) end) end
      end
      local repelled = false
      if am.cseen and c and c.alive > 0 then
        if am.rseen and rr and rr.alive == 0 and rr.dead > 0 then repelled = true
        elseif rr and rr.alive > 0 and c.ax and rr.ax and dist(c.ax, c.az, rr.ax, rr.az) > (P.ambush_flee or 3500) then repelled = true end
      end
      if repelled then
        am.done = true
        local near = c.ax and dist(px, pz, c.ax, c.az) <= (P.repel_player_radius or 1500)
        C.emit({ type = "waylay_repelled", a = am.a, b = am.b, id = id, near_player = near or nil })
        dlog(string.format("ambush repelled: %s vs %s near_player=%s", tostring(am.a), tostring(am.b), tostring(near)))
      end
    end
  end
end

---------------------------------------------------------------------------------------------- ROBBERY: loot of NPC squads near the player
-- Up to 12 squads that took part in a fight (nearby foreign ones fell/are dead, the fight is not at the player): an inventory snapshot -> growth = loot.
-- When the squad leaves the player's radius or vanishes - KMM_Conductor.loot_add(fid, cat, n, victim) + the event loot_carried (once per squad).
-- The best armour (by the gear_scores.json table: sid -> [score, group, flags]) is put on by the robber, not sold.
-- A weapon into hands is taken by a separate pass NAT.WPN (below) - by the items themselves and for all loaded NPCs, not only after a fight.
local LT, nlt, LREP, nrep = {}, 0, {}, 0
local GS, GS_TRIED
local gear_cd = {}        -- handle -> os.clock() of the last re-dressing
local gstat = { equipped = 0, carried = 0, tracked = 0 }
local cat_memo, ncm = {}, 0

local function gear_scores()
  if GS or GS_TRIED then return GS end
  GS_TRIED = true
  local t = C.read_json("gear_scores.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/gear_scores.json"))
  GS = (type(t) == "table" and t.s) or nil
  return GS
end
local function item_cat(it)   -- item category: KMM_Stock lists; unknown -> lux (expensive) or scrap
  local gd = it:getGameData()
  local sid = gd and gd.stringID
  if not sid then return "scrap" end
  local c = cat_memo[sid]
  if c then return c end
  local ty = gd.type
  local ok, r = false, nil
  if KMM_Stock and KMM_Stock.item_cat then ok, r = pcall(KMM_Stock.item_cat, sid, ty) end
  c = ok and r or nil
  if not c and ty == 2 then c = "weapons" elseif not c and ty == 3 then c = "armor" end
  if not c then
    local okv, v = pcall(function() return it:getValueSingle(false) end)   -- Item has no getValue (BindingsReference: InventoryItemBase.getValueSingle)
    c = (okv and tonumber(v) or 0) >= (P.loot_lux_value or 500) and "lux" or "scrap"
  end
  if ncm > 2000 then cat_memo, ncm = {}, 0 end
  cat_memo[sid] = c; ncm = ncm + 1
  return c
end
local function inv_snapshot(inv)   -- { category = units } over the whole inventory (worn too)
  local snap = {}
  for _, it in ipairs(inv:getAllItems()) do
    local c = item_cat(it)
    snap[c] = (snap[c] or 0) + (tonumber(it.quantity) or 1)
  end
  return snap
end
local function race_name(ch)
  local ok, r = pcall(function() local x = ch:getRace(); return tostring((x.data and x.data.name) or x.name or "") end)   -- RaceData: the name is in .data.name (save_replay 2026-11-13); x.name - test stubs
  return ok and r:lower() or ""
end

-- T-006/T-013: in a civilized town (walls KC.town_walls_r; not ruins, nests, towers, camps, outposts of relic factions) do not put on an item above
-- the bar ceiling (rules/streams/wardrobe.json place_caps.bar; the sid list - traces.json place_cap.over, written by tools/streams/traces.py) and
-- take a squad template with trimmed gear (place_cap.templates: sid -> variant sid). Town coordinates are static: the list is built once.
NAT.GEAR = {}   -- over: set sid (false - no data), towns: { {x, z, r, name} }, n: counters; a NAT field, not a local: the main function has a limit of 200 locals
function NAT.GEAR.civil(info, owner)   -- a town with residential walls: type from KC.WALLED, not a ruin, the owner is not a relic faction
  if type(info) ~= "table" then return false end
  local ty = info.type
  if not (ty == nil or ty == 1 or ty == 2 or ty == 3 or ty == 5 or ty == 6 or ty == 7) then return false end
  if type(info.name) == "string" and info.name:lower():find("ruin", 1, true) then return false end
  local f = owner and CFG and CFG.factions and CFG.factions[owner]
  if f and f.relic then return false end
  return true
end
function NAT.GEAR.list()
  if NAT.GEAR.towns then return NAT.GEAR.towns end
  local ok, list = pcall(function() return C.towns() end)
  if not ok or type(list) ~= "table" or #list == 0 then return nil end
  local tw = {}
  for _, t in ipairs(list) do
    local info = CFG and CFG.town_info and CFG.town_info[t.sid]
    if t.x and t.z and info and NAT.GEAR.civil(info, t.owner) then tw[#tw + 1] = { t.x, t.z, NAT.walls_r(info), info.name or t.name or t.sid } end
  end
  local oks, S = pcall(function() return C.state() end)
  if oks and S then NAT.GEAR.towns = tw end   -- town owners are known only with a live conductor state: before it the list is not cached
  return tw
end
function NAT.GEAR.init()
  if NAT.GEAR.over ~= nil then return end
  NAT.GEAR.over = false
  local pc = TR and TR.place_cap
  if type(pc) == "table" and type(pc.over) == "table" then
    local set = {}
    for _, sid in ipairs(pc.over) do set[sid] = true end
    NAT.GEAR.over = set
  end
end
function NAT.GEAR.civil_at(x, z)   -- the record of the list of civilian towns inside whose walls the point is; nil outside walls
  if not (x and z) then return nil end
  local tw = NAT.GEAR.list()
  if not tw then return nil end
  for _, p in ipairs(tw) do
    if dist(x, z, p[1], p[2]) < p[3] then return p end
  end
  return nil
end
function NAT.GEAR.at(x, z)   -- -> set of sids of items above the ceiling if the point is inside the walls of a civilian town; otherwise nil
  NAT.GEAR.init()
  if not NAT.GEAR.over or not (x and z) then return nil end
  return NAT.GEAR.civil_at(x, z) and NAT.GEAR.over or nil
end
function NAT.GEAR.cap_character(ch, x, z)
  -- T-015 L2: only carried (not equipped) over-cap items go: removeItemAutoDestroy on a worn item was never traced in game (only on shop
  -- inventories). The removal runs under a crash lock around the first call of the session (probe "cap_remove"); the caller invokes it
  -- once the faction change is confirmed.
  local over = NAT.GEAR.at(x, z)
  if not over then return 0 end
  local oki, inv = pcall(function() return ch:getInventory() end)
  if not oki then return nil, tostring(inv) end
  if not inv then return nil, "character inventory unavailable" end
  local okl, items = pcall(function()
    local found = {}
    for _, it in ipairs(inv:getAllItems()) do
      local gd = it:getGameData()
      if gd and over[gd.stringID] and not it.isEquipped then found[#found + 1] = it end
    end
    return found
  end)
  if not okl then return nil, tostring(items) end
  if #items == 0 then return 0 end
  local failed
  local ran = probe_call("cap_remove", function()
    for _, it in ipairs(items) do
      local okr, why = pcall(function() return inv:removeItemAutoDestroy(it, tonumber(it.quantity) or 1) end)
      if not okr then failed = tostring(why); return end
    end
  end, false)
  if not ran then return nil, "cap_remove probe locked" end
  if failed then return nil, failed end
  return #items
end
-- the march target is a town handle: is it civilian. The town name from the engine (probe "town_gate", the lock only around the first call), then the town_info record
-- (the nearest namesake to the hint). The name was not read or the town is not in the data -> we count it civilian (a trimmed variant is safer).
function NAT.GEAR.dest(tt, hx, hz)
  local nm
  probe_call("town_name", function() nm = tt:getName() end, false)   -- T-015 L2: own key, first call only
  if type(nm) ~= "string" or nm == "" then return true, "?" end
  local best, bd, best_sid, known
  for sid, t in pairs((CFG and CFG.town_info) or {}) do
    if t.name == nm and t.x then
      known = true
      local d = dist(t.x, t.z, hx or t.x, hz or t.z)
      if not best or d < bd or (d == bd and sid < best_sid) then best, bd, best_sid = t, d, sid end
    end
  end
  if not best then return not known, nm end
  local owner
  local ok, towns = pcall(function() return C.towns() end)
  if ok and type(towns) == "table" then
    for _, t in ipairs(towns) do if t.sid == best_sid then owner = t.owner; break end end
  end
  return NAT.GEAR.civil(best, owner), nm
end
-- squad template by place. A civilized town = born inside the walls (spawn), a march target (town, target_town) or a player-character target inside the walls (target).
-- An ordinary squad there takes a variant without items above the ceiling (place_cap.templates). An off-world squad (place_cap.offworld: Astartes, imperial
-- remnants, Chaos, xenos; rule 6 of the concept: they keep to far zones) does not go to a civilized town and is not born there, and has no variants:
-- the town target is removed (spawn returns the effective target, it is taken by settle/NAT.apply/trv_register of the callers); a birth inside walls or a hunt
-- of the player inside walls is skipped: spawn returns nil and the reason, do_job answers false,"nopoint" (retry with another point outside walls) or
-- false,"offworld" (the request is removed, the EXT budget returns), the task is not counted as done. stats.offworld_skip counts the skips.
-- -> sid, target_town, skip ("spawn" | "target" | nil). Counters and the first 20 log lines: stats.gear_*.
function NAT.GEAR.offworld(sid)
  local pc = TR and TR.place_cap
  if not (sid and type(pc) == "table" and type(pc.offworld) == "table") then return false end
  if not NAT.GEAR.off then NAT.GEAR.off = {}; for _, x in ipairs(pc.offworld) do NAT.GEAR.off[x] = true end end
  return NAT.GEAR.off[sid] == true
end
function NAT.GEAR.why_skip(os0)   -- the reason of an off-world spawn skip since the moment os0: "nopoint" (a point inside walls: retry with another point) | "offworld" (a target in a town) | nil
  if (stats.offworld_skip or 0) <= (os0 or 0) then return nil end
  return NAT.GEAR.last_skip == "target" and "offworld" or "nopoint"
end
function NAT.GEAR.pick(sid, x, z, th, tt, vsid)   -- vsid: the capped variant of a template that is not in traces.json (KMM_Elite data)
  local variants = TR and TR.place_cap and TR.place_cap.templates
  local v = vsid or (variants and sid and variants[sid])
  local away = NAT.GEAR.offworld(sid)
  if not away and (not v or v == sid) then return sid, tt end
  NAT.GEAR.init()
  if not NAT.GEAR.over then return sid, tt end
  local why, nm
  if NAT.GEAR.civil_at(x, z) then why = "spawn"
  elseif tt ~= nil then
    local okd, civ, name = pcall(NAT.GEAR.dest, tt, x, z)
    if not okd or civ then why, nm = "town", okd and name or "?" end
  elseif th ~= nil then
    local okp, pos = pcall(function() return th:getPosition() end)
    local px, pz = nil, nil
    if okp and pos then px, pz = xz(pos) end
    local tw = px and NAT.GEAR.civil_at(px, pz)
    if tw then why, nm = "target", tw[4] end
  end
  stats.gear_checked = (stats.gear_checked or 0) + 1
  if not why then stats.gear_kept = (stats.gear_kept or 0) + 1; return sid, tt end
  if away then
    stats.gear_offworld = (stats.gear_offworld or 0) + 1
    if stats.gear_offworld <= 20 then dlog(string.format("gear by place: %s off-world template keeps to remote zones (%s%s: %s)", tostring(sid), why, nm and (" " .. tostring(nm)) or "", why == "town" and "no town target" or "skipped")) end
    if why == "town" then return sid, nil end
    return nil, tt, why
  end
  stats.gear_capped = (stats.gear_capped or 0) + 1
  if stats.gear_capped <= 20 then dlog(string.format("gear by place: %s capped template (%s%s)", tostring(sid), why, nm and (" " .. tostring(nm)) or "")) end
  return v, tt
end

-- re-dressing: better than the worn one in the same group by a noticeable threshold -> equipItem. Returns true, the category of the new and the old.
local function try_equip(ch, inv, now, handle, x, z)
  local gs = gear_scores()
  if not gs then return false end
  if now - (gear_cd[handle] or -1000) < (P.loot_equip_gap or 60) then return false end
  local over = NAT.GEAR.at(x, z)   -- nil outside a town
  local worn, best_new = {}, {}
  local raceN
  for _, it in ipairs(inv:getAllItems()) do
    local gd = it:getGameData()
    local rec = gd and gs[gd.stringID]
    if rec then
      local sc, grp, fl = rec[1], rec[2], rec[3] or 0
      if it.isEquipped then
        if fl % 2 == 1 then return false end   -- a WH character: we do not touch
        if not worn[grp] or sc > worn[grp].sc then worn[grp] = { sc = sc, it = it } end   -- ptr: frame (local to this call)
      elseif fl % 2 == 0 and grp:sub(1, 6) == "armour" then   -- weapons have one owner: NAT.WPN
        local locked = fl >= 2
        if locked then raceN = raceN or race_name(ch) end
        if (not locked or raceN:find("whistler", 1, true)) and not (over and over[gd.stringID]) then
          if not best_new[grp] or sc > best_new[grp].sc then best_new[grp] = { sc = sc, it = it } end   -- ptr: frame (local to this call)
        end
      end
    end
  end
  local pick, gain
  local ratio, diff = P.loot_equip_ratio or 1.3, P.loot_equip_diff or 0.5
  for grp, n in pairs(best_new) do
    local w = worn[grp]
    local g
    if w then
      if n.sc >= w.sc * ratio and n.sc - w.sc >= diff then g = n.sc - w.sc end
    else g = n.sc end   -- an empty armour slot is taken
    if g and (not gain or g > gain) then pick, gain = grp, g end
  end
  if not pick then return false end
  local n, w = best_new[pick], worn[pick]
  gear_cd[handle] = now
  local ok = inv:equipItem(n.it)
  if ok == false then return false end
  return true, item_cat(n.it), w and item_cat(w.it) or nil
end
local g_equip = guarded("loot_equip", try_equip)

---------------------------------------------------------------------------------------------- WEAPONS IN HAND (playtest word 28.11)
-- NPCs fight with the best weapon they carry. Every loaded NPC outside the player faction is looked at in turn (not only after a
-- fight): the weapons are compared as item instances (class, grade, damage as made by their maker, weight) against the character's
-- own skill, strength and dexterity. Primary = `back` slot (the `hip` one when `back` holds a crossbow); a crossbow is only
-- replaced by a crossbow. The displaced weapon goes to the free hip slot if it fits, else to the main grid; nothing is destroyed.
-- No near-player exclusion here: the one of the loot tracking only keeps fights next to the player out of the loot economy.
-- What protects the player's side: player characters, the player faction and anyone "with the player" are skipped, and a
-- character in combat is left alone (the weapon may be in the hands). Traders' squads are skipped (shop stock).
-- Every engine call new in game sits under KMM_Gov.probe_call: wpn_state, wpn_items, wpn_stats, wpn_can, wpn_room, wpn_move,
-- and for the rare paths wpn_restore (put back) and wpn_drop (to the ground).
-- NAT field, not a local: the main chunk is near the 200-local limit.
NAT.WPN = { cd = {}, ncd = 0, cur = 0, pause = -1e9, streak = 0, errs = 0, t_sum = -1e9, said = {}, skip = {},
            n = { looked = 0, swapped = 0, failed = 0, noroom = 0, vetoed = 0 } }
NAT.WPN.SKILL = { [0] = "katanas", [1] = "sabres", [2] = "blunt", [3] = "heavyWeapons", [4] = "hackers", [8] = "polearms" }
NAT.WPN.GROUP = { ["weapon:katana"] = 0, ["weapon:sabre"] = 1, ["weapon:blunt"] = 2, ["weapon:heavy"] = 3, ["weapon:hacker"] = 4, ["weapon:polearm"] = 8 }
function NAT.WPN.rd(fn) local ok, v = pcall(fn); if ok then return v end end
function NAT.WPN.num(fn) local ok, v = pcall(fn); if ok and type(v) == "number" and v == v then return v end end
function NAT.WPN.obj(fn) local ok, v = pcall(fn); if ok and v and v ~= true then return v end end
function NAT.WPN.count(why) NAT.WPN.skip[why] = (NAT.WPN.skip[why] or 0) + 1; NAT.WPN.last = why end
function NAT.WPN.once(key, msg) if not NAT.WPN.said[key] then NAT.WPN.said[key] = true; dlog(msg) end end
function NAT.WPN.probe(key, fn)   -- -> ok, results of fn; without Gov the call is not made
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.probe_call) then return false, "no KMM_Gov" end
  return g.probe_call(key, fn)
end
function NAT.WPN.allowed()
  if NAT.WPN.stale then return false, "stale after a removal" end
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.probe_call and g.probe_ok) then return false, "no KMM_Gov" end
  for _, k in ipairs({ "wpn_state", "wpn_items", "wpn_move", "wpn_restore", "wpn_drop" }) do
    if not g.probe_ok(k) then return false, "probe " .. k .. " off" end
  end
  return true
end
-- who may be touched: -> nil, or the reason to leave the character alone
function NAT.WPN.state(ch)
  local W = NAT.WPN
  local p = W.rd(function() return ch:isPlayerCharacter() end)
  if p ~= false then return "player" end
  if W.rd(function() return ch:isWithThePlayer() end) ~= false then return "with player" end   -- unreadable counts as yes
  -- live state: the snapshot is up to a few seconds old
  if W.rd(function() return ch:isDead() end) ~= false then return "dead" end
  if W.rd(function() return ch:isDown() end) ~= false then return "down" end
  if W.rd(function() return ch:isUnconcious() end) ~= false then return "unconscious" end
  local okh, hands = pcall(function() return ch.weaponInHands end)
  if not okh then return "hands unread" end
  if hands then return "weapon in hands" end
  local c = W.rd(function() return ch:isInCombatMode(true, true) end)
  if c ~= false then return "combat" end
  if W.rd(function() return ch:isAnimal() end) then return "animal" end   -- the pass skips animals first; kept for a direct look
  local s = W.rd(function() return ch:isSlave() end)
  if s == 1 or s == true then return "slave" end   -- SlaveStateEnum IS_SLAVE; escaping and freed ones may arm themselves
  local g = rawget(_G, "KMM_Gov")
  local c
  if g and g.captive then c = g.captive(ch) end   -- R12: the one reader
  if not c then return "chains unread" end
  if c.chained then return "chained" end
end
-- weapons of an inventory as plain readings; -> list, wh (an equipped off-world piece: the character is left alone)
function NAT.WPN.items(inv, gs)
  local W = NAT.WPN
  local list, wh = {}, false
  local function add(item, forceEq)
    local gd = item:getGameData()
    local sid = gd and gd.stringID
    local rec = sid and gs[sid]
    local eq = (forceEq or item.isEquipped) and true or false
    if eq and rec and (rec[3] or 0) % 2 == 1 then wh = true end
    local grp = rec and rec[2] or nil
    local ty = gd and gd.type
    if sid and ((grp and (grp == "crossbow" or W.GROUP[grp])) or ty == 2 or ty == 107) then
      local e = { sid = sid, name = tostring(gd.name or sid), data = gd, rec = rec, eq = eq, item = item }   -- ptr: frame (list of one character, dropped with the call)
      local sec = W.rd(function() return item.inventorySection end)
      if type(sec) == "string" and sec ~= "" then e.slot = sec end
      if forceEq then   -- an equipped weapon read through getPrimaryWeapon/getSecondaryWeapon: skip it when getAllItems gave it already
        for _, o in ipairs(list) do if o.sid == sid and o.eq and o.slot == e.slot then return end end
      end
      e.wide, e.high = W.num(function() return item.itemWidth end), W.num(function() return item.itemHeight end)
      e.xbow = grp == "crossbow" or ty == 107 or W.obj(function() return item:isCrossbow() end) ~= nil
      e.cat = (not e.xbow) and grp and W.GROUP[grp] or nil
      local w = W.obj(function() return item:isWeapon() end)
      if w then
        e.lvl = W.num(function() return w.level_0_100 end)
        if not e.lvl then local l = W.num(function() return w:getLevel01() end); e.lvl = l and l * 100 or nil end
        if not e.xbow then
          local c = W.num(function() return w.category end) or W.num(function() return w:getCategory() end)
          if c and W.SKILL[c] then e.cat = c end
          local cw = W.num(function() return w.combatWeight end)
          if cw and cw > 0 then e.weight = cw end
          e.atk = W.num(function() return w.modAttack end)
          local sw = W.obj(function() return w:isSword() end)
          if sw then
            local cut, blunt = W.num(function() return sw.cutDamage end), W.num(function() return sw.bluntDamage end)
            if cut and blunt and cut >= 0 and blunt >= 0 and cut + blunt > 0 then e.cut, e.blunt = cut, blunt end
            e.def = W.num(function() return sw.modDefence end)
          end
        end
      end
      list[#list + 1] = e
    end
  end
  local nall = 0
  for _, item in ipairs(inv:getAllItems()) do nall = nall + 1; add(item, false) end
  local nbase = #list
  -- equipped weapons: getAllItems is not proven to carry the slot items (a 30.11 pass saw "no weapon" in 90 % of the looks)
  local pw, sw = W.obj(function() return inv:getPrimaryWeapon() end), W.obj(function() return inv:getSecondaryWeapon() end)
  for _, w in ipairs({ pw or false, sw or false }) do
    if w then pcall(add, w, true) end
  end
  W.rdn = { all = nall, num = W.num(function() return inv:getNumItems() end), base = nbase, added = #list - nbase,
            prim = pw and "yes" or "no", sec = sw and "yes" or "no" }
  return list, wh
end
function NAT.WPN.stats(ch)
  local W = NAT.WPN
  local st = ch:getStats()
  if not st then return nil end
  local sk = { str = W.num(function() return st._strength end), dex = W.num(function() return st._dexterity end),
               unarmed = W.num(function() return st.unarmed end) }
  for cat, field in pairs(W.SKILL) do sk[cat] = W.num(function() return st[field] end) end
  return sk
end
function NAT.WPN.short(e, sk) return (sk and sk.str and e.weight) and math.max(0, e.weight - sk.str) or 0 end
-- one number per weapon for one character, on a given basis ("inst" | "grade" | "record"). inst follows the game's damage rule
-- (cut grows with weapon skill + dexterity, blunt with half the skill + 1.5 strength) as a ratio, so the engine's unit does not matter;
-- missing strength slows the swing down to half over 20 levels.
function NAT.WPN.rate(e, basis, sk)
  local S = (sk and e.cat and sk[e.cat]) or 0
  local speed = 1 - 0.5 * math.min(1, NAT.WPN.short(e, sk) / 20)
  if basis == "inst" then
    local D, T = (sk and sk.dex) or 0, (sk and sk.str) or 0
    local mods = 1 + math.max(-40, math.min(40, (e.atk or 0) + (e.def or 0))) / 100
    return (e.cut * (S + D + 40) + e.blunt * (0.5 * S + 1.5 * T + 40)) * speed * mods
  end
  local sc = e.rec[1]
  if basis == "grade" then sc = sc * (0.3 + 1.7 * math.max(0, math.min(100, e.lvl)) / 100) end
  return sc * (S + 40) * speed
end
function NAT.WPN.basis(a, b)
  local blind = a.sid == b.sid and a.lvl and b.lvl and a.lvl ~= b.lvl and a.cut == b.cut and a.blunt == b.blunt   -- the damage read ignores the grade
  if a.cut and b.cut and not (a.xbow or b.xbow or blind) then return "inst" end
  if a.rec and b.rec then
    if a.lvl and b.lvl then return "grade" end
    return "record"
  end
end
-- is cand clearly better than cur for this character? -> ratio, basis | nil
function NAT.WPN.better(cand, cur, sk)
  local W = NAT.WPN
  local basis = W.basis(cand, cur)
  if not basis then return nil end
  local need
  if cand.xbow then need = P.wpn_xbow_ratio or 1.2
  else
    if cand.cat and cand.cat == cur.cat then need = P.wpn_same_ratio or 1.1
    else   -- another class only with the skill known and not far behind the one in use
      local a, b = sk and cand.cat and sk[cand.cat], sk and cur.cat and sk[cur.cat]
      if not (a and b) or a < b - (P.wpn_skill_gap or 15) then return nil end
      need = P.wpn_cross_ratio or 1.35
    end
    if W.short(cand, sk) > math.max(P.wpn_short_max or 10, W.short(cur, sk)) then return nil end   -- too heavy for this one
  end
  local base = W.rate(cur, basis, sk)
  if base <= 0 then return nil end
  local ratio = W.rate(cand, basis, sk) / base
  if ratio < need then return nil end
  return ratio, basis
end
function NAT.WPN.fits(e, slot)   -- footprints seen in saves: hip up to 7 x 1, back up to 10 x 2
  if not (e.wide and e.high) then return slot == "back" end
  if slot == "hip" then return e.wide <= 7 and e.high <= 1 end
  return e.wide <= 10 and e.high <= 2
end
function NAT.WPN.ok_item(e, race, over)   -- the restrictions of the build: known flags, not off-world, race lock, town cap
  if not e.rec then return false end
  local fl = e.rec[3] or 0
  if fl % 2 == 1 then return false end
  if fl >= 2 and not race():find("whistler", 1, true) then return false end
  return not (over and over[e.sid])
end
-- -> { new, old (in the target slot, may be nil), cur (compared with, may be nil), slot, ratio, basis, hip_free } | nil, why
function NAT.WPN.plan(list, sk, race, over)
  local W = NAT.WPN
  local back, hip
  for _, e in ipairs(list) do
    if e.eq then
      if e.slot == "back" then back = e elseif e.slot == "hip" then hip = e else return nil, "slot unread" end
    end
  end
  local function pick(slot, cur, xbow)
    local cands = {}
    for _, e in ipairs(list) do
      if e ~= cur and e.xbow == xbow and (not e.eq or (not xbow and slot == "back" and e == hip)) and W.fits(e, slot) and W.ok_item(e, race, over) then
        cands[#cands + 1] = e
      end
    end
    local best, br, bb
    if cur then
      for _, e in ipairs(cands) do
        local r, b = W.better(e, cur, sk)
        if r and (not br or r > br) then best, br, bb = e, r, b end
      end
    else   -- nothing in hand: the best of what is carried, all on one basis
      local basis = "inst"
      for _, e in ipairs(cands) do
        if basis == "inst" and not e.cut then basis = "grade" end
        if basis == "grade" and not e.lvl then basis = "record" end
      end
      for _, e in ipairs(cands) do
        if W.short(e, sk) <= (P.wpn_short_max or 10) then
          local r = W.rate(e, basis, sk)
          if not br or r > br then best, br, bb = e, r, basis end
        end
      end
      br = nil
    end
    return best, br, bb
  end
  local slot, cur
  if back and back.xbow then
    if not (hip and hip.xbow) then slot, cur = "hip", hip end
  elseif back then slot, cur = "back", back
  elseif not (hip and hip.xbow) then slot, cur = "back", hip end
  if slot then
    local old
    if slot == "back" then old = back else old = hip end   -- not `and/or`: an empty back must stay empty-handed (nil)
    local new, r, b = pick(slot, cur, false)
    -- empty-handed and better with bare hands than with this weapon: a martial artist carrying loot
    if new and not (back or hip) and sk and (sk.unarmed or 0) >= 20 and sk.unarmed > ((new.cat and sk[new.cat]) or 0) then new = nil end
    if new then return { new = new, old = old, cur = cur, slot = slot, ratio = r, basis = b, hip_free = (hip == nil or new == hip) } end
  end
  for _, c in ipairs({ { "back", back }, { "hip", hip } }) do
    if c[2] and c[2].xbow then
      local new, r, b = pick(c[1], c[2], true)
      if new then return { new = new, old = c[2], cur = c[2], slot = c[1], ratio = r, basis = b, hip_free = false } end
    end
  end
  return nil
end
-- The move itself. One rule above all: an item the inventory may still hold is never added a second time (two references to one
-- item corrupt the heap, as in the crash of 17.11). So every add after a removal asks inv:hasItem first, an unreadable answer
-- counts as held, and equipItem is not used at all (the item would be outside every inventory).
-- 03.12: inv:hasItem(Item) failed under pcall on every move ever tried ("ErrorCode 0x000000", 6 of 6), so no weapon was ever taken.
-- Fallback: the item's own record Item:getInventoryWeAreIn() (a hand). Its owner = this inventory's owner -> held. An invalid hand
-- answers "not held" only for an item a removal has just returned (W.out[x], set by take, dropped before any add attempt: a silent
-- add may leave the handle unset, and "false" then would add the item twice) and after this channel matched a held item (wia_seen).
-- A removed item whose handle still names the owner = stale channel (W.stale): no further move this session. Another owner: unknown.
NAT.WPN.out = setmetatable({}, { __mode = "k" })
function NAT.WPN.where(inv, x)   -- true | false | nil, by the item's inventory handle
  local W = NAT.WPN
  if W.stale then return nil end
  local okh, h = pcall(function() return x:getInventoryWeAreIn() end)
  if not okh or h == nil then W.once("wia_read", "wpn probe getInventoryWeAreIn unreadable: " .. tostring(h)); return nil end
  local okv, valid = pcall(function() return h:isValid() end)
  if not okv then return nil end
  if valid ~= true then
    if W.wia_seen and W.out[x] then return false end
    if W.wia_seen then return nil end
    W.once("wia_unproven", "wpn probe getInventoryWeAreIn: invalid hand before any match (channel unproven, read as unknown)")
    return nil
  end
  local hs = W.rd(function() return h:toString() end)
  local os_ = W.rd(function() return inv.owner:getHandle():toString() end)
  if type(hs) ~= "string" or type(os_) ~= "string" then return nil end
  if hs == os_ then
    if not W.wia_seen then W.wia_seen = true; dlog("wpn probe getInventoryWeAreIn matched the owner: held read by the item handle") end
    return true
  end
  return nil   -- in another inventory: never "false" (adding it here would hold one item twice)
end
-- strict (the check before anything is taken out): without hasItem only the item handle counts, never the list, so every read after
-- a removal goes through a channel that has just answered for this very item (a removed item with an unknown state is never left).
-- 05.12: inv:hasItem answered boolean false for weapons read from this very inventory (equipped sections), so no move ever started
-- ("hasItem unreadable", every session). The sections own their items: InventorySection:hasItem(Item) per section of
-- inv:getAllSections() (KenshiLua BindingsReference). true = a section holds it; false = every section answered false; nil = unreadable.
function NAT.WPN.in_sections(inv, x)
  local W = NAT.WPN
  local secs = W.rd(function() return inv:getAllSections() end)
  if type(secs) ~= "table" and type(secs) ~= "userdata" then W.once("sec_read", "wpn probe getAllSections unreadable: " .. tostring(secs)); return nil end
  local n, unknown = 0, false
  local okl = pcall(function()
    for _, sec in ipairs(secs) do
      local ok, r = pcall(function() return sec:hasItem(x) end)
      if ok and r == true then
        if not W.sec_seen then W.sec_seen = true; dlog("wpn probe section hasItem: held read by the item's section") end
        n = -1; return
      end
      if ok and r == false then n = n + 1 else unknown = true end
    end
  end)
  if n == -1 then return true end
  if not okl or unknown or n == 0 then
    W.once("sec_unknown", string.format("wpn probe section hasItem unreadable or no sections (read as unknown): iterated=%s unknown=%s answered=%d",
      tostring(okl), tostring(unknown), n))
    return nil
  end
  if not W.out[x] then return nil end   -- same rule as by_handle: false only for an item a removal has just returned
  return false
end
-- 06.12: in game both hasItem reads still gave no answer ("section hasItem unreadable or no sections", taken 0). An equipped
-- weapon is read through getPrimaryWeapon/getSecondaryWeapon (a Weapon object), so the reads that found the item answer for it:
-- its handle among the handles of getAllItems and of the two weapon slots (the same reads NAT.WPN.items uses).
-- true = found; false = every read answered, every handle was readable and none matched; nil = anything unread.
-- The key of an item is also kept from before its removal (W.kof, set by take while the gate has just read it held), so "out"
-- after a removal never rests on reading the handle of a removed item.
NAT.WPN.kof = setmetatable({}, { __mode = "k" })
function NAT.WPN.hkey(x)
  local ok, s = pcall(function() return x:getHandle():toString() end)
  if ok and type(s) == "string" and s ~= "" then return s end
end
function NAT.WPN.by_handle(inv, x)
  local W = NAT.WPN
  local keys, any = {}, false
  local k0 = W.hkey(x)
  if k0 then keys[k0] = true; any = true end
  local k1 = W.kof[x]
  if k1 then keys[k1] = true; any = true end
  if not any then W.once("hnd_read", "wpn probe item handle unreadable (read as unknown)"); return nil end
  local unk = false
  local okl, found = pcall(function()
    for _, it in ipairs(inv:getAllItems()) do
      local k = W.hkey(it)
      if k and keys[k] then return true end
      if not k then unk = true end
    end
    return false
  end)
  if not okl then return nil end
  if found ~= true then
    for _, get in ipairs({ "getPrimaryWeapon", "getSecondaryWeapon" }) do
      local ok, w = pcall(function() return inv[get](inv) end)
      if not ok then return nil end
      if w and w ~= true then
        local k = W.hkey(w)
        if not k then return nil end
        if keys[k] then found = true; break end
      end
    end
  end
  if found == true then
    if not W.hnd_seen then W.hnd_seen = true; dlog("wpn probe by handle: held read by the item handle among the inventory reads") end
    return true
  end
  if unk then return nil end
  -- "not held" is believed only for an item a removal has just returned (W.out[x]); after an add was tried (section_add clears
  -- W.out[x]) the reads may lag behind a silent add, and false would let put_back add the item a second time (heap corruption)
  if not W.out[x] then W.once("hnd_nofalse", "wpn probe by handle: not found after an add was tried (read as unknown, no second add)"); return nil end
  return false
end
-- review 11.12: a boolean false of inv:hasItem is worthless for an equipped weapon (R2), so in that branch only the handle channel
-- or the sections may answer (the handles first: they read the same lists the item was found in); nothing answered = unknown
-- (nil), never false (false lets a caller add the item a second time).
function NAT.WPN.held(inv, x, strict)   -- true | false | nil (unreadable)
  local okv, v = pcall(function() return inv:hasItem(x) end)
  if okv and v == false then
    local s = NAT.WPN.in_sections(inv, x)
    if s == true then return true end
    local h = NAT.WPN.by_handle(inv, x)
    if h ~= nil then return h end
    return s
  end
  if not okv then
    NAT.WPN.once("held_err", "wpn probe hasItem failed (" .. tostring(v) .. "): held read by the item's inventory handle")
    local sc = NAT.WPN.in_sections(inv, x)
    if sc == true then return true end
    local h = NAT.WPN.by_handle(inv, x)
    if h ~= nil then return h end
    if sc ~= nil then return sc end
    local w = NAT.WPN.where(inv, x)
    if w ~= nil or strict then return w end
    local found = NAT.WPN.rd(function()
      for _, it in ipairs(inv:getAllItems()) do
        if it == x then return true end
      end
    end)
    if found then return true end
    return nil
  end
  if type(v) == "boolean" then return v end
  -- 30.11 21:23: hasItem answered a non-boolean for an item just read from this inventory (the binding has two overloads).
  -- A number is a count (0 = not held); anything else: look for the item in the list. Found = held; not found stays unknown
  -- (never "false": a false answer lets the caller add the item a second time).
  NAT.WPN.once("held_raw", "wpn probe hasItem: raw answer type " .. type(v) .. " " .. tostring(v))
  if type(v) == "number" then return v ~= 0 end
  local found = NAT.WPN.rd(function()
    for _, it in ipairs(inv:getAllItems()) do
      if it == x then return true end
    end
  end)
  if found then return true end
end
function NAT.WPN.section_add(inv, x, slot)   -- x is in no inventory -> true (it is there now) | false (refused) | nil (unknown)
  local ret
  NAT.WPN.out[x] = nil   -- an add is tried: from now on an invalid handle is no proof the item is out
  NAT.WPN.rd(function() ret = inv:getSection(slot):addItem(x, 1) end)   -- may place the item and still return nothing
  if ret == false then NAT.WPN.out[x] = true end   -- an explicit refusal by the engine: the item is still out, "not held" may be believed again
  local h = NAT.WPN.held(inv, x)
  if h == true or ret == true then return true end
  if h == false and ret == false then return false end   -- an explicit refusal, read by hasItem
  return nil
end
-- an item taken out goes back: its section, else the main grid (probe wpn_restore), else the ground (probe wpn_drop).
-- -> where it is: the section, "main", "ground", "held" (not added: already or maybe held), "lost" (no add worked)
function NAT.WPN.put_back(inv, x, slot)
  local W = NAT.WPN
  if W.held(inv, x) ~= false then return "held" end
  if slot and slot ~= "main" then
    local ok, r = W.probe("wpn_restore", function() return W.section_add(inv, x, slot) end)
    if ok and r == true then return slot end
    if W.held(inv, x) ~= false then return "held" end
  end
  W.out[x] = nil
  local ok, r = W.probe("wpn_restore", function() return inv:addItem(x, 1, false, false) end)
  if ok and r == true then return "main" end
  if ok and r == false then W.out[x] = true end   -- explicit refusal of the grid: still out
  local h = W.held(inv, x)
  if h ~= false then return h and "main" or "held" end
  ok, r = W.probe("wpn_drop", function() return inv:addItem(x, 1, true, false) end)   -- destroyOnFail stays false
  if ok then return r == true and "main" or "ground" end
  dlog("wpn FAIL: a weapon could not be given back: " .. tostring(r))
  return "lost"
end
-- take both out (never destroy), the new one into the slot, the old one to the free hip slot or the main grid; a failed step
-- puts back what was taken. -> true, where the new one sits, where the old one went | false, failed step
function NAT.WPN.move(inv, plan)
  local W = NAT.WPN
  local new, old = plan.new, plan.old
  -- the read every later step relies on, tried while both are certainly held
  if W.held(inv, new.item, true) ~= true or (old and W.held(inv, old.item, true) ~= true) then return false, "hasItem unreadable" end
  local function take(x, back_to)
    local key = W.kof[x] or W.hkey(x)   -- read while the gate has just read x held
    local got = W.obj(function() return inv:removeItemDontDestroy_returnsItem(x, 1, false) end)
    if got then W.out[got] = true; if key then W.kof[got] = key end end
    local hg = got and W.held(inv, got)
    if hg == false then return got end
    W.out[got or x] = nil
    if got and hg == nil then
      -- removed, and no read can say where the item is: it may be outside every inventory. No add (it might be held), no further move.
      W.stale = true
      if not W.lost_said then W.lost_said = true; dlog("wpn LOST " .. tostring(W.rd(function() return got.name end) or "?") .. ": removed, state unknown after the removal, no further move this session") end
    end
    if got and hg == true and W.wia_seen then
      W.stale = true
      dlog("wpn probe: a removed item still reads held by its inventory handle - item handle channel stale, no further move this session")
    end
    if not got then W.put_back(inv, x, back_to) end   -- no-op unless it left the inventory without being returned
    return nil
  end
  local o2, n2
  if old then o2 = take(old.item, plan.slot); if not o2 then return false, "take old" end end
  n2 = take(new.item, new.eq and new.slot or "main")
  if not n2 then
    if o2 then W.put_back(inv, o2, plan.slot) end
    return false, "take new"
  end
  local placed = W.section_add(inv, n2, plan.slot)
  if placed ~= true then
    local nw = W.put_back(inv, n2, new.eq and new.slot or "main")   -- skipped by itself when unknown
    local ow = o2 and W.put_back(inv, o2, plan.slot) or "-"
    return false, "equip new (new -> " .. nw .. ", old -> " .. ow .. ")"
  end
  local at = W.rd(function() return n2.inventorySection end)
  local went = "-"
  if o2 then
    local hip
    if plan.slot == "back" and plan.hip_free and W.fits(old, "hip") then hip = W.section_add(inv, o2, "hip") end
    if hip == true then went = "hip" else went = W.put_back(inv, o2, nil) end
  end
  return true, (type(at) == "string" and at ~= "") and at or plan.slot, went
end
function NAT.WPN.desc(e)
  if not e then return "nothing" end
  return string.format("%s [%s] L=%s cut=%s blunt=%s cls=%s kg=%s", e.name, e.sid, e.lvl and string.format("%.0f", e.lvl) or "?",
    e.cut and string.format("%.2f", e.cut) or "?", e.blunt and string.format("%.2f", e.blunt) or "?", tostring(e.cat or (e.xbow and "xbow") or "?"),
    e.weight and string.format("%.0f", e.weight) or "?")
end
-- one character; -> "swapped" | "failed" | "noroom" | "vetoed" | nil
function NAT.WPN.look(ch, r, gs)
  local W = NAT.WPN
  local oks, why = W.probe("wpn_state", function() return W.state(ch) end)
  if not oks then error("state: " .. tostring(why)) end
  if why then W.count(why); return nil end
  local oki, list, wh = W.probe("wpn_items", function() local i = ch:getInventory(); local l, w = W.items(i, gs); return l, w end)
  if not oki then error("items: " .. tostring(list)) end
  if wh then W.count("off-world wearer"); return nil end
  if #list == 0 then
    W.count("no weapon")
    if (W.nprobe or 0) < 3 and W.rdn then   -- first-call probe: what the reads see on an NPC counted unarmed
      W.nprobe = (W.nprobe or 0) + 1
      local x = W.rdn
      dlog(string.format("wpn probe no weapon: getNumItems=%s getAllItems=%s weapons(base)=%s added by equipped read=%s primary=%s secondary=%s hasWeaponEquipped=%s",
        tostring(x.num), tostring(x.all), tostring(x.base), tostring(x.added), x.prim, x.sec,
        tostring(W.rd(function() return ch:getInventory():hasWeaponEquipped() end))))
    end
    return nil
  end
  if W.rdn and W.rdn.added > 0 and (W.nadd or 0) < 3 then
    W.nadd = (W.nadd or 0) + 1
    dlog(string.format("wpn probe equipped read: getNumItems=%s getAllItems=%s base weapons=%s added=%s", tostring(W.rdn.num), tostring(W.rdn.all), tostring(W.rdn.base), tostring(W.rdn.added)))
  end
  local spare = 0
  for _, e in ipairs(list) do if not e.eq or e.slot == "hip" then spare = spare + 1 end end
  if spare == 0 then W.count("nothing spare"); return nil end
  local okk, sk = W.probe("wpn_stats", function() return W.stats(ch) end)
  if not okk then W.once("stats", "wpn: skills unreadable (" .. tostring(sk) .. "): only same-class changes"); sk = nil end
  local e1 = list[1]
  W.once("read", string.format("wpn read (first): %s eq=%s slot=%s size=%sx%s | str=%s dex=%s skill=%s", W.desc(e1), tostring(e1.eq),
    tostring(e1.slot), tostring(e1.wide), tostring(e1.high), tostring(sk and sk.str), tostring(sk and sk.dex), tostring(sk and e1.cat and sk[e1.cat])))
  local rn
  local function race() rn = rn or race_name(ch); return rn end
  local plan, nope = W.plan(list, sk, race, NAT.GEAR.at(r.x, r.z))
  if nope then W.once("plan_" .. nope, "wpn FAIL: " .. nope .. " (" .. W.desc(e1) .. ")") end
  if not plan then W.count(nope or "none better"); return nil end
  local inv = ch:getInventory()
  -- the engine's own veto (a missing arm and the like): trusted only when it accepts the weapon now in use
  if plan.cur then
    local okc, veto = W.probe("wpn_can", function()
      local ai = ch:getAI()
      return ai:canUseWeapon(plan.cur.item) == true and ai:canUseWeapon(plan.new.item) == false
    end)
    if okc and veto == true then W.n.vetoed = W.n.vetoed + 1; return "vetoed" end
    if not okc then W.once("can", "wpn: canUseWeapon unavailable (" .. tostring(veto) .. ")") end
  else   -- nothing to test the veto against: the engine must not refuse the new one
    local okc, can = W.probe("wpn_can", function() return ch:getAI():canUseWeapon(plan.new.item) end)
    if not okc then W.once("can", "wpn: canUseWeapon unavailable (" .. tostring(can) .. ")"); W.count("use unchecked"); return nil end
    if can == false then W.n.vetoed = W.n.vetoed + 1; return "vetoed" end
  end
  local old = plan.old
  if old then   -- the old one may end in the grid (also when the hip refuses it): is there room
    local frees = not plan.new.eq and plan.new.wide and old.wide and plan.new.wide >= old.wide and plan.new.high >= old.high
    if not frees then
      local okr, room = W.probe("wpn_room", function() return inv:getSection("main"):hasRoomForItem(old.data, 1) end)
      if not okr or room ~= true then
        W.n.noroom = W.n.noroom + 1
        if not okr then W.once("room", "wpn FAIL: room check (" .. tostring(room) .. ")") end
        return "noroom"
      end
    end
  end
  local name = tostring(W.rd(function() return ch:getName() end) or "?")
  local who = string.format("%s (%s %s)", name, tostring(r.fid), tostring(r.pkey))
  local okm, done, at, went = W.probe("wpn_move", function() return W.move(inv, plan) end)
  if okm and done then
    W.n.swapped = W.n.swapped + 1; W.streak = 0
    dlog(string.format("wpn ok: %s takes %s into %s, over %s (%s x%s); old -> %s", who, W.desc(plan.new), at, W.desc(plan.cur),
      tostring(plan.basis), plan.ratio and string.format("%.2f", plan.ratio) or "-", went))
    return "swapped"
  end
  W.n.failed = W.n.failed + 1; W.streak = W.streak + 1
  dlog(string.format("wpn FAIL: %s %s: new %s, old %s", who, tostring(okm and at or done), W.desc(plan.new), W.desc(plan.old)))
  if W.streak >= (P.wpn_fail_streak or 3) then
    W.streak = 0; W.pause = os.clock() + (P.wpn_fail_pause or 1800)
    dlog("wpn: moves keep failing, pause " .. tostring(P.wpn_fail_pause or 1800) .. " s")
  end
  return "failed"
end
-- T-003 porters carry shop goods: the cargo of an active KMM_Town job is not theirs to wield
function NAT.WPN.porter(h)
  local t = rawget(_G, "KMM_Town")
  if not (t and t.carrying) then return false end
  local ok, v = pcall(t.carrying, h)
  return not ok or v == true
end
function NAT.WPN.summary()
  local W = NAT.WPN
  local keys, parts = {}, {}
  for k in pairs(W.skip) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do parts[#parts + 1] = k .. "=" .. W.skip[k] end
  return string.format("wpn: looked %d, taken %d, failed %d, no room %d, vetoed %d, errors %d; skipped: %s",
    W.n.looked, W.n.swapped, W.n.failed, W.n.noroom, W.n.vetoed, W.errs, #parts > 0 and table.concat(parts, ", ") or "-")
end
function NAT.WPN.pass(px, pz)
  local W = NAT.WPN
  if P.wpn_enabled == false then return end
  local now = os.clock()
  if now < W.pause then return end
  local gs = gear_scores()
  if not gs then W.once("table", "wpn FAIL: gear_scores.json not read"); return end
  local ok, why = W.allowed()
  if not ok then W.once("off", "wpn FAIL: pass not allowed: " .. tostring(why)); return end
  local ep = PACE.epoch()
  if W.ep ~= ep then W.ep, W.cd, W.ncd, W.cur = ep, {}, 0, 0 end
  local pf = CFG.player_faction
  local list = get_snap(snap_ttl()).list
  local n, looked, handles = #list, 0, 0
  local start = W.cur
  for k = 1, n do
    local i = (start + k - 1) % n + 1
    local r = list[i]
    W.cur = i
    if not r.dead and r.fid and r.fid ~= pf and dist(px, pz, r.x, r.z) <= (P.wpn_radius or 8000) then
      handles = handles + 1
      local h
      if r.pkey == "" then W.count("no squad")   -- trader or not cannot be told
      elseif r.down then W.count("down")
      elseif pkf(r, "trader") then W.count("trader")
      else h = r.h end
      if h and W.porter(h) then W.count("porter"); h = nil end
      if h and now >= (W.cd[h] or -1e9) then
        if W.ncd > 3000 then W.cd, W.ncd = {}, 0 end
        if not W.cd[h] then W.ncd = W.ncd + 1 end
        W.cd[h] = now + (P.wpn_look_gap or 120)
        local okl, res
        if W.rd(function() return r.ch:isAnimal() end) then   -- returns the animal object, nil for people; not a look
          W.count("animal")
        else
          looked = looked + 1; W.n.looked = W.n.looked + 1
          okl, res = pcall(W.look, r.ch, r, gs)
        end
        if okl == nil then   -- an animal: nothing more
        elseif not okl then
          W.errs = W.errs + 1
          if W.errs <= 5 then dlog("wpn FAIL: " .. tostring(res)) end
        elseif res then
          W.cd[h] = now + (res == "swapped" and (P.wpn_swap_gap or 600) or (P.wpn_fail_gap or 1800))
          if res == "swapped" or res == "failed" then break end   -- one inventory change per pass
        end
      end
    end
    if looked >= (P.wpn_look_per_pass or 4) or handles >= (P.wpn_handles_per_pass or 40) then break end
  end
  if (W.n.looked > 0 or next(W.skip)) and now - W.t_sum >= (P.wpn_report_seconds or 600) then
    W.t_sum = now
    dlog(W.summary())
  end
end

local function loot_finish(key, e)
  LT[key] = nil; nlt = nlt - 1
  if LREP[key] then return end
  local total = 0
  for _, n in pairs(e.gain) do total = total + math.max(0, n) end
  if total <= 0 or not e.victim then return end
  if nrep > 400 then LREP, nrep = {}, 0 end
  LREP[key] = true; nrep = nrep + 1
  local upi = (CFG.params.stock and CFG.params.stock.units_per_item) or {}
  for c, n in pairs(e.gain) do
    if n > 0 then pcall(C.loot_add, e.fid, c, n * (upi[c] or 1), e.victim) end
  end
  gstat.carried = gstat.carried + 1
  local lname = (C.name_known or C.name)(e.fid)   -- an event without a faction name is not told (T-011 A1)
  if lname then C.emit({ type = "loot_carried", a = e.fid, b = e.victim, n = total,   -- ptr: key (faction id)
           text = string.format("A band of %s hauls plunder from a fight and heads for a market.", lname) })
  else gstat.carried_untold = (gstat.carried_untold or 0) + 1 end
    -- TRADE: where the loot will be carried - the nearest NON-hostile town with a shop (only log/diagnostics: the API gives no orders to the squad)
  local dest = "?"
  pcall(function()
    local g1 = e.lx and e or nil
    if not g1 then return end
    local best, bd
    for _, t in ipairs(C.towns()) do
      if t.x and t.owner and (t.kind == "city" or t.kind == "town") and (t.owner == e.fid or C.rel(e.fid, t.owner) > -30) and not (t.mine == true) then
        local d = dist(e.lx, e.lz, t.x, t.z)
        if not bd or d < bd then best, bd = t, d end
      end
    end
    if best then dest = string.format("%s (%.0f away)", tostring(best.name), bd) end
  end)
  dlog(string.format("loot carried: %s from %s n=%d, nearest friendly market: %s", tostring(e.fid), tostring(e.victim), total, dest))
end

local function loot_scan(px, pz)
  if P.loot_enabled == false then return end
  local R = P.loot_radius or 5000
  local FR = P.loot_fight_radius or 1500
  local PR = P.loot_player_radius or 2000
  local now = os.clock()
  local pf = CFG.player_faction
  local pcs = {}
  local okp, all = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
  if okp then for _, pc in pairs(all) do local x, z = xz(pc:getPosition()); if x then pcs[#pcs + 1] = { x, z } end end end
  local downed, groups, dead_keys = {}, {}, {}
  for _, r in ipairs(get_snap(snap_ttl()).list) do
    local fid, cx, cz = r.fid, r.x, r.z
    if fid and dist(px, pz, cx, cz) <= R then
      local key = r.pl and r.pkey or ""
      if r.down then
        downed[#downed + 1] = { x = cx, z = cz, fid = fid }
        if key ~= "" then dead_keys[key] = true end
      elseif key ~= "" and fid ~= pf then
        local g = groups[key]
        if not g then g = { fid = fid, chars = {} }; groups[key] = g end
        g.chars[#g.chars + 1] = { ch = r.ch, x = cx, z = cz, r = r }   -- S5: the handle lazily (r.h) - only for those whose inventory we look at ; ptr: frame (this scan's groups)
      end
    end
  end
  if nlt == 0 and #downed == 0 then return end   -- S5: neither victims nor tracked squads - no work further
  local function victim_near(g)   -- a foreign faction lies near the squad, and not at the player
    for _, d in ipairs(downed) do
      if d.fid ~= g.fid and d.fid ~= pf then
        local near_p = false
        for _, p in ipairs(pcs) do if dist(p[1], p[2], d.x, d.z) <= PR then near_p = true; break end end
        if not near_p then
          for _, c in ipairs(g.chars) do if dist(c.x, c.z, d.x, d.z) <= FR then return d.fid end end
        end
      end
    end
  end
  local budget = P.loot_equip_per_pass or 2
  local maxn = P.loot_max_squads or 12
  for key, g in pairs(groups) do
    local e = LT[key]
    local v = victim_near(g)
    if not e and v and nlt < maxn and not LREP[key] then
      e = { fid = g.fid, victim = v, t0 = now, gain = {}, base = {}, seen = now }   -- ptr: key (faction id)
      LT[key] = e; nlt = nlt + 1; gstat.tracked = gstat.tracked + 1
    end
    if e then
      e.seen = now
      if v then e.victim = e.victim or v end
      if g.chars[1] then e.lx, e.lz = g.chars[1].x, g.chars[1].z end
      local window = (now - e.t0) <= (P.loot_window_seconds or 400)
      for i = 1, math.min(#g.chars, P.loot_chars_per_squad or 8) do
        local c = g.chars[i]
        c.h = c.h or c.r.h
        local okS, snap = pcall(function() return inv_snapshot(c.ch:getInventory()) end)
        if okS and snap then
          local prev = e.base[c.h]
          e.base[c.h] = snap
          if prev and window then
            local armsgain = false
            for cat, n in pairs(snap) do
              local d = n - (prev[cat] or 0)
              if d > 0 then
                e.gain[cat] = (e.gain[cat] or 0) + math.min(d, 60)
                if cat == "armor" or cat == "weapons" then armsgain = true end
              end
            end
            if armsgain and budget > 0 then
              local inv = c.ch:getInventory()
              local done, ncat, ocat = g_equip(c.ch, inv, now, c.h, c.x, c.z)
              if done then
                budget = budget - 1; gstat.equipped = gstat.equipped + 1
                if ncat then e.gain[ncat] = (e.gain[ncat] or 0) - 1 end     -- the worn is not sold
                if ocat then e.gain[ocat] = (e.gain[ocat] or 0) + 1 end     -- the taken-off old one is ordinary loot
                e.base[c.h] = nil
              end
            end
          end
        end
      end
    end
  end
  for key, e in pairs(LT) do
    if not groups[key] then
      if dead_keys[key] then LT[key] = nil; nlt = nlt - 1            -- the squad fell: the loot does not go away
      elseif now - e.seen >= (P.loot_leave_seconds or 10) then loot_finish(key, e)
      end
    elseif now - e.t0 > (P.loot_max_track_seconds or 900) then loot_finish(key, e)
    end
  end
end

---------------------------------------------------------------------------------------------- tick
local last_ev, t_tick, t_prices, t_base, t_tier, t_dead, t_lost, t_loot = 0, 0, 0, 0, 0, 0, 0, 0
local t_beat   -- S5: number of the snapshot beat
-- REV2: a raid on the player's base waits until one of the player's characters is near the base (otherwise the base is not loaded and the raiders have nothing to storm);
-- not waited within base_hold_days -> an abstract outcome "empty" (the raiders' loot), a real theft from the base containers - the plugin (NEEDS_REKENSHI REV2).
function NAT.base_target(job)
  local B = C.state().base
  local gx, gz
  if job.why == "ore" then
    gx, gz = job.tx, job.tz
  elseif B and B.known then
    gx, gz = B.x, B.z
  end
  if not (gx and gz) or NAT.walled(gx, gz) then return nil end
  return gx, gz
end
function NAT.base_gate(job, pcs_xz)
  local gx, gz = NAT.base_target(job)
  if not gx then return "invalid" end
  for _, p in ipairs(pcs_xz) do if dist(p[1], p[2], gx, gz) <= (P.base_near or 7000) then return "go" end end
  if vday() - (job.day or vday()) > (P.base_hold_days or 10) then return "expired" end
  return "wait"
end
-- ROADS: 1-2 game days before a raid on the base, the raider's scouts appear out of sight near the base and go back; the raid itself waits rel_day
function NAT.scout_step(job, now)   -- "go" | "hold" | "spawned"
  if not roads_on("scouts") then return "go" end
  if job.rel_day then return (vday() >= job.rel_day) and "go" or "hold" end
  local gx, gz = NAT.base_target(job)
  local sid = gx and tier_sid(job.fid, -9)
  if not sid then job.rel_day = vday(); return "go" end
  local pcs = pc_xz()
  local bx, bz = gx, gz
  local rmin = P.scout_r_min or 2500
  local sx, sz = pick_unseen(pcs, function() local a = math.random() * 2 * math.pi; local r = rmin + math.random() * 2000; return bx + r * math.cos(a), bz + r * math.sin(a) end)
  if not sx then
    job.stries = (job.stries or 0) + 1
    if job.stries > (P.unseen_retry_max or 20) then job.rel_day = vday(); return "go" end
    job.at = now + (P.unseen_retry_seconds or 20)
    return "hold"
  end
  local fx, fz = C.fpos(job.fid)
  if not fx then for _, t in ipairs(C.towns()) do if t.owner == job.fid and t.x then fx, fz = t.x, t.z; break end end end   -- no faction centre: any of its towns
  local home = fx and town_of(job.fid, fx, fz) or nil
  local pl
  pl, home = spawn(job.fid, sid, sx, 0, sz, math.random(1, 2), nil, home)   -- 1-2 scouts, the target is their own town (they go back)
  if not pl then job.rel_day = vday(); return "go" end   -- no scouts (template): the raid goes without a herald, as at a point refusal
  local led = home and NAT.apply(pl, "scout", job.fid, "travel", false)
  trv_register("scout", job.fid, pl, sx, sz, nil, nil, fx, fz, led)
  local lead = (RP().scout_lead_min or 1) + math.random() * ((RP().scout_lead_max or 2) - (RP().scout_lead_min or 1))
  job.rel_day = vday() + lead
  C.emit({ type = "raid_scout", a = job.fid, base = { x = bx, z = bz }, lead_days = lead })
  stats.spawned = stats.spawned + 1; stats.by_kind.scout = (stats.by_kind.scout or 0) + 1
  dlog(string.format("raid scout: %s near base, raid in %.1f days", tostring(job.fid), lead))
  return "spawned"
end
function NAT.br_scan(px, pz, snap)
  if #BR == 0 then return end
  local now = os.clock()
  local info = kinfo(snap or get_snap(snap_ttl()))
  for i = #BR, 1, -1 do
    local r = BR[i]
    if now - r.t0 > (P.base_raid_ttl_seconds or 1500) then table.remove(BR, i)
    else
      if #r.keys == 0 then   -- spawn did not return a platoon: we take foreign squads of this faction at the spawn point
        for k, e in pairs(info) do if e.fid == r.fid and not e.trader and e.x and dist(e.x, e.z, r.x, r.z) <= 3000 then r.keys[#r.keys + 1] = k end end
      end
      local alive, dead = 0, 0
      for _, k in ipairs(r.keys) do local e = info[k]; if e then alive = alive + e.alive; dead = dead + e.dead end end
      if alive > 0 then r.seen = true end
      if r.seen and alive == 0 and dead > 0 then
        table.remove(BR, i)
        stats.base_repelled = (stats.base_repelled or 0) + 1
        pcall(C.base_result, "repelled", r.fid)
        dlog("base raid repelled: " .. tostring(r.fid))
      end
    end
  end
end

-- arrival of travellers: at the target or left the loaded zone toward it -> a quiet despawn out of sight + crediting the numbers; died - the cargo is lost
local function trv_finish(t)
  if t.id then C.road_arrive(t.id, "visible")
  else C.emit({ type = "traveler_arrived", a = t.fid, fid = t.fid, kind = t.kind, from = t.from, to = t.to, how = "visible" }) end
  stats.arrived = (stats.arrived or 0) + 1
end
local function trv_scan(px, pz, snap)
  if #TRV == 0 then return end
  local now = os.clock()
  local info = kinfo(snap or get_snap(snap_ttl()))
  local pcs = pc_xz()
  local R = RP()
  local umin = P.unseen_min or 3500
  for i = #TRV, 1, -1 do
    local t = TRV[i]
    if not t.key then
      for k, e in pairs(info) do
        if e.fid == t.fid and e.ax and dist(e.ax, e.az, t.sx, t.sz) <= 2500 and (e.trader and true or false) == (t.kind == "caravan") then t.key = k; break end
      end
    end
    local e = t.key and info[t.key]
    local expired = now - t.t0 > (R.trv_ttl_seconds or 1500)
    local near = 1e9
    if e and e.alive > 0 then
      t.seen, t.lx, t.lz, t.ls = true, e.ax, e.az, now
      for _, p in ipairs(pcs) do near = math.min(near, dist(e.ax, e.az, p[1], p[2])) end
      local d = t.tx and dist(e.ax, e.az, t.tx, t.tz)
      local arrived = expired or (d and (d <= (R.arrive_radius or 2200) or (near >= (R.leave_dist or 7500) and t.d0 and d <= t.d0 - 2000)))
      if arrived and NAT.has(t.key) then   -- U1: a permanent core squad - credited without own despawn, then the engine leads it
        NAT.n.arrive = NAT.n.arrive + 1
        trv_finish(t); table.remove(TRV, i)
      elseif arrived and near >= umin then   -- a quiet despawn only out of sight (a temporary one - also under a core package, otherwise they pile up at the player)
        for _, ch in ipairs(e.chars) do pcall(function() if not ch:isDead() then ch:declareDead() end end) end
        trv_finish(t); table.remove(TRV, i)
      elseif now - t.t0 > 2 * (R.trv_ttl_seconds or 1500) then table.remove(TRV, i) end
    elseif e and e.alive == 0 and e.dead > 0 and t.seen then
      if t.id then C.road_lost(t.id) end
      pcall(RD.loss, t.fid, t.lx, t.lz)
      stats.traveler_lost = (stats.traveler_lost or 0) + 1
      table.remove(TRV, i)
    elseif t.seen and t.ls and now - t.ls > 10 then   -- vanished from the loaded zone alive: went on by itself
      trv_finish(t); table.remove(TRV, i)
    elseif expired or (not t.seen and now - t.t0 > 180) then table.remove(TRV, i) end   -- not found: the conductor's journal will credit it by term itself
  end
end
local g_trvscan = guarded("traveler_scan", trv_scan)
RD.g_hz = guarded("road_hazard_scan", function(snap, px, pz) RD.scan(snap); RD.ASN.probe_step(snap, px, pz); RD.ASN.follow(snap) end)
RD.g_asn = guarded("assassin_step", function() return RD.ASN.step() end)
local t_grid, t_trib, t_bnt = 0, 0, 0
local trib_next = {}
local g_roadgrid = guarded("road_grid", function() for _, p in ipairs(pc_xz()) do C.road_visit(p[1], p[2]) end end)
local g_tribute = guarded("road_tribute", function(px, pz)   -- tribute collectors of a suzerain go to the vassal (DIPLO), cooldown in the conductor
  if not (roads_on("tribute") and roads_on("couriers") and C.tribute_pairs) or #Q >= 3 then return end
  local pf, now = CFG.player_faction, os.clock()
  local towns   -- built once per pass, on the first pair that needs it
  for _, pr in ipairs(C.tribute_pairs()) do
    local a, b = pr[1], pr[2]
    local key = a .. "|" .. b
    if a ~= pf and b ~= pf and TR.factions[a] and (trib_next[key] or 0) <= now then
      towns = towns or C.towns()
      for _, t in ipairs(towns) do
        if t.owner == b and t.x and dist(px, pz, t.x, t.z) <= (RP().tribute_radius or 30000) then
          trib_next[key] = now + 300
          enqueue({ kind = "courier", fid = a, b = b, why = "tribute", ev = 0 })
          return
        end
      end
    end
  end
end)

local g_events = guarded("events", function(px, pz)
  local evs = C.state().events
  for _, ev in ipairs(evs) do
    if ev.id > last_ev then last_ev = ev.id; pcall(RD.ASN.on_ev, ev); on_event(ev, px, pz) end
  end
  while #ALQ > 0 do on_event(table.remove(ALQ, 1), px, pz) end
end)
local g_spawn = guarded("spawn", function(px, pz, py, pc)
  day_roll()
  if #Q == 0 then return end
  local now = os.clock()
  if now - last_spawn < (P.min_gap_seconds or 75) then return end
  if day_count >= (P.max_per_day or 8) then return end
  for i = #Q, 1, -1 do   -- wealth gate: the squad stayed poor and weak until the term - the trace is cancelled (the world does not wait forever)
    local j = Q[i]
    if j.poor_gate and j.pg_until and now > j.pg_until and PACE.poor() then
      table.remove(Q, i); stats.skipped_poor = (stats.skipped_poor or 0) + 1
      dlog(string.format("trace %s dropped: %s - player squad stayed poor and weak", tostring(j.kind), tostring(j.why)))
    end
  end
  local best, bs = nil, -1   -- PACE: the best ready non-base_raid by score; base_raid is handled the old way (gate/scouting) and is more important than all
  local full = NAT.full()   -- U1: the player already has nat_live_max live temporary core squads - only non-critical ones wait
  for i, job in ipairs(Q) do
    if job.kind ~= "base_raid" and (not job.at or now >= job.at) and not (job.day_at and NAT.day() < job.day_at) and not (full and PACE.class(job) ~= "critical") then
      if PACE.blocked(job, now) then PACE.waited_host = PACE.waited_host + 1
      else local sc = PACE.score(job, now); if sc > bs then best, bs = i, sc end end
    end
  end
  for i, job in ipairs(Q) do
    if job.kind == "base_raid" or i == best then
    local gate = (job.kind == "base_raid") and NAT.base_gate(job, pc_xz()) or "go"
    if gate == "invalid" then
      table.remove(Q, i)
      stats.skipped_no_base = (stats.skipped_no_base or 0) + 1
      return
    end
    if gate == "expired" then
      table.remove(Q, i)
      stats.base_unattended = (stats.base_unattended or 0) + 1
      pcall(C.base_result, "unattended", job.fid)
      return
    end
    local sg = "go"
    if gate == "go" and job.kind == "base_raid" and (not job.at or now >= job.at) then
      sg = NAT.scout_step(job, now)
      if sg == "spawned" then last_spawn = now; day_count = day_count + 1; return end
    end
    if gate == "go" and sg == "go" and (not job.at or now >= job.at) then
      table.remove(Q, i)
      local okj, why = do_job(job, px, pz, py, pc)
      if okj then last_spawn = now; day_count = day_count + 1; PACE.took(job, now)
      elseif why == "offworld" then   -- T-013: an off-world squad does not go to a target in a town: the request is removed, the EXT budget returns
        stats.offworld_drop = (stats.offworld_drop or 0) + 1
        if job.kind == "ext" then
          EXTB.n = math.max(0, EXTB.n - 1)
          local tg = job.tag or "?"; EXTB.tag[tg] = math.max(0, (EXTB.tag[tg] or 1) - 1)
        end
      elseif why == "hzwait" then   -- E6: the road is closed by beasts or wrecks: the caravan trip waits a fraction of a day (max_waits, then it goes escorted)
        job.day_at = NAT.day() + RD.RC("road_hazard", "wait_days", 0.25); table.insert(Q, i, job)
      elseif why == "townwait" then   -- T-015 L2: the player stays at the target town: no retry is counted, the job waits until its own deadline
        job.tw_until = job.tw_until or (now + (P.first_hour_town_wait_seconds or 5400))
        if now <= job.tw_until then job.at = now + (P.unseen_retry_seconds or 20); table.insert(Q, i, job)
        else dlog(string.format("trace %s dropped: %s (%s), waited %.0f s", tostring(job.tag or job.kind), tostring(job.why), tostring(job.gname), P.first_hour_town_wait_seconds or 5400)) end
      elseif why == "nopoint" or why == "colpool" then   -- no valid point out of sight: we do not spawn closer, we retry later (column pool full - in game days)
        job.tries = (job.tries or 0) + 1
        local cp = why == "colpool"
        if job.tries <= (cp and (P.col_pool_max or 6) or (P.unseen_retry_max or 20)) then
          if cp then job.day_at = NAT.day() + (P.col_pool_days or 0.5) else job.at = now + (P.unseen_retry_seconds or 20) end
          table.insert(Q, i, job)
        elseif job.gname then   -- T-007: a request at the walls is finally abandoned: the reason into the log, the EXT budget returns
          if job.gd then dlog(string.format("trace %s dropped: no unseen point at %s (player d=%s)", tostring(job.tag or job.kind), tostring(job.gname), string.format("%.0f", job.gd)))
          else dlog(string.format("trace %s dropped: %s", tostring(job.tag or job.kind), tostring(job.gname))) end
          if job.kind == "ext" then
            EXTB.n = math.max(0, EXTB.n - 1)
            local tg = job.tag or "?"; EXTB.tag[tg] = math.max(0, (EXTB.tag[tg] or 1) - 1)
          end
        else   -- T-015 L2: a job without a reason line was dropped silently after its retries (the first-hour band)
          stats.dropped_nopoint = (stats.dropped_nopoint or 0) + 1
          dlog(string.format("trace %s dropped: %s - no unseen point after %d tries", tostring(job.tag or job.kind), tostring(job.why or job.kind), job.tries - 1))
        end
      end
      return
    end
    end
  end
end)
local g_bounty = guarded("bounty", function() return BNT.step() end)
local g_brscan = guarded("base_raid_scan", NAT.br_scan)
local g_dead = guarded("dead_caravans", kill_dead_caravans)
local g_prices = guarded("prices", prices)
local g_lost = guarded("caravan_lost", lost_scan)
local g_loot = guarded("loot_scan", loot_scan)
NAT.gw = guarded("weapon_pass", NAT.WPN.pass)
local g_base = guarded("base_track", base_track)
local g_tier = guarded("tier_watch", tier_watch)
local g_first = guarded("first_hour", first_hour)
local g_pko = guarded("pace_ko", PACE.ko_step)
local g_her = guarded("herald", PACE.herald_step)
local g_visible = guarded("visible", visible_materialize)
local g_vsub = guarded("visible_sub", visible_sub)
local g_amb = guarded("ambush", amb_materialize)
local g_ambscan = guarded("ambush_scan", amb_scan)
local g_arrive = guarded("arrive", arrive_materialize)
NAT.g = guarded("native_release", NAT.step)   -- U1: release of permanent Traces squads by term
NAT.gc = guarded("native_live", function(snap) return NAT.count(kinfo(snap or get_snap(snap_ttl()))) end)
local function scan_window(px, pz)   -- lost + amb + br share one snapshot (one walk instead of three)
  local ok, snap = pcall(get_snap, snap_ttl())
  if not ok then snap = nil end   -- API error: each function itself addresses the snapshot and disables itself under its own name
  g_lost(px, pz, snap); g_ambscan(px, pz, snap); g_brscan(px, pz, snap); g_trvscan(px, pz, snap); RD.g_hz(snap, px, pz)
  if #NAT.tmp > 0 then NAT.gc(snap) end   -- U1: live temporary squads under a core package near the player
end

local function tick_a(px, pz, py, pc)   -- the one-second tick, the part before the snapshot scans
  if last_ev == 0 then   -- old events before entering the world are not traces
    local evs = C.state().events
    last_ev = (#evs > 0) and evs[#evs].id or 0
    if last_ev == 0 then last_ev = -1 end
    g_first(px, pz)
  end
  g_pko(os.clock())
  g_her(px, pz, os.clock())
  g_events(px, pz)
  g_spawn(px, pz, py, pc)
  g_vsub()
  g_visible(px, pz, py)
  g_amb(px, pz, py)
  g_arrive(px, pz, py)
end
local function tick_b(now, px, pz)   -- the one-second tick, the part after the scans
  if now - t_base >= 30 then t_base = now; g_base() end
  if now - t_tier >= 20 then t_tier = now; g_tier(px, pz) end
  if now - t_grid >= (RP().grid_seconds or 8) then t_grid = now; g_roadgrid() end
  if now - t_trib >= 60 then t_trib = now; g_tribute(px, pz) end
  if now - t_bnt >= 20 then t_bnt = now; g_bounty(); RD.g_asn() end
  NAT.g()
end
local function scans(now, sm, beat, px, pz)   -- scans by snapshot: in game (sm) by beats, offline without a frame stamp - by their own periods, as before
  if sm then
    if #dead_watch > 0 and beat_due(beat, P.dead_scan_seconds or 4) then t_dead = now; g_dead() end
    if beat_due(beat, P.lost_scan_seconds or 5) then t_lost = now; scan_window(px, pz) end
    -- R9: the dead, lost, loot and weapon scans (periods 4-6 s) all fell on the same even beat, one frame: loot and weapons take the other one
    if beat_due(beat, P.loot_scan_seconds or 6, 1) then t_loot = now; g_loot(px, pz) end
    if beat_due(beat, P.wpn_scan_seconds or 6, 1) then NAT.gw(px, pz) end
    if beat_due(beat, P.price_seconds or 20) then t_prices = now; g_prices(px, pz) end
  else
    if now - t_dead >= (P.dead_scan_seconds or 4) then t_dead = now; g_dead() end
    if now - t_lost >= (P.lost_scan_seconds or 5) then t_lost = now; scan_window(px, pz) end
    if now - t_loot >= (P.loot_scan_seconds or 6) then t_loot = now; g_loot(px, pz) end
    if now - (NAT.t_wpn or 0) >= (P.wpn_scan_seconds or 6) then NAT.t_wpn = now; NAT.gw(px, pz) end
    if now - t_prices >= (P.price_seconds or 20) then t_prices = now; g_prices(px, pz) end
  end
end
local function tick()
  if not init() or not P.enabled then return end
  if not probe_set and C.set_ambush_probe then probe_set = true; C.set_ambush_probe(function(a, b, t, id) return amb_probe(a, b, t, id) end) end
  local now = os.clock()
  local full = now - t_tick >= 1      -- the one-second tick, as before
  local sm = stamp_mode()
  local beat = math.floor(now / SNAP_BEAT)
  local bf = sm and beat ~= t_beat    -- S5: the first frame of the snapshot beat (scans by snapshot - only here, together with Self/Stock)
  if not (full or bf) then return end
  if bf then t_beat = beat end
  if full then t_tick = now end
  if not C.state() then return end
  local px, pz, py, pc = player_pos()
  if not px then return end
  PXZ[1], PXZ[2] = px, pz
  if full then tick_a(px, pz, py, pc) end
  if bf or (full and not sm) then scans(now, sm, beat, px, pz) end
  if full then tick_b(now, px, pz) end
end

if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function(...) if _G.KMM_Gov then return KMM_Gov.run("traces", tick, ...) else return tick(...) end end)) end

KMM_Traces = {
  queue = function() return Q end,
  stats = function() return stats end,
  weather = function() return weather_check() end,
  disabled = function() return DISABLED end,
  _tick = function() tick() end,
  item_tiers = function() return TR and TR.item_tiers or nil end,   -- S5: Self takes the parsed traces.json, does not read it a second time
  tier_pick = function(fid, shift, adj) if not init() then return nil end; return tier_sid(fid, shift, adj) end,
  tier_stats = function() return tier_stats end,
  ambush = function() return AMB, AQ end,
  waylay = function(a, b, tsid, id) if not init() then return false end; local ok, r = pcall(amb_probe, a, b, tsid, id or 0); return ok and r == true end,   -- EXIT1: visible caravan ambush of robber fid a on caravan fid b near town tsid (player within ambush_radius of the town) -> true when queued
  travelers = function() return TRV end,
  native = function() if not init() then return nil end; return NAT.n, NAT.reg().L, NAT.PKG, NAT.alive, NAT.tmp end,   -- U1: counters, the registry of permanent ones, packages
  _native_step = function() NAT.t = -1e9; return NAT.g() end,
  _enqueue = function(job) enqueue(job) end,
  held = function(p) return NAT.held(p) end,   -- T-010 (16): reason a persistent squad must not be released now (a member caged, chained, kidnapped)
  persistent = function(k) return NAT.has(k) end,   -- T-003: the platoon key is still in the registry of permanent ones (alive or not lost)
  gear_variant = function(sid, x, z) if not init() then return sid end; local ok, v, _, skip = pcall(NAT.GEAR.pick, sid, x, z); if not ok then return sid end; if skip then return false end; return v end,   -- T-013: direct platoon creators; false = off-world template, not for a town
  gear_cap_character = function(ch, x, z)
    if not init() then return nil, "Traces not ready" end
    local ok, n, why = pcall(NAT.GEAR.cap_character, ch, x, z)
    if ok then return n, why end
    return nil, tostring(n)
  end,
  spawn_place = function(fid, sid, x, y, z, maxnum, tt, variant) if not init() then return nil end; local ok, pl, town, why = pcall(spawn, fid, sid, x, y, z, maxnum, nil, tt, variant); if not ok then stats.spawn_err = (stats.spawn_err or 0) + 1; dlog("spawn_place failed: " .. tostring(pl)); return nil, nil, "error" end; return pl, town, why end,   -- T-013: spawn by place for other modules (KMM_Elite): -> squad, target town, skip reason
  walled = function(x, z) if not init() then return false end; local ok, r = pcall(NAT.walled, x, z); return ok and r == true end,   -- T-015 L2: a point inside the walls of a walled town (cached list)
  offworld = function(sid) if not init() then return false end; local ok, r = pcall(NAT.GEAR.offworld, sid); return ok and r == true end,   -- T-013: template of an off-world faction
  unkeep = function(k) local ok, r = pcall(NAT.unkeep, k); return ok and r end,   -- T-003 review S2: the gang's owner left the world
  -- T-004: the one registry of persistent squads for module owners (pools outlaws, nemesis, recruit; request{pool=} creates them at spawn)
  claim = function(pl, fid, kind, pool) if not init() then return nil, "Traces not ready" end; local ok, k, why = pcall(NAT.claim, pl, fid, kind, pool); if ok then return k, why end; return nil, tostring(k) end,   -- existing platoon -> key | nil, why
  release = function(k) local ok, r = pcall(NAT.release, k); return ok and r == true end,   -- now when loaded, else due (NAT.step releases it on load); true = key was registered
  find = function(k) local ok, p, loaded, st = pcall(NAT.pfind, k); if ok then return p, loaded, st end; return nil, nil, "error" end,   -- platoon, loaded, state ok|miss|dead|lost|gone
  rekey = function(old, new) local ok, r = pcall(NAT.rekey, old, new); return ok and r == true end,
  pool_free = function(pool) local ok, used, cap = pcall(NAT.pool_free, pool); if ok then return used, cap end; return 0, 0 end,   -- used, cap
  free = function(pl) local ok, r = pcall(NAT.free, pl); return ok and r == true end,   -- a platoon that never got a registry entry: temporary again
  prey = function(x, z, r, maxn, skip, hfid) if not init() then return nil end; return prey(x, z, r, maxn, skip, hfid) end,   -- T-003 P2: a weak NPC squad nearby
    -- EXT API: request{tag, fid, sid|shift, n<=3, size, from_x/from_z (side of arrival), to_fid/to_x/to_z (target town), target="player", on_spawn(pls,x,z,keys)}
    --   persist=true: a permanent squad for the task term (pool ext, release through nat_persist_days); keep=true: permanent until death (pool keep)
    -- spawn out of sight near the player through the shared queue (Traces limits); the far world is led by the external module itself in C.state()
  window = function(extra) return (P and P.unseen_max or 6000) + (extra or 0) end,   -- T-007: requests at the walls make sense while the player is closer than this to the point
  town_r = function(sid) local i = CFG and CFG.town_info and CFG.town_info[sid]; return NAT.walls_r(i) end,
  request = function(job) if type(job) ~= "table" or not job.fid or not init() then return false end
    if PACE.fate_refuses(job) then return false end
    if job.tag == "waylay" then   -- one owner of robbery on the road: the player near the victim town sees the real ambush (amb_probe), far away a travelling band with a target and no persistence
      if job.tsid and job.to_fid and amb_probe(job.fid, job.to_fid, job.tsid, job.ev or 0) then stats.waylay_visible = (stats.waylay_visible or 0) + 1; return true end
      job.persist, job.keep, job.pool = nil, nil, nil
    end
    if job.pool and not NAT.MOD[job.pool] then dlog(string.format("ext %s refused: unknown module pool %s", tostring(job.tag), tostring(job.pool))); return false end
    if (job.persist or job.keep or job.pool) and NAT.cfg("enabled", true) ~= false and NAT.cfg("persist", true) ~= false then   -- T-003 review S3 (concept rule 2)
      local pool = NAT.pool_of("ext:", job.keep, job.pool)
      local okn, used, cap = pcall(NAT.used, pool)
      if okn and used + math.max(1, math.min(job.n or 1, 3)) > cap then
        stats.pool_full = (stats.pool_full or 0) + 1
        dlog(string.format("ext %s refused: persistent pool %s full (%d/%d), no temporary squad instead", tostring(job.tag), pool, used, cap))
        return false
      end
    end
    if job.target == "player" and VH_TAGS[job.tag] and vanilla_hunt(job.fid) then   -- T-001 H: the hunt is already run by a vanilla campaign
      stats.vanilla_hunt = (stats.vanilla_hunt or 0) + 1; return false
    end
        -- EXT budget (2026-11-13, replay: 28 of 45 spawns in 8 days were ext): <= ext_per_day per game day for all modules, <= ext_per_tag per tag
    local dk = math.floor((C.state() and C.state().last_day) or 0)
    if EXTB.day ~= dk then EXTB.day, EXTB.n, EXTB.tag = dk, 0, {} end
    local tg = job.tag or "?"
    if weather_check().bad and math.random() < (P.wx_ext_reject or 0.7) then stats.wx_skipped = (stats.wx_skipped or 0) + 1; return false end   -- a storm: travellers wait it out
        -- PACE: the daily EXT limit; beyond it (up to +ext_bonus) we let in a "long unseen" tag (stale_days) or in a drought (no spawns for drought_seconds)
    local cap = P.ext_per_day or 4
    if EXTB.n >= cap then
      local drought = os.clock() - last_spawn > (P.drought_seconds or 900)
      if EXTB.n >= cap + (P.ext_bonus or 2) or not (drought or PACE.stale(tg) >= (P.stale_days or 3)) then stats.ext_rejected = (stats.ext_rejected or 0) + 1; return false end
      if drought then PACE.drought = PACE.drought + 1 end
    end
    if (EXTB.tag[tg] or 0) >= (P.ext_per_tag or 1) then stats.ext_rejected = (stats.ext_rejected or 0) + 1; return false end
    for _, q in ipairs(Q) do if q.kind == "ext" and q.tag == tg then return false end end
    EXTB.n = EXTB.n + 1; EXTB.tag[tg] = (EXTB.tag[tg] or 0) + 1; job.kind = "ext"; job.why = job.why or job.tag; job.ev = job.ev or 0; enqueue(job); return true end,
  near = function(x, z, r) if not init() then return false end; local px, pz = player_pos(); if not px or not x then return false end; return dist(px, pz, x, z) <= (r or P.radius or 70000) end,
  bounty = function() return BNT end,
  road = function() return RD end,   -- E6/L16: hazard memory and assassin orders (tests)
  tgm = TGM,   -- B5: town_of/read/set/probe of the native Town.tradeGoodsMults
  pace = function() return { n = PACE.n, seen = PACE.seen, waited_host = PACE.waited_host, drought = PACE.drought, last_host = PACE.last_host,
                              waited_ko = PACE.waited_ko or 0, waited_poor = PACE.waited_poor or 0, ko_t = PACE.ko_t } end,
  heralds = function() return PACE.HER end,
  _pace = PACE,
  _nat = NAT,   -- offline test (B2 site_pick)
  pace_class = function(job) return PACE.class(job), PACE.hostile(job) end,
  loot_state = function() return LT, gstat end,
  _equip = function(ch, inv, now, h) return try_equip(ch, inv, now or os.clock(), h or "h") end,
  weapons = function() return NAT.WPN end,   -- weapon pass: counters n, cooldowns; _pass(px, pz) runs one pass
  _weapon_pass = function(px, pz) if not init() then return nil end; return NAT.gw(px or 0, pz or 0) end,
}

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Traces ~= nil then rawset(_G, "KMM_Traces", KMM_Traces) end
