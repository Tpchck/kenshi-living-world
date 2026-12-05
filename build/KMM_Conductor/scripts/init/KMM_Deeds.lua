-- KMM_Deeds - the world's deed bus (P6, 2026-11-15). The world reacts to DEEDS, not to dice rolls: the core itself calls
-- FactionRelations::affectRelations(self, otherFaction, eventType, multiplier) on every act (attack, victory, kill,
-- execution, help in battle, first aid, "carried to bed", capture), including the player's (CallbacksReference CR:65, verified in code).
-- Meaning of the arguments (by FactionEvent names, K/FactionRelations.h:39-56, verified in code; direction ? until a game log):
--   self.me - the faction whose attitude changes ("us" in ATTACKED_US...) = b; otherFaction - who did it = a.
-- The callback is frequent (a crowd fight), so it holds only a counter in the aggregate window: pair (a, b, tone) -> count, sum of multipliers,
-- the heaviest deed. Every flush_s seconds (a tick under KMM_Gov) the window is flushed into KMM_Conductor.emit as one event per pair:
--   { type = "deed", kind, tone = "harm"|"help", a, b, by_player, to_player, n, w, counts, aggressive, x, z, town_sid, town_name, text }
-- Does not duplicate the conductor: a plain player attack on a faction and a faction on the player already go as player_raid / attack_on_player
-- (hook Character::_NV_hitByMeleeAttack), so an "attacked" involving the player is not emitted; for NPCs an "attacked" without outcome is a minor
-- skirmish, also only a counter. One event per (a, b, kind) per game day; event ceilings per day separately for NPC and player.
-- Coordinates: the callback gives no positions; fighting happens only in a loaded zone, so the place = the player character's position at flush (?).
-- Y1 (2026-11-15) WITNESSES: a player deed (by_player) is marked witnessed=true/false by vanilla signals, not by our own variable:
--   1) callback BountyManager::notifyCrimeWitnessed(self, faction, againstWho, expiryTime, crimeType) (CallbacksReference, verified in code):
--      the core calls it when a crime was noticed; self.me is the criminal (field BountyManager.me, verified in code; that it is exactly the criminal - ?).
--      If self.me is a player character, we remember the time per faction "faction" ("to whom"). A player deed against b within the wit_s window - seen (src=crime).
--   2) no crime (a fight in the wasteland, help) - the awareness of the nearest live NPCs from the KMM_Gov snapshot:
--      Character.getSensoryData -> SensoryData.amIAwareOfThisGuy(player, wit_need_see) (SensoryData.h verified in code; meaning of the flag ?). Someone conscious
--      knows - seen (src=sense); nobody around or nobody knows - not seen. Survivors will tell, those killed to the last man will not.
--   Neither callback nor snapshot (or all calls failed) - witnessed=nil (as before Y1). A deed against the player (to_player) - witnessed=true (the NPCs did it
--   themselves). NPC <-> NPC - no field. An unseen deed also goes to the bus (Sync - a pair hint): subscribers filter.
--   An unseen deed without a signal that happened less than wit_hold_s ago waits one window (a witness may notice a bit later).
--   A separate dedup key (unseen, then seen the same day - two events). API: KMM_Deeds.crime_seen(fid, within_s).
-- State: S.ext.deeds (conductor save, days and dedup). Log: C:/KenshiModMap/logs/deeds.log. All under pcall;
-- a callback error disables only the callback, a tick error - the module until restart. Kenshi Lua 5.1; everything - fields of the table D.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Deeds] "
local D = { off = false, hook_off = false, crime_off = false, hooked = false, crime = {}, ncrime_log = 0, last = -1000, last_flush = -1000, nlog = 0,
            agg = {}, nagg = 0, hq = {}, hq_n = 0, hq_r = 0, vic = {}, nvic = 0, last_wake = -1000, sec = -1, sec_n = 0, seen_first = false,
            st = { calls = 0, kept = 0, dropped = 0, unknown = 0, same = 0, emitted = 0, dup = 0, capped = 0, minor = 0, foreign = 0, flushes = 0,
                   crimes = 0, crime_pl = 0, wit_yes = 0, wit_no = 0, wit_nil = 0, held = 0, sense_err = 0, unbacked = 0, by_record = 0, vic_mark = 0, vic_tell = 0, heat_sent = 0, heat_nolink = 0 } }

D.DEF = {
  enabled = true,
  tick_s = 2,            -- the tick checks whether it is time to flush
  flush_s = 10,          -- aggregate window, real seconds
  max_calls_s = 300,     -- callbacks per second above this - only the dropped counter
  max_keys = 64,         -- pairs in one window
  npc_day = 8,           -- NPC <-> NPC events per game day
  player_day = 16,       -- events involving the player per game day
  known_only = true,     -- the other side must be a faction of the conductor model (animals, small fry - skipped)
  town_r = 6000,         -- closer to a town - the event is tied to the town (town_sid/town_name for rumours)
  heat = true,           -- L18: witnessed crimes of the player go to KMM_Town.heat_crime (false: none sent)
  witness = true,        -- Y1: witnessed mark on player deeds (false - the field is not set, as before Y1)
  hit_s = 120,           -- a blow between the sides not earlier than the deed start minus this (otherwise no deed)
  late_s = { [5] = 600, [8] = 600, [9] = 600, [12] = 900 },   -- late events come long after the last blow: bled out, first aid, bed, caged
  rec_max = 6,           -- no hit: harm may be backed by the engine's own record on up to this many downed or dead of b
  rec_flush = 24,        -- and at most this many record reads in one flush over all pairs
  rec_r = 2500,          -- the named winner must be alive and this close to the victim (the field keeps the last winner for ever)
  wit_s = 30,            -- a player crime noticed by the core counts for a deed no longer than this, real seconds
  wit_pre_s = 5,         -- and not earlier than the deed start minus this
  wit_hold_s = 4,        -- a deed without a witness younger than this waits one window (the witness callback may come later)
  wit_r = 3000,          -- search radius for possible witnesses around the deed place
  wit_max = 8,           -- ask no more than this many NPCs (the nearest)
  wit_pcs = 3,           -- how many player characters to ask about
  vic_days = 1,          -- a downed victim who is up again within this many game days tells the deed once
  vic_cap = 12,          -- remembered victims at most (plain values: handle string, deed copy, day)
  vic_max = 6,           -- victims of one deed read per search
  vic_tick_s = 5,        -- real seconds between wake-up checks
  wit_need_see = true,   -- second argument of amIAwareOfThisGuy (sees or hears now)
  log_max = 800,
  log = KMM_ROOT("C:/KenshiModMap/logs/deeds.log"),
}
-- FactionEvent (K/FactionRelations.h:39-56, EnumsReference FactionRelations.FactionEvent): name, tone, weight, aggressive
D.KIND = {
  [0] = { "attacked", "harm", 1, false }, [1] = { "attacked", "harm", 1, true },
  [2] = { "defeated", "harm", 2, false }, [3] = { "defeated", "harm", 2, true },
  [4] = { "killed", "harm", 5 }, [5] = { "killed", "harm", 3 }, [6] = { "executed", "harm", 6 },
  [7] = { "aided", "help", 3 }, [8] = { "first_aid", "help", 1 }, [9] = { "bed", "help", 2 },
  [10] = { "defeated_enemy", "help", 3 }, [11] = { "killed_enemy", "help", 4 }, [12] = { "captured", "harm", 4 },
}
D.SEV = {}
for _, k in pairs(D.KIND) do D.SEV[k[1]] = math.max(D.SEV[k[1]] or 0, k[3]) end
D.CRIME = { [1] = "enslaving", [2] = "lockpicking", [3] = "stealing", [4] = "murder", [5] = "assault", [6] = "assault_vip",
            [7] = "slave_freeing", [8] = "smuggling", [9] = "terrorism", [10] = "looting", [11] = "trespassing", [12] = "escape_prison",
            [13] = "fencing", [14] = "farm_eating", [15] = "kidnapping", [16] = "uniform_theft" }   -- CrimeEnum (EnumsReference)
D.TEXT = {
  attacked = "%s attacked %s", defeated = "%s beat down fighters of %s", killed = "%s killed people of %s",
  executed = "%s executed a prisoner of %s", captured = "%s took people of %s prisoner",
  aided = "%s fought beside %s", first_aid = "%s patched up the wounded of %s", bed = "%s carried the wounded of %s to safety",
  defeated_enemy = "%s beat down the enemies of %s", killed_enemy = "%s killed the enemies of %s",
}

function D.log(msg)
  if D.nlog >= D.DEF.log_max then return end
  D.nlog = D.nlog + 1
  local ok, f = pcall(io.open, D.DEF.log, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", tostring(msg), "\n"); f:close() end
  pcall(function() if KenshiLua and KenshiLua.log then KenshiLua.log(TAG .. tostring(msg)) end end)
end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_Deeds.<mechanic>): pause 1/5/30 min and retry instead of "until restart".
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
function D.fail(where, err)
  local p = down(D, "off", "KMM_Deeds.module", err)
  D.log((p and ("failed, retry in " .. p .. " s") or "disabled until restart") .. " in " .. where .. ": " .. tostring(err))
end
function D.cfg()
  local c = D.DEF
  local ok, p = pcall(function() return KMM_Conductor.cfg().params.deeds end)
  if ok and type(p) == "table" then
    c = {}
    for k, v in pairs(D.DEF) do c[k] = v end
    for k, v in pairs(p) do c[k] = v end
  end
  return c
end
function D.fid(f)   -- Faction -> stringID, name (as in the conductor: getData() or the data field)
  if not f then return nil end
  local gd = f:getData() or f.data
  if not gd then return nil end
  return gd.stringID, gd.name
end
function D.fid_me(rels) return D.fid(rels and rels.me) end

-- core callback: counter only ----------------------------------------------------------------------------------------------
function D.on_rel(rels, other, et, mult)
  if D.off or D.hook_off then return end
  local st, c = D.st, D.C or D.DEF
  local BR = rawget(_G, "KMM_Bridge")   -- T-010 (7): Bridge ripple makes its own affectRelations calls in the player's name: not a deed of the player
  local okbr, brb = pcall(function() return type(BR) == "table" and BR.busy and BR.busy() end)
  if okbr and brb == true then
    st.bridge = (st.bridge or 0) + 1
    if st.bridge == 1 then D.log("bridge ripple calls are not deeds: skipped while KMM_Bridge.busy (counted in stats.bridge)") end
    return
  end
  st.calls = st.calls + 1
  local now = os.clock()
  local s = math.floor(now)
  if s ~= D.sec then D.sec, D.sec_n = s, 0 end
  D.sec_n = D.sec_n + 1
  if D.sec_n > c.max_calls_s then st.dropped = st.dropped + 1; return end
  local k = D.KIND[tonumber(et) or -1]
  if not k then st.unknown = st.unknown + 1; return end
  local okb, b, bn = pcall(D.fid_me, rels)
  local oka, a, an = pcall(D.fid, other)
  if not (okb and oka and a and b) then st.unknown = st.unknown + 1; return end
  if a == b then st.same = st.same + 1; return end
  if not D.seen_first then
    D.seen_first = true
    D.log(string.format("first callback: event %s (%s) %s > %s mult %s", tostring(et), k[1], tostring(a), tostring(b), tostring(mult)))
  end
  local key = a .. "|" .. b .. "|" .. k[2]
  local r = D.agg[key]
  if not r then
    if D.nagg >= c.max_keys then st.dropped = st.dropped + 1; return end
    r = { a = a, b = b, an = an, bn = bn, tone = k[2], n = 0, w = 0, c = {}, t0 = now }
    D.agg[key] = r; D.nagg = D.nagg + 1
  end
  r.n = r.n + 1
  r.t1 = now
  local lw = (c.late_s or D.DEF.late_s)[tonumber(et)]
  if lw and lw > (r.late or 0) then r.late = lw end
  r.w = r.w + math.abs(tonumber(mult) or 1)
  r.c[k[1]] = (r.c[k[1]] or 0) + 1
  if not r.top or k[3] > D.SEV[r.top] then r.top = k[1] end
  if k[4] then r.aggr = true end
  st.kept = st.kept + 1
end

-- Y1: core witness callback - only a time mark ------------------------------------------------------------------------
function D.on_crime(bm, fac, who, expiry, crime)
  if D.off or D.crime_off then return end
  local st = D.st
  st.crimes = st.crimes + 1
  local okp, isp = pcall(function() local me = bm and bm.me; return me and me:isPlayerCharacter() end)
  if not (okp and isp) then return end   -- other people's crimes - counter only
  local okf, sid = pcall(D.fid, fac)
  sid = (okf and sid) or "?"
  local e = D.crime[sid]
  if not e then e = {}; D.crime[sid] = e end
  e.t, e.c = os.clock(), tonumber(crime) or -1
  st.crime_pl = st.crime_pl + 1
  local nm = D.CRIME[e.c]   -- L18: plain name into a ring slot; the main-thread tick sends it to Town (this handler only queues)
  if nm then local n = D.hq_n + 1; D.hq[n % 16 + 1] = nm; D.hq_n = n end
  if D.ncrime_log < 40 then
    D.ncrime_log = D.ncrime_log + 1
    D.log(string.format("crime seen: %s (%s) against %s expiry %s", tostring(crime), D.CRIME[e.c] or "?", sid, tostring(expiry)))
  end
end
function D.heat_drain(c)   -- main thread: queued crime names -> Town (the single writer of heat)
  local n = D.hq_n
  if D.hq_r >= n then return end
  local from = math.max(D.hq_r, n - 16)
  D.hq_r = n
  if c.heat == false then return end
  local T = rawget(_G, "KMM_Town")
  if not (type(T) == "table" and type(T.heat_crime) == "function") then D.st.heat_nolink = D.st.heat_nolink + 1; return end
  for i = from + 1, n do
    local nm = D.hq[i % 16 + 1]
    if nm and pcall(T.heat_crime, nm) then D.st.heat_sent = D.st.heat_sent + 1 end
  end
end
function D.crime_for(fid, since, now, c)   -- a player crime against fid noticed by the core (or the faction was not read) in the window
  for _, k in ipairs({ fid or "?", "?" }) do
    local e = D.crime[k]
    if e and e.t >= since and now - e.t <= c.wit_s then return e end
  end
end
function D.sense(c, pf, px, pz, r0)   -- true/false: someone alive nearby is aware of the player; nil - nothing to check with
  if not px then return nil end
  local G = rawget(_G, "KMM_Gov")
  local okS, snap = pcall(function() return G and G.snapshot and G.snapshot(5) end)
  if not (okS and type(snap) == "table" and snap.list) then return nil end
  local pcs = {}
  pcall(function()
    for _, ch in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if #pcs >= c.wit_pcs then break end
      local okd, dead = pcall(function() return ch:isDead() end)
      if okd and not dead then pcs[#pcs + 1] = ch end
    end
  end)
  if #pcs == 0 then return nil end
  local cand, r2, vict = {}, c.wit_r * c.wit_r, {}
  for _, r in ipairs(snap.list) do
    if r.fid ~= pf and not r.dead and r.x then
      local d2 = (r.x - px) ^ 2 + (r.z - pz) ^ 2
      if d2 < r2 then
        local isv = false   -- a downed man of the victim side is the one it happened to, not a witness: no slot for him
        if r0 and r.fid == r0.b then local okd, dn = pcall(function() return r.down end); isv = okd and dn and true or false end
        if isv then
          if #vict < (c.vic_max or D.DEF.vic_max) then vict[#vict + 1] = r end
        else cand[#cand + 1] = { d2, r.ch } end
      end
    end
  end
  if #cand == 0 then D.mark_victims(c, r0, vict, pf); return false, 0, 0 end
  table.sort(cand, function(u, v) return u[1] < v[1] end)
  local asked, errs, need = 0, 0, c.wit_need_see ~= false
  for i = 1, math.min(#cand, c.wit_max) do
    local ch = cand[i][2]
    local ok, aw = pcall(function()
      if ch:isDead() or ch:isDown() then return nil end
      local sd = ch:getSensoryData()
      for _, pc in ipairs(pcs) do if sd:amIAwareOfThisGuy(pc, need) then return true end end
      return false
    end)
    if not ok then errs = errs + 1
    elseif aw ~= nil then
      asked = asked + 1
      if aw then return true, asked, #cand end
    end
  end
  D.st.sense_err = D.st.sense_err + errs
  if asked == 0 and errs > 0 then return nil end   -- no call passed: no signal
  D.mark_victims(c, r0, vict, pf)
  return false, asked, #cand
end
-- An unseen deed of the player: downed victims whose engine record names the player's side were hit on their feet (they faced
-- the doer). Each is remembered by handle string with a plain copy of the deed; D.wake lets him tell it once when he is up.
function D.mark_victims(c, r, vict, pf)
  local G = rawget(_G, "KMM_Gov")
  if not (r and #vict > 0 and type(G) == "table" and G.probe_call) then return end
  local Cn = rawget(_G, "KMM_Conductor")
  local okd, day = pcall(D.day, Cn)
  if not okd then return end
  for _, m in ipairs(vict) do
    if D.nvic >= (c.vic_cap or D.DEF.vic_cap) or (D.rec_left or 0) <= 0 then return end
    D.rec_left = D.rec_left - 1
    local ran, ok, fid = D.defeater(G, m, c.rec_r or D.DEF.rec_r)
    if ran ~= true then return end
    if ok == true and fid == pf then
      local okh, h = pcall(function() return m.h end)
      if okh and type(h) == "string" and not D.vic[h] then
        local cc = {}
        for k, v in pairs(r.c) do cc[k] = v end
        D.vic[h] = { day = day, fid = r.b, r = { a = r.a, b = r.b, an = r.an, bn = r.bn, tone = r.tone, top = r.top, n = r.n, w = r.w, c = cc, aggr = r.aggr } }
        D.nvic = D.nvic + 1
        D.st.vic_mark = D.st.vic_mark + 1
      end
    end
  end
end
-- A remembered victim who is up again (alive, not down) within vic_days tells the deed: it goes back into the window as a seen
-- deed (src=victim) and the flush emits it like any other.
function D.wake(c)
  if D.nvic == 0 then return end
  local G = rawget(_G, "KMM_Gov")
  local Cn = rawget(_G, "KMM_Conductor")
  local okd, day = pcall(D.day, Cn)
  if not okd then return end
  for h, v in pairs(D.vic) do
    if day - v.day > (c.vic_days or D.DEF.vic_days) then D.vic[h] = nil; D.nvic = D.nvic - 1 end
  end
  if D.nvic == 0 then return end
  local okS, snap = pcall(function() return G and G.snapshot and G.snapshot(5) end)
  if not (okS and type(snap) == "table" and snap.list) then return end
  local fids = {}
  for _, v in pairs(D.vic) do fids[v.fid] = true end
  for _, m in ipairs(snap.list) do
    if m.fid and fids[m.fid] then
      local ok1, up = pcall(function() return not m.dead and not m.down end)
      if ok1 and up then
        local okh, h = pcall(function() return m.h end)
        local v = okh and type(h) == "string" and D.vic[h]
        if v then
          D.vic[h] = nil; D.nvic = D.nvic - 1
          local r = v.r
          local key = r.a .. "|" .. r.b .. "|" .. r.tone .. "|victim"
          if not D.agg[key] and D.nagg < (c.max_keys or D.DEF.max_keys) then
            local now = os.clock()
            r.t0, r.t1, r.told = now, now, true
            D.agg[key] = r; D.nagg = D.nagg + 1
            D.st.vic_tell = D.st.vic_tell + 1
            D.log(string.format("victim teller: %s %s>%s is up again and tells it (stats.vic_tell)", tostring(r.top), r.a, r.b))
          end
        end
      end
    end
  end
end
function D.witness(c, r, pf, px, pz, now)   -- -> witnessed (true/false/nil), source, crime record
  local e = D.crime_for(r.b, (r.t0 or now) - c.wit_pre_s, now, c)
  if e then return true, "crime", e end
  local w, asked, nc = D.sense(c, pf, px, pz, r)
  if w == nil then return nil, "nosignal" end
  return w, (w and "sense" or "none") .. " " .. tostring(asked) .. "/" .. tostring(nc)
end

-- flush of the window into the bus --------------------------------------------------------------------------------------------------------
function D.state(S)
  S.ext = S.ext or {}
  local X = S.ext.deeds
  if type(X) ~= "table" then X = { v = 1, day = -1, seen = {}, npc = 0, pl = 0, tot = 0 }; S.ext.deeds = X end
  return X
end
function D.day(C)
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d end
  local okc, cd = pcall(C.day)
  return okc and tonumber(cd) or 0
end
function D.player_pos()
  local ok, x, z = pcall(function()
    for _, ch in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local p = ch:getPosition()
      if p then return p.x, p.z end
    end
  end)
  if ok then return x, z end
end
function D.town_near(CFG, x, z, r)
  if not (x and CFG and CFG.town_info) then return nil end
  local best, bd = nil, r * r
  for sid, t in pairs(CFG.town_info) do
    if t.x then
      local d = (t.x - x) ^ 2 + (t.z - z) ^ 2
      if d < bd or (d == bd and best and sid < best) then best, bd = sid, d end
    end
  end
  return best, best and (CFG.town_info[best].name or best)
end
function D.in_walls(r, day, px, pz, player)   -- T-007: a deed inside walls -> town name. A player deed - by the player's position; an NPC pair - a fight of this
  local ok, t = pcall(function()                -- pair inside walls on the same day and not farther than 60 s from the deed window (see KC.PST.brawl)
    local KC = rawget(_G, "KMM_C_INT")
    if not (KC and KC.PST) then return nil end
    if player then return px and KC.PST.in_walls(px, pz, px, pz) or nil end
    local lo, hi = r.a, r.b
    if lo > hi then lo, hi = hi, lo end
    local w = KC.PST.walls and KC.PST.walls[lo .. "|" .. hi]
    if w and w.day == day and math.abs((r.t1 or w.t) - w.t) <= 60 then return w.town end
    return nil
  end)
  return ok and t or nil
end
-- The affectRelations callback comes from both overloads (CallbacksReference, KenshiLua 0.3.12-alpha): in the "sum" one the third
-- argument is points (dialogue, reward), not a FactionEvent. Fractional, negative and >12 are cut off by D.KIND; an integer 0..12 cannot be told
-- apart by the arguments themselves. So a deed is taken only with independent evidence - a melee blow (KMM_Conductor_Runtime,
-- KC.hits) not earlier than since: harm - between a and b; help - a hit himself or b's people were hit. No evidence - no deed.
function D.fought(a, b, since)   -- there was a blow a -> b (nil for a or b - either side) not earlier than since (os.clock)
  local KC = rawget(_G, "KMM_C_INT")
  local t = KC and KC.hits and KC.hits[(a or "") .. ">" .. (b or "")]
  return t ~= nil and t >= since
end
-- Defeat, kill, execution and capture also carry the engine's own record on the victim: Character.lastGuyWhoDefeatedMe
-- (proven in game by the knockout hold lines). A downed or dead member of b beaten by a member of a backs the deed even
-- without a melee blow in the window (crossbows, turrets, a capture long after the fight). First reads under a crash lock.
function D.defeater(G, m, wr)   -- -> ran, ok, faction of the living winner named on the downed m (nil: none, gone or far)
  return G.probe_call("deed_defeater", function()
    return pcall(function()
      local hd = m.ch.lastGuyWhoDefeatedMe
      local w = hd and hd:getCharacter()
      if not w or w:isDead() then return nil end   -- a stale record: the winner is gone
      local p = w:getPosition()
      if not (p and m.x) or (p.x - m.x) ^ 2 + (p.z - m.z) ^ 2 > wr * wr then return nil end   -- or far away
      return (D.fid(w:getFaction()))
    end)
  end)
end
D.RECORD = { defeated = true, killed = true, executed = true, captured = true }
function D.by_record(r, c)
  local G = rawget(_G, "KMM_Gov")
  if not (D.RECORD[r.top] and type(G) == "table" and G.probe_call and G.snapshot) then return false end
  local okS, snap = pcall(G.snapshot, 5)
  if not (okS and type(snap) == "table" and snap.list) then return false end
  local left = c.rec_max or D.DEF.rec_max
  local wr = c.rec_r or D.DEF.rec_r
  for _, m in ipairs(snap.list) do
    if left <= 0 or (D.rec_left or 0) <= 0 then break end
    if m.fid == r.b and m.ch then
      local okd, down = pcall(function() return m.dead or m.down end)   -- the snapshot's own cached "is down"
      if okd and down then
        left, D.rec_left = left - 1, D.rec_left - 1
        local ran, ok, fid = D.defeater(G, m, wr)
        if ran == true and ok == true and fid == r.a then
          if not D.rec_said then
            D.rec_said = true
            D.log(string.format("backed by engine record: %s %s>%s (stats.by_record)", tostring(r.top), r.a, r.b))
          end
          return true
        end
        if ran ~= true then return false end   -- the lock is on: no more reads
      end
    end
  end
  return false
end
function D.backed(r, c)
  local since = r.t0 - math.max(c.hit_s, r.late or 0)
  if r.tone == "help" then return D.fought(r.a, nil, r.t0 - c.hit_s) or D.fought(nil, r.b, since) end
  if D.fought(r.a, r.b, since) or D.fought(r.b, r.a, since) then return true end
  if D.by_record(r, c) then D.st.by_record = D.st.by_record + 1; return true end
  return false
end
-- a new load-gate epoch: the window and the blow records belong to the world before the load
function D.new_world()
  local G = rawget(_G, "KMM_Gov")
  local ok, ep = pcall(function() return G and G.epoch and G.epoch() end)
  if not (ok and ep) then return false end
  local changed = D.ep ~= nil and ep ~= D.ep
  D.ep = ep
  if changed then
    D.agg, D.nagg = {}, 0
    D.vic, D.nvic = {}, 0
    D.crime = {}
    D.hq_r = D.hq_n   -- queued crimes of the old world heat nothing
    local KC = rawget(_G, "KMM_C_INT")
    if KC and KC.hits then KC.hits = {} end
  end
  return changed
end
function D.flush(C, S, c)
  D.new_world()
  if D.nagg == 0 then return end
  D.rec_left = c.rec_flush or D.DEF.rec_flush
  local agg = D.agg
  D.agg, D.nagg = {}, 0
  D.st.flushes = D.st.flushes + 1
  local X = D.state(S)
  local day = math.floor(D.day(C))
  if X.day ~= day then X.day, X.seen, X.npc, X.pl = day, {}, 0, 0 end
  local CFG = C.cfg()
  local pf, known = CFG.player_faction, CFG.factions or {}
  local keys = {}
  for k in pairs(agg) do keys[#keys + 1] = k end
  table.sort(keys)   -- determinism (test, per-day ceilings)
  local px, pz
  local now = os.clock()
  for sid, e in pairs(D.crime) do if now - e.t > 2 * c.wit_s then D.crime[sid] = nil end end
  for _, key in ipairs(keys) do
    local r = agg[key]
    local bp, tp = r.a == pf, r.b == pf
    local player = bp or tp
    local wit, wsrc, wcr
    local backed = r.told or D.backed(r, c)
    if r.told then
      wit, wsrc = true, "victim"
    elseif backed and bp and c.witness ~= false and r.top ~= "attacked" and not (c.known_only and not known[r.b]) then
      if not px then px, pz = D.player_pos() end
      wit, wsrc, wcr = D.witness(c, r, pf, px, pz, now)
    elseif tp and c.witness ~= false then
      wit, wsrc = true, "to_player"
    end
    if not backed then
      D.st.unbacked = D.st.unbacked + 1
      if D.st.unbacked == 1 then D.log(string.format("no hit or engine record between the sides: %s %s>%s dropped (amount overload; stats.unbacked)", r.top, r.a, r.b)) end
    elseif wit == false and not r.held and now - (r.t1 or now) < c.wit_hold_s and D.nagg < c.max_keys then
      r.held = true   -- a witness may notice a bit later: one waiting window, ceilings and dedup are untouched
      D.agg[key] = r; D.nagg = D.nagg + 1
      D.st.held = D.st.held + 1
    elseif r.top == "attacked" then
      D.st.minor = D.st.minor + 1   -- player: already player_raid / attack_on_player; NPC: a skirmish without outcome
    elseif c.known_only and not ((bp or known[r.a]) and (tp or known[r.b])) then
      D.st.foreign = D.st.foreign + 1
    else
      local dk = r.a .. "|" .. r.b .. "|" .. r.top .. (wit == false and "|unseen" or "")
      if X.seen[dk] then
        D.st.dup = D.st.dup + 1
      elseif (player and X.pl >= c.player_day) or (not player and X.npc >= c.npc_day) then
        D.st.capped = D.st.capped + 1
      else
        X.seen[dk] = true
        if player then X.pl = X.pl + 1 else X.npc = X.npc + 1 end
        X.tot = (X.tot or 0) + 1
        if not px then px, pz = D.player_pos() end
        local tsid, tname = D.town_near(CFG, px, pz, c.town_r)
        local function nm(fid, en)
          if fid == pf then return "the Nameless" end
          local okn, n = pcall(C.name_known or C.name, fid)   -- no raw sid in a text
          if okn and n and n ~= fid then return n end
          return (en and en ~= "") and en or "a band"
        end
        local an, bn = nm(r.a, r.an), nm(r.b, r.bn)
        local text = string.format(D.TEXT[r.top] or "%s and %s clashed", an, bn)
        text = text:sub(1, 1):upper() .. text:sub(2) .. (tname and (" near " .. tname) or "") .. "."
        local cs = {}
        for kk, v in pairs(r.c) do cs[#cs + 1] = kk .. ":" .. v end
        table.sort(cs)
        local ev = { type = "deed", kind = r.top, tone = r.tone, a = r.a, b = r.b, by_player = bp or nil, to_player = tp or nil,
                     n = r.n, w = math.floor(r.w * 100 + 0.5) / 100, counts = table.concat(cs, " "), aggressive = r.aggr,
                     x = px, z = pz, town_sid = tsid, town_name = tname, text = text,
                     witnessed = wit, witness_src = wsrc and wsrc:match("^%S+") or nil, crime = wcr and D.CRIME[wcr.c] or nil }
        local oke, ee = pcall(C.emit, ev)
        if oke then
          D.st.emitted = D.st.emitted + 1
          local inw = D.in_walls(r, day, px, pz, player)
          D.log(string.format("deed: %s %s %s>%s n=%d %s%s", r.top, bp and "by_player" or (tp and "to_player" or "npc"), r.a, r.b, r.n, text,
            inw and (" in_town " .. inw) or ""))
          if bp then
            local sk = wit == true and "wit_yes" or (wit == false and "wit_no" or "wit_nil")
            D.st[sk] = D.st[sk] + 1
            D.log(string.format("witness: %s %s>%s %s src=%s%s", r.top, r.a, r.b, wit == true and "seen" or (wit == false and "unseen" or "unknown"),
                                tostring(wsrc), wcr and (" crime=" .. (D.CRIME[wcr.c] or tostring(wcr.c))) or ""))
          end
        else
          D.log("emit failed: " .. tostring(ee))
        end
      end
    end
  end
end

-- registration and tick ---------------------------------------------------------------------------------------------------------
local function guarded(name, fn, flag)   -- a core callback failure disables only it (flag D[flag]); a tick failure - the whole module
  return function(...)
    if live(D, "off") then return end
    if flag and live(D, flag) then return end
    local ok, err = pcall(fn, ...)
    if not ok then
      if not flag then D.fail(name, err)
      else D.log("hook " .. name .. " " .. why_p(down(D, flag, "KMM_Deeds." .. name, err)) .. ": " .. tostring(err)) end
    elseif flag then h_ok("KMM_Deeds." .. name)
    elseif not D.off then h_ok("KMM_Deeds.module") end
  end
end
-- T-001 H (23.11): core callbacks are registered at file load (bottom of the file), not from the first tick: under runtime_off the tick does not
-- run, and the deed bus was silent; the first tick stays as a fallback. While the module is off (KMM_Gov.off("deeds")) or a load is going on
-- (busy), handlers return at once - the window does not pile up.
local function quiet()   -- no KMM_Gov (the load gate and the switch are not visible) - stay silent
  local GVb = rawget(_G, "KMM_Gov")
  if type(GVb) ~= "table" then return true end
  return (GVb.busy and GVb.busy()) or (GVb.off and GVb.off("deeds")) or false
end
-- Both hooks below are registered with { workerThread = true } (the engine raises them on a game worker thread). Their handlers only
-- read the arguments and write plain values into D's own tables and the log (no game state is changed). w_* count every call that
-- reached Lua, from either thread; the first one of each is logged.
function D.wcount(k)
  local st = D.st
  st[k] = (st[k] or 0) + 1
  if st[k] == 1 then D.log("hook call reached Lua: " .. k .. " (registered with workerThread)") end
end
function D.hooks()
  if D.hooked or not (Events and Events.on) then return end
  D.hooked = true
  local ok, err = pcall(function()
    Events.on("FactionRelations::affectRelations", guarded("affectRelations", function(rels, other, et, mult) D.wcount("w_rel"); if quiet() then return end; D.on_rel(rels, other, et, mult) end, "hook_off"), { workerThread = true })
  end)
  D.log(ok and "affectRelations hook registered" or ("hook registration failed: " .. tostring(err)))
  local okw, errw = pcall(function()   -- Y1: crime witness (vanilla wanted mechanism)
    Events.on("BountyManager::notifyCrimeWitnessed", guarded("notifyCrimeWitnessed", function(bm, fac, who, exp, cr) D.wcount("w_crime"); if quiet() then return end; D.on_crime(bm, fac, who, exp, cr) end, "crime_off"), { workerThread = true })
  end)
  if not okw then forever(D, "crime_off", "KMM_Deeds.notifyCrimeWitnessed", "Events.on: " .. tostring(errw), "noapi") end
  D.log(okw and "witness: notifyCrimeWitnessed hook registered" or ("witness: hook registration failed: " .. tostring(errw)))
  local okt, errt = pcall(function()   -- L18: log-only sign that the engine tells of a theft (counter and the first-call line, nothing else)
    Events.on("Item::_NV_notifyTheftFrom", guarded("notifyTheftFrom", function() D.wcount("w_theft") end, "theft_off"), { workerThread = true })
  end)
  D.log(okt and "theft: Item::_NV_notifyTheftFrom sign registered (log only)" or ("theft: sign registration failed: " .. tostring(errt)))
end
function D.tick()
  if live(D, "off") then return end
  local c = D.cfg()
  D.C = c
  if c.enabled == false or os.clock() - D.last < c.tick_s then return end
  D.last = os.clock()
  if not D.hooked then D.hooks() end
  D.new_world()
  pcall(D.heat_drain, c)
  if D.nvic > 0 and os.clock() - D.last_wake >= (c.vic_tick_s or D.DEF.vic_tick_s) then
    D.last_wake = os.clock()
    local okw, ew = pcall(D.wake, c)
    if not okw then D.log("victim wake failed: " .. tostring(ew)) end
  end
  if os.clock() - D.last_flush < c.flush_s then return end
  D.last_flush = os.clock()
  local C = rawget(_G, "KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" then D.agg, D.nagg = {}, 0; return end   -- no world yet: do not pile up the window
  D.flush(C, S, c)
end
function D.gov_tick()
  local G = rawget(_G, "KMM_Gov")
  if G and G.run then return G.run("deeds", D.tick) end
  return D.tick()
end

KMM_Deeds = {
  stats = function()
    local o = {}
    for k, v in pairs(D.st) do o[k] = v end
    o.pending = D.nagg
    local C = rawget(_G, "KMM_Conductor")   -- the blow hook's queue counters (hit_calls, hit_queued, hit_drained, hit_dropped) ride on this line
    local ok, hs = pcall(function() return C and C.hit_stats and C.hit_stats() end)
    if ok and type(hs) == "table" then for k, v in pairs(hs) do o[k] = v end end
    return o
  end,
  disabled = function()
    if D.off then return { deeds = true } end
    local o = {}
    if D.hook_off then o.deeds_hook = true end
    if D.crime_off then o.deeds_witness = true end
    return o
  end,
  crime_seen = function(fid, within_s)   -- Y1: the core noticed a player crime against fid within within_s seconds -> crime name or nil
    local e = fid and D.crime[fid]
    if e and os.clock() - e.t <= (tonumber(within_s) or D.DEF.wit_s) then return D.CRIME[e.c] or tostring(e.c) end
  end,
  fought = function(a, b, since) return D.fought(a, b, since) end,   -- for kmm_bridge (another mod)
  today = function() local C = rawget(_G, "KMM_Conductor"); local S = C and C.state and C.state(); return S and D.state(S) end,
  on_rel = function(rels, other, et, mult) return D.on_rel(rels, other, et, mult) end,   -- offline test
  on_crime = function(bm, fac, who, exp, cr) return D.on_crime(bm, fac, who, exp, cr) end,   -- offline test
  _tick = function() D.last, D.last_flush = -1000, -1000; D.tick() end,
  _D = D,
}
if Events and Events.on then pcall(function() Events.on("GameWorld::charsUpdate", guarded("tick", function() D.gov_tick() end)) end) end
pcall(D.hooks)   -- T-001 H: affectRelations / notifyCrimeWitnessed at load

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Deeds ~= nil then rawset(_G, "KMM_Deeds", KMM_Deeds) end
