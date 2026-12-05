-- KMM_Siege - town sieges (2026-11-13, "living world"). Part of the conductor's attacks on a town turns into a siege of 3..7 game days.
-- Far world: S.ext.siege in the conductor state (saved; only numbers/strings/tables; old saves create the slot lazily).
-- Town store: native fields of the KMM_Stock model s.siege/s.cut (production x0.4, market and caravans closed) + extra loss of food/medicine.
-- Trade caravans: the conductor picks the hungriest store in the plan - a besieged town would be target no. 1, so the ROADS records
--   (road_state().tr) heading there are turned back to the source (the cargo is credited there).
-- Outcome: assault (the town goes to the besieger - the conductor state is edited the same way as act("capture"), + event town_captured) or withdrawal.
-- Visible: player near the town -> KMM_Traces.request: besieger squads (arriving from their faction's side) and a defender patrol.
-- Limits: <= 2 sieges in the world, town cooldown 30 d, one besieger - one siege, player towns are not touched, a capital is not taken by assault.
-- Fail-safe: all under pcall, the first error disables the module until restart (a line in logs/siege.log). No work at start.
-- Q4 (2026-11-15): siege = the engine's native campaign. Start through the conductor path (C.camp(): CA.pick/CA.fire/CA.note -> FactionWarMgr:triggerCampaign [2],
--   only near the player), binding to the new CampaignInstance in the besieger's warMgr.activeCampaigns (uniqueID, enemy = defender),
--   outcome from currentPhase (Phase: VICTORY 3 -> town fell, RETREATING 2 -> siege lifted, ASSAULT_2_HAPPY 4 -> buy-off; vanished -> by the last phase).
--   While the campaign lives we place no Traces squads of our own (the field belongs to the engine's forces). Campaign unavailable -> the old force roll (marker "fallback roll").
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = rawget(_G, "KMM_Siege") or {}
_G.KMM_Siege = M
rawset(_G, "KMM_Siege", M)   -- T-010: visible to other init sandboxes (Traces asks M.holds)
M.cfg = M.cfg or {
  enabled = true,
  max_active = 2, cooldown = 30, min_days = 3, max_days = 7,
  start_chance = 0.6,        -- share of suitable attacks (raid / attack_repelled) that become a siege
  food_drain = 0.05, med_drain = 0.03, weapons_drain = 0.02,   -- share of the store norm per day
  defender_mult = 1.2, hunger_bonus = 0.5, storm_ratio = 1.0,  -- the assault succeeds if siege force >= storm_ratio * defence force
  breakthrough_food = 0.25, breakthrough_pop_loss = 0.1, breakthrough_unrest_gain = 0.25,
  supply_low = 0.15, supply_low_days = 2, supply_drain = 0.025,
  vis_radius = 70000, vis_gap_s = 5, atk_squads = 2, def_squads = 1, squad_size = 5, storm_squads = 3,
  progress_every = 2, native_alarm = true, alarm_pulse = 30, sdir = KMM_ROOT("C:/KenshiModMap/state/"),
  log = KMM_ROOT("C:/KenshiModMap/logs/siege.log"),
  native = true,     -- siege through the native campaign; false = own model only (roll)
  camp_tries = 3,    -- start attempts per siege (by days when the player is near the town)
  camp_radius = nil, -- "player near" for the start; nil = conductor load_radius (params.campaign)
  bind_days = 2,     -- days to wait for the CampaignInstance after the start (overload [2] queues), otherwise fallback
  gate_days = 5,     -- a broken gate (storm phase reached): days the caravans stay out (stock s.cut), half of it the market stays tight (s.siege)
  camp_max = 20,    -- limit of a siege with a live campaign (days from start), then the besieger withdraws
}
local CF = M.cfg
local OFF, SUB, LASTCLK, LOGGED = false, nil, 0, 0

local function log(msg)
  pcall(function()
    local f = io.open(CF.log, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Siege] ", tostring(msg), "\n"); f:close() end
  end)
end
local function set_phase(s, phase)
  if s.phase ~= phase then
    s.phase = phase
    log("siege " .. tostring(s.tname or s.town) .. " phase=" .. phase)
  end
end
local function C() return rawget(_G, "KMM_Conductor") end
local function gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("siege", ...) end end   -- R1: module summary
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_Siege.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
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
local ST = { off = false }   -- HEALTH: OFF = ST.off (registry pause or permanent without Gov)
local function is_off() OFF = live(ST, "off"); return OFF end
local function mod_fail(nm, e) local p = down(ST, "off", "KMM_Siege.module", e); OFF = true; log(nm .. " " .. why_p(p) .. ": " .. tostring(e)) end
local function guard(nm, fn, ...)
  if is_off() then return nil end
  local ok, a, b = pcall(fn, ...)
  if not ok then mod_fail(nm, a); return nil end
  h_ok("KMM_Siege.module")
  return a, b
end

-- state slot (lazy)
function M.slot()
  local c = C(); local S = c and c.state()
  if not S then return nil end
  S.ext = S.ext or {}
  local x = S.ext.siege
  if type(x) ~= "table" then x = { v = 1, active = {}, cd = {}, last = -1, n = 0, storms = 0, lifted = 0 }; S.ext.siege = x end
  x.active = x.active or {}; x.cd = x.cd or {}
  return x
end
function M.state() return M.slot() end
function M.holds(sid, a, b)   -- T-010: a siege stands at this town (or between this pair): Traces keeps its war column away
  -- review: a module that is off (failed, config, runtime_off) runs no siege: stale entries in the save must not hold the war columns back
  if is_off() or not CF.enabled then return false end
  local G = rawget(_G, "KMM_Gov")
  if type(G) == "table" and type(G.off) == "function" then
    local okg, off = pcall(G.off, "siege")
    if okg and off == true then return false end
  end
  local x = M.slot()
  if not x then return false end
  if sid and x.active[sid] then return true end
  if a and b then for _, s in pairs(x.active) do if s.a == a and s.b == b then return true end end end
  return false
end
function M.disabled() return is_off() end

local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
local function sorted_keys(t) local k = {}; for key in pairs(t) do k[#k + 1] = key end; table.sort(k, function(a, b) return tostring(a) < tostring(b) end); return k end
local function tinfo(sid)
  for _, t in ipairs(C().towns()) do if t.sid == sid then return t end end
end
local function stock_of(sid)
  local st = C().stock_state()
  return st and st.towns and st.towns[sid]
end
local function food_level(sid)
  local st = sid and stock_of(sid)
  local v = st and st.lv and tonumber(st.lv.food)
  return type(v) == "number" and v == v and v or nil
end
local function supply_town(fid, target)
  local tx, tz = target.x, target.z
  local best, bd
  if not (tx and tz) then return nil end
  for _, t in ipairs(C().towns()) do
    if t.owner == fid and t.sid ~= target.sid and t.x and t.z and food_level(t.sid) ~= nil then
      local d = (t.x - tx) ^ 2 + (t.z - tz) ^ 2
      if not bd or d < bd then best, bd = t.sid, d end
    end
  end
  return best
end
local function siege_days(sid)
  local food = food_level(sid)
  if food == nil then return math.random(CF.min_days, CF.max_days) end
  local span = CF.max_days - CF.min_days
  return math.floor(CF.min_days + span * math.max(0, math.min(1, food)) + 0.5)
end
local function nm(fid) return C().name(fid) or tostring(fid) end

-- native call crash guard (pcall does not catch a native crash): lock before the first call; a lock at start = the previous call crashed -> .off for good
local PROBE = {}
local function probe_ok(k)
  if PROBE[k] == nil then
    local st = true
    pcall(function()
      local lock, offp = CF.sdir .. "probe_" .. k .. ".lock", CF.sdir .. "probe_" .. k .. ".off"
      local f = io.open(offp, "r")
      if f then f:close(); st = false; return end
      f = io.open(lock, "r")
      if f then
        f:close(); st = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", k); o:close() end
        os.remove(lock); log("native " .. k .. " DISABLED forever: previous session crashed in the call")
      end
    end)
    PROBE[k] = st
  end
  return PROBE[k]
end
local function probe_call(k, fn)
  if not probe_ok(k) then return false end
  local lock = CF.sdir .. "probe_" .. k .. ".lock"
  local first = not PROBE[k .. "#done"]
  if first then pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end) end
  local ok, r = pcall(fn)
  if first then pcall(os.remove, lock); PROBE[k .. "#done"] = true end
  return ok, r
end

-- native town alarm (TownBase.setAlarmState [L:13666], enum TownAlarmState ALARM_NONE=0/ALARM_ATTACK=3): residents hide, guards take posts, shops close as in vanilla.
-- The town is taken through the owner's FactionWarMgr.myTowns (only loaded ones give a live object); the sid is checked against data.stringID.
local function find_town(sid, fid)
  local gw = getGameWorld()
  local fo = gw.factionMgr:getFactionByStringID(fid)
  local list = fo and fo.warMgr and fo.warMgr.myTowns
  if not list then return nil end
  for _, t in pairs(list) do
    local ok, gd = pcall(function() return t.data or t:getGameData() end)   -- RootObjectBase.data [L:11860] / getGameData [L:11870]; TownBase has no getData
    if ok and gd and gd.stringID == sid then return t end
  end
end
local function set_alarm(s, on)
  if not CF.native_alarm then return false end
  local T = rawget(_G, "KMM_Traces")
  local t0 = tinfo(s.town)
  if not (T and T.near and t0 and t0.x and T.near(t0.x, t0.z, CF.vis_radius)) then return false end
  local ok, done = probe_call("setAlarmState", function()
    local t = find_town(s.town, s.b)
    if not t then return false end
    local E = rawget(_G, "TownAlarmState")
    local v = on and ((E and E.ALARM_ATTACK) or 3) or ((E and E.ALARM_NONE) or 0)
    t:setAlarmState(v)
    return true
  end)
  if ok and done then s.alarm = on and true or nil; return true end
  return false
end
function M.alarm_pulse(now)   -- the native alarm is reset by vanilla by itself; we keep it up while the siege lasts and the town is loaded
  local x = M.slot()
  if not x then return end
  for _, key in ipairs(sorted_keys(x.active)) do
    local s = x.active[key]
    if s and (s.apulse or 0) + CF.alarm_pulse <= now then s.apulse = now; set_alarm(s, true) end
  end
end

-- choice of town b for a siege from side a
local function pick_town(a, b, hint)
  local c = C()
  local ax, az = c.fpos(a)
  local best, bd
  for _, t in ipairs(c.towns()) do
    if t.owner == b and t.kind == "city" and t.x then
      local d = (t.sid == hint) and -1 or (ax and math.sqrt((t.x - ax) ^ 2 + (t.z - az) ^ 2) or 0)
      if not bd or d < bd then best, bd = t, d end
    end
  end
  return best
end

-- ===== Q4: native siege campaign (FactionWarMgr / CampaignInstance) =====
-- s.nat: nil (not started) | "fired" (started, waiting for the instance) | "bound" (s.cid = uniqueID) | "lost" (unavailable -> fallback)
local PH = { GATHERING = 0, ASSAULTING = 1, RETREATING = 2, VICTORY = 3, ASSAULT_2_HAPPY = 4, ASSAULT_2_ANGRY = 5 }
local PHN = {}; for k, v in pairs(PH) do PHN[v] = k end
local SIEGE_PHASE = { [PH.GATHERING] = "camp", [PH.ASSAULTING] = "press", [PH.VICTORY] = "storm",
                      [PH.RETREATING] = "lift", [PH.ASSAULT_2_HAPPY] = "lift", [PH.ASSAULT_2_ANGRY] = "press" }
M.PH = PH
local function camp_api()   -- conductor path (L2.camp); nil if the campaign core is off
  local c = C()
  local ok, CA = pcall(function() return c.camp and c.camp() end)
  if not (ok and type(CA) == "table" and CA.fire and CA.pick and CA.data and CA.near_player and CA.home_pos) then return nil, "no conductor campaign api" end
  local off = CA.OFF
  if type(CA.off_now) == "function" then local okn, v = pcall(CA.off_now); if okn then off = v end end   -- HEALTH: registry pause, not permanent
  if off or (CA.PROBE and CA.PROBE["triggerCampaign"] == false) then return nil, "triggerCampaign disabled" end
  local G = CA.CP and CA.CP() or {}
  if G.enabled == false then return nil, "params.campaign.enabled=false" end
  return CA, G
end
local function warmgr(fid)
  local fo = getGameWorld().factionMgr:getFactionByStringID(fid)
  return fo and fo.warMgr, fo
end
local function phase_num(v)
  if type(v) == "number" then return v end
  local n = tonumber(v)
  if n then return n end
  local E = rawget(_G, "Phase")
  if type(E) == "table" then for k, ev in pairs(E) do if ev == v and PH[k] then return PH[k] end end end
  return nil
end
-- active campaigns of a faction: { {id, ph, enemy, mp}... } (lektor: # and index; in tests - a Lua table)
local function camps_of(fid)
  local wm = warmgr(fid)
  local l = wm and wm.activeCampaigns
  local out = {}
  if not l then return out end
  for i = 1, #l do
    local inst = l[i]
    if inst then
      local en = inst.enemy
      local esid = en and ((en.data and en.data.stringID) or en.id)
      out[#out + 1] = { id = inst.uniqueID, ph = phase_num(inst.currentPhase), enemy = esid, mp = inst.manPowerLastCount }
    end
  end
  return out
end
M.camps_of = camps_of
local function claimed(x, id, me)
  for _, o in pairs(x.active) do if o ~= me and o.cid == id then return true end end
end
-- start: the same path as the conductor's CA.try (pick/fire/note, world limits), but without its roll: the siege is already decided
local function camp_launch(s, day, x)
  local CA, G = camp_api()
  if not CA then s.nwhy = G; return false end
  local t = tinfo(s.town)
  if not (t and t.x) then s.nwhy = "town has no coords"; return false end
  local R = CF.camp_radius or G.load_radius or 15000
  if not CA.near_player(t.x, t.z, R) then s.nwhy = "player far"; return false end   -- unloaded zone: queue behaviour not verified
  s.ctries = (s.ctries or 0) + 1
  if not (CA.data() and CA.data().factions[s.a]) then s.nwhy = "no FACTION_CAMPAIGN for attacker"; s.ctries = 99; return false end
  if CA.limits_ok and not CA.limits_ok(s.a) then s.nwhy = "campaign limits"; return false end
  local sid = CA.pick(s.a, { "assault", "raid" }, G.max_forces or 30)
  if not sid then s.nwhy = "no usable campaign"; s.ctries = 99; return false end
  local wa, wb = warmgr(s.a), warmgr(s.b)
  if not (wa and wb) then s.nwhy = "no warMgr"; return false end
  local target = wb:getNearestTown({ x = t.x, y = 0, z = t.z })
  local home = wa:getNearestTown(CA.home_pos(s.a, t.x, t.z))
  if not (target and home) then s.nwhy = "no target/home town"; return false end
  local pre = {}
  for _, e in ipairs(camps_of(s.a)) do if e.id then pre[#pre + 1] = e.id end end
  if not CA.fire(s.a, sid, target, home) then s.nwhy = "triggerCampaign failed"; return false end
  if CA.note then CA.note(s.a) end
  s.nat, s.fday, s.csid, s.cpre = "fired", day, sid, pre
  x.fired = (x.fired or 0) + 1
  log(string.format("campaign fired %s -> %s (%s) %s day %s", s.a, s.b, s.town, sid, day))
  return true
end
-- poll: bind to the instance and read the phase; returns the outcome ("storm" | "withdraw" | "tribute" | "ended") or nil
local function camp_poll(s, day, x)
  local list = camps_of(s.a)
  if s.nat == "fired" then
    local pre = {}; for _, id in ipairs(s.cpre or {}) do pre[id] = true end
    for _, e in ipairs(list) do
      if e.id and not pre[e.id] and (e.enemy == nil or e.enemy == s.b) and not claimed(x, e.id, s) then
        s.nat, s.cid, s.ph, s.mp = "bound", e.id, e.ph, e.mp
        x.native = (x.native or 0) + 1
        if SIEGE_PHASE[e.ph] then set_phase(s, SIEGE_PHASE[e.ph]) end
        log(string.format("campaign bound %s id=%s phase=%s men=%s", s.town, tostring(e.id), tostring(PHN[e.ph or -1] or e.ph), tostring(e.mp)))
        break
      end
    end
    if s.nat == "fired" then
      if day - (s.fday or day) > (CF.bind_days or 2) then
        s.nat, s.nwhy = "lost", "campaign never started (queue/world state)"
        log("campaign not started " .. s.town .. " -> fallback roll later")
      end
      return nil
    end
  end
  if s.nat ~= "bound" then return nil end
  local cur
  for _, e in ipairs(list) do if e.id == s.cid then cur = e; break end end
  if not cur then   -- the campaign is over (endCampaign): outcome by the last seen phase
    log(string.format("campaign gone %s last phase=%s", s.town, tostring(PHN[s.ph or -1] or s.ph)))
    if s.ph == PH.VICTORY then return "storm" elseif s.ph == PH.ASSAULT_2_HAPPY then return "tribute" elseif s.ph == PH.RETREATING then return "withdraw" end
    return "ended"
  end
  if cur.ph ~= s.ph then log(string.format("phase %s %s -> %s men=%s", s.town, tostring(PHN[s.ph or -1] or s.ph), tostring(PHN[cur.ph or -1] or cur.ph), tostring(cur.mp))) end
  s.ph, s.mp = cur.ph, cur.mp
  if SIEGE_PHASE[s.ph] then set_phase(s, SIEGE_PHASE[s.ph]) end
  if s.ph == PH.VICTORY then return "storm" end
  if s.ph == PH.RETREATING then return "withdraw" end
  if s.ph == PH.ASSAULT_2_HAPPY then return "tribute" end
  return nil
end
local finish
-- campaign step for a siege: start (if not yet) / poll; true = the siege ended with the campaign's outcome. Engine failure -> fallback, the module lives.
local function camp_step(s, day, x)
  if CF.native == false or s.nat == "lost" then return false end
  local ok, how = pcall(function()
    if s.nat == nil then
      if (s.ctries or 0) >= (CF.camp_tries or 3) then return nil end
      if not camp_launch(s, day, x) then return nil end
    end
    return camp_poll(s, day, x)
  end)
  if not ok then
    s.nat, s.nwhy = "lost", "engine error: " .. tostring(how)
    log("campaign error " .. s.town .. " -> fallback roll: " .. tostring(how))
    return false
  end
  if not how then return false end
  log(string.format("outcome from campaign %s: %s (phase %s)", s.town, how, tostring(PHN[s.ph or -1] or s.ph)))
  finish(s, day, how, x)
  return true
end
M.camp_step = camp_step

function M.begin(a, b, hint, day, native)
  local c, x = C(), M.slot()
  local S = c.state()
  local pf = c.cfg().player_faction
  local function no(why) gov("why", why, tostring(a) .. " on " .. tostring(b) .. " day " .. tostring(day)); return false end
  if not (x and S and a and b and a ~= b) or a == pf or b == pf then return no("no state or a player side") end
  local GF = rawget(_G, "KMM_GangFate")
  if GF and GF.quiet and GF.quiet(a) then return no("attacker without a chief") end
  local fa, fb = S.F[a], S.F[b]
  if not (fa and fb and fa.alive and fb.alive) or fa.player or fb.player then return no("a side is dead or the player") end
  if count(x.active) >= CF.max_active then return no("sieges at the limit") end
  for _, s in pairs(x.active) do if s.a == a then return no("attacker already besieging") end end
  local t = pick_town(a, b, hint)
  if not t then return no("no town to besiege") end
  if x.active[t.sid] then return no("town already besieged") end
  if (x.cd[t.sid] or -1) > day then return no("town cooldown") end
  local days = siege_days(t.sid)
  local mood
  if c.town_mood then
    local okm, value = pcall(c.town_mood, t.sid)
    if okm and type(value) == "table" then mood = value end
  end
  local s = { a = a, b = b, town = t.sid, tname = t.name, day0 = day, day_end = day + days,
              pa = c.power(a), pd = c.power(b) * CF.defender_mult, def0 = c.power(b), supply = supply_town(a, t),
              food0 = food_level(t.sid), pop0 = mood and tonumber(mood.pop),
              unrest0 = mood and tonumber(mood.unrest), prog = -1, vis = -1 }
  if native and CF.native ~= false then s.nat, s.fday, s.cpre = "fired", day, {} end   -- the conductor already started a native campaign of this pair today: bind to it
  x.active[t.sid] = s; x.n = (x.n or 0) + 1
  set_phase(s, "camp")
  gov("did")
  local told = c.emit({ type = "siege_started", a = a, b = b, town_sid = t.sid, town_name = t.name, days = days,
           text = string.format("%s laid siege to %s (%s). Expected to last about %d days.", nm(a), t.name, nm(b), days) })
  s.eid = type(told) == "table" and told.id or nil   -- the besiegers' request names it: their spawn marks the news
  log(string.format("start %s -> %s (%s) day %s..%s pa=%.0f pd=%.0f", a, b, t.sid, day, s.day_end, s.pa, s.pd))
  return true
end

-- result: assault or withdrawal. how: storm | withdraw (native RETREATING or roll) | tribute | ended | stalled | dead | peace
local LIFT_TXT = {
  withdraw = "%s lifted the siege of %s and pulled back.",
  tribute = "%s took tribute from %s and lifted the siege.",
  ended = "The host of %s broke up before %s; the siege is over.",
  stalled = "%s gave up the long siege of %s.",
  sacked = "%s broke into %s, sacked it and marched off.",
}
-- a besieger or storm platoon of this siege still in the persistent registry: the news of the siege has a squad in the save
local function standing(s)
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.persistent and type(s.keys) == "table") then return nil end
  for _, side in ipairs({ "s", "a" }) do
    for _, k in ipairs(type(s.keys[side]) == "table" and s.keys[side] or {}) do
      local ok, v = pcall(T.persistent, k)
      if ok and v == true then return k end
    end
  end
end
local function cap_guard(s)   -- a capital and the last town are not taken by assault (also at campaign VICTORY: then it is a sack)
  local c = C(); local fb = c.state().F[s.b]
  local cap = c.cfg().factions[s.b] and c.cfg().factions[s.b].capital
  return fb and s.town ~= cap and count(fb.towns) > 1
end
finish = function(s, day, how, x)
  local c = C(); local S = c.state()
  local F = S.F
  local nat = s.nat == "bound" or nil
  local breached = s.phase == "storm" and how ~= "dead" and how ~= "peace"   -- the walls were broken (storm phase) before the end
  if how == "storm" and nat and not cap_guard(s) then how = "sacked" end
  set_phase(s, (how == "storm" or how == "sacked") and "storm" or "lift")
  x.active[s.town] = nil
  x.cd[s.town] = day + CF.cooldown
  local fa, fb = F[s.a], F[s.b]
  if s.alarm then set_alarm(s, false) end
  if breached or how == "sacked" or how == "storm" then   -- damaged gate: the stock model keeps caravans and the market out until it is mended
    local st = stock_of(s.town)
    if st and CF.gate_days and CF.gate_days > 0 then
      st.cut = math.max(st.cut or -1, day + CF.gate_days); st.siege = math.max(st.siege or -1, day + math.ceil(CF.gate_days / 2))
      x.gates = (x.gates or 0) + 1
      log(string.format("acted gate_damaged: %s gate broken (%s), caravans cut until day %d, market tight until day %d", s.town, how, day + CF.gate_days, day + math.ceil(CF.gate_days / 2)))
    end
  end
  if how == "storm" and fa and fb and fb.towns[s.town] then
    x.storms = (x.storms or 0) + 1
    local txt = string.format("After %d days of siege %s stormed %s and took it from %s.", day - s.day0, nm(s.a), s.tname, nm(s.b))
    if c.capture_town then
      c.capture_town(s.a, s.b, s.town, { siege = true, str_a = 0.9, str_b = 0.85, rel = -15, text = txt })
    else   -- fallback path: core without capture_town
      fb.towns[s.town] = nil; fa.towns[s.town] = true
      fa.unrest = fa.unrest or {}; fa.unrest[s.town] = { level = 1.0, prev = s.b }
      S.stats.captures = (S.stats.captures or 0) + 1
      fa.strength = fa.strength * 0.9; fb.strength = fb.strength * 0.85
      c.add_rel(s.a, s.b, -15)
      c.emit({ type = "town_captured", a = s.a, b = s.b, town_sid = s.town, town_name = s.tname, siege = true, native = nat, text = txt })
    end
    log("storm " .. s.town)
  else
    if fa then fa.strength = fa.strength * 0.93 end
    if s.fb and fb then   -- fallback roll without a campaign: the garrison paid for the walls and its sortie shows (Traces COLUMN_OF siege_sortie, column of b)
      fb.strength = fb.strength * 0.97
      x.fb_repelled = (x.fb_repelled or 0) + 1
      pcall(c.emit, { type = "siege_sortie", a = s.a, b = s.b, town_sid = s.town, town_name = s.tname, siege = true,
                      text = string.format("%s drove %s back from the walls of %s at a cost; the garrison is thinner.", nm(s.b), nm(s.a), s.tname) })
      log("acted column: fallback withdraw " .. s.town .. " -> siege_sortie (garrison -3%, sortie column queued)")
    end
    x.lifted = (x.lifted or 0) + 1
    local k = standing(s)
    c.emit({ type = "siege_lifted", a = s.a, b = s.b, town_sid = s.town, town_name = s.tname, why = how, native = nat, squad = k, mark = k and "squad" or nil,
             text = string.format(LIFT_TXT[how] or LIFT_TXT.withdraw, nm(s.a), s.tname) })
    log("lifted " .. s.town .. " " .. tostring(how))
  end
end

local function visible(s, day)
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.request and T.near) then return end
  local done_a = (s.visa or -1) >= day   -- T-007: besiegers at the walls are ordered separately from defenders (only when the player is in the load window)
  if s.vis >= day and done_a then return end
  local c = C()
  local t = tinfo(s.town)
  if not (t and t.x and T.near(t.x, t.z, CF.vis_radius)) then gov("why", "walls: player too far"); return end
  local first = s.vis < day
  if first then s.vis = day; s.apulse = os.clock(); set_alarm(s, true) end
  if s.nat == "fired" or s.nat == "bound" then s.visa = day; gov("why", "walls: native campaign holds the field"); return end   -- the native campaign holds the field: we place no squads of our own
  local ax, az = c.fpos(s.a)
  local storm = s.phase == "storm"
  -- T-003 review S4: the squads of earlier days are still in the world (persistent): order only the missing ones
  s.keys = type(s.keys) == "table" and s.keys or {}
  local function alive(side)
    local keep = {}
    for _, k in ipairs(type(s.keys[side]) == "table" and s.keys[side] or {}) do
      local okp, v = pcall(T.persistent or function() return false end, k)
      if okp and v == true then keep[#keep + 1] = k end
    end
    s.keys[side] = keep
    return #keep
  end
  local function got(side) return function(_, _, _, keys) for _, k in ipairs(keys or {}) do if k then table.insert(s.keys[side], k) end end end end
  -- T-007 review S1: the storm squads are counted on their own side (s.keys.s), so patrolling besiegers (s.keys.a) do not eat the storm strength
  local side = storm and "s" or "a"
  local na = (storm and CF.storm_squads or CF.atk_squads) - alive(side)
  local nd = first and (CF.def_squads - alive("d")) or 0
  local okw, win = pcall(function() return T.window((T.town_r(s.town) or 1500) + 900) end)   -- a player closer than this - the walls have a spawn point
  local inwin = okw and T.near(t.x, t.z, win)
  if na > 0 and (storm or inwin) then
    T.request({ tag = storm and "siege_storm" or "siege_besiegers", fid = s.a, shift = 0, n = na, size = CF.squad_size,
                from_x = ax, from_z = az, to_fid = s.b, to_x = t.x, to_z = t.z, persist = true, on_spawn = got(side), ev = s.eid,
                gate = not storm })   -- T-003 rule 2: persistent; T-007: besiegers patrol at the walls (vanilla 5201), the storm walks in (breakthrough)
    s.visa = day
  elseif na <= 0 then s.visa = day end
  if nd > 0 then
    T.request({ tag = "siege_defenders", fid = s.b, shift = 0, n = nd, size = CF.squad_size,
                from_x = t.x, from_z = t.z, to_fid = s.b, to_x = t.x, to_z = t.z, persist = true, on_spawn = got("d") })
  end
  if first and (na <= 0 or nd <= 0) then log(string.format("squads in the world %s: besiegers %d, storm %d, defenders %d (ordered %d/%d)", s.town, #(s.keys.a or {}), #(s.keys.s or {}), #s.keys.d, math.max(na, 0), math.max(nd, 0))) end
end

local function day_step(s, day, x)
  local c = C(); local S = c.state()
  local fa, fb = S.F[s.a], S.F[s.b]
  if not (fa and fb and fa.alive and fb.alive) then return finish(s, day, "dead", x) end
  local GF = rawget(_G, "KMM_GangFate")
  if GF and GF.quiet and GF.quiet(s.a) then return finish(s, day, "withdraw", x) end   -- docs/decisions/0014
  if not fb.towns[s.town] then if s.alarm then set_alarm(s, false) end; set_phase(s, "lift"); x.active[s.town] = nil; x.cd[s.town] = day + CF.cooldown; return log("owner changed " .. s.town) end
  if c.rel(s.a, s.b) > 10 then return finish(s, day, "peace", x) end
    -- store: market/caravans closed (native siege/cut), supply loss
  local st = stock_of(s.town)
  if st then
    st.siege = math.max(st.siege or -1, day + 1); st.cut = math.max(st.cut or -1, day + 1)
    c.stock_spend(s.town, "food", CF.food_drain); c.stock_spend(s.town, "med", CF.med_drain); c.stock_spend(s.town, "weapons", CF.weapons_drain)
  end
  if s.supply and not fa.towns[s.supply] then
    local target = tinfo(s.town)
    s.supply = target and supply_town(s.a, target) or nil
    s.low_supply_days = 0
    if not s.supply and s.nat ~= "bound" and s.nat ~= "fired" then return finish(s, day, "stalled", x) end
  end
  if s.supply then
    c.stock_spend(s.supply, "food", CF.supply_drain)
    local supply_food = food_level(s.supply)
    if supply_food ~= nil and supply_food <= CF.supply_low then s.low_supply_days = (s.low_supply_days or 0) + 1
    else s.low_supply_days = 0 end
    if s.nat ~= "bound" and s.nat ~= "fired" and s.low_supply_days >= CF.supply_low_days then return finish(s, day, "stalled", x) end
  end
    -- caravans heading to the besieged town are turned back
  local r = c.road_state and c.road_state()
  if r and r.tr then
    for _, e in pairs(r.tr) do
      if e.k == "caravan" and e.to == s.town and e.from and e.from ~= s.town then e.to = e.from; x.turned = (x.turned or 0) + 1 end
    end
  end
  if camp_step(s, day, x) then return end   -- outcome from the native campaign's phase
  local n = day - s.day0
  if s.nat ~= "bound" and s.nat ~= "fired" and n > 0 then
    if s.phase == nil or s.phase == "camp" then set_phase(s, "press") end
    if s.phase ~= "storm" then
      local defender_food = food_level(s.town)
      local food_break = defender_food ~= nil and s.food0 ~= nil
        and (s.food0 <= 0 or defender_food <= s.food0 * (1 - CF.breakthrough_food))
      local okm, mood = false, nil
      if c.town_mood then okm, mood = pcall(c.town_mood, s.town) end
      local pop = okm and type(mood) == "table" and tonumber(mood.pop) or nil
      local unrest = okm and type(mood) == "table" and tonumber(mood.unrest) or nil
      local population_break = pop and s.pop0 and pop <= s.pop0 * (1 - CF.breakthrough_pop_loss)
      local unrest_break = unrest and s.unrest0 and unrest >= s.unrest0 + CF.breakthrough_unrest_gain
      if food_break or population_break or unrest_break then set_phase(s, "storm") end
    end
  end
  visible(s, day)
  if n >= 2 and n - s.prog >= CF.progress_every and (s.nat == "bound" or day < s.day_end) then
    s.prog = n
    local lv = st and st.lv and st.lv.food
    local hungry = lv and lv < 0.5
    local nat = s.nat == "bound"
    local k = standing(s)
    c.emit({ type = "siege_progress", a = s.a, b = s.b, town_sid = s.town, town_name = s.tname, n = n, hungry = hungry and true or false,
             squad = k, mark = k and "squad" or nil, native = nat or nil, phase = nat and PHN[s.ph or -1] or nil, men = nat and s.mp or nil,
             text = hungry and string.format("Hunger in %s. The siege by %s enters day %d.", s.tname, nm(s.a), n)
                           or (nat and s.ph == PH.GATHERING) and string.format("%s gathers its host before %s, day %d.", nm(s.a), s.tname, n)
                           or (nat and (s.ph == PH.ASSAULTING or s.ph == PH.ASSAULT_2_ANGRY)) and string.format("%s assaults %s, day %d of the siege.", nm(s.a), s.tname, n)
                           or string.format("The siege of %s by %s goes on, day %d.", s.tname, nm(s.a), n) })
  end
  if s.nat == "bound" then   -- live campaign: wait for the outcome from its phase, no roll needed; a limit against an endless siege
    local max_days = CF.camp_max or 20
    if n >= max_days then log("campaign stalled " .. s.town .. " day " .. n); finish(s, day, "stalled", x) end
    return
  end
  if s.nat == "fired" then return end   -- waiting for the instance (bind_days), then "lost" -> roll
  if day >= s.day_end then
    log(string.format("fallback roll %s (campaign: %s)", s.town, tostring(CF.native == false and "native=false" or s.nwhy or "not launched")))
    local lv = (st and st.lv and st.lv.food) or 1
    local hunger = math.max(0, math.min(1, 1 - lv))
    local pa = c.power(s.a) * (1 + CF.hunger_bonus * hunger) * (0.85 + 0.3 * math.random())
    local pd = c.power(s.b) * CF.defender_mult
    local cap = c.cfg().factions[s.b] and c.cfg().factions[s.b].capital
    local ntowns = count(fb.towns)
    s.fb = true   -- exit wave 3: the far outcome leaves an event Traces turns into a column on the ground
    if s.phase == "storm" and pa >= CF.storm_ratio * pd and s.town ~= cap and ntowns > 1 then finish(s, day, "storm", x) else finish(s, day, "withdraw", x) end
  end
end

function M.daily(day)
  local x = M.slot()
  if not x then return end
  local from = math.max(x.last + 1, day - 8)
  if x.last < 0 then from = day end
  for d = from, day do
    for _, key in ipairs(sorted_keys(x.active)) do
      local s = x.active[key]
      if s then local ok, e = pcall(day_step, s, d, x); if not ok then x.active[key] = nil; error(e, 0) end end
    end
  end
  x.last = day
end

function M.camp_pulse(day)   -- the campaign phase changes within a day (VICTORY lives briefly until endCampaign): poll every tick (<= 2 sieges)
  local x = M.slot()
  if not x then return end
  for _, key in ipairs(sorted_keys(x.active)) do
    local s = x.active[key]
    if s and (s.nat == "fired" or s.nat == "bound") then camp_step(s, day, x) end
  end
end

local function on_attack(ev)
  local c = C()
  if is_off() or not CF.enabled or not (ev and ev.a and ev.b) then return end
  local x = M.slot()
  if not x or ev.siege then return end
  gov("tried")
  if math.random() > CF.start_chance then gov("why", "chance roll"); return end
  guard("begin", M.begin, ev.a, ev.b, ev.town_sid, math.floor(c.day()), ev.native == true)
end

-- exit wave 4: hook_camp_end (KMM_Gov hookbus, count only: no campaign id). Marks fired sieges and asks the next tick to read the campaign
-- list at once; the bound sieges settle through camp_poll (campaign gone -> last seen phase). Sign: "hook camp_end: ... camp_pulse polled at once".
local HKS = { pend = 0, calls = 0, ended = 0, settled = 0 }
M.hk = HKS
local function on_camp_end(ev)
  if is_off() or not CF.enabled then return end
  local x = M.slot()
  if not (x and next(x.active)) then return end
  HKS.pend = HKS.pend + math.max(1, tonumber(ev and ev.n) or 1)
end
local function hk_settle(x, day)
  if HKS.pend <= 0 then return end
  local n = HKS.pend; HKS.pend = 0; HKS.calls = HKS.calls + 1
  local before = 0; for _ in pairs(x.active) do before = before + 1 end
  M.camp_pulse(day)
  local after = 0; for _ in pairs(x.active) do after = after + 1 end
  HKS.ended = HKS.ended + n; HKS.settled = HKS.settled + (before - after)
  log(string.format("hook camp_end: %d ended, sieges %d -> %d settled by engine outcome (calls %d); camp_pulse polled at once, fallback roll only without a campaign", n, before, after, HKS.calls))
end
local function tick()
  if is_off() or not CF.enabled then return end
  local c = C()
  if not (c and c.state and c.state()) then return end
  if not SUB then
    SUB = {}
    SUB[1] = c.subscribe("attack_repelled", on_attack)
    SUB[2] = c.subscribe("raid", on_attack)
    SUB[3] = c.subscribe("hook_camp_end", on_camp_end)
  end
  local day = math.floor(c.day() or 0)
  local x = M.slot()
  if x and next(x.active) then
    M.alarm_pulse(os.clock()); hk_settle(x, day); M.camp_pulse(day)
    if day > x.last then M.daily(day) end
    local now = os.clock()   -- S1: squads at the walls follow the player entering the load window, not only the day rollover (s.vis/s.visa stop double orders)
    M.vis_t = M.vis_t or {}
    for _, key in ipairs(sorted_keys(x.active)) do
      local s = x.active[key]
      if s and s.nat ~= "fired" and s.nat ~= "bound" and now - (M.vis_t[key] or -1e9) >= (CF.vis_gap_s or 5) then
        M.vis_t[key] = now
        visible(s, day)
      end
    end
  end
end

M._tick = function() guard("tick", tick) end
M.begin_manual = function(a, b, hint) return guard("begin", function() return M.begin(a, b, hint, math.floor(C().day())) end) end   -- test/console

if rawget(_G, "Events") and Events.on and not M._hooked then
  M._hooked = true
  local function guarded(fn) return function(...) local ok, e = pcall(fn, ...); if not ok then mod_fail("handler", e) end end end
  Events.on("GameWorld::charsUpdate", guarded(function()
    local now = os.clock()
    if now - LASTCLK < 5 then return end
    local GVm = rawget(_G, "KMM_Gov"); if GVm and GVm.busy and GVm.busy() then return end   -- LOAD GATE
    if GVm and GVm.off and GVm.off("siege") then return end   -- runtime_off (wave 3)
    LASTCLK = now
    if GVm and GVm.mark then GVm.mark("siege") end 
    M._tick()
    if GVm and GVm.mark then GVm.mark("-") end
  end))
end
