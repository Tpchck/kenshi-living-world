-- KMM_Conductor_Runtime: part of KMM_Conductor (world conductor), run by KC._BOOT in KMM_Conductor.lua
-- A part of the world conductor (KMM_Conductor.lua assembles the parts and registers events). Line 1 is ASCII: the chunk name in tests.
-- Here: fail-safety (guarded, debug.log), the on_tick tick, the on_hit blow, PERSIST (PST).
-- The part's code runs not at file load but in KC._BOOT() in KC._PARTS order (as a single file would),
-- once all parts are loaded - the KenshiLua file load order does not matter.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local KC = rawget(_G, "KMM_C_INT")   -- shared namespace of the conductor parts (former locals of the main chunk: KC.<name>)
if type(KC) ~= "table" then KC = { _SEG = {} }; _G.KMM_C_INT = KC end
if KC._booted then KC._SEG, KC._booted = {}, false end   -- scripts reloaded: collect the parts again
KC._SEG.Runtime = function()
function KC.advance(day, staged)
  if not KC.S then KC.S = KC.fresh_state() end
  KC.ensure_slots(KC.S)
  if KC.S.last_day >= 0 and day + 0.5 < KC.S.last_day then
    KC.log(string.format("game time went back (%.2f < %.2f) — new world state", day, KC.S.last_day))
    KC.S = KC.fresh_state()
  end
  KC.S.last_day = day
  if not KC.S.next_tick then KC.S.next_tick = day + (KC.P.first_tick_days or KC.P.tick_days) end   -- T-015 L3: first world step on day 1-2, then every tick_days
  if not KC.S.next_event then KC.S.next_event = day + (KC.P.first_event_after_days or KC.next_interval()) end
  if not staged and #KC.WS.q > 0 then KC.ws_pump(true) end   -- synchronous mode: first finish the game queue
  while day >= KC.S.next_tick do KC.world_step(KC.S.next_tick, staged); KC.S.next_tick = KC.S.next_tick + KC.P.tick_days end
  if staged then KC.ws_pump(false) end
  if day >= KC.S.next_event then KC.major_event(day); KC.S.next_event = day + KC.next_interval() end
  KC.DAY = day
  KC.GL.pump()   -- GOALS: a portion of the queue (day_chunk style)
  if KC.TF and KC.TF.tick then KC.TF.tick() end   -- turf: reserved states (throttled, own pcall)
  if KC.PACT and KC.PACT.tick then KC.PACT.tick() end   -- base pact: reserved states (same gap, own pcall)
  if KC.WSL.tick then KC.WSL.tick() end   -- LINKN: reconcile town owners with variants (own pcall inside and self-disable)
end

---------------------------------------------------------------------------------------------- debug.log
KC.DEBUG_LOG = KMM_ROOT("C:/KenshiModMap/logs/debug.log")
function KC.dlog(msg)
  local line = string.format("%s day=%.3f %s", os.date("%Y-%m-%d %H:%M:%S"), KC.DAY or -1, tostring(msg))
  KC.append_file(KC.DEBUG_LOG, line)
  KC.log("TEST " .. tostring(msg))
end
function KC.chfid(ch)
  local ok, fid = pcall(function() local f = ch:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
  return ok and fid or nil
end
-- B4: the chain owner for Character:setChainedMode(on, owner: hand) (B:3481). Order: 1) the nearest (<= radius) live loaded character
-- of the captor faction fid - vanilla, the slave belongs to the captor; 2) prefer (a character, e.g. the player in a self-test); 3) an empty hand (a copy of
-- getMySlaveOwner + setNull, as in Traces/Elite) - "nobody's prisoner" (?: engine behaviour not seen); 4) the old variant - the character himself.
-- Returns the hand and a label (captor|prefer|none|self). A GL field, not a local - the limit of 200.
KC.GL.chain_owner = function(ch, fid, prefer, radius)
  local best, bd
  if fid then
    pcall(function()
      local cx, cz = KC.xz(ch:getPosition())
      for c in pairs(getGameWorld():getCharacterUpdateList()) do
        if c ~= ch then
          local okc, d = pcall(function()
            if c:isDead() or c:isPlayerCharacter() or KC.chfid(c) ~= fid then return nil end
            local x, z = KC.xz(c:getPosition())
            return math.sqrt((x - cx) ^ 2 + (z - cz) ^ 2)
          end)
          if okc and d and d <= (radius or 3000) and (not bd or d < bd) then best, bd = c, d end
        end
      end
    end)
  end
  local okh, h
  if best then okh, h = pcall(function() return best:getHandle() end); if okh and h then return h, "captor" end end
  if prefer then okh, h = pcall(function() return prefer:getHandle() end); if okh and h then return h, "prefer" end end
  okh, h = pcall(function() local x = ch:getMySlaveOwner(); x:setNull(); return x end)
  if okh and h then return h, "none" end
  return ch:getHandle(), "self"
end
KC.DISABLED = {}
function KC.guard_log(msg)
  KC.append_file((KC.P and KC.P.guard and KC.P.guard.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log"), os.date("%Y-%m-%d %H:%M:%S") .. " [KMM_Conductor] " .. msg)
  KC.log(msg)
end
-- HEALTH (2026-11-15): refusal -> KMM_Gov registry pause (KMM_Conductor.<nm>) and retry; KC.DISABLED[nm] = true for the time of the pause
-- (readers take it as "off"); without Gov - the old "until restart".
function KC.guarded(nm, fn)
  local key = "KMM_Conductor." .. nm
  return function(...)
    if KC.GL.h_live(KC.DISABLED, nm) then return end
    local ok, err = pcall(fn, ...)
    if not ok then KC.GL.h_bad(KC.DISABLED, nm, key, err, nm, KC.guard_log)
    else KC.GL.h_done(KC.DISABLED, nm) end
  end
end
KC.g_sim = KC.guarded("simulation", function(day) KC.advance(day, true) end)
KC.g_rel = KC.guarded("relations", function() KC.write_relations() end)
KC.g_dispatch = KC.guarded("dispatch", function() KC.try_dispatch() end)
KC.g_scan = KC.guarded("scan_loaded", function() KC.scan_loaded() end)
KC.rng_seeded = false
-- HOOKBUS subscribers (exit wave 4): hook_day -> own day clocks, hook_b_built -> player base value. Handlers only count and set flags
-- (they run from the KMM_Gov drain, which is not behind the load gate); the work is done by on_tick (gated) or is plain arithmetic.
-- Signs (debug.log): "hook day edge: ..." (counts), "hook b_built: ... acted base_tech" (bonus counted). b_built gives no position, so the bonus decays by built_decay_day per day.
KC.HK = { day_pend = false, edge_first = 0, poll_first = 0, built = 0, built_day = -1, built_today = 0, built_tot = 0, calls = 0, lastlog = -1 }
function KC.HK.decay(d)   -- the bonus from a building of unknown owner fades slowly (also the NPC buildings counted by mistake)
  local B = KC.S and KC.S.base
  local H = KC.HK
  if H.decay_day == nil then H.decay_day = d end
  local n = d - H.decay_day
  if n <= 0 then return end
  H.decay_day = d
  if not (B and (B.built_bonus or 0) > 0) then return end
  local dec = math.min(B.built_bonus, n * ((KC.P.player_base or {}).built_decay_day or 1.5))
  B.built_bonus = B.built_bonus - dec
  B.value = math.max(0, (B.value or 0) - dec)
end
function KC.HK.day_mark(day)
  local H = KC.HK
  pcall(H.decay, math.floor(day))
  H.day_pend = false
  local last = KC.S and KC.S.last_day or -1
  if last >= 0 and math.floor(day) > math.floor(last) then H.edge_first = H.edge_first + 1 else H.poll_first = H.poll_first + 1 end
  H.calls = H.calls + 1
  local d = math.floor(day)
  if H.lastlog ~= d then
    H.lastlog = d
    KC.log(string.format("hook day edge: day %d edge_first=%d poll_first=%d (clock advanced at the engine edge, poll kept as fallback); Stock poll polls at once", d, H.edge_first, H.poll_first))
  end
end
KC.subscribe("hook_day", function(ev)
  if not KC.S then return end
  KC.HK.day_pend = true
  local St = rawget(_G, "KMM_Stock")
  if St and St.day_edge then pcall(St.day_edge) end
end)
-- b_built: the notification carries no argument (no owner read), so it counts a finished building while the player's base is known
-- (loaded surroundings = the player's own site in practice; an NPC building in the same loaded zone also counts: unproven split).
KC.subscribe("hook_b_built", function(ev)
  local B = KC.S and KC.S.base
  if not (B and B.known) then return end
  local PB = KC.P.player_base or {}
  local H = KC.HK
  local d = math.floor(KC.S.last_day or KC.DAY or 0)
  pcall(H.decay, d)
  if H.built_day ~= d then H.built_day, H.built_today = d, 0 end
  local n = math.max(1, tonumber(ev.n) or 1)
  local room = (PB.built_day_cap or 4) - H.built_today
  if room <= 0 then return end
  n = math.min(n, room)
  local per, cap = PB.built_value or 6, PB.built_cap or 60
  local cur = B.built_bonus or 0
  local add = math.min(n * per, cap - cur)
  if add <= 0 then return end
  B.built_bonus = cur + add
  B.value = (B.value or 0) + add   -- the next set_base adds built_bonus again to the fresh value (KMM_Conductor.set_base)
  H.built_today, H.built_tot = H.built_today + n, H.built_tot + n
  local lvl = 0
  for i, th in ipairs(PB.tech_value or { 60, 110, 180 }) do if B.value >= th then lvl = i end end
  KC.log(string.format("hook b_built: +%d finished -> base value +%.0f (bonus %.0f/%.0f, value %.0f, estimated tech level %d); counted, the raid target pick and campaign tech cap read it; position unknown, decays",
    n, add, B.built_bonus, cap, B.value, lvl))
end)
KC.PST = nil   -- PERSIST: the table below; declared here so that on_tick sees it as an upvalue
function KC.on_tick()
  if not KC.CFG then return end
  pcall(KC.hit_drain)   -- worker-thread blows queued by KC.on_hit_w
  if not KC.rng_seeded then KC.rng_seeded = true; if not ((KC.CFG.params and KC.CFG.params.rng_fixed) or rawget(_G, "KMM_TEST")) then math.randomseed(os.time()) end end   -- rng_fixed: offline tests keep their own seed   -- not at top level (lua_lint: top_io)
  local day = KC.game_day()
  if not day then return end
  if KC.PST.want_last then pcall(KC.PST.adopt_last, day) end
  if KC.HK.day_pend then KC.xsafe("hook_day_mark", KC.HK.day_mark, day) end   -- hookbus day edge: who saw the new day first (one read per edge)
  KC.g_sim(day)
  if KC.DISABLED.simulation then return end
  if KC.ACT and KC.S then KC.xsafe("actor", KC.ACT.step, day) end   -- ACTOR: the player's warband, measured once a game day
  if KC.P.materialize.relations_enabled then KC.g_rel() end
  KC.GL.cs_tick()   -- S2: strength/wealth/towns are reconciled with the core in portions
  KC.g_dispatch()
  local now = os.clock()
  if now - KC.last_scan >= 2 then KC.last_scan = now; KC.g_scan() end
  if KC.S and KC.S.bcamp and KC.L2.camp and KC.L2.camp.base_step and now - (KC.bcamp_t or -1e9) >= ((KC.P.player_base or {}).poll_seconds or 30) then   -- U2: phase of a base-raid campaign (one faction, cheap)
    KC.bcamp_t = now; KC.xsafe("base_camp", KC.L2.camp.base_step)
  end
end

---------------------------------------------------------------------------------------------- ACTOR (the player's warband in the model)
-- docs/ideas/player-warband-actor.md. The player faction is already a model faction (conductor.json factions[player_faction],
-- player = true); the planners skip it as a raid, trade or capture target, so no engine call ever treats it as an NPC faction.
-- Once per game day it is measured, never set in the engine: strength from KMM_Nemesis.worth (the existing player-squad read:
-- living members, mean overall skill, carried item value), notoriety from the bus (Deeds of the player, leaders who fell to him,
-- knockouts by a player character from the G3 trace queue drained in KMM_Gov) with a daily decay. The measure is mirrored into
-- F[player].strength (KC.power of the player = the warband); S.actor keeps the rest (in the conductor save).
-- Answers: rivalry (event actor_rival -> KMM_Traces assassin order "rival_squad" aimed at the player), Nemesis growth pace and
-- Elite chance read the band (KMM_Conductor.actor()). Log: "actor player: strength S band B notoriety N" once per game day,
-- "actor player: first decision ..." once per save.
KC.ACT = { DEF = {
  enabled = true,
  gear_tiers = { 1000, 5000, 15000, 40000 },   -- carried item value per member (cats) -> gear tier 0..4
  bands = { 5, 15, 35, 70 },                    -- strength -> band 1..5 (model faction strengths run 10..159)
  decay = 0.97,                                  -- notoriety x this per game day (half-life about 23 days)
  note_cap = 100,
  w_deed = { killed = 3, executed = 4, captured = 3, defeated = 1.5, attacked = 0.5,
             aided = 1, first_aid = 0.5, bed = 0.5, defeated_enemy = 1.5, killed_enemy = 2 },
  deed_n_cap = 4,                                -- a deed counts at most this many times its weight
  unseen = 0.25,                                 -- a deed nobody saw (witnessed == false) counts this share
  leader = 8,                                    -- a town leader killed or taken by the player
  rival = { min_band = 3, min_note = 20, chance = 0.25, cooldown_days = 7, fid_days = 20, avoid_ratio = 0.4, revenge_days = 90 },
} }
function KC.ACT.cfg()
  local c = KC.P and KC.P.actor
  if type(c) ~= "table" then return KC.ACT.DEF end
  local out = {}
  for k, v in pairs(KC.ACT.DEF) do if c[k] == nil then out[k] = v else out[k] = c[k] end end
  return out
end
function KC.ACT.slot()
  local A = KC.S.actor
  if type(A) ~= "table" then A = { v = 1, note = 0 }; KC.S.actor = A end
  if type(A.rv) ~= "table" then A.rv = {} end
  A.note = tonumber(A.note) or 0
  return A
end
function KC.ACT.get()   -- read-only copy for other modules
  if not KC.S then return nil end
  local A = KC.S.actor
  if type(A) ~= "table" or not A.day then return nil end
  return { day = A.day, strength = A.s, band = A.band, notoriety = A.note, n = A.n, skill = A.skill, gear_tier = A.gt, money = A.money }
end
function KC.ACT.band() local A = KC.S and KC.S.actor; return (type(A) == "table" and tonumber(A.band)) or 1 end
function KC.ACT.add(w, why)
  if not (KC.S and type(w) == "number" and w > 0) then return end
  local c, A = KC.ACT.cfg(), KC.ACT.slot()
  A.note = math.min(c.note_cap, A.note + w)
  A.nadd = A.nadd or {}
  A.nadd[why] = (A.nadd[why] or 0) + 1
end
function KC.ACT.measure(c)
  local NM = rawget(_G, "KMM_Nemesis")
  if not (NM and type(NM.worth) == "function") then return nil, "no worth read" end
  local ok, W = pcall(NM.worth)
  if not (ok and type(W) == "table") then return nil, "worth failed" end
  local n = tonumber(W.n) or 0
  if n < 1 then return nil, "no living squad" end
  local per, gt = (tonumber(W.gear) or 0) / n, 0
  for i, v in ipairs(c.gear_tiers) do if per >= v then gt = i end end
  local sk = tonumber(W.skill) or 0
  local s = n * (0.5 + sk / 50) * (1 + 0.25 * gt)
  local band = 1
  for i, v in ipairs(c.bands) do if s >= v then band = i + 1 end end
  return { n = n, skill = sk, gt = gt, s = s, band = band, money = tonumber(W.money) }
end
function KC.ACT.step(day)
  local c = KC.ACT.cfg()
  local pf = KC.CFG.player_faction
  if c.enabled == false or not (KC.S and pf and KC.S.F[pf]) or type(day) ~= "number" then return end
  local A = KC.ACT.slot()
  local d = math.floor(day)
  if A.day == d then return end
  if A.day and d > A.day then A.note = A.note * (c.decay ^ math.min(120, d - A.day)) end
  A.day = d
  local m, why = KC.ACT.measure(c)
  if m then
    A.s, A.band, A.n, A.skill, A.gt, A.money, A.miss = m.s, m.band, m.n, m.skill, m.gt, m.money, nil
    KC.S.F[pf].strength = math.max(1, m.s)
  else A.miss = why end
  KC.log(string.format("actor player: strength %.1f band %d notoriety %.1f (n %s skill %.0f gear tier %s money %s%s)", A.s or 0, A.band or 1, A.note,
    tostring(A.n or "?"), A.skill or 0, tostring(A.gt or "?"), tostring(A.money or "?"), A.miss and (", not measured: " .. A.miss) or ""))
  KC.xsafe("actor_rival", KC.ACT.rival, d, A, c)
end
-- RIVALRY: a hostile faction near the player picks the warband the way choose_action picks a raid target (raid weight of its
-- ambition, power ratio, the REV2 shyness of the weak unless wronged), scaled by notoriety. One pick at most a day, chance and
-- cooldowns; the answer itself is a KMM_Traces assassin order (on the event), no new spawn path.
function KC.ACT.rival(d, A, c)
  local R = c.rival
  if (A.band or 1) < R.min_band and A.note < R.min_note then return end
  if d - (A.rv_last or -1000) < R.cooldown_days then return end
  if math.random() >= R.chance then return end
  local pf = KC.CFG.player_faction
  local px, pz = KC.player_xz()
  if not px then return end
  local rad = tonumber((KC.P.player_region or {}).radius) or 60000
  local ap = math.max(1, KC.power(pf))
  local W = ((KC.P.utility or {}).weights or {}).raid or {}
  local best, bu
  for fid, f in pairs(KC.S.F) do
    if f.alive and not f.player and fid ~= pf and not f.relic and d - (A.rv[fid] or -1000) >= R.fid_days
       and KC.rel(fid, pf) < 0 and not KC.treaty_between(fid, pf) and not (KC.PACT and KC.PACT.held and KC.PACT.held(fid))
       and not (KC.gang_quiet and KC.gang_quiet(fid)) then
      local fx, fz = KC.FPOS(fid)
      if fx and math.sqrt((fx - px) ^ 2 + (fz - pz) ^ 2) <= rad then
        local ratio = KC.power(fid) / ap
        local w = f.wronged and f.wronged[pf]
        local wr = w and d - w < R.revenge_days
        if ratio >= R.avoid_ratio or wr or f.ambition == "revenge" then
          local u = (W[f.ambition] or 1) * math.min(2, ratio) * (1 + A.note / 50) * (wr and 1.5 or 1) * (0.8 + 0.4 * math.random())
          if not bu or u > bu then best, bu = fid, u end
        end
      end
    end
  end
  if not best then A.rv_none = (A.rv_none or 0) + 1; return end
  A.rv_last, A.rv[best], A.rv_n = d, d, (A.rv_n or 0) + 1
  KC.emit({ type = "actor_rival", a = best, b = pf, band = A.band or 1, notoriety = math.floor(A.note + 0.5),
            text = string.format("%s now count %s among the rivals to be dealt with.", KC.name(best), KC.name(pf)) })
  if not A.first then
    A.first = d
    KC.log(string.format("actor player: first decision rival by %s (band %d notoriety %.1f) day %d", tostring(best), A.band or 1, A.note, d))
  end
end
-- knockouts of the G3 trace queue (KMM_Gov.trace_drain -> hook event trace_ko): attacker = raw character id (0 = none seen).
-- The player's ids are read with KMM_Native.trace_id per character, cached for 30 s within one world epoch (never across a load).
KC.ACT.ids, KC.ACT.ids_ep, KC.ACT.ids_t = nil, -1, -1e9
function KC.ACT.pc_ids()
  local G = rawget(_G, "KMM_Gov")
  local ep = (G and type(G.epoch) == "function" and G.epoch()) or 0
  local now = os.clock()
  if KC.ACT.ids and KC.ACT.ids_ep == ep and now >= KC.ACT.ids_t and now - KC.ACT.ids_t < 30 then return KC.ACT.ids end
  local nat = rawget(_G, "KMM_Native")
  if not (nat and type(nat.trace_id) == "function") then return nil end
  local pcs = KC.player_chars()
  if not pcs then return nil end
  local ids = {}
  local function read()
    local k = 0
    for _, pc in pairs(pcs) do
      k = k + 1
      if k > 30 then break end
      local id = nat.trace_id(pc)
      if type(id) == "number" and id ~= 0 then ids[id] = true end
    end
  end
  local ok
  if G and type(G.probe_call) == "function" then ok = G.probe_call("trace_id_pc", read) else ok = pcall(read) end
  if not ok then return nil end
  KC.ACT.ids, KC.ACT.ids_ep, KC.ACT.ids_t = ids, ep, now
  return ids
end
function KC.ACT.on_ko(ev)
  if not KC.S or KC.ACT.cfg().enabled == false then return end
  local at = tonumber(ev.attacker)
  if not at or at == 0 then return end
  local ids = KC.ACT.pc_ids()
  if not (ids and ids[at]) then return end
  local A = KC.ACT.slot()
  A.ko_tot = (A.ko_tot or 0) + 1   -- count only: the notoriety of a knockout has one owner, the "defeated" deed (KMM_Deeds FactionEvent 2/3)
end
KC.subscribe("deed", function(ev)
  if not ev.by_player then return end
  local c = KC.ACT.cfg()
  local w = c.w_deed[ev.kind]
  if not w then return end
  w = w * math.min(c.deed_n_cap, math.max(1, tonumber(ev.n) or 1))
  if ev.witnessed == false then w = w * c.unseen end
  KC.ACT.add(w, "deed")
end)
KC.subscribe("leader_*", function(ev)
  if ev.by_player and (ev.type == "leader_killed" or ev.type == "leader_captured") then KC.ACT.add(KC.ACT.cfg().leader, "leader") end
end)
KC.subscribe("trace_ko", function(ev) KC.ACT.on_ko(ev) end)

-- a real attack on the player: a player character is hit by an NPC of faction X (not more than once per day per faction) -> bus + allies' obligations
KC.last_hit = {}
function KC.duel(fid)   -- X3: a blow in a fair duel (kmm_diplo) - not an attack: neither player_raid/attack_on_player, nor memory, nor blood
  local D = fid and rawget(_G, "KMM_Diplo")
  if not (D and D.duel) then return false end
  local ok, cur = pcall(D.duel)
  return ok and type(cur) == "table" and cur.fid == fid
end
-- Fresh melee blows between factions (os.clock). Evidence for KMM_Deeds and kmm_bridge: the affectRelations callback is called also
-- for the "sum" overload, where the third argument is points, not a FactionEvent; in Lua both are a number.
KC.hits = {}
function KC.note_hit(a, b)
  if not (a and b) or a == b then return end
  local t = os.clock()
  KC.hits[a .. ">" .. b], KC.hits[a .. ">"], KC.hits[">" .. b] = t, t, t
end
-- Worker-thread split (30.11): Character::_NV_hitByMeleeAttack is raised on a game worker thread, so the hook is registered with
-- { workerThread = true }. The worker part (KC.on_hit_w) only reads plain values (handles, handle strings) into a bounded queue;
-- KC.hit_drain resolves the handles and runs KC.on_hit on the main thread from KC.on_tick. Counters: KC.hit_stats().
KC.HQ = { q = {}, cap = 64, per_tick = 32, last = {}, calls = 0, queued = 0, drained = 0, dropped = 0, dup = 0, gone = 0 }
function KC.on_hit_w(self, _, _, attacker)
  local H = KC.HQ
  H.calls = H.calls + 1
  if not (KC.S and KC.CFG and KC.CFG.player_faction) then return end
  local ok, e = pcall(function()
    local vh = self:getHandle()
    local vk = vh and vh:toString()
    if not vk or vk == "" then return end
    local ah, ak
    if attacker then ah = attacker:getHandle(); ak = ah and ah:toString() end
    local now = os.clock()
    local dk = vk .. ">" .. tostring(ak)
    local t0 = H.last[dk]
    if t0 and now - t0 < 0.25 then H.dup = H.dup + 1; return end   -- a blow series: one entry a quarter second
    if (H.nlast or 0) > 400 then H.last, H.nlast = {}, 0 end
    H.last[dk] = now; H.nlast = (H.nlast or 0) + 1
    if #H.q >= H.cap then table.remove(H.q, 1); H.dropped = H.dropped + 1 end   -- drop the oldest
    H.q[#H.q + 1] = { vh = vh, ah = ah, t = now }
    H.queued = H.queued + 1
  end)
  if not ok then H.err = tostring(e) end
end
local function hit_char(hd) local ok, ch = pcall(function() return hd and hd:isValid() and hd:getCharacter() end); return (ok and ch) or nil end
function KC.hit_drain()   -- main thread only
  local H = KC.HQ
  local n = #H.q
  if n == 0 then return end
  local take = math.min(n, H.per_tick)
  local batch = {}
  for i = 1, take do batch[i] = H.q[i] end
  local rest = {}
  for i = take + 1, n do rest[#rest + 1] = H.q[i] end
  H.q = rest
  for _, e in ipairs(batch) do
    H.drained = H.drained + 1
    local v = hit_char(e.vh)
    if not v then H.gone = H.gone + 1
    else
      local a = e.ah and hit_char(e.ah) or nil
      pcall(KC.on_hit, v, nil, nil, a)
    end
  end
end
function KC.hit_stats() local H = KC.HQ; return { hit_calls = H.calls, hit_queued = H.queued, hit_drained = H.drained, hit_dropped = H.dropped, hit_dup = H.dup, hit_gone = H.gone, hit_pending = #H.q } end
function KC.on_hit(self, _, _, attacker)
  if not (KC.S and KC.CFG.player_faction and KC.S.F[KC.CFG.player_faction]) then return end
  local okp, isp = pcall(function() return self:isPlayerCharacter() end)
  if okp and not isp and attacker then
    local oka, ap = pcall(function() return attacker:isPlayerCharacter() end)
    if oka and not ap and KC.PST and KC.PST.brawl then pcall(KC.PST.brawl, self, attacker) end   -- diagnostics: who hits whom (NPC against NPC)
    if oka and not ap then local NM = rawget(_G, "KMM_Nemesis"); if NM and NM.on_npc_hit then pcall(NM.on_npc_hit, self, attacker) end end   -- NPC brain: growth without the player
    if oka and ap then
      local okv, vf = pcall(function() local f = self:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
      if okv and KC.duel(vf) then return end
      if okv then KC.note_hit(KC.CFG.player_faction, vf) end
      local NM = rawget(_G, "KMM_Nemesis"); if NM and NM.on_player_hit then pcall(NM.on_player_hit, self, attacker) end   -- the world's memory of the player
      if okv and vf and KC.S.F[vf] and vf ~= KC.CFG.player_faction then
        local day = KC.game_day() or KC.DAY
        local key = "p|" .. vf
        if not KC.last_hit[key] or day - KC.last_hit[key] >= 1 then
          KC.last_hit[key] = day; KC.DAY = day
          KC.emit({ type = "player_raid", a = KC.CFG.player_faction, b = vf, text = string.format("The Nameless fought %s.", KC.name(vf)) })
        end
      end
    end
    return
  end
  if not (okp and isp) or not attacker then return end
  local okf, fid = pcall(function() local f = attacker:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
  if okf and KC.duel(fid) then return end
  if okf then KC.note_hit(fid, KC.CFG.player_faction) end
  if okf and fid and fid ~= KC.CFG.player_faction then local NM = rawget(_G, "KMM_Nemesis"); if NM and NM.on_player_attacked then pcall(NM.on_player_attacked, fid) end end   -- the debtor comes to help
  if not (okf and fid and KC.S.F[fid]) or fid == KC.CFG.player_faction then return end
  local day = KC.game_day() or KC.DAY
  if KC.last_hit[fid] and day - KC.last_hit[fid] < 1 then return end
  KC.last_hit[fid] = day
  KC.DAY = day
  KC.emit({ type = "attack_on_player", a = fid, b = KC.CFG.player_faction, text = string.format("%s attacked the Nameless.", KC.name(fid)) })
end

-- PERSIST (2026-11-13): in the game session of 21:00:40 a save load gave "no v1 state", although the key is in quick.save
-- (600 KB, offline loadstring reads it without errors). Therefore: (1) three ways to read sdata + diagnostics in the log;
-- (2) a backup copy in a file named after the save (SaveManager) - read if it could not be taken from the save.
KC.PST = { DIR = KMM_ROOT("C:/KenshiModMap/state/") }   -- (local declared before on_tick) one local: the main chunk has a limit of 200 Lua 5.1 locals
function KC.PST.save_ids()
  local ids = {}
  pcall(function()
    local sm = SaveManager and SaveManager.getSingleton and SaveManager.getSingleton()
    if not sm then return end
    for _, k in ipairs({ "name", "currentGame" }) do
      local okv, v = pcall(function() return sm[k] end)
      if okv and type(v) == "string" and v ~= "" then
        local id = v:gsub("[^%w%-_ ]", "_")
        if not ids[id] then ids[#ids + 1] = id; ids[id] = k end
      end
    end
  end)
  return ids
end
function KC.PST.sdata_get(gd, key)
  local how, v = nil, nil
  local ok1, a = pcall(function() return gd.sdata[key] end)
  if ok1 and type(a) == "string" and a ~= "" then return a, "index" end
  local ok2, t = pcall(function() return gd.sdata:toTable() end)
  if ok2 and type(t) == "table" and type(t[key]) == "string" then return t[key], "toTable" end
  pcall(function() for k, x in pairs(gd.sdata) do if k == key then v = x; how = "pairs" end end end)
  if type(v) == "string" and v ~= "" then return v, how end
  local diag = { "index=" .. type(a) }
  pcall(function() diag[#diag + 1] = "gd=" .. type(gd) .. " sdata=" .. type(gd.sdata) end)
  pcall(function() diag[#diag + 1] = "size=" .. tostring(gd.sdata:size()) end)
  pcall(function() diag[#diag + 1] = "has=" .. tostring(gd.sdata:has(key)) end)
  return nil, table.concat(diag, " ")
end
-- SAVE-PARTS (2026-11-18): the sdata string is cut to 4095 bytes when read in KenshiLua (session 17.11 21:24: "deserialize failed:
-- len=4095", while in quick.save the key is whole, ~650 KB), and the world was held by the backup files state/<name>.kmmstate, which
-- were also written under the name of the previous loaded game (currentGame): the save "Run B5" got the world of another run.
-- Now the state is written in parts of PART bytes: kmm_conductor_state.1..N + the index kmm_conductor_state.idx =
-- "p1;n=N;len=L;tok=T"; it is read by the index with a length check of each part. The old whole key is no longer written (an empty
-- string: the save does not double in size); old saves are read as before. The tok mark (also S.tok) ties the save to the backup
-- file: the file and last.kmmstate are taken only if the mark matched. The file is written only under the name of the save being written.
KC.PST.PART = 4000
function KC.PST.sget(gd, key)
  local ok, v = pcall(function() return gd.sdata[key] end)
  if ok and type(v) == "string" then return v end
  return nil
end
-- A save before SAVE-PARTS (no mark): the whole key is read cut to 4095 bytes - this is the start of the state of the same save.
-- The file (and last.kmmstate) is accepted only if it begins with these bytes (checked on saves of 17.11: the start tells apart
-- Run B3/B4/B5 and autosave1, files of another run match no campaign save).
function KC.PST.prefix_ok(fs)
  local pre = KC.PST.want_prefix
  return not pre or (type(fs) == "string" and fs:sub(1, #pre) == pre)
end
function KC.PST.parse_idx(s)
  if type(s) ~= "string" then return nil end
  local n, len, tok = s:match("^p1;n=(%d+);len=(%d+);tok=([%w%-]*)$")
  if not n then return nil end
  return { n = tonumber(n), len = tonumber(len), tok = tok }
end
function KC.PST.parts_get(gd)   -- string, index | nil, index|nil, reason
  local I = KC.PST.parse_idx(KC.PST.sget(gd, KC.STATE_KEY .. ".idx"))
  if not I then return nil, nil, "no index" end
  local P, out = KC.PST.PART, {}
  for i = 1, I.n do
    local p = KC.PST.sget(gd, KC.STATE_KEY .. "." .. i)
    local want = (i < I.n) and P or (I.len - P * (I.n - 1))
    if not p then return nil, I, "part " .. i .. " missing" end
    if #p ~= want then return nil, I, string.format("part %d is %d bytes, expected %d", i, #p, want) end
    out[i] = p
  end
  return table.concat(out), I
end
function KC.PST.parts_put(gd, str, tok)   -- -> number of parts
  local P = KC.PST.PART
  local n = math.max(1, math.ceil(#str / P))
  local old = KC.PST.parse_idx(KC.PST.sget(gd, KC.STATE_KEY .. ".idx"))
  for i = 1, n do gd.sdata[KC.STATE_KEY .. "." .. i] = str:sub((i - 1) * P + 1, i * P) end
  if old then for i = n + 1, old.n do gd.sdata[KC.STATE_KEY .. "." .. i] = "" end end   -- tail of the previous write
  gd.sdata[KC.STATE_KEY .. ".idx"] = string.format("p1;n=%d;len=%d;tok=%s", n, #str, tok)
  return n
end
-- BRAWL (2026-11-14, playtest: in Mongrel Guild of Surgeons and Iron Company were beaten - by whom?): NPC-vs-NPC fights are written to debug.log,
-- no more than once per 0.5 s and once per game day per faction pair. Log only, does not affect the world.
KC.PST.brawl_last, KC.PST.brawl_seen = 0, {}
KC.PST.walls = {}   -- T-007: faction pair (alphabetical) -> { day, town } - a fight inside the walls on this game day (for the deed line in KMM_Deeds)
-- T-007 (step 1, measurement): in_town <town> - both sides within the town wall radius from town_info (params.walls_r; the engine getRadius() is tried in KMM_Traces gate_point)
function KC.PST.in_walls(x1, z1, x2, z2)   -- -> town name or nil; only walled towns (KC.WALLED), radius - KC.town_walls_r
  local ti = KC.CFG and KC.CFG.town_info
  if not (ti and x1 and x2) then return nil end
  local best, bd
  for _, t in pairs(ti) do
    if t.x and (t.type == nil or KC.WALLED[t.type]) then
      local r = KC.town_walls_r(t)
      local d = math.max((t.x - x1) ^ 2 + (t.z - z1) ^ 2, (t.x - x2) ^ 2 + (t.z - z2) ^ 2)
      if d <= r * r and (not bd or d < bd) then bd, best = d, t.name or "?" end
    end
  end
  return best
end
function KC.PST.brawl(victim, attacker)
  local now = os.clock()
  if now - KC.PST.brawl_last < 0.5 then return end
  KC.PST.brawl_last = now
  local function fid(ch) local f = ch:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID, gd and gd.name end
  local vf, vn = fid(victim)
  local af, an = fid(attacker)
  if not (vf and af) or vf == af then return end
  KC.note_hit(af, vf)
  local day = math.floor(KC.game_day() or KC.DAY or 0)
  local okx, x, z = pcall(function() return KC.xz(victim:getPosition()) end)
  local oka, ax, az = pcall(function() return KC.xz(attacker:getPosition()) end)
  local inw = (okx and oka) and KC.PST.in_walls(x, z, ax, az) or nil
  if inw then
    local lo, hi = af, vf
    if lo > hi then lo, hi = hi, lo end
    KC.PST.walls[lo .. "|" .. hi] = { day = day, town = inw, t = os.clock() }
  end
  local key = af .. ">" .. vf .. (inw and ("@" .. inw) or "")
  if KC.PST.brawl_seen[key] == day then return end
  KC.PST.brawl_seen[key] = day
  local near = "?"
  if okx and x and KC.CFG.town_info then
    local bd
    for _, t in pairs(KC.CFG.town_info) do
      if t.x then local d = (t.x - x) ^ 2 + (t.z - z) ^ 2; if not bd or d < bd then bd, near = d, t.name end end
    end
  end
  local okr, r = pcall(function() return KC.rel(af, vf) end)
  KC.sub_log(string.format("brawl: %s hit %s near %s (model rel %s)%s", tostring(an), tostring(vn), tostring(near), tostring(okr and r or "?"),
    inw and (" in_town " .. inw) or ""))
end
function KC.PST.fp()   -- run fingerprint: names of the player's characters (sorted); needed so that last.kmmstate does not pick up another run
  local names = {}
  pcall(function()
    local pcs = getPlayerInterface():getAllPlayerCharacters()
    for _, pc in pairs(pcs) do local ok, n = pcall(function() return pc:getName() end); if ok and type(n) == "string" then names[#names + 1] = n end end
  end)
  table.sort(names)
  return names
end
function KC.PST.fp_match(a, b)   -- >= half of the names of the smaller list matched (hiring/death of fighters between saves does not interfere)
  if type(a) ~= "table" or type(b) ~= "table" or #a == 0 or #b == 0 then return false end
  local set, hit = {}, 0
  for _, n in ipairs(a) do set[n] = true end
  for _, n in ipairs(b) do if set[n] then hit = hit + 1 end end
  return hit * 2 >= math.min(#a, #b)
end
-- PERSIST-2 (2026-11-14): if neither the save nor the file named after the save gave a state, on the first tick with player characters
-- we try state/last.kmmstate (the last save): taken only if the run fingerprint matched and the state is not "from the future".
function KC.PST.adopt_last(day)
  if not KC.PST.want_last then return end
  local fp = KC.PST.fp()
  if #fp == 0 then return end   -- characters are not loaded yet: wait for the next tick
  KC.PST.want_last = nil
  local derr = KC.PST.deser_err; KC.PST.deser_err = nil
  if derr then KC.log(derr .. " (save and state files; last-file is the last fallback)") end   -- the fallback save paths did not help
  local cands = {}
  if KC.PST.want_cg then cands[#cands + 1] = { id = KC.PST.want_cg, label = "file:" .. KC.PST.want_cg .. " (epoch load)" } end
  cands[#cands + 1] = { id = "last", label = "last-file" }
  KC.PST.want_cg = nil
  for _, c in ipairs(cands) do
    local fs = KC.read_file(KC.PST.DIR .. c.id .. ".kmmstate")
    local v = fs and KC.deserialize(fs) or nil
    local nm = c.id .. ".kmmstate"
    if not (v and v.version == KC.VERSION) then KC.log(nm .. ": none or old version")
    elseif c.id == "last" and v.test_run then KC.log(nm .. ": written by a harness test save, not adopted")
    elseif KC.PST.want_tok and v.tok ~= KC.PST.want_tok then KC.log(nm .. ": other save (tag " .. tostring(v.tok) .. ")")
    elseif not KC.PST.prefix_ok(fs) then KC.log(nm .. ": does not match this save (prefix)")
    elseif not KC.PST.fp_match(v.fp, fp) then KC.log(nm .. ": other playthrough (" .. table.concat(v.fp or {}, ",") .. ")")
    elseif day and (v.last_day or -1) > day + 0.5 then KC.log(string.format("%s is from the future (day %.1f > %.1f)", nm, v.last_day or -1, day))
    else
      KC.S = v; KC.ensure_slots(KC.S)
      KC.log(string.format("world state loaded via %s (fingerprint %d names): %d events, %d treaties", c.label, #fp, #KC.S.events, KC.count(KC.S.treaties)))
      KC.guard_log(string.format("loaded via %s tag=%s day=%.1f", c.label, tostring(v.tok or "-"), v.last_day or -1))
      return
    end
  end
  KC.log("no state file fits this world — keeping new world state")
  KC.guard_log("no v1 state: epoch load found no fitting file (new world state)")
end
-- R1 (05.12): the engine event loadFromSerialise does not reach Lua since the KenshiLua update of 26.11. KMM_Gov calls this once
-- per world epoch (main thread, gate open); the state is taken from state/<currentGame>.kmmstate or last.kmmstate by adopt_last
-- (party fingerprint, no future day), on the first tick with the player's characters. Skipped when the event did fire.
function KC.PST.on_epoch(ep)
  local _, cg = KC.PST.sm_names()
  local id = type(cg) == "string" and cg ~= "?" and cg:gsub("[^%w%-_ ]", "_") or nil
  -- on_load of this same load already read the save's own state (tag-checked there): keep it (review S2). The engine event marked
  -- the previous epoch of the gate, so Gov skips nothing here; the window is the gap between the two gate closings of one load.
  local ev = KC.PST.ev
  if ev and ev.S and KC.S == ev.S and os.time() - (ev.t or 0) <= 120 then
    KC.PST.want_last, KC.PST.want_cg, KC.PST.deser_err = nil, nil, nil
    KC.guard_log(string.format("epoch %s load: state read by on_load kept (%ds old)", tostring(ep), os.time() - (ev.t or 0)))
    return
  end
  KC.PST.ev = nil
  if (tonumber(ep) or 0) > 0 or not KC.S then KC.S = KC.fresh_state() end   -- epoch 0: the model is the boot state, nothing abandoned
  KC.PST.want_tok, KC.PST.want_prefix, KC.PST.deser_err = nil, nil, nil
  KC.PST.want_last, KC.PST.want_cg = true, id
  KC.guard_log(string.format("epoch %s load: waiting for the party (currentGame=%s)", tostring(ep), tostring(cg)))
end
-- T-001 G (23.11): save/load are always open - the module emergency switch (runtime_off) does not lose its state in the save for the session.
-- Signs in debug.log: "state saved N parts tag=... name=... currentGame=..." and "loaded via index (N parts) tag=...". The save name
-- (SaveManager.name) cannot be checked in the serialise callback (there is no SaveManager::save callback in KenshiLua; on 17.11 a quicksave was written as
-- "Run B2"): next to the state file a <name>.kmmtok with the mark is written; on load the file's mark <currentGame> is compared with the save's mark
-- -> "name check ... match|lag|none". The state file is taken only if the marks match anyway (PST.on_load).
function KC.PST.sm_names()
  local nm, cg = "?", "?"
  pcall(function()
    local sm = SaveManager and SaveManager.getSingleton and SaveManager.getSingleton()
    if not sm then return end
    local ok1, a = pcall(function() return sm.name end); if ok1 and type(a) == "string" then nm = a end
    local ok2, b = pcall(function() return sm.currentGame end); if ok2 and type(b) == "string" then cg = b end
  end)
  return nm, cg
end
function KC.PST.name_check(I)
  local _, cg = KC.PST.sm_names()
  local id = tostring(cg):gsub("[^%w%-_ ]", "_")
  local ft = KC.read_file(KC.PST.DIR .. id .. ".kmmtok")
  ft = type(ft) == "string" and ft:match("^%s*([%w%-]+)") or nil
  local st = I and I.tok ~= "" and I.tok or nil
  local verdict = (not st or not ft) and "none" or (ft == st and "match" or "lag")
  KC.guard_log(string.format("name check: currentGame=%s file tag=%s save tag=%s -> %s", tostring(cg), tostring(ft or "-"), tostring(st or "-"), verdict))
end
function KC.PST.on_serialise(_, gameData)
  if not KC.S then return end
  local fp = KC.PST.fp(); if #fp > 0 then KC.S.fp = fp end
  local tok = string.format("%x-%x", os.time(), math.random(0, 0x3fffffff))
  KC.S.tok = tok
  do local nmt = KC.PST.sm_names(); KC.S.test_run = (type(nmt) == "string" and nmt:sub(1, 9) == "kmm_test_") or nil end
  local okz, str = pcall(KC.serialize, KC.S)
  if not okz then KC.log("serialise failed: " .. tostring(str)); return end
  local ok, np = pcall(KC.PST.parts_put, gameData, str, tok)
  if ok then
    pcall(function() gameData.sdata[KC.STATE_KEY] = "" end)   -- the whole key is no longer written (only 4095 bytes are read)
  else
    KC.log("serialise into save parts failed: " .. tostring(np))
    local okw, err = pcall(function() gameData.sdata[KC.STATE_KEY] = str end)   -- the old path: the save is not left without state
    if not okw then KC.log("serialise into save failed: " .. tostring(err)) end
  end
  local ids, wrote = KC.PST.save_ids(), {}
  for _, id in ipairs(ids) do
    if ids[id] == "name" then   -- only the save being written; currentGame is the previously loaded game (17.11: "Run B5" got a foreign world)
      local okf, f = pcall(io.open, KC.PST.DIR .. id .. ".kmmstate", "w")
      if okf and f then pcall(function() f:write(str) end); f:close(); wrote[#wrote + 1] = ids[id] .. "=" .. id end
      local okt, ft = pcall(io.open, KC.PST.DIR .. id .. ".kmmtok", "w")
      if okt and ft then pcall(function() ft:write(tok) end); ft:close() end
    end
  end
  -- harness test copies (kmm_test_*) never write the shared last-file: a new game would adopt their world (review S1)
  local nm0 = KC.PST.sm_names()
  if type(nm0) == "string" and nm0:sub(1, 9) == "kmm_test_" then
    wrote[#wrote + 1] = "last skipped (test save)"
  else
    local okl, fl = pcall(io.open, KC.PST.DIR .. "last.kmmstate", "w")
    if okl and fl then pcall(function() fl:write(str) end); fl:close(); wrote[#wrote + 1] = "last" end
  end
  KC.log(string.format("state saved: %d bytes in %s parts, tag %s, files=[%s]", #str, ok and tostring(np) or "no", tok, table.concat(wrote, ", ")))
  local nm, cg = KC.PST.sm_names()
  KC.guard_log(string.format("state saved %s parts tag=%s name=%s currentGame=%s bytes=%d files=[%s]", ok and tostring(np) or "no", tok, nm, cg, #str, table.concat(wrote, ", ")))
  pcall(function() rawget(_G, "KMM_Gov").mod_report("save") end)   -- R1: the module summaries also at every save
end
function KC.PST.on_load(_, gameData)
  pcall(function() local GVb = rawget(_G, "KMM_Gov"); if GVb and GVb.quiet then GVb.quiet("save loaded") end; if GVb and GVb.world_loaded_by_event then GVb.world_loaded_by_event("conductor") end end)   -- LOAD GATE; the epoch path skips this world
  local v, how
  local sp, I, pwhy = KC.PST.parts_get(gameData)
  pcall(KC.PST.name_check, I)
  KC.PST.want_tok = I and I.tok ~= "" and I.tok or nil
  KC.PST.want_prefix = nil
  KC.PST.deser_err = nil
  local derr   -- "deserialize failed" is written only if the fallback paths also gave no state (adopt_last)
  if sp then
    v, derr = KC.deserialize(sp, true)
    how = string.format("index (%d parts)", I.n)
  end
  if not v then   -- a save before SAVE-PARTS: the whole key (read only if shorter than 4096 bytes)
    local s, h = KC.PST.sdata_get(gameData, KC.STATE_KEY)
    local e2
    if s then v, e2 = KC.deserialize(s, true); derr = derr or e2 end
    how = v and "whole key (" .. tostring(h) .. ")" or nil
    if not v and not KC.PST.want_tok and type(s) == "string" and #s > 0 then KC.PST.want_prefix = s end
    if not v then
      local diag = "parts: " .. tostring(pwhy) .. "; key: " .. tostring(h)
      for _, id in ipairs(KC.PST.save_ids()) do
        local fs = KC.read_file(KC.PST.DIR .. id .. ".kmmstate")
        local fv, e3
        if fs then fv, e3 = KC.deserialize(fs, true); derr = derr or e3 end
        if fv and KC.PST.want_tok and fv.tok ~= KC.PST.want_tok then
          KC.log("state file " .. id .. " belongs to another save (tag " .. tostring(fv.tok) .. "), skipped")
        elseif fv and not KC.PST.prefix_ok(fs) then
          KC.log("state file " .. id .. " does not match this save (prefix), skipped")
        elseif fv then
          v = fv
          how = "file:" .. id .. (KC.PST.want_tok and " (tag ok)" or KC.PST.want_prefix and " (prefix ok)" or " (file accepted without check)")
          break
        end
      end
      if not v then how = "none (" .. diag .. ")"; KC.PST.deser_err = derr end
    end
  end
  if v and v.version == KC.VERSION then KC.S = v; KC.ensure_slots(KC.S); KC.PST.ev = { S = v, t = os.time() }; pcall(function() KC.log(string.format("world state loaded via %s: %d events, %d treaties", how, #KC.S.events, KC.count(KC.S.treaties))) end)
  else KC.S = KC.fresh_state(); KC.PST.want_last = true; KC.log("no v1 state in this save — new world state; " .. tostring(how)) end
  local nm, cg = KC.PST.sm_names()
  KC.guard_log(string.format("loaded via %s tag=%s name=%s currentGame=%s%s", tostring(how), tostring(I and I.tok or "-"), nm, cg,
    (v and v.version == KC.VERSION) and "" or " (new world state)"))
end
end
if KC._BOOT then KC._BOOT() end
