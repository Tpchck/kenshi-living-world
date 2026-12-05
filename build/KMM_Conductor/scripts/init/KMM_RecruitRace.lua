-- KMM_RecruitRace (V1, package 5, 2026-11-15): race for recruits, variant A from docs/modules/runtime/recruitrace.md.
-- The player stands in a town, a bar recruit is nearby (a squad from the template "Recruits list ...", not unique, not a slave, not the player).
-- The best by skill (CharStats:getOverallSkillLevel_0_100) gets a race timer in game hours, the recruit says a grim hint (say).
-- The player hired him himself (Notify PlayerInterface::recruit or the recruit is already among the player's characters): the race is cancelled, recruit_kept on the bus.
-- Timer expired: the recruit is taken by wandering seekers (Drifters or another Q1 rival faction that is nearby) -
--   Faction:createNewEmptyActivePlatoon(template Drifter solo, permanent, pos) -> Character:setFaction(fac, ap) (probe: getFaction and the platoon
--   key after the call) -> a permanent squad through the KMM_Traces registry (pool recruit) -> Blackboard:replaceAIPackage("Wandering from town to town").
--   The squad lives in the game save, the recruit can later be met in the world. recruit_taken on the bus.
-- setFaction probe: the first transfer in a session under the crash guard (state/probe_rr_*.lock/.off). The call failed/crashed -> off for good
--   (state/recruitrace.off); the call passed but the faction was not confirmed within confirm_n ticks -> off until restart. The squad is created
--   temporary and made permanent only after confirmation; release of permanent ones - only loaded ones (review batch5 M3/M8).
-- Review batch34 taken into account: platoon key not read -> the squad is not made permanent (H2); record loss -> only after N misses, into orphans,
--   T-004: the ceiling, losses and release of permanent squads are run by the Traces registry (T.claim/T.release/T.find); pointers are not kept between ticks, a world change resets
--   the runtime (H3); no fallback by writing the _persistentSquad field directly (M5); for an unloaded platoon death only by isDead (M4).
-- Limits: 1 race at a time, <=1 loss per game week, <=persist_max permanent squads of the module (records + orphans).
-- State: S.ext.recruitrace (conductor save). Polling every tick_s from the KMM_Gov.snapshot snapshot, candidate choice every pick_s.
-- Markers (logs/recruitrace.log): race start, recruit cancel by player, race lapsed, setFaction ok/FAIL, package ok/FAIL,
--   recruit taken, recruit pool full, squad stays temporary, disabled.
-- X2 (package 6, block "X2" below): merc hired / contract FAIL / merc contract ended / merc watch dropped; slave rumor, slave scan;
--   lever <merc|slave> disabled. Bus: recruit_merc_hired/_left, recruit_slave_eyed.
--   All under pcall; an error switches the module off until restart. Lua 5.1, everything as M fields.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = { off = false, rt = {}, S = nil, PROBE = {}, tname = {}, stats = { races = 0, kept = 0, lapsed = 0, taken = 0, fail = 0, errors = 0 } }
M.P = {
  tick_s = 4, start_s = 30, pick_s = 20, house_s = 60,
  race_h = { 30, 54 },        -- game hours for the player's decision
  week_h = 168,               -- no more than one loss per game week
  cd_h = 24, cd_kept_h = 48,  -- pause after a race (after the player hired - longer)
  near_r = 4000,              -- recruit in a bar near the player
  say_r = 2500,               -- hint, only if the player is near
  rival_r = 40000,            -- rival squad that "saw" the recruit
  min_skill = 8,
  confirm_n = 3,              -- ticks to confirm setFaction (the faction/platoon key may update not at once)
  cap_retry = 3,              -- ticks in a row to wait for the recruit in the snapshot to remove extra gear (T-015 L2 review), then a "skipped" line
  lapse_miss = 15,            -- polls in a row without the recruit in the snapshot: after that the race waits for him to return to the snapshot
  unseen_h = 168,             -- the recruit did not appear in the snapshot for this many hours after the race term -> the race is quietly dropped
  factions = { "51707-rebirth.mod", "1233-gamedata.base", "14508-gamedata.base", "95512-rebirth.mod", "1214-gamedata.base" },
  tpl = "2206-gamedata.base", -- «Drifter solo» (SQUAD_TEMPLATE)
  pkg = "2675-gamedata.base", -- «Wandering from town to town» (AI_PACKAGE)
  persist_max = 6, scan = 1500,   -- persist_max: records of taken recruits; the squads cap is the recruit pool in Traces (nat_recruit_max)
  uniques_file = KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/recruit_uniques.json"),
  sdir = KMM_ROOT("C:/KenshiModMap/state/"),
  log = KMM_ROOT("C:/KenshiModMap/logs/recruitrace.log"),
}
M.SAY_START = {
  "Drifters bought my drinks tonight. Hire me soon, or I walk with them.",
  "Some wanderers want my blade. They pay in a few days. Do you?",
  "Coin talks, boss. Theirs is already on the table.",
}
M.SAY_HALF = {
  "They leave soon. So do I, unless you pay.",
  "Last nights in this bar. Decide.",
}
M.SAY_TAKEN = "Too slow. I ride with %s now."

function M.log(msg)
  pcall(function()
    local fh = io.open(M.P.log, "a")
    if fh then fh:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_RecruitRace] ", tostring(msg), "\n"); fh:close() end
  end)
end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_RecruitRace.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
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
local function forever_(t, f, key, why, kind) t[f], t[f .. "_p"] = true, nil; h_off(key, why, kind) end
local function why_p(p) return p and ("failed, retry in " .. p .. " s") or "disabled until restart" end
-- forever: file state/recruitrace.off (the core lever setFaction failed - save protection against a half-moved recruit, a decision of earlier reviews);
-- in the registry it is off with reason "unsafe". Otherwise - registry pause and retry.
function M.disable(why, forever, offfile)
  if forever or offfile then
    forever_(M, "off", "KMM_RecruitRace.module", why, forever and "unsafe" or "offfile")
    M.log("disabled" .. (forever and " forever" or " (off file)") .. ": " .. tostring(why))
  else
    local p = down(M, "off", "KMM_RecruitRace.module", why)
    M.log((p and ("failed, retry in " .. p .. " s") or "disabled until restart") .. ": " .. tostring(why))
  end
  if forever then pcall(function() local fh = io.open(M.P.sdir .. "recruitrace.off", "w"); if fh then fh:write(tostring(why)); fh:close() end end) end
end
local function guarded(nm, fn) return function(...) local ok, e = pcall(fn, ...); if not ok then M.disable(nm .. ": " .. tostring(e), false) end end end
function M.off_file()
  local ok, r = pcall(function() local fh = io.open(M.P.sdir .. "recruitrace.off", "r"); if fh then fh:close(); return true end; return false end)
  return ok and r
end

-- native call crash guard: lock before the first call in a session; a lock at start -> .off for good
function M.probe_ok(x)
  local st = M.PROBE[x]
  if st == nil then
    local lock, offp = M.P.sdir .. "probe_rr_" .. x .. ".lock", M.P.sdir .. "probe_rr_" .. x .. ".off"
    st = true
    pcall(function()
      local fh = io.open(offp, "r")
      if fh then fh:close(); st = false; return end
      fh = io.open(lock, "r")
      if fh then
        fh:close(); st = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(lock)
        M.log("native " .. x .. " DISABLED forever: previous session crashed during the call")
      end
    end)
    M.PROBE[x] = st
  end
  return st
end
function M.probe_call(x, fn)
  if not M.probe_ok(x) then return false end
  local lock = M.P.sdir .. "probe_rr_" .. x .. ".lock"
  local first = not M.PROBE[x .. "#done"]
  if first then pcall(function() local fh = io.open(lock, "w"); if fh then fh:write(tostring(os.time())); fh:close() end end) end
  local ok, a = pcall(fn)
  if first then pcall(os.remove, lock); M.PROBE[x .. "#done"] = true end
  if not ok then M.log("native " .. x .. " error: " .. tostring(a)) end
  return ok, a
end

function M.C() return rawget(_G, "KMM_Conductor") end
function M.st(c)
  local S = c and c.state and c.state()
  if type(S) ~= "table" then return nil end
  S.ext = S.ext or {}
  local R = S.ext.recruitrace
  if type(R) ~= "table" then R = {}; S.ext.recruitrace = R end
  R.taken = R.taken or {}
  return R, S
end
function M.hours(c)
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if ok and type(h) == "number" then return h end
  local okd, d = pcall(c.day)
  return (okd and type(d) == "number") and d * 24 or nil
end
function M.rnd(r) return r[1] + math.random() * (r[2] - r[1]) end
function M.dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end
function M.emit(c, ev) local ok, e = pcall(c.emit, ev); if not ok then M.log("emit: " .. tostring(e)) end end
function M.fname(c, fid) local ok, n = pcall(c.name, fid); return (ok and type(n) == "string" and n ~= "") and n or "a band" end
function M.verb(c, fid, s, p)   -- verb agreement with the faction name; a stub without the helper keeps the plural
  if c.verb then local ok, v = pcall(c.verb, fid, s, p); if ok and v then return v end end
  return p
end
function M.fthe(c, fid)
  local ok, n = pcall(c.the or function(f) return "the " .. c.name(f) end, fid)
  return (ok and type(n) == "string" and n ~= "") and n or "a band"
end
function M.say(ch, line) local ok = pcall(function() ch:say(line) end); return ok end
-- handle key: hand:toString() (game-verified, ledger ore/stock). tostring(hand) gives the userdata address, new on every call (review batch6 M6),
--   rec.h of the Gov snapshot is now also hand:toString() (M.rh takes it, and if absent recomputes from rec.ch)
function M.hk(hand)
  if hand == nil then return nil end
  local ok, s = pcall(function() return hand:toString() end)
  return (ok and type(s) == "string" and s ~= "") and s or nil
end
function M.chk(ch) local ok, hd = pcall(function() return ch:getHandle() end); return ok and M.hk(hd) or nil end
-- T-015 L2 review: the handle key of a snapshot record is its lazy rec.h (Gov: hand:toString(), computed once per record and cached for the snapshot's life);
-- the per-record getHandle + toString here walked the whole snapshot on every scan. Without rec.h (older Gov) the key is computed from the character.
function M.rh(rec)
  local ok, h = pcall(function() return rec.h end)
  if ok and type(h) == "string" and h ~= "" then return h end
  return M.chk(rec.ch)
end

function M.player()   -- the player's first position, his character
  local ok, x, z, pc = pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local p = pc:getPosition()
      if p then return p.x or p[1], p.z or p[3], pc end
    end
  end)
  if ok and x and z then return x, z, pc end
end
function M.player_has(h)   -- the recruit is already among the player's characters (fallback cancel path)
  local ok, r = pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if M.chk(pc) == h then return true end
    end
    return false
  end)
  return ok and r
end

-- bar recruit: a squad from the template "Recruits list ..." (vanilla data: 14 such bar squads; DC_IS_RECRUITABLE is not readable from Lua)
function M.is_recruit_tpl(rec)
  local tsid = rec.tsid
  if not tsid then return false end
  local v = M.tname[tsid]
  if v == nil then
    local ok, nm = pcall(function() local pl = rec.pl; return pl and pl.squadTemplate and pl.squadTemplate.name end)
    nm = (ok and type(nm) == "string") and nm:lower() or ""
    v = nm:find("recruit", 1, true) ~= nil and not nm:find("prison", 1, true) and not nm:find("slave", 1, true)
    M.tname[tsid] = v
  end
  return v
end
function M.skill(ch)
  local ok, s = pcall(function() return ch:getStats():getOverallSkillLevel_0_100() end)
  return (ok and type(s) == "number") and s or nil
end
function M.rivalset()   -- already with the seekers (including those taken by us) - not candidates
  if not M.RS then M.RS = {}; for _, fid in ipairs(M.P.factions) do M.RS[fid] = true end end
  return M.RS
end
-- T11: mod uniques a rival may claim in a bar (names from the recruits stream, build/KMM_Conductor/recruit_uniques.json); read once
function M.uniques()
  if M.UQ == nil then
    M.UQ = false
    local c = M.C()
    local ok, d = pcall(function() return c and c.read_json and c.read_json("recruit_uniques.json", M.P.uniques_file) end)
    if ok and type(d) == "table" and type(d.names) == "table" then
      M.UQ = {}
      local n = 0
      for _, nm in ipairs(d.names) do if type(nm) == "string" then M.UQ[nm] = true; n = n + 1 end end
      M.log("rival uniques loaded: " .. n .. " names")
    end
  end
  return M.UQ or nil
end
function M.unique_ok(rec)   -- a listed mod unique standing in a town (any squad template: the bar list of a mod need not be a "Recruits list")
  local uq = M.uniques()
  if not uq then return false end
  local ok, nm = pcall(function() return rec.ch:getName() end)
  if not (ok and type(nm) == "string" and uq[nm] == true) then return false end
  -- a name alone is not enough: a generic NPC may carry the same random name; only a real unique counts
  if rec.unique then return true end
  local oku, u = pcall(function() return rec.ch:isUnique() end)
  return oku and u == true
end
function M.eligible(rec, pf)
  if rec.dead or (pf and rec.fid == pf) or M.rivalset()[rec.fid or ""] then return false end
  local uniq = M.unique_ok(rec)
  if not uniq and not M.is_recruit_tpl(rec) then return false end
  local tr = rawget(_G, "KMM_Traces")   -- T-013: a recruit of an off-world template is not handed to a rival in a town
  local oko, away = pcall(function() return tr and tr.offworld and rec.tsid and tr.offworld(rec.tsid) end)
  if oko and away then return false end
  if not rec.town or rec.down or rec.combat or (rec.unique and not uniq) then return false end
  local ok, bad = pcall(function()
    local ch = rec.ch
    if ch:isPlayerCharacter() or (ch:isUnique() and not uniq) then return true end
    local sl = ch:isSlave()
    return sl ~= nil and sl ~= 0 and sl ~= false
  end)
  return ok and not bad
end
function M.pick(snap, px, pz, pf)
  local best, bs
  for _, rec in ipairs(snap.list or {}) do
    if rec.x and M.dist(rec.x, rec.z, px, pz) <= M.P.near_r and M.eligible(rec, pf) then
      local s = M.skill(rec.ch)
      if s and s >= M.P.min_skill and (not bs or s > bs) then best, bs = rec, s end
    end
  end
  return best, bs
end
function M.rival(snap, px, pz)   -- rival faction: the one whose squad is nearby; otherwise the first existing from the list
  local set = {}
  for i, fid in ipairs(M.P.factions) do set[fid] = i end
  local bi, btsid
  for _, rec in ipairs(snap.list or {}) do
    local i = rec.fid and set[rec.fid]
    if i and (not bi or i < bi) and rec.x and M.dist(rec.x, rec.z, px, pz) <= M.P.rival_r then bi, btsid = i, rec.tsid end
  end
  if bi then return M.P.factions[bi], btsid end
  for _, fid in ipairs(M.P.factions) do
    local ok, fo = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid) end)
    if ok and fo then return fid, nil end
  end
end
function M.find(snap, race)   -- the recruit's record in a fresh snapshot by platoon key and handle (pointers are not kept between ticks)
  local b = snap.by_pkey and snap.by_pkey[race.pkey]
  for _, rec in ipairs(b or {}) do if M.rh(rec) == race.h then return rec end end
  -- T-015 L2: the race lives on while the recruit is unloaded and is decided when he is seen again; a renumbered platoon key must not hide him:
  -- the handle is looked for in the whole snapshot (throttled: the scan walks every character) and the race follows the new key
  local now = os.clock()
  if race.h and snap.list and now - (M.rt.fscan or -1e9) >= (M.P.find_scan_s or 30) then
    M.rt.fscan = now
    for _, rec in ipairs(snap.list) do
      if rec.pkey ~= race.pkey and M.rh(rec) == race.h then
        M.log(string.format("race follows %s to platoon key %s (was %s)", tostring(race.name), tostring(rec.pkey), tostring(race.pkey)))
        race.pkey = rec.pkey
        return rec
      end
    end
  end
  return nil
end

function M.start(c, R, rec, skill, hours, snap, px, pz)
  if not M.pool_ok(R, hours) then M.gov("why", "recruitrace", "recruit pool full"); return end
  local fid, tsid = M.rival(snap, px, pz)
  if not fid then R.next_h = hours + M.P.cd_h; M.gov("why", "recruitrace", "no rival faction"); return end
  local okn, nm = pcall(function() return rec.ch:getName() end)
  local okt, tn = pcall(function() return rec.town:getName() end)
  local h = M.chk(rec.ch)
  if not (h and rec.pkey and rec.pkey ~= "") then M.gov("why", "recruitrace", "recruit handle or squad key unread"); return end
  local t1 = hours + M.rnd(M.P.race_h)
  local week = (R.last_take_h or -1e9) + M.P.week_h
  if t1 < week then t1 = week end
  R.race = { h = h, pkey = rec.pkey, name = okn and nm or "a sellsword", skill = math.floor(skill + 0.5), fid = fid, rtsid = tsid,
             town = (okt and type(tn) == "string" and tn ~= "") and tn or "the town", t0 = hours, t1 = t1, half = false, miss = 0 }
  M.stats.races = M.stats.races + 1
  M.gov("did", "recruitrace")
  M.log(string.format("race start %s (skill %d) in %s: %s will take him in %.0f h", R.race.name, R.race.skill, R.race.town, fid, t1 - hours))
  if M.unique_ok(rec) then
    R.race.unique = true
    M.log(string.format("rival eyes unique %s (skill %d) in %s: %s", R.race.name, R.race.skill, R.race.town, fid))
  end
  M.say(rec.ch, M.SAY_START[math.random(1, #M.SAY_START)])
end
function M.finish(R, hours, cd, why)
  R.race = nil
  R.next_h = hours + cd
  M.log(why)
end

-- moving the recruit to a rival faction, step 1: a new TEMPORARY squad + setFaction (the first attempt of the session = a probe under the crash guard).
-- Call failed/guard -> off for good. Call passed -> confirmation in the following ticks (M.confirm): the faction and platoon key
-- may update not at once. The squad is made permanent only after confirmation; on failure the empty temporary squad is released.
function M.take(c, R, rec, hours)
  local race = R.race
  local ch = rec.ch
  local okd, dead = pcall(function() return ch:isDead() or ch:isPlayerCharacter() end)
  if not okd or dead then return M.finish(R, hours, M.P.cd_h, "race lapsed: recruit dead or not takeable") end
  local okw, gw = pcall(getGameWorld)
  if not okw or not gw then return M.finish(R, hours, M.P.cd_h, "race lapsed: game world unavailable") end
  local okf, fo = pcall(function() return gw.factionMgr:getFactionByStringID(race.fid) end)
  if not okf then return M.finish(R, hours, M.P.cd_h, "race lapsed: faction lookup failed: " .. tostring(fo)) end
  if not fo then return M.finish(R, hours, M.P.cd_h, "race lapsed: faction " .. tostring(race.fid) .. " not found") end
  local okd1, tpl = pcall(function() return gw.gamedata:getData(M.P.tpl, (itemType and itemType.SQUAD_TEMPLATE) or 52) end)
  if not okd1 then return M.finish(R, hours, M.P.cd_h, "race lapsed: squad template lookup failed: " .. tostring(tpl)) end
  local tsid = M.P.tpl   -- the template the platoon is made from: the Drifter solo, on the fallback path the recruit's own
  if not tpl and race.rtsid then
    tsid = race.rtsid
    local okd2, fallback = pcall(function() return gw.gamedata:getData(race.rtsid, (itemType and itemType.SQUAD_TEMPLATE) or 52) end)
    if not okd2 then return M.finish(R, hours, M.P.cd_h, "race lapsed: recruit template lookup failed: " .. tostring(fallback)) end
    tpl = fallback
  end
  if not tpl then return M.finish(R, hours, M.P.cd_h, "race lapsed: no squad template") end
  local okpos, pos = pcall(function() return ch:getPosition() end)
  if not (okpos and pos) then return M.finish(R, hours, M.P.cd_h, "race lapsed: recruit position unavailable") end
  local tr = rawget(_G, "KMM_Traces")   -- T-013: in a civilised town the platoon takes the template variant without over-cap gear
  local okx, vsid = pcall(function() return tr and tr.gear_variant and pos and tr.gear_variant(tsid, pos.x, pos.z) end)
  if okx and type(vsid) == "string" and vsid ~= tsid then
    local okt, vt = pcall(function() return gw.gamedata:getData(vsid, (itemType and itemType.SQUAD_TEMPLATE) or 52) end)
    if not okt then return M.finish(R, hours, M.P.cd_h, "race lapsed: town variant lookup failed: " .. tostring(vt)) end
    if vt then tpl = vt end
  end
  local okw, away = pcall(function() return tr and tr.offworld and tr.offworld(tsid) end)   -- an off-world template never goes into a town
  if (okx and vsid == false) or (okw and away) then return M.finish(R, hours, M.P.cd_h, "race lapsed: off-world template stays out of the town") end
  local okp, pl = M.probe_call("platoon", function() return fo:createNewEmptyActivePlatoon(tpl, false, pos) end)
  local ap = okp and pl and select(2, pcall(function() return pl:getActivePlatoon() end))
  if not (okp and pl and ap and type(ap) ~= "string") then
    if okp and pl then M.free(pl) end
    M.stats.fail = M.stats.fail + 1
    M.log(string.format("setFaction FAIL %s: no new platoon (%s)", race.name, tostring(pl)))
    R.race = nil
    R.next_h = hours + M.P.cd_h
    return M.disable("createNewEmptyActivePlatoon " .. (okp and "returned no platoon" or "call failed"), not okp)
  end
  local okk, key = pcall(function() return pl:getPlatoonStringID() end)
  key = (okk and type(key) == "string" and key ~= "") and key or nil
  local okc = M.probe_call("setfaction", function() ch:setFaction(fo, ap) end)
  if not okc then
    M.free(pl)
    M.stats.fail = M.stats.fail + 1
    M.log(string.format("setFaction FAIL %s -> %s: call failed", race.name, race.fid))
    R.race = nil
    return M.disable("setFaction call failed", true)
  end
  local okv, fid2 = pcall(function() local f = ch:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
  R.pend = { h = race.h, key = key, okey = race.pkey, fid = race.fid, name = race.name, unique = race.unique, skill = race.skill, town = race.town,
             fidok = okv and fid2 == race.fid, tries = 0, x = pos.x, z = pos.z }
  R.race = nil
  M.log(string.format("setFaction called %s -> %s (platoon %s, faction now %s): confirming", race.name, race.fid, tostring(key), tostring(fid2)))
end
-- step 2: confirmation by a fresh snapshot (pointers of the previous tick are not used)
function M.confirm(c, R, snap, hours)
  local pd = R.pend
  pd.tries = pd.tries + 1
  local rec
  for _, k in ipairs({ pd.key or "", pd.okey or "" }) do
    for _, r in ipairs((snap and snap.by_pkey and snap.by_pkey[k]) or {}) do if M.rh(r) == pd.h then rec = r end end
    if rec then break end
  end
  local fidok = rec and rec.fid == pd.fid
  if fidok then pd.fidok = true end
  if fidok and pd.key and rec.pkey == pd.key then return M.finalize(c, R, rec, hours, true) end
  if pd.tries < M.P.confirm_n then return end
  if pd.fidok then return M.finalize(c, R, rec, hours, false) end
  M.stats.fail = M.stats.fail + 1
  M.log(string.format("setFaction FAIL %s -> %s: faction not confirmed after %d checks", pd.name, pd.fid, pd.tries))
  local p, loaded = M.find_pl(pd.fid, pd.key)
  if p and loaded then M.free(p) end
  R.pend = nil
  R.next_h = hours + M.P.cd_h
  return M.disable("setFaction not confirmed", false)
end
-- step 3: permanent squad (lives in the game save) + package; without a confirmed key or over the ceiling - temporary (H2)
function M.finalize(c, R, rec, hours, keyok)
  local pd = R.pend
  local tr0 = rawget(_G, "KMM_Traces")   -- N2 / T-015 L2: the recruit carries no over-cap gear out of a civilised town; only now, after the faction change is confirmed
  if type(tr0) == "table" and type(tr0.gear_cap_character) == "function" and not pd.cap_done then
    -- T-015 L2 review: the recruit may be missing from this try's snapshot, and an entry from an older save has no town position: the cap is retried on the
    -- next confirm ticks (the entry stays pending, pd.h keeps finding him), the squad's own position stands in for a missing town position, and
    -- only a recruit that never shows up ends with one "skipped" line
    local cx, cz = pd.x, pd.z
    if rec and (cx == nil or cz == nil) then cx, cz = rec.x, rec.z end
    if rec and rec.ch and cx and cz then
      pd.cap_done = true
      local okcap, removed, why = pcall(function() return tr0.gear_cap_character(rec.ch, cx, cz) end)
      if not okcap or removed == nil then M.log(string.format("town gear cap skipped for %s: %s", pd.name, tostring(okcap and why or removed))) end
    else
      pd.cap_wait = (pd.cap_wait or 0) + 1
      if pd.cap_wait <= (M.P.cap_retry or 3) then return end
      M.log(string.format("town gear cap skipped for %s: %s", pd.name, rec and "no position" or "recruit not in the snapshot"))
    end
  end
  R.pend = nil
  M.log(string.format("setFaction ok %s -> %s (platoon %s%s)", pd.name, pd.fid, tostring(pd.key), keyok and "" or ", key unconfirmed"))
  local pl, loaded
  if keyok then pl, loaded = M.find_pl(pd.fid, pd.key) end
  if pl and not loaded then pl = nil end
  local pk
  if not pl then
    M.log(string.format("squad stays temporary %s: platoon not confirmed/loaded", pd.name))
  else   -- T-004: permanence, ceiling (pool recruit) and release - the Traces registry; a full pool or a refusal - the squad stays temporary
    local T = rawget(_G, "KMM_Traces")
    local okc, k, why = false, nil, "KMM_Traces missing"
    if type(T) == "table" and T.claim then okc, k, why = pcall(T.claim, pl, pd.fid, "recruit", "recruit"); if not okc then why = k; k = nil end end
    if k then pk = k else M.log(string.format("squad stays temporary %s: %s", pd.name, tostring(why))) end
  end
  local gd
  pcall(function() gd = getGameWorld().gamedata:getData(M.P.pkg, (itemType and itemType.AI_PACKAGE) or 72) end)
  local okb, board = false, nil
  if pl then okb, board = pcall(function() return pl:getBlackboard() end) end
  if gd and okb and board then
    local okr = M.probe_call("pkg", function() board:replaceAIPackage(gd) end)
    M.log(string.format("package %s %s on %s", okr and "ok" or "FAIL", M.P.pkg, pd.name))
  else M.log(string.format("package FAIL %s on %s: %s", M.P.pkg, pd.name, not gd and "no AI_PACKAGE data" or (pl and "no blackboard" or "platoon not found"))) end
  local fname = M.fname(c, pd.fid)
  if rec then M.say(rec.ch, string.format(M.SAY_TAKEN, M.fthe(c, pd.fid))) end
  local okd2, day = pcall(c.day)
  R.taken[#R.taken + 1] = { n = pd.name, s = pd.skill, f = pd.fid, pk = pk, d = okd2 and day or 0, town = pd.town }
  while #R.taken > M.P.persist_max do   -- FIFO: the oldest record goes, its squad is released through the registry (the engine drops it on unload)
    local old = table.remove(R.taken, 1)
    M.unhold(old)
  end
  R.last_take_h = hours
  R.next_h = hours + M.P.cd_h
  M.stats.taken = M.stats.taken + 1
  M.log(string.format("recruit taken %s (skill %d) by %s at %s", pd.name, pd.skill or 0, pd.fid, pd.town))
  if pd.unique then M.log(string.format("rival took unique %s by %s at %s", pd.name, pd.fid, pd.town)) end
  M.emit(c, { type = "recruit_taken", a = pd.fid, who = pd.name, town_name = pd.town,
              text = string.format("%s hired %s, a sellsword from the bar in %s, before anyone else paid.", fname, pd.name, pd.town) })
end

-- cleanup of the module's permanent squads: one record per pass
function M.find_pl(fid, key)
  local fo
  pcall(function() fo = getGameWorld().factionMgr:getFactionByStringID(fid) end)
  if not (fo and key) then return nil end
  for _, m in ipairs({ "getActivePlatoons", "getUnloadedPlatoons" }) do
    local ok, lst = pcall(function() return fo[m](fo) end)
    local n = 0
    if ok and lst then pcall(function() n = #lst end) end
    for i = 1, math.min(n, M.P.scan) do
      local p = lst[i]
      local okk, k = pcall(function() return p:getPlatoonStringID() end)
      if okk and k == key then return p, m == "getActivePlatoons" end
    end
  end
  return nil
end
function M.free(pl)   -- a fresh platoon that never got a registry entry: temporary again (Traces owns the engine call)
  local T = rawget(_G, "KMM_Traces")
  if type(T) == "table" and T.free then pcall(T.free, pl) end
end
function M.unhold(t)   -- the record stops holding its squad: Traces releases it now if loaded, else when it loads
  if not (t and t.pk) then return end
  local T = rawget(_G, "KMM_Traces")
  if type(T) == "table" and T.release then pcall(T.release, t.pk) end
  t.pk = nil
end
function M.gov(fn, name, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn](name, ...) end end   -- R1: module summary
function M.pool_ok(R, hours)   -- T-004: a race starts only when the recruit pool has a free place; full -> the oldest taken recruit is released (once) and the race waits
  local T = rawget(_G, "KMM_Traces")
  if type(T) ~= "table" or not T.pool_free then return true end
  local ok, used, cap = pcall(T.pool_free, "recruit")
  if not ok or not used or used < (cap or 0) then return true end
  for _, t in ipairs(R.taken) do
    if t.pk and t.rel then   -- a release is already pending: wait for the engine to unload it (one line a day)
      local day = math.floor((hours or 0) / 24)
      if R.pool_wait_day ~= day then
        R.pool_wait_day = day
        M.log("recruit pool full, waiting for released squads to unload")
      end
      return false
    end
  end
  for _, t in ipairs(R.taken) do
    if t.pk then
      M.log(string.format("recruit pool full %d/%d: the oldest taken (%s) is released, the race waits for the free place", used, cap, tostring(t.n)))
      local key = t.pk
      pcall(T.release, key); t.rel = true
      if T.persistent then
        local okp, persistent = pcall(T.persistent, key)
        if okp and not persistent then t.pk, t.rel = nil, nil end
      end
      return false
    end
  end
  return false
end
function M.house(c, R)   -- one taken record per pass: the registry says whether its squad is alive; the squad gone (dead, all lost) -> released
  if #R.taken == 0 then return end
  R.hi = ((R.hi or 0) % math.max(1, #R.taken)) + 1
  local t = R.taken[R.hi]
  if not (t and t.pk) then return end
  local T = rawget(_G, "KMM_Traces")
  if type(T) ~= "table" or not T.find then return end
  local ok, p, loaded, st = pcall(T.find, t.pk)
  if not ok then return end
  if not p then
    if st == "dead" or st == "lost" or st == "gone" then t.pk, t.rel = nil, nil end   -- the registry let the key go (Traces logged why)
    return
  end
  local okd2, isd = pcall(function() return p.isDead end)
  local gone = okd2 and isd == true
  if not gone and loaded then   -- an unloaded platoon has no characters: 0 is not death (M4)
    local okc, n = pcall(function() return p:getCharacterCount() end)
    gone = okc and n == 0
  end
  if gone and loaded then M.unhold(t) end   -- an unloaded one is not released: wait for it to load
end

function M.on_recruit(_, character)
  local race = M.R and M.R.race
  if not (race and character) then return end
  local h = M.chk(character)
  if h and h == race.h then M.rt.cancel = h end
end
function M.hook()
  if M.hooked ~= nil then return end
  M.hooked = false
  local ok, e = pcall(function()
    if Events and Events.on then
      Events.on("PlayerInterface::recruit", guarded("recruit", function(...) local GVb = rawget(_G, "KMM_Gov"); if GVb and GVb.busy and GVb.busy() then return end; return M.on_recruit(...) end))
      M.hooked = true
    end
  end)
  M.log(ok and M.hooked and "recruit hook ok" or ("recruit hook unavailable (" .. tostring(e) .. "), fallback: player roster check"))
end

-- ===== X2 (package 6): two more levers of competition for people, docs/modules/runtime/recruitrace.md section 4 items 2 and 3 =====
-- merc: a rival squad near the player hires a Mercenary Guild squad. Call Blackboard:setContractJob(hire line, leader handle),
--   the line is a vanilla one ("Two days [4000 cats]": AI contract -> package Bodyguard, 48 h). If the contract did not appear,
--   second path: Blackboard:_setContractJob(Bodyguard, 48, handle). Immediate check: hasContractJob(). The contract ends -> the mercenaries
--   leave (core), the module writes recruit_merc_left: a window for an attack.
--   A mercenary is only a "free" guild squad in a town (bar): not permanent (Platoon:isPersistentSquad) and not in the registries of our modules
--   (V1 taken, Traces NAT reg/tmp, Outlaws L by platoon key; Outlaws/Nemesis leaders by name) - review batch6 M1.
-- slave: the player in a town, a slave nearby (isSlave == IS_SLAVE) whose owner is a trader or slaver (shop), a competing slaver nearby
--   (Slave Traders / Slave Hunters, another squad) -> rumour recruit_slave_eyed, the owner and the cage do not change. Owner change
--   (changeSlaveOwner) was removed 17.11: the slave stayed in the shop cage ownerless and unsellable forever in the save (review batch6 H5).
-- Each lever: no more than once per game week, only near the player, its own refusal: call failed -> off for good
--   (state/recruitrace_<lever>.off), result not confirmed -> until restart. Pointers are not kept between ticks (only strings),
--   permanent squads are neither created nor released.
M.Q = {
  pick_s = 20, week_h = 168, cd_h = 24,
  near_r = 5000, pair_r = 6000,            -- competitor and mercenaries near the player; mercenaries near the competitor
  merc_fid = "1214-gamedata.base",          -- Mercenary Guild
  merc_line = "5079-gamedata.base",         -- hire DIALOGUE_LINE: AI contract 5090 (Bodyguard), 48 h
  merc_pkg = "5090-gamedata.base", merc_h = 48, grace_h = 24,
  slavers = { "1084-gamedata.base", "55101-rebirth.mod" },   -- Slave Traders, Slave Hunters
  slave_r = 4000, buyer_r = 8000, min_skill = 8,
}
M.X = { off = {}, ff = {} }
M.SAY_MERC = "The guild walks with me now. Try your luck."

function M.lever_ok(nm)
  local pk = M.X.off_p and M.X.off_p[nm]
  if M.X.off[nm] and pk and h_up(pk) then M.X.off[nm], M.X.off_p[nm] = nil, nil end   -- HEALTH: the lever pause expired
  if M.X.off[nm] then return false end
  if M.X.ff[nm] == nil then
    M.X.ff[nm] = false
    pcall(function() local fh = io.open(M.P.sdir .. "recruitrace_" .. nm .. ".off", "r"); if fh then fh:close(); M.X.ff[nm] = true end end)
    if M.X.ff[nm] then M.X.off[nm] = "off file"; M.log("lever " .. nm .. " off: state/recruitrace_" .. nm .. ".off present") end
  end
  return not M.X.off[nm]
end
function M.lever_off(nm, why, forever)
  M.X.off[nm] = why
  M.X.off_p = M.X.off_p or {}
  local key, p = "KMM_RecruitRace.lever_" .. nm, nil
  if forever then M.X.off_p[nm] = nil; h_off(key, why, "unsafe")
  else
    local t = {}; p = down(t, "x", key, why)
    M.X.off_p[nm] = p and key or nil
  end
  M.log("lever " .. nm .. (p and (" failed, retry in " .. p .. " s") or (" disabled" .. (forever and " forever" or " until restart"))) .. ": " .. tostring(why))
  if forever then pcall(function() local fh = io.open(M.P.sdir .. "recruitrace_" .. nm .. ".off", "w"); if fh then fh:write(tostring(why)); fh:close() end end) end
end
function M.probe_kill(x, why)   -- one call branch is no longer tried (the lever may live on another branch)
  M.PROBE[x] = false
  pcall(function() local fh = io.open(M.P.sdir .. "probe_rr_" .. x .. ".off", "w"); if fh then fh:write(tostring(why)); fh:close() end end)
end
function M.has_contract(board) local ok, v = pcall(function() return board:hasContractJob() end); return ok and v == true end
function M.is_slave1(st) return st == 1 or (SlaveStateEnum ~= nil and st == SlaveStateEnum.IS_SLAVE) end
function M.town_of(pc) local ok, n = pcall(function() return pc:getCurrentTownLocation():getName() end); return (ok and type(n) == "string" and n ~= "") and n or "the road" end
function M.pfac(c) local ok, pf = pcall(function() return c.cfg().player_faction end); return ok and pf or nil end
function M.lead(rec)   -- the leader of the record's squad: Character, handle (userdata), handle string, name; nil if dead/player/slave
  local ok, leader, hand, hs, nm = pcall(function()
    local ch = rec.pl:getSquadLeader()
    if not ch or ch:isDead() or ch:isPlayerCharacter() or M.is_slave1(ch:isSlave()) then return nil end
    local hd = ch:getHandle()
    return ch, hd, M.hk(hd), ch:getName()
  end)
  if ok and leader and hand and hs then return leader, hand, hs, nm end
end

function M.x2(c, R, snap, hours, now)
  R.merc = type(R.merc) == "table" and R.merc or {}
  R.slave = type(R.slave) == "table" and R.slave or {}
  R.slave.bought = nil   -- old saves: the list of bought slaves is no longer kept
  local function run(nm, fn, ...)
    local ok, e = pcall(fn, ...)
    if not ok then M.stats.errors = M.stats.errors + 1; M.lever_off(nm, "error: " .. tostring(e), false) end
  end
  if now - (M.rt.x2 or -1e9) < M.Q.pick_s then return end
  M.rt.x2 = now
  local px, pz, pc = M.player()
  if not px then return end
  if M.lever_ok("merc") then
    if R.merc.act then run("merc", M.merc_watch, c, R, snap, hours)
    elseif hours >= (R.merc.next_h or -1e9) then run("merc", M.merc_try, c, R, snap, hours, px, pz, pc) end
  end
  if M.lever_ok("slave") and hours >= (R.slave.next_h or -1e9) then run("slave", M.slave_try, c, R, snap, hours, px, pz, pc) end
end

-- M1: squads already run by our modules - platoon keys and leader names from public registries (only strings, pointers are not read)
function M.busy(R)
  local B = { k = {}, n = {} }
  local function key(v) if type(v) == "string" and v ~= "" then B.k[v] = true end end
  local function name(v) if type(v) == "string" and v ~= "" then B.n[v] = true end end
  for _, t in ipairs(R.taken or {}) do key(t.pk) end
  pcall(function()
    local T = rawget(_G, "KMM_Traces")
    local _, reg, _, _, tmp = T.native()
    for _, x in ipairs(reg or {}) do key(x.k) end
    for _, x in ipairs(tmp or {}) do key(x.k) end
  end)
  pcall(function()
    local O = rawget(_G, "KMM_Outlaws").state()
    for _, o in pairs(O.L or {}) do key(o.pk); name(o.n) end
  end)
  pcall(function() for _, h in pairs(rawget(_G, "KMM_Nemesis").hunters()) do name(h.n) end end)
  return B
end
function M.free_merc(rec, B)   -- a free guild mercenary: not in registries, not permanent, the leader is not one of our named
  if B.k[rec.pkey] then return false end
  local okp, per = pcall(function() return rec.pl:isPersistentSquad() end)
  if not okp or per == true then return false end
  if next(B.n) then
    local okn, nm = pcall(function() return rec.pl:getSquadLeader():getName() end)
    if not okn or B.n[nm or ""] then return false end
  end
  return true
end

-- item 2: a competitor outbids the mercenaries
function M.merc_try(c, R, snap, hours, px, pz, pc)
  local Q, pf = M.Q, M.pfac(c)
  M.gov("tried", "merc")
  local rset = {}
  for _, fid in ipairs(M.P.factions) do if fid ~= Q.merc_fid then rset[fid] = true end end
  local riv, rd
  for _, rec in ipairs(snap.list or {}) do
    if rec.x and rset[rec.fid or ""] and rec.fid ~= pf and not rec.dead and rec.pkey ~= "" then
      local d = M.dist(rec.x, rec.z, px, pz)
      if d <= Q.near_r and (not rd or d < rd) and not rec.down and not rec.combat then riv, rd = rec, d end
    end
  end
  if not riv then M.gov("why", "merc", "no rival squad near"); return end
  local leader, hand, lh, ln = M.lead(riv)
  if not leader then M.gov("why", "merc", "rival leader unread"); return end
  local merc, md, seen, busy = nil, nil, {}, nil
  for _, rec in ipairs(snap.list) do
    if rec.x and rec.fid == Q.merc_fid and rec.pkey ~= "" and rec.pkey ~= riv.pkey and not seen[rec.pkey] and not rec.dead then
      seen[rec.pkey] = true
      local d = M.dist(rec.x, rec.z, riv.x, riv.z)
      if d <= Q.pair_r and M.dist(rec.x, rec.z, px, pz) <= Q.near_r and (not md or d < md) and not rec.combat and not rec.trader and rec.town then
        busy = busy or M.busy(R)
        if M.free_merc(rec, busy) then
          local okb, board = pcall(function() return rec.pl:getBlackboard() end)
          if okb and board and not M.has_contract(board) then merc, md = rec, d end
        end
      end
    end
  end
  if not merc then M.gov("why", "merc", "no free guild squad near"); return end
  local okb, board = pcall(function() return merc.pl:getBlackboard() end)
  if not (okb and board) then M.gov("why", "merc", "guild blackboard unread"); return end
  local gw = getGameWorld()
  local line, pkg
  pcall(function() line = gw.gamedata:getData(Q.merc_line, (itemType and itemType.DIALOGUE_LINE) or 19) end)
  local via
  if line then
    local okc = M.probe_call("contract", function() board:setContractJob(line, hand) end)
    if okc and M.has_contract(board) then via = "setContractJob"
    elseif not okc and M.PROBE.contract ~= false then M.probe_kill("contract", "setContractJob call failed") end
  end
  if not via then
    pcall(function() pkg = gw.gamedata:getData(Q.merc_pkg, (itemType and itemType.AI_PACKAGE) or 72) end)
    if pkg then
      local okc2 = M.probe_call("contract2", function() board:_setContractJob(pkg, Q.merc_h, hand) end)
      if okc2 and M.has_contract(board) then via = "_setContractJob"
      elseif not okc2 and M.PROBE.contract2 ~= false then M.probe_kill("contract2", "_setContractJob call failed") end
    end
  end
  if not via then
    M.stats.fail = M.stats.fail + 1
    M.gov("why", "merc", "contract not confirmed")
    M.log(string.format("contract FAIL %s <- squad %s: %s", tostring(ln), merc.pkey, (line or pkg) and "no contract after calls" or "no contract data"))
    if M.PROBE.contract == false and M.PROBE.contract2 == false then return M.lever_off("merc", "both contract calls failed", true) end
    R.merc.next_h = hours + Q.cd_h
    return M.lever_off("merc", "contract not confirmed", false)
  end
  local th = Q.merc_h
  pcall(function() local e = board:getContractExpiryTime():getTotalHours() - hours; if e > 0 and e < 1000 then th = e end end)
  local tn = M.town_of(pc)
  R.merc.act = { mk = merc.pkey, lh = lh, ln = ln, rf = riv.fid, t_end = hours + th, town = tn }
  R.merc.next_h = hours + Q.week_h
  M.stats.merc = (M.stats.merc or 0) + 1
  M.gov("did", "merc")
  M.log(string.format("merc hired %s (%s) <- guild squad %s via %s, contract %.0f h near %s", tostring(ln), riv.fid, merc.pkey, via, th, tn))
  M.say(leader, M.SAY_MERC)
  M.emit(c, { type = "recruit_merc_hired", a = riv.fid, b = Q.merc_fid, leader_name = ln, town_name = tn,
              text = string.format("%s of %s hired Mercenary Guild blades near %s. Strike when the contract runs out.", tostring(ln), M.fthe(c, riv.fid), tn) })
end
function M.merc_watch(c, R, snap, hours)
  local a = R.merc.act
  local b = snap.by_pkey and snap.by_pkey[a.mk]
  local rec = b and b[1]
  if rec then
    local okb, board = pcall(function() return rec.pl:getBlackboard() end)
    if okb and board and not M.has_contract(board) then
      R.merc.act = nil
      M.log(string.format("merc contract ended %s: guild squad %s left (window open)", tostring(a.ln), a.mk))
      M.emit(c, { type = "recruit_merc_left", a = a.rf, b = M.Q.merc_fid, leader_name = a.ln, town_name = a.town,
                  text = string.format("The hired blades left %s of %s. The contract ran out.", tostring(a.ln), M.fthe(c, a.rf)) })
    end
    return
  end
  if hours > (a.t_end or 0) + M.Q.grace_h then R.merc.act = nil; M.log("merc watch dropped " .. tostring(a.ln) .. ": guild squad not loaded") end
end

-- R4: a caged slave whose owner matches no loaded trader or slaver is sold by the town he is caged in: "the cages of <town>"
-- is true whoever owns him, and the lever is a rumour only. TownBase:getFaction is the read the town_owners probe passed in game.
function M.cage_seller(ch, pf)   -- { fid, pkey = "" } | nil, "free" (not seen caged) | "town" (no usable town faction)
  local G = rawget(_G, "KMM_Gov")
  local cp
  if G and G.captive then cp = G.captive(ch) end
  if not (cp and cp.caged) then return nil, "free" end
  local ok, fid = M.probe_call("cage_town", function()
    local t = ch:getCurrentTownLocation()
    local f = t and t:getFaction()
    local gd = f and (f:getData() or f.data)
    return gd and gd.stringID
  end)
  if ok and type(fid) == "string" and fid ~= "" and fid ~= pf then return { fid = fid, pkey = "" } end
  return nil, "town"
end
-- what an unmatched owner hand names (diagnostic of the one scan line): the hand string and, if it is a loaded character,
-- his faction and trader flag
function M.owner_text(own, os_)
  local txt = "hand " .. tostring(os_ or "unreadable")
  local ok, who = M.probe_call("owner_char", function()
    local ch = own:getCharacter()
    if not ch then return "no character" end
    local f = ch:getFaction()
    local gd = f and (f:getData() or f.data)
    return string.format("character of %s, trader %s", tostring(gd and gd.stringID), tostring(ch:isATrader()))
  end)
  return txt .. ", " .. (ok and tostring(who) or "not resolved")
end

-- item 3: slave market race
function M.slave_try(c, R, snap, hours, px, pz, pc)
  local Q, pf = M.Q, M.pfac(c)
  M.gov("tried", "slaves")
  local okt, intown = pcall(function() return pc:getCurrentTownLocation() ~= nil end)
  if not (okt and intown) then M.gov("why", "slaves", "player not in a town"); return end
  local sset = {}
  for _, f in ipairs(Q.slavers) do sset[f] = true end
  local ph = {}
  pcall(function() for _, p in pairs(getPlayerInterface():getAllPlayerCharacters()) do local k = M.chk(p); if k then ph[k] = true end end end)
  local near, byh = {}, nil
  for _, rec in ipairs(snap.list or {}) do
    if rec.x and not rec.dead and M.dist(rec.x, rec.z, px, pz) <= Q.buyer_r then near[#near + 1] = rec end
  end
  local function owner_rec(os_)   -- slave owner: a trader/slaver among the loaded ones nearby (keys computed once per pass)
    if not byh then
      byh = {}
      for _, r in ipairs(near) do
        if r.trader or sset[r.fid or ""] then local h = M.chk(r.ch); if h then byh[h] = r end end
      end
    end
    return byh[os_]
  end
  local best, bs, bown, bok, nsl = nil, nil, nil, nil, 0
  local d = { noowner = 0, player = 0, loaded = 0, unmatched = 0, cage = 0, free = 0, town = 0, low = 0 }   -- R4: where each near slave stopped
  local sample
  for _, rec in ipairs(near) do
    if rec.town and rec.fid ~= pf and M.dist(rec.x, rec.z, px, pz) <= Q.slave_r and not rec.unique then
      local ok, st, own = pcall(function() local ch = rec.ch; return ch:isSlave(), ch:getMySlaveOwner() end)
      if ok and M.is_slave1(st) then
        nsl = nsl + 1
        local os_ = M.hk(own)
        if os_ and ph[os_] then
          d.player = d.player + 1
        else
          local o = os_ and owner_rec(os_)
          if o then d.loaded = d.loaded + 1
          else
            if own == nil then d.noowner = d.noowner + 1
            else
              d.unmatched = d.unmatched + 1
              if not sample and not M.X.diag then sample = M.owner_text(own, os_) end
            end
            local why
            o, why = M.cage_seller(rec.ch, pf)
            if o then d.cage = d.cage + 1; os_ = nil else d[why] = d[why] + 1 end
          end
          if o then
            local s = M.skill(rec.ch)
            if not (s and s >= Q.min_skill) then d.low = d.low + 1
            elseif not bs or s > bs then best, bs, bown, bok = rec, s, o, os_ end
          end
        end
      end
    end
  end
  if not best then
    M.gov("why", "slaves", nsl == 0 and "no slaves near" or (d.low > 0 and "slave skill below the floor") or "no slave with a known seller")
    if nsl > 0 and not M.X.diag then
      M.X.diag = true
      M.log(string.format("slave scan: %d slaves near, none fits (owner loaded %d, unmatched %d, none %d, player's %d; sold by the cage's town %d, not caged %d, town faction unread %d; skill below %d: %d; unmatched owner: %s)",
            nsl, d.loaded, d.unmatched, d.noowner, d.player, d.cage, d.free, d.town, Q.min_skill, d.low, sample or "-"))
    end
    return
  end
  local buyer, bd, leader, hand, lh, ln
  for _, rec in ipairs(near) do
    if sset[rec.fid or ""] and rec.pkey ~= "" and not (bown.pkey == "" and rec.fid == bown.fid) and rec.pkey ~= bown.pkey and rec.pkey ~= best.pkey and not rec.trader and not rec.combat and not rec.down then
      local d = M.dist(rec.x, rec.z, best.x, best.z)
      if not bd or d < bd then
        local l1, h1, s1, n1 = M.lead(rec)
        if l1 and s1 ~= bok then buyer, bd, leader, hand, lh, ln = rec, d, l1, h1, s1, n1 end
      end
    end
  end
  if not buyer then M.gov("why", "slaves", "no rival slaver squad near"); return end
  local okn, sn = pcall(function() return best.ch:getName() end)
  sn = (okn and type(sn) == "string" and sn ~= "") and sn or "a slave"
  local tn = M.town_of(pc)
  R.slave.next_h = hours + Q.week_h
  M.stats.slave_rumor = (M.stats.slave_rumor or 0) + 1
  M.gov("did", "slaves")
  M.log(string.format("slave rumor %s (skill %d, seller %s%s): %s of %s eyes the cages of %s", sn, math.floor(bs + 0.5), tostring(bown.fid),
        bown.pkey == "" and " by the cage's town" or "", tostring(ln), tostring(M.fname(c, buyer.fid)), tn))
  local buyer_name = M.fthe(c, buyer.fid)
  buyer_name = buyer_name:sub(1, 1):upper() .. buyer_name:sub(2)
  M.emit(c, { type = "recruit_slave_eyed", a = buyer.fid, b = bown.fid, leader_name = sn, town_name = tn,
              text = string.format("%s %s their eye on %s, the strongest in the cages of %s. They will come back with coin.", buyer_name, M.verb(c, buyer.fid, "has", "have"), sn, tn) })
end

function M.tick()
  if live(M, "off") then return end
  local now = os.clock()
  M.t0 = M.t0 or now
  if now - M.t0 < M.P.start_s or now - (M.last or -1e9) < M.P.tick_s then return end
  M.last = now
  if M.off_file() then return M.disable("state/recruitrace.off present", false, true) end
  local c = M.C()
  if not (c and c.state and c.emit and c.day) then return end
  local R, S = M.st(c)
  if not R then return end
  local ep = 0   -- T-017: the world epoch of the load gate
  pcall(function() ep = rawget(_G, "KMM_Gov").epoch() end)
  if M.S ~= S or M.E ~= ep then   -- another save or world: do not touch the runtime of the previous world
    if M.S ~= nil then M.log("world changed: runtime reset") end
    M.S, M.E, M.rt = S, ep, {}
    if R.pend then M.log("pending transfer dropped (loaded from save): " .. tostring(R.pend.name)); R.pend = nil end
  end
  M.R = R
  M.hook()
  local hours = M.hours(c)
  if not hours then return end
  if now - (M.rt.house or -1e9) >= M.P.house_s then M.rt.house = now; M.house(c, R) end
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot(2.0)
  if snap then M.x2(c, R, snap, hours, now) end
  if R.pend then return M.confirm(c, R, snap, hours) end
  local race = R.race
  if race then
    if M.rt.cancel == race.h or M.player_has(race.h) then
      M.stats.kept = M.stats.kept + 1
      M.emit(c, { type = "recruit_kept", a = race.fid, who = race.name, town_name = race.town,
                  text = string.format("Someone outbid %s for %s at the bar in %s.", M.fthe(c, race.fid), race.name, race.town) })
      M.rt.cancel = nil
      return M.finish(R, hours, M.P.cd_kept_h, "recruit cancel by player " .. race.name)
    end
    if not snap then return end
    local rec = M.find(snap, race)
    if not rec or rec.dead then
            -- 2026-11-17: the player left the town (bar unloaded) - the race is not cancelled: it is decided when the recruit is in the snapshot again
            -- (the player returned after the term -> the recruit is already being taken from him before his eyes). Dead or did not appear unseen_h after the term -> dropped.
      race.miss = (race.miss or 0) + 1
      if (rec and rec.dead) or hours >= race.t1 + (M.P.unseen_h or 168) then
        M.stats.lapsed = M.stats.lapsed + 1
        return M.finish(R, hours, M.P.cd_h, ((rec and rec.dead) and "race lapsed: recruit dead " or "race lapsed: recruit not seen again ") .. race.name)
      end
      if race.miss == M.P.lapse_miss then M.log("race waits: recruit unloaded, decided when seen again " .. race.name) end
      return
    end
    race.miss = 0
    if hours >= race.t1 then
      if hours - (R.last_take_h or -1e9) < M.P.week_h then race.t1 = (R.last_take_h or 0) + M.P.week_h; return end
      if rec.down or rec.combat then return end
      return M.take(c, R, rec, hours)
    end
    if not race.half and hours >= (race.t0 + race.t1) / 2 then
      local px, pz = M.player()
      if px and rec.x and M.dist(px, pz, rec.x, rec.z) <= M.P.say_r then
        race.half = true
        M.say(rec.ch, M.SAY_HALF[math.random(1, #M.SAY_HALF)])
      end
    end
    return
  end
  if hours < (R.next_h or -1e9) or hours < (R.last_take_h or -1e9) + M.P.week_h - M.P.race_h[2] then
    if now - (M.rt.cdsay or -1e9) >= M.P.pick_s then M.rt.cdsay = now; M.gov("why", "recruitrace", "cooldown between races") end
    return
  end
  if not snap or now - (M.rt.pick or -1e9) < M.P.pick_s then return end
  M.rt.pick = now
  local px, pz, pc = M.player()
  if not px then return end
  M.gov("tried", "recruitrace")
  local okt, intown = pcall(function() return pc:getCurrentTownLocation() ~= nil end)
  if not (okt and intown) then M.gov("why", "recruitrace", "player not in a town"); return end
  local okf, pf = pcall(function() return c.cfg().player_faction end)
  local rec, skill = M.pick(snap, px, pz, okf and pf or nil)
  if rec then M.start(c, R, rec, skill, hours, snap, px, pz) else M.gov("why", "recruitrace", "no eligible recruit near") end
end

function M.run()
  local ok, err = pcall(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("recruitrace", M.tick) end
    return M.tick()
  end)
  if not ok then M.stats.errors = M.stats.errors + 1; M.disable("tick: " .. tostring(err), false)
  elseif not M.off then h_ok("KMM_RecruitRace.module") end
end
function M._reset() M.off, M.rt, M.S, M.R, M.PROBE, M.tname, M.t0, M.last, M.hooked, M.X = false, {}, nil, nil, {}, {}, nil, nil, nil, { off = {}, ff = {} } end

if Events and Events.on then pcall(function() Events.on("GameWorld::charsUpdate", guarded("tick", M.run)) end) end
KMM_RecruitRace = M

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_RecruitRace ~= nil then rawset(_G, "KMM_RecruitRace", KMM_RecruitRace) end
