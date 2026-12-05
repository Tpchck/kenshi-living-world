-- KMM_Fates - fates of the world's heroes (2026-11-13, "Living world").
-- The conductor keeps 20-40 fictional "heroes" (mercenary, gang leader, army captain, relic hunter, trader): name, faction, role, tier T0..T3,
-- place (town/camp), reputation. Once per game day some heroes take a fate step by conductor events (faction victories) and chance:
-- tier promotion, own camp, switching faction, wound, capture (slavery), death (replaced by a new hero). Each change is a C.emit (chronicle/rumours).
-- Visible: the player near a hero's place -> KMM_Traces.request: a squad of the hero's tier faction goes to the hero's town; the squad leader is renamed to the hero's name
-- (Character:setName, ActivePlatoon:setName from the reference). The leader's death (isDead / leader name changed) -> hero fate + chronicle.
-- State: S.ext.fates (in the conductor save, lazy creation, ~10 KB). Does nothing at start; all under pcall, on an error the module switches off until restart.
-- S6 (2026-11-15): links with the core and modules. Heavy deeds (bus KMM_Deeds: killed/executed/captured) of a hero's squad against a faction
-- with a law -> the hero's bounty with the victim's law enforcers (h.bb/h.b, mechanic KMM_Outlaws: add_bounty/lawful/law), on a live leader -
-- at once the core's native bounty (unfairAddToBounty under the Outlaws crash guard probe_call), otherwise - when the squad comes out (Outlaws native_bounty).
-- The bounty melts and attracts hunters (death/prison). A repeat meeting with the player -> the leader's native long memory (KMM_Nemesis remember
-- -> KMM_Native.remember_lt). Whether the faction is alive and its hostility to the player are read from the core (C.alive, FactionRelations) with a fallback.
-- Own: h.bb/h.b (the core character exists only while the squad is near the player), h.met (the leader is a new character every time - the core memory does not survive a spawn).
-- Log: C:/KenshiModMap/logs/fates.log. Kenshi Lua 5.1; everything - fields of the table M (local limit).
-- T-003 (pillar P3, consequences stay; returned from a4f55e1^): a hero's band is a real persistent squad. It appears once,
-- through KMM_Traces.request with keep=true (engine persistent squad, keep pool: no release by age) and a vanilla AI package
-- by role (wandering town to town for mercenaries, traders and relic hunters; travel to the home town for chiefs and captains),
-- and then lives on out of sight. While its platoon key stays in the Traces registry the hero gets no second squad; when the
-- engine loses the squad (dead or gone from the faction lists) the hero falls ("fell with his band"). No squad appears if
-- persistence is not possible (max_kept). Links back: KMM_Outlaws hire (wanted man signs on as a mercenary captain) and hunter
-- (a mercenary hero collects a bounty), KMM_Diplo duel line for hero squads (keys()). Switch: runtime_off "fates".
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Fates] "
local M = { off = false, live = {}, wins = {}, subbed = false, last = -1000, pend = nil, nlog = 0, DAY_EMITS = 0 }

local DEF = {
  enabled = true,
  count = 28,            -- target number of heroes (20..40)
  tick_s = 8,            -- real seconds between module ticks
  step_p = 0.30,         -- share of heroes taking a fate step per game day
  max_catchup = 3,       -- no more days per tick (save load)
  max_emits_day = 5,     -- no more rumour events per game day
  death_p = { 0.05, 0.04, 0.03, 0.02 },   -- death per step by tier T0..T3
  capture_p = 0.03, wound_p = 0.12,
  vis_r = 25000,         -- the player closer than this to the hero's place -> the hero's squad may appear
  cd_h = 48,             -- game hours between appearances of one hero
  spawn_p = 0.5,         -- chance of appearing at a check (once per tick_s) when all conditions are met
  max_live = 3,          -- simultaneously watched hero squads
  pend_s = 120,          -- s of waiting for a request spawn
  watch_s = 1800,        -- s of watching a hero's squad
  log_max = 400,
  deed_bounty = true,    -- S6: hero deeds -> bounty
  deed_r = 30000,        -- a deed is credited to the hero of the faction whose home is closer than this to the deed place (or a live squad near the player)
  deed_day = 2,          -- deeds per hero per game day
  deeds_day = 6,         -- deeds of all heroes per game day
  deed_cap = 50000,      -- ceiling of a hero's bounty
  bounty_decay = 0.01,   -- the bounty melts per day
  justice_per = 1 / 400000, justice_max = 0.04,   -- hunters: chance per fate step from the bounty
  hostile_rel = -30,     -- the hero's faction attitude to the player in the core is not above -> the leader goes after the player
  memory = true, mem_day = 4,   -- the leader's native memory at a repeat meeting; no more records per game day
  max_kept = 12,         -- T-003: permanent hero squads in the world (Traces pool keep, nat_keep_max 16)
}
local PKG = { mercenary = "wander", trader = "wander", relic_hunter = "wander", bandit_chief = "travel", army_captain = "travel" }   -- T-003: vanilla package by role
local ROLES = { "mercenary", "bandit_chief", "army_captain", "relic_hunter", "trader" }
local ROLE_TITLE = { mercenary = "mercenary captain", bandit_chief = "bandit chief", army_captain = "army captain",
                     relic_hunter = "relic hunter", trader = "caravan master" }
local ROLE_W = { mercenary = 3, bandit_chief = 2, army_captain = 2, relic_hunter = 2, trader = 2 }
local SYL_A = { "Ha", "Ka", "Ro", "Va", "Tha", "Mo", "Ze", "Bru", "Sha", "Dro", "Ner", "Kel", "Jo", "Ur", "Ska", "Gru", "Ya", "Lo", "Ta", "Fen" }
local SYL_B = { "r", "rr", "n", "k", "l", "d", "m", "x", "th", "g" }
local SYL_C = { "a", "o", "u", "ek", "ar", "en", "ak", "ra", "is", "on" }
local EPI = { "Scar", "Ironhand", "Blackwater", "Deadeye", "Gutter", "Rustblade", "Longstride", "Ashfang", "Bonesaw", "Quickknife",
              "Stormhide", "Redsand", "Hollow", "Dustwalker", "Coldiron", "Skinner", "Burnt", "Oldmoon", "Halfhand", "Greycloak" }
local BANDITISH = { "bandit", "raider", "thie", "outlaw", "gang", "skin", "hungry", "rust", "cannibal", "pirate" }

function M.log(msg)
  if M.nlog >= DEF.log_max then return end
  M.nlog = M.nlog + 1
  local ok, f = pcall(io.open, KMM_ROOT("C:/KenshiModMap/logs/fates.log"), "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", tostring(msg), "\n"); f:close() end
  pcall(function() if KenshiLua and KenshiLua.log then KenshiLua.log(TAG .. tostring(msg)) end end)
end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_Fates.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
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
function M.fail(where, err)
  local p = down(M, "off", "KMM_Fates.module", err)
  M.log((p and ("failed, retry in " .. p .. " s") or "disabled until restart") .. " in " .. where .. ": " .. tostring(err))
end
function M.cfg()
  local c = DEF
  local ok, p = pcall(function() return KMM_Conductor.cfg().params.fates end)
  if ok and type(p) == "table" then
    c = {}
    for k, v in pairs(DEF) do c[k] = v end
    for k, v in pairs(p) do c[k] = v end
  end
  return c
end
function M.rnd(a, b) return math.random(a, b) end
function M.pick(t) return t[math.random(1, #t)] end
function M.today(C)
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return math.floor(d) end
  local ok2, d2 = pcall(C.day)
  return ok2 and math.floor(d2 or 0) or 0
end
function M.hours(C)
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if ok and type(h) == "number" then return h end
  return M.today(C) * 24
end

-- state -----------------------------------------------------------------------------------------------------------
function M.F(S)
  S.ext = S.ext or {}
  local F = S.ext.fates
  if type(F) ~= "table" then F = { v = 1, nid = 1, H = {}, day = nil }; S.ext.fates = F end
  F.H = F.H or {}; F.nid = F.nid or 1
  return F
end
function M.hero_list(F)
  local out = {}
  for k, h in pairs(F.H) do out[#out + 1] = h end
  table.sort(out, function(a, b) return a.i < b.i end)
  return out
end

-- world: towns, factions -------------------------------------------------------------------------------------------------
function M.world(C, S, day)
  local W = M.W
  if W and W.day == day and W.S == S then return W end
  W = { day = day, S = S, towns = {}, by = {}, own = {}, cand = {} }
  for _, t in ipairs(C.towns() or {}) do
    if t.x and t.z then
      W.towns[#W.towns + 1] = t; W.by[t.sid] = t
      if t.owner then W.own[t.owner] = W.own[t.owner] or {}; table.insert(W.own[t.owner], t) end
    end
  end
  local tr = C.read_json("traces.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/traces.json"))
  W.tr = (tr and tr.factions) or {}
  local pf = C.cfg().player_faction
  for fid, f in pairs(S.F or {}) do
    local e = W.tr[fid]
    if f.alive and not f.player and not f.sleeper and fid ~= pf and e and e.tiers and next(e.tiers) and (W.own[fid] or C.fpos(fid)) then
      W.cand[#W.cand + 1] = fid
    end
  end
  table.sort(W.cand)
  M.W = W
  return W
end
function M.tname(W, h)
  local t = h.s and W.by[h.s]
  return t and t.name or "the wastes"
end
function M.faction_pick(C, W, role, not_fid)
  local best, tot = {}, 0
  for _, fid in ipairs(W.cand) do
    if fid ~= not_fid and M.tier_sid(W, fid, 1) then   -- a hero of a faction without a squad template could never be met
      local nm = string.lower(tostring(C.name(fid) or ""))
      local w = 1
      local owns = W.own[fid] ~= nil
      if role == "bandit_chief" then
        local b = false
        for _, k in ipairs(BANDITISH) do if nm:find(k, 1, true) then b = true; break end end
        w = b and 5 or (owns and 0.3 or 2)
      elseif role == "army_captain" or role == "trader" then
        w = owns and 4 or 0.3
      end
      best[#best + 1] = { fid, w }; tot = tot + w
    end
  end
  if tot <= 0 then return nil end
  local r = math.random() * tot
  for _, p in ipairs(best) do r = r - p[2]; if r <= 0 then return p[1] end end
  return best[#best][1]
end
function M.place(C, W, h)   -- the hero's town: the faction's own town, otherwise the nearest to the faction position
  local own = W.own[h.f]
  local t
  if own and #own > 0 then t = M.pick(own)
  else
    local fx, fz = C.fpos(h.f)
    local bd
    if fx then for _, x in ipairs(W.towns) do local d = (x.x - fx) ^ 2 + (x.z - fz) ^ 2; if not bd or d < bd then bd, t = d, x end end end
  end
  if t then h.s, h.x, h.z = t.sid, t.x + math.random(-400, 400), t.z + math.random(-400, 400); h.camp = nil
  else local fx, fz = C.fpos(h.f); h.s, h.x, h.z = nil, fx, fz end
end
function M.new_name(F)
  for _ = 1, 30 do
    local nm = M.pick(SYL_A) .. M.pick(SYL_B) .. M.pick(SYL_C) .. " " .. M.pick(EPI)
    local used = false
    for _, h in pairs(F.H) do if h.n == nm then used = true; break end end
    if not used then return nm end
  end
  return M.pick(SYL_A) .. M.pick(SYL_C) .. " " .. M.pick(EPI) .. F.nid
end
function M.pick_role()
  local tot = 0
  for _, r in ipairs(ROLES) do tot = tot + ROLE_W[r] end
  local x = math.random() * tot
  for _, r in ipairs(ROLES) do x = x - ROLE_W[r]; if x <= 0 then return r end end
  return "mercenary"
end
function M.new_hero(C, F, W, day, tier)
  local role = M.pick_role()
  local fid = M.faction_pick(C, W, role)
  if not fid then return nil end
  if not tier then
    local r = math.random()
    tier = r < 0.6 and 0 or (r < 0.9 and 1 or (r < 0.98 and 2 or 3))
  end
  local h = { i = F.nid, n = M.new_name(F), f = fid, r = role, t = tier, rep = math.random(-10, 20), w = 0, st = "a", since = day, sp = -1000 }
  F.nid = F.nid + 1
  F.H["h" .. h.i] = h
  M.place(C, W, h)
  if role == "bandit_chief" and tier >= 2 then M.camp(h, W) end
  return h
end
function M.camp(h, W)
  local t = h.s and W.by[h.s]
  if not t then return false end
  local a = math.random() * 6.2832
  local d = math.random(4000, 8000)
  h.x, h.z, h.camp = t.x + math.cos(a) * d, t.z + math.sin(a) * d, true
  return true
end

-- events ---------------------------------------------------------------------------------------------------------------
function M.emit(C, W, h, typ, text, extra)
  if M.DAY_EMITS >= (M.cfg().max_emits_day or 5) then return end
  M.DAY_EMITS = M.DAY_EMITS + 1
  local ev = { type = typ, a = h.f, town_sid = h.s, town_name = M.tname(W, h), leader_name = h.n, status = h.st, text = text, met = ((h.met or 0) > 0) or nil }   -- met: the player's squad met this hero (Rumors tells such a fate first)
  if extra then for k, v in pairs(extra) do ev[k] = v end end
  pcall(C.emit, ev)
  M.log(string.format("[day %s] %s: %s", tostring(M.W and M.W.day), typ, text))
end
function M.sub(C)
  if M.subbed then return end
  M.subbed = true
  pcall(function()
    C.subscribe("*", function(ev)
      local t = ev.type
      if (t == "town_captured" or t == "raid" or t == "joint_raid" or t == "military") and ev.a then
        M.wins[ev.a] = math.min(5, (M.wins[ev.a] or 0) + 1)
      elseif t == "deed" then M.on_deed_g(ev) end
    end)
  end)
end

-- S6: core and modules -----------------------------------------------------------------------------------------------------
function M.stat(k) M.stats[k] = (M.stats[k] or 0) + 1 end
function M.OM()   -- the KMM_Outlaws bounty mechanic (add_bounty, lawful, probe_call, native_bounty): reused, not duplicated
  local O = rawget(_G, "KMM_Outlaws")
  local OM = type(O) == "table" and O._M
  if type(OM) == "table" and OM.add_bounty and OM.engine_add and OM.probe_call and OM.DEED_B and not OM.off then
    if M.om_warn then M.om_warn = nil; M.log("bounty link back: KMM_Outlaws available") end
    return OM
  end
    -- Outlaws pause (Gov registry) - temporary: the link returns by itself; one marker per transition
  if not M.om_warn then M.om_warn = true; M.log("bounty link waits: KMM_Outlaws " .. ((type(OM) == "table") and "paused" or "not loaded")) end
  return nil
end
function M.alive(C, S, fid)   -- the conductor core (C.alive is always exported)
  local ok, v = pcall(C.alive, fid)
  return ok and v == true
end
function M.prel(C, fid)   -- the hero faction's attitude to the player: the core's FactionRelations, fallback - the conductor model (C.rel), otherwise nil
  local pf = C.cfg().player_faction
  if not pf then return nil end
  local ok, v = pcall(function()
    local fm = getGameWorld().factionMgr
    return fm:getFactionByStringID(fid).relations:getFactionRelation(fm:getFactionByStringID(pf))
  end)
  if ok and type(v) == "number" and v == v then return v, "core" end
  if C.rel then local ok2, r = pcall(C.rel, fid, pf); if ok2 and type(r) == "number" then return r, "model" end end
  return nil
end
function M.hostile(C, cfg, h)   -- the leader goes after the player: the faction is hostile in the core; without the core - the old rule by fame
  if h.r ~= "bandit_chief" then return false end
  local r = M.prel(C, h.f)
  if r ~= nil then return r <= (cfg.hostile_rel or -30) end
  return h.rep < 20
end
function M.deed_who(cfg, F, ev)   -- whose deed: a live named faction squad near the player, otherwise the faction's hero nearest to the deed place
  local best, bd
  for _, h in ipairs(M.hero_list(F)) do
    if h.f == ev.a and h.st == "a" then
      local lv = M.live["h" .. h.i]
      if lv and lv.named then return h, lv end
      if ev.x and ev.z and h.x and h.z then
        local d = (h.x - ev.x) ^ 2 + (h.z - ev.z) ^ 2
        if d <= cfg.deed_r * cfg.deed_r and (not bd or d < bd) then best, bd = h, d end
      end
    end
  end
  return best, nil
end
function M.outlaw_owns(C, S, ev)   -- one deed - one bounty: the same crediting rule as in KMM_Outlaws (deed_who: a live gang
    -- or the faction's nearest wanted one within deed_r); if Outlaws takes the deed for itself - Fates does not touch it
  local O = rawget(_G, "KMM_Outlaws")
  local OM = type(O) == "table" and O._M
  if type(OM) ~= "table" or OM.off or OM.deed_off or not (OM.deed_who and OM.O and OM.cfg) then return false end
  local ok, r = pcall(function()
    local oc = OM.cfg()
    if oc.deed_bounty == false or not (OM.DEED_B and OM.DEED_B[ev.kind]) then return false end
    if type(S.ext.outlaws) ~= "table" or not OM.data(C) then return false end
    return OM.deed_who(OM.O(S), oc, ev) ~= nil
  end)
  return ok and r == true
end
function M.lawful(C, OM, W, fid)   -- public KMM_Outlaws.lawful; without Outlaws data - the faction's towns / own police
  local O = rawget(_G, "KMM_Outlaws")
  if type(O) == "table" and O.lawful then
    local ok, v = pcall(O.lawful, fid)
    if ok and v == true then return true end
    local okd, D = pcall(OM.data, C)
    if ok and okd and D then return false end
  end
  return W.own[fid] ~= nil or (OM.law and OM.law(fid) ~= fid)
end
function M.epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
-- T-017: a live entry holds no engine object: { key = platoon string key, hd = leader handle (a value), ep = world epoch,
-- t, named, hostile }. The platoon is resolved at the call from the Gov snapshot (records checked against the engine's
-- live set), the hero from the handle; nothing of an earlier epoch is resolved (pcall does not stop an access violation).
function M.live_pl(lv)
  if not (lv and lv.key and lv.ep == M.epoch()) then return nil end
  local G = rawget(_G, "KMM_Gov")
  if not (G and G.snapshot) then return nil end
  local ok, snap = pcall(G.snapshot)
  for _, r in ipairs((ok and snap and snap.by_pkey and snap.by_pkey[lv.key]) or {}) do
    local okp, p = pcall(function() local x = r.pl; if x and x:getPlatoonStringID() == lv.key then return x end end)
    if okp and p then return p end
  end
end
function M.hero(lv)   -- the hero himself by handle: Character | nil (unloaded, gone, another world)
  if not (lv and lv.hd and lv.ep == M.epoch()) then return nil end
  local ok, c = pcall(function() if lv.hd:isValid() then return lv.hd:getCharacter() end end)
  return ok and c or nil
end
function M.boss(lv, p)   -- the hero, else the leader of the loaded squad
  local c = M.hero(lv)
  if c then return c end
  p = p or M.live_pl(lv)
  if not p then return nil end
  local ok, l = pcall(function() return p:getSquadLeader() end)
  return ok and l or nil
end
function M.sync_S(S)   -- another save/world (T-017: a new state table or a new load gate epoch): do not touch the previous world
  local ep = M.epoch()
  if M.live_S ~= S or M.live_E ~= ep then
    if M.live_E ~= nil and M.live_E ~= ep then
      local hands = {}
      for _, lv in pairs(M.live) do if lv.hd then hands[#hands + 1] = lv.hd end end
      pcall(function() rawget(_G, "KMM_Gov").held_report(hands) end)
    end
    if M.live_S ~= nil and next(M.live) then M.log("world changed: live squads dropped") end
    M.live_S, M.live_E = S, ep; M.live = {}; M.pend = nil; M.W = nil
  end
end
function M.bounty_add(OM, h, fid, amt)   -- public KMM_Outlaws.add_bounty (M.OM() has already checked the module)
  return rawget(_G, "KMM_Outlaws").add_bounty(h, fid, amt)
end
function M.on_deed(ev)
  if live(M, "off") or live(M, "deed_off") or type(ev) ~= "table" then return end
  local cfg = M.cfg()
  if cfg.deed_bounty == false or ev.by_player or ev.to_player or not (ev.a and ev.b) or ev.a == ev.b then return end
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" or type(S.ext) ~= "table" or type(S.ext.fates) ~= "table" then return end
  local OM = M.OM()
  if not (OM and OM.DEED_B[ev.kind]) then return end
  M.sync_S(S)
  if M.outlaw_owns(C, S, ev) then M.stat("deed_outlaw"); return end
  local F = M.F(S)
  local h, lv = M.deed_who(cfg, F, ev)
  if not h then return end
  local day = M.today(C)
  local W = M.world(C, S, F.day or day)
  if not M.lawful(C, OM, W, ev.b) then M.stat("deed_lawless"); return end
  if M.deed_d ~= day then M.deed_d = day; M.deed_n = 0 end
  if type(h.dd) ~= "table" or h.dd.d ~= day then h.dd = { d = day, n = 0, k = {} } end
  local dk = tostring(ev.b) .. "|" .. ev.kind
  if h.dd.k[dk] then M.stat("deed_dup"); return end
  h.b = h.b or 0; h.bb = h.bb or {}
  if h.dd.n >= cfg.deed_day or M.deed_n >= cfg.deeds_day or h.b >= cfg.deed_cap then M.stat("deed_capped"); return end
  h.dd.k[dk] = true; h.dd.n = h.dd.n + 1; M.deed_n = M.deed_n + 1
  local amt = math.floor(OM.DEED_B[ev.kind] * (h.t + 1) * (1 + 0.25 * (math.min(math.max(tonumber(ev.n) or 1, 1), 5) - 1)))
  amt = math.max(0, math.min(amt, cfg.deed_cap - h.b))
  local b0 = h.b
  local lf = M.bounty_add(OM, h, ev.b, amt)
  local inc = h.b - b0
  h.rep = math.max(-100, h.rep - 3)
  M.stat("deed")
  local nat = "later"
  if lv and inc >= 1 then
    local ocfg = OM.cfg and OM.cfg() or {}
    local leader = ocfg.native_bounty ~= false and M.boss(lv) or nil
    if ocfg.native_bounty == false then nat = "off"
    elseif leader then
      local _, why = OM.engine_add(leader, lf, inc)   -- T-010: the engine bounty is written by Outlaws only
      nat = why
    end
  end
  M.log(string.format("deed bounty +%d on %s (%s %s, law %s): native %s", inc, h.n, ev.kind, tostring(ev.b), tostring(lf), nat))
  local vn = tostring(C.name(ev.b) or ev.b)
  local tmpl = (OM.DEED_T and OM.DEED_T[ev.kind]) or "wronged %s"
  M.emit(C, W, h, "fate_deed", string.format("Witnesses%s name %s, %s of %s: %s. The law now offers %d cats for the capture.",
         ev.town_name and (" near " .. ev.town_name) or "", h.n, ROLE_TITLE[h.r], tostring(C.name(h.f)), string.format(tmpl, vn), h.b),
         { b = ev.b, deed = ev.kind, bounty = h.b, status = "wanted", town_sid = ev.town_sid or h.s, town_name = ev.town_name or M.tname(W, h) })
end
function M.on_deed_g(ev)   -- an error disables only the deed link, not the module and not the victory subscription
  if type(ev) == "table" and ev.by_player and ev.witnessed == false then M.stat("deed_unwitnessed"); return end   -- Y1: a player deed without witnesses - the world does not know of it
  local ok, err = pcall(M.on_deed, ev)
  if not ok then M.log("deed bounty " .. why_p(down(M, "deed_off", "KMM_Fates.deed_bounty", err)) .. ": " .. tostring(err)) end
end
function M.bounty_day(cfg, h)   -- the bounty melts (as in Outlaws "at the bottom")
  if not (h.b and h.b > 0 and h.bb) then return end
  local tot = 0
  for f, v in pairs(h.bb) do
    v = math.floor(v * (1 - (cfg.bounty_decay or 0.01)))
    if v < 100 then h.bb[f] = nil else h.bb[f] = v; tot = tot + v end
  end
  h.b = tot
  if tot <= 0 then h.b, h.bb, h.lf = nil, nil, nil end
end
function M.justice(C, F, W, cfg, h, day)   -- the core's bounty hunters go after the bounty: death or prison (the bounty is closed)
  if not (h.b and h.b > 0) then return false end
  if math.random() >= math.min(cfg.justice_max, h.b * cfg.justice_per) then return false end
  M.stat("justice")
  if math.random() < 0.5 then M.die(C, F, W, h, day, "was hunted down by bounty hunters"); return true end
  h.st = "e"; h.un = day + math.random(15, 40)
  M.emit(C, W, h, "fate_jailed", string.format("%s was taken alive by bounty hunters near %s; the %d-cat bounty is paid.", h.n, M.tname(W, h), h.b),
         { status = "jailed", bounty = h.b })
  M.log(string.format("justice: %s jailed, bounty %d closed", h.n, h.b))
  h.b, h.bb, h.lf = nil, nil, nil
  return true
end
function M.on_meet(C, cfg, h, lv, p)   -- the hero's squad near the player: the core's native bounty + the leader's native memory at a repeat meeting
  local leader = M.boss(lv, p)
  if not leader then return end
  if h.b and h.b > 0 and h.bb then
    local OM = M.OM()
    local O = rawget(_G, "KMM_Outlaws")
    local nb = (type(O) == "table" and O.native_bounty) or (OM and OM.native_bounty)
    if OM and nb then
      local e0 = OM.engine_total and OM.engine_total(leader)
      local ok, r = pcall(nb, h, leader)
      local e1 = OM.engine_total and OM.engine_total(leader)
      M.log(string.format("native bounty %s on %s: ours %d, engine %s -> %s", (ok and r) and OM.verdict(1, e0, e1) or "FAIL", h.n, h.b, tostring(e0), tostring(e1)))
    end
  end
  h.met = (h.met or 0) + 1
  if cfg.memory == false or h.met < 2 then return end
  local day = M.today(C)
  if M.mem_d ~= day then M.mem_d = day; M.mem_n = 0 end
  if M.mem_n >= (cfg.mem_day or 4) then M.stat("mem_capped"); return end
  local NM = rawget(_G, "KMM_Nemesis")
  local rem = type(NM) == "table" and NM.remember   -- public export of KMM_Nemesis
  local tag = lv.hostile and "LT_MY_INTRUDER" or "LT_FRIENDLY_AQUAINTANCE"   -- an enemy remembers a stranger, the rest - an acquaintance
  if type(rem) ~= "function" then
    if not M.mem_warn then M.mem_warn = true; M.log("memory link idle: KMM_Nemesis remember missing") end
    return
  end
  M.mem_n = M.mem_n + 1
  local ok, err = pcall(rem, leader, tag)
  M.stat("memory")
  M.log(string.format("memory %s for %s (meeting #%d): %s", tag, h.n, h.met, ok and "sent" or ("error " .. tostring(err))))
end

-- fate step -------------------------------------------------------------------------------------------------------------
function M.remove(F, h)
  F.H["h" .. h.i] = nil; M.live["h" .. h.i] = nil
  if h.pk then   -- T-003 review S2: the band outlives its hero -> it leaves the keep pool and ages out (ext pool), the slot is not lost
    local T = rawget(_G, "KMM_Traces")
    if T and T.unkeep then local ok, r = pcall(T.unkeep, h.pk); M.log(string.format("band of %s: key %s %s", h.n, tostring(h.pk), (ok and r) and "back to the engine (ages out)" or "not in the registry")) end
    h.pk = nil
  end
end
function M.die(C, F, W, h, day, how)
  local fn = C.name(h.f)
  local bt = (h.b and h.b > 0) and string.format(" The %d-cat bounty is closed.", h.b) or ""
  M.emit(C, W, h, "fate_death", string.format("%s, %s of %s, %s near %s.%s", h.n, ROLE_TITLE[h.r], fn, how, M.tname(W, h), bt),
         { status = "dead", bounty = h.b })
  M.remove(F, h)
  M.new_hero(C, F, W, day, math.random() < 0.85 and 0 or 1)   -- replacement: a new name rises in place of the fallen
  M.stats.deaths = M.stats.deaths + 1
end
function M.promote(C, F, W, h)
  h.t = h.t + 1; h.w = 0; h.rep = math.min(100, h.rep + 10)
  M.emit(C, W, h, "fate_rise", string.format("%s, %s of %s, has risen in rank after victories near %s.", h.n, ROLE_TITLE[h.r], C.name(h.f), M.tname(W, h)),
         { status = "rise" })
  M.stats.rise = M.stats.rise + 1
end
function M.defect(C, F, W, h, why, nf)
  nf = nf or M.faction_pick(C, W, h.r, h.f)   -- defect_live passes the faction the engine already set
  if not nf then return false end
  local old = h.f
  h.f = nf; h.camp = nil; h.rep = h.rep - 5
  M.place(C, W, h)
  M.emit(C, W, h, "fate_defect", string.format("%s, once of %s, now serves %s.", h.n, C.name(old), C.name(nf)), { b = old, status = why or "defect" })
  M.stats.defect = M.stats.defect + 1
  return true
end
-- exit of the model's "defect" and "wounded" for a hero whose kept squad stands near the player (ADR 0017). Far (no loaded squad): model
-- unchanged (kept heroes are not rolled). defect: his leader really changes side through the lever of RecruitRace (new temporary platoon of the
-- new faction + Character:setFaction, same crash guard, same off files); wounded: the squad runs (Blackboard:runAway, as KMM_Self retreat).
function M.defect_live(C, F, W, h, lv, p, why)
  local RR = rawget(_G, "KMM_RecruitRace")
  if not (RR and RR.probe_call and RR.P and RR.P.tpl) then return false end
  if RR.off_file and RR.off_file() then M.log("defect lever: off (RecruitRace off file), model only for " .. tostring(h.n)); return false end
  local ch = M.boss(lv, p)
  local okd, dead = pcall(function() return ch == nil or ch:isDead() or ch:isPlayerCharacter() end)
  if not okd or dead then return false end
  local nf = M.faction_pick(C, W, h.r, h.f)
  if not nf then return false end
  local okw, gw = pcall(getGameWorld)
  if not okw or not gw then return false end
  local okf, fo = pcall(function() return gw.factionMgr:getFactionByStringID(nf) end)
  local okt, tpl = pcall(function() return gw.gamedata:getData(RR.P.tpl, (itemType and itemType.SQUAD_TEMPLATE) or 52) end)
  local okp, pos = pcall(function() return ch:getPosition() end)
  if not (okf and fo and okt and tpl and okp and pos) then return false end
  local okpl, pl = RR.probe_call("platoon", function() return fo:createNewEmptyActivePlatoon(tpl, false, pos) end)
  local ap = okpl and pl and select(2, pcall(function() return pl:getActivePlatoon() end))
  if not (okpl and pl and ap and type(ap) ~= "string") then
    if okpl and pl and RR.free then RR.free(pl) end
    M.log("defect lever: no new platoon for " .. h.n)
    return false
  end
  local okc = RR.probe_call("setfaction", function() ch:setFaction(fo, ap) end)
  if not okc then
    if RR.free then RR.free(pl) end
    M.log("defect lever: setFaction call failed for " .. h.n)
    return false
  end
  local old, pk = h.f, h.pk
  if pk then   -- the rest of the band is no longer the hero's: it leaves the keep pool and ages out
    local T = rawget(_G, "KMM_Traces")
    if T and T.unkeep then pcall(T.unkeep, pk) end
    h.pk = nil
  end
  M.live["h" .. h.i] = nil
  h.sp = M.hours(C)   -- the defected hero still walks nearby in his new platoon: no second squad of the same name before cd_h
  M.defect(C, F, W, h, why, nf)
  M.stats.defect_live = (M.stats.defect_live or 0) + 1
  M.log(string.format("acted defect: %s walked out of his squad and now serves %s (was %s), setFaction", h.n, tostring(nf), tostring(old)))
  return true
end
function M.wound_live(C, F, W, h, lv, p, day)
  local ok = pcall(function() p:getBlackboard():runAway() end)
  if not ok then return false end
  h.st = "w"; h.un = day + math.random(3, 8)
  if h.t >= 1 then M.emit(C, W, h, "fate_wounded", string.format("%s was badly wounded near %s.", h.n, M.tname(W, h)), { status = "wounded" }) end
  M.stats.wound = M.stats.wound + 1
  M.stats.wound_live = (M.stats.wound_live or 0) + 1
  M.log(string.format("acted wounded: the squad of %s breaks off and runs (runAway)", h.n))
  return true
end
function M.kept_fate(C, F, W, cfg, h, day)
  local lv = M.live["h" .. h.i]
  if not lv or h.st ~= "a" then return end
  local p = M.live_pl(lv)
  if not p then return end
  local S = C.state()
  if not M.alive(C, S, h.f) then M.defect_live(C, F, W, h, lv, p, "fall"); return end
  local r = math.random()
  if h.r == "mercenary" and r < 0.08 then M.defect_live(C, F, W, h, lv, p, "hire")
  elseif r > 1 - cfg.wound_p then M.wound_live(C, F, W, h, lv, p, day) end
end
function M.fate(C, F, W, cfg, h, day)
  local S = C.state()
  if M.kept(rawget(_G, "KMM_Traces"), h) then   -- T-003: the hero has a live permanent squad - life, death and capture are decided by the core, the model only accumulates fame
    h.w = h.w + 1; h.rep = math.min(100, h.rep + 2)
    pcall(M.kept_fate, C, F, W, cfg, h, day)
    return
  end
  if not M.alive(C, S, h.f) then M.defect(C, F, W, h, "fall"); return end
  if M.justice(C, F, W, cfg, h, day) then return end
  local bonus = M.wins[h.f] or 0
  if bonus > 0 and math.random() < 0.5 then M.wins[h.f] = bonus - 1; h.w = h.w + 1 end   -- faction victory by conductor events
  local r = math.random()
  local pd = (cfg.death_p[h.t + 1] or 0.03)
  if r < pd then M.die(C, F, W, h, day, "was killed in battle"); return end
  if r < pd + cfg.capture_p then
    h.st = "e"; h.un = day + math.random(15, 40)
    M.emit(C, W, h, "fate_enslaved", string.format("%s was taken by slavers near %s.", h.n, M.tname(W, h)), { status = "enslaved" })
    M.stats.slave = M.stats.slave + 1
    if cfg.far_trace ~= false then   -- exit wave 3: a slaver caravan (Traces slave_caravan, queued) carries him from the place of capture
      local okc = pcall(C.emit, { type = "slave_caravan", town_sid = h.s, town_name = M.tname(W, h), leader_name = h.n,
                                  text = string.format("Slavers drive captives out of %s; %s is among them.", M.tname(W, h), h.n) })
      M.stats.slave_trace = (M.stats.slave_trace or 0) + (okc and 1 or 0)
      M.log("acted slave_caravan: " .. h.n .. " carried off from " .. tostring(M.tname(W, h)))
    end
    return
  end
  if r < pd + cfg.capture_p + cfg.wound_p then
    h.st = "w"; h.un = day + math.random(3, 8)
    if h.t >= 1 then M.emit(C, W, h, "fate_wounded", string.format("%s was badly wounded near %s.", h.n, M.tname(W, h)), { status = "wounded" }) end
    M.stats.wound = M.stats.wound + 1
    return
  end
  h.w = h.w + 1; h.rep = math.min(100, h.rep + 2)
  if h.w >= 3 + 2 * h.t and h.t < 3 then M.promote(C, F, W, h); return end
  local q = math.random()
  if h.r == "bandit_chief" and h.t >= 1 and not h.camp and h.w >= 2 and q < 0.3 then
    if M.camp(h, W) then
      M.emit(C, W, h, "fate_gang", string.format("%s has taken command of a gang near %s.", h.n, M.tname(W, h)), { status = "gang" })
      M.stats.camp = M.stats.camp + 1
    end
  elseif h.r == "mercenary" and q < 0.08 then M.defect(C, F, W, h, "hire")
  elseif h.r == "relic_hunter" and q < 0.06 then
    h.rep = math.min(100, h.rep + 8)
    M.emit(C, W, h, "fate_relic", string.format("%s returned from the ruins near %s with a relic.", h.n, M.tname(W, h)), { status = "relic" })
  elseif h.r == "trader" and q < 0.06 then
    h.rep = math.min(100, h.rep + 3)
    M.emit(C, W, h, "fate_trade", string.format("%s the caravan master grew rich on the roads near %s.", h.n, M.tname(W, h)), { status = "trade" })
  elseif q > 0.9 and not h.camp then M.place(C, W, h) end   -- moved to another town (quietly)
end
function M.day_step(C, F, day)
  local S = C.state()
  local cfg = M.cfg()
  local W = M.world(C, S, day)
  M.DAY_EMITS = 0
  local list = M.hero_list(F)
  for _, h in ipairs(list) do
    if F.H["h" .. h.i] then
      M.bounty_day(cfg, h)
      if h.st == "w" and day >= (h.un or 0) then h.st = "a"; h.un = nil
      elseif h.st == "e" and day >= (h.un or 0) then
        h.st = "a"; h.un = nil; h.rep = math.min(100, h.rep + 5)
        M.emit(C, W, h, "fate_escape", string.format("%s escaped slavery and is back near %s.", h.n, M.tname(W, h)), { status = "escaped" })
      elseif h.st == "a" and math.random() < cfg.step_p then M.fate(C, F, W, cfg, h, day) end
    end
  end
  local want = math.max(20, math.min(40, math.floor(cfg.count)))
  local n = 0; for _ in pairs(F.H) do n = n + 1 end
  local guard = 0
  while n < want and guard < 50 do
    guard = guard + 1
    if M.new_hero(C, F, W, day) then n = n + 1 end
  end
  M.stats.days = M.stats.days + 1
end

-- visible -------------------------------------------------------------------------------------------------------------
function M.tier_sid(W, fid, tier)
  local e = W.tr[fid]
  if not (e and e.tiers) then return nil end
  for d = 0, 3 do
    for _, k in ipairs({ tier - d, tier + d }) do
      local sid = e.tiers["T" .. k]
      if k >= 0 and k <= 3 and sid then return sid end
    end
  end
end
function M.rename(h, lv, p)   -- p: the platoon resolved in this tick (spawn, snapshot)
  p = p or M.live_pl(lv)
  if not p then return false end
  local ok, leader = pcall(function() return p:getSquadLeader() end)
  if not (ok and leader) then return false end
  local ok2 = pcall(function() leader:setName(h.n) end)
  pcall(function() p:getActivePlatoon():setName(h.n) end)
  if ok2 then
    lv.named = true
    local okh, hd = pcall(function() return leader:getHandle() end)
    if okh and hd then lv.hd = hd end   -- the hero himself: the engine may hand squad leadership to another member
  end
  return ok2
end
function M.near(T, x, z, r)   -- Traces is lazy: before its first tick P = nil and near throws an error - not a reason to switch off
  local ok, v = pcall(T.near, x, z, r)
  return ok and v == true
end
function M.gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("fates", ...) end end   -- R1: module summary
function M.vis(C, F, W, cfg, T)
  if M.pend and os.clock() - M.pend.t < cfg.pend_s then return end
  M.pend = nil
  local nl = 0; for _ in pairs(M.live) do nl = nl + 1 end
  if nl >= cfg.max_live then M.gov("why", "hero squads near at the limit"); return end
  local hrs = M.hours(C)
  if M.nkept(T, F) >= (cfg.max_kept or 12) then M.gov("why", "kept hero squads at the limit"); return end   -- review N3: once per tick
  local met = false
  for _, h in ipairs(M.hero_list(F)) do
    local sid = h.st == "a" and h.x and h.z and M.tier_sid(W, h.f, h.t)   -- no squad template in the game: the hero is never met, the next one is
    if sid and (hrs - (h.sp or -1000)) >= cfg.cd_h and not M.live["h" .. h.i] and not M.kept(T, h) and M.near(T, h.x, h.z, cfg.vis_r) then
      met = true
      M.gov("tried")
      if math.random() >= cfg.spawn_p then M.gov("why", "chance roll")
      else
        do
          local t = h.s and W.by[h.s]
          local id = "h" .. h.i
          local hostile = M.hostile(C, cfg, h)
          local S0 = M.live_S
          h.sp = hrs
          local job = { tag = "fate", fid = h.f, sid = sid, n = 1, size = 3 + h.t, from_x = h.x, from_z = h.z, to_fid = h.f,
                        to_x = t and t.x or h.x, to_z = t and t.z or h.z,
                        target = hostile and "player" or nil, keep = not hostile, persist = hostile, pkg = (not hostile) and PKG[h.r] or nil,
                        on_spawn = function(pls, _, _, keys)
                          M.sync_S(C.state())   -- T-017: the entry belongs to the world the squad was made in
                          if M.live_S ~= S0 or F.H[id] ~= h then   -- a request from a previous world/save or the hero left: his squad is the core's again
                            local Tr = rawget(_G, "KMM_Traces")
                            if keys and keys[1] and type(Tr) == "table" and Tr.release then pcall(Tr.release, keys[1]) end
                            return
                          end
                          M.pend = nil
                          local pl = pls and pls[1]
                          if not hostile then h.pk = keys and keys[1] or nil end   -- T-003: key of the hero's permanent squad (nil - the core did not take it); a hostile gang ages in the ext pool
                          if pl then
                            local okk, k = pcall(function() return pl:getPlatoonStringID() end)
                            local lv = { key = (okk and type(k) == "string" and k ~= "") and k or (keys and keys[1]), ep = M.epoch(),
                                         t = os.clock(), hostile = hostile }
                            M.live[id] = lv
                            M.rename(h, lv, pl)
                            local okm, em = pcall(M.on_meet, C, cfg, h, lv, pl)
                            if not okm then M.log("meet link error: " .. tostring(em)) end
                            M.stats.spawn = M.stats.spawn + 1
                            M.log(string.format("squad of %s (%s T%d) spawned near player, %s", h.n, h.r, h.t,
                              h.pk and ("persistent key " .. tostring(h.pk) .. " (kept until it dies)")
                                or (hostile and keys and keys[1]) and ("hostile, persistent key " .. tostring(keys[1]) .. " (ages out)") or "NOT persistent (Traces refused)"))
                          end
                        end }
          local okq, acc = pcall(T.request, job)
          if okq and acc then M.pend = { t = os.clock(), id = id }; M.gov("did")
          else h.sp = hrs - cfg.cd_h + 1; M.gov("why", "Traces refused the request") end   -- refused by the shared spawn budget: retry in an hour, keep the meeting
        end
        return   -- one request per tick
      end
    end
  end
  if not met then M.gov("why", "no hero due near the player") end
end
function M.kept(T, h)   -- T-003: the hero has a permanent squad in the world (the key is still in the Traces registry)
  if not (h.pk and T and T.persistent) then return false end
  local ok, v = pcall(T.persistent, h.pk)
  return ok and v == true
end
function M.nkept(T, F)
  local n = 0
  for _, h in pairs(F.H) do if h.st == "a" and M.kept(T, h) then n = n + 1 end end
  return n
end
function M.lost(C, F, W, T)   -- the core lost the hero's permanent squad (died out of sight / vanished from the faction lists): hero fate
  if not (T and T.persistent) then return end
  local ids = {}
  for id, h in pairs(F.H) do if h.pk and not M.live[id] then ids[#ids + 1] = id end end   -- review S1: M.die adds a hero; walk a copy
  table.sort(ids)
  for _, id in ipairs(ids) do
    local h = F.H[id]
    if h and h.pk then
      local ok, v = pcall(T.persistent, h.pk)
      if ok and v == false then
        M.log(string.format("band of %s gone: key %s left the persistent registry (dead or lost out of sight)", h.n, tostring(h.pk)))
        h.pk = nil
        if h.st == "a" then M.stats.slain = M.stats.slain + 1; M.die(C, F, W, h, M.today(C), "fell with their band far from the roads") end
      end
    end
  end
end
function M.watch(C, F, W)
  for id, lv in pairs(M.live) do
    local h = F.H[id]
    if not h or os.clock() - lv.t > M.cfg().watch_s then M.live[id] = nil
    else
      local p = M.live_pl(lv)
      local leader
      if p then local ok, l = pcall(function() return p:getSquadLeader() end); leader = ok and l or nil end
      local dead = false
      if leader and not lv.named then M.rename(h, lv, p) end
      if lv.named and lv.hd then
        -- 2026-11-16: a new squad leader is not a death (Kelkra Oldmoon "died" 49 s after spawn, no fight): check the hero
        local hero = M.hero(lv)
        local okd, d = pcall(function() return hero ~= nil and hero:isDead() end)
        if okd and d == true then dead = true end
      elseif leader then
        local okd, d = pcall(function() return leader:isDead() end)
        if okd and d == true then dead = true end
      end
      local okp, pd = pcall(function() return p ~= nil and p.isDead end)
      if okp and pd == true then dead = true end
      if dead and lv.named then
        M.stats.slain = M.stats.slain + 1
        M.die(C, F, W, h, M.today(C), "was cut down with their band")
      end
    end
  end
end

-- tick -------------------------------------------------------------------------------------------------------------------
function M.tick()
  if live(M, "off") then return end
  local now = os.clock()
  local cfg0 = M.cfg()
  if cfg0.enabled == false or now - M.last < (cfg0.tick_s or 8) then return end
  M.last = now
  local C = rawget(_G, "KMM_Conductor")
  if not (C and C.state and C.cfg and C.towns) then return end
  local S = C.state()
  if type(S) ~= "table" or not S.F then return end
  M.sync_S(S)
  local day = M.today(C)
  if day <= 0 then return end
  M.sub(C)
  local F = M.F(S)
  if not F.day then F.day = day - 1 end
  if day > F.day then
    local steps = math.min(day - F.day, cfg0.max_catchup or 3)
    for i = 1, steps do M.day_step(C, F, F.day + i) end
    F.day = day
  end
  local W = M.world(C, S, F.day)
  M.watch(C, F, W)
  local T = rawget(_G, "KMM_Traces")
  M.lost(C, F, W, T)
  if T and T.request and T.near then M.vis(C, F, W, cfg0, T) end
end
M.stats = { days = 0, rise = 0, defect = 0, slave = 0, wound = 0, camp = 0, deaths = 0, spawn = 0, slain = 0 }

local function guarded()
  local ok, err = pcall(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("fates", M.tick) end
    return M.tick()
  end)
  if not ok then M.fail("tick", err) else h_ok("KMM_Fates.module") end
end
M.guarded = guarded

KMM_Fates = {
  state = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state and C.state(); return S and S.ext and S.ext.fates end,
  heroes = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state and C.state(); return S and M.hero_list(M.F(S)) or {} end,
  stats = function() return M.stats end,
  disabled = function() return M.off and { fates = true } or {} end,
  live = function() return M.live end,
  keys = function()   -- T-003: key of a hero's permanent platoon -> hero name (KMM_Diplo: duel challenge)
    local C = rawget(_G, "KMM_Conductor"); local S = C and C.state and C.state()
    local out = {}
    if S then for _, h in pairs(M.F(S).H) do if h.pk and h.st == "a" then out[h.pk] = h.n end end end
    return out
  end,
  _tick = function() M.last = -1000; M.tick() end,
    -- accept a hero from outside (KMM_Outlaws: a seasoned criminal joined a faction). o = { n, f, r, t, rep, x, z, s }; -> hero or nil
  adopt = function(o)
    if M.off or type(o) ~= "table" or not (o.n and o.f) then return nil end
    local C = rawget(_G, "KMM_Conductor"); local S = C and C.state and C.state()
    if type(S) ~= "table" then return nil end
    local F = M.F(S)
    for _, h in pairs(F.H) do if h.n == o.n then return nil end end
    local day = M.today(C)
    local h = { i = F.nid, n = o.n, f = o.f, r = ROLE_TITLE[o.r or ""] and o.r or "mercenary", t = math.max(0, math.min(3, o.t or 1)),
                rep = o.rep or -10, w = 0, st = "a", since = day, sp = -1000, x = o.x, z = o.z, s = o.s }
    F.nid = F.nid + 1
    F.H["h" .. h.i] = h
    if not h.x then local ok, W = pcall(M.world, C, S, day); if ok and W then M.place(C, W, h) end end
    return h
  end,
  _M = M,
}
if Events and Events.on then pcall(Events.on, "GameWorld::charsUpdate", guarded) end

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Fates ~= nil then rawset(_G, "KMM_Fates", KMM_Fates) end
