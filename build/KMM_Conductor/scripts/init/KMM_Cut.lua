-- KMM_Cut — ADR 0013 stage 5: NPCs cut organs and limbs from beaten NPCs, only for a reason, near the player's eyes.
-- Victim: an unconscious NPC person seen on his feet in a fight within up_s, beaten (lastGuyWhoDefeatedMe) by an NPC squad.
--   harvest: a poor bandit squad, bounty not worth carrying -> the cutter gets the engine's KILL_CAGE_OCCUPANT order (134, the act
--            the player's harvest menu gives); if the victim dies with the cutter beside him, one organ goes into the cutter's bag.
--   maim:    a hunter or slaver squad, victim far more skilled than the winner and bounty >= maim_min_bounty -> one leg, rarely the
--            weapon arm (MedicalSystem:amputate).
--   feast:   a cannibal, Fogmen or Fishmen squad (the cutting member is of an eating race, feast_races) -> one limb, sometimes.
--            Skin bandits and Cannibal Hunters stay out. Eaters never bandage (treat_classes: hunter, slaver only).
-- The player's verb (playtest word 29.11): the KMM_Native menu entries "Amputate <limb>" on a downed person (own, allied or foreign) queue
--   a request (limb, body position, orderer position); this module takes it (KMM_Native.limb_take), finds both characters, checks the
--   same rules (dismemberment option, blood, limb still original, a medic kit on the orderer), walks the orderer to the body when far and
--   makes the cut with the same amputate call as the NPC cuts. It also tells the plugin whether the entries may show (KMM_Native.limb_menu).
-- A hunter or slaver squad also treats its prize (a dead one pays half): after an amputation, and while a bountied prize bleeds
-- (lying or carried), a squadmate with a medic kit gets the engine's FIRST_AID_ORDER (25) on him.
-- Never: a player character, the player faction, anyone isWithThePlayer, uniques, traders, animals (the game's own way),
-- skeletons (no flesh), law enforcers as cutters. A read of these that fails excludes the character.
-- Once per victim (S.ext.cut.done and: only a victim with all four limbs original), squad cooldown, day cap (saved with the game).
-- Nothing of the engine is kept across ticks but hands (values) and strings; a new world or load-gate epoch drops them.
-- Every engine call new in game runs under the crash lock KMM_Gov.probe_call (one key each); debug.log: "probe <key>: ok|FAILED".
-- Params: rules/conductor_params.json params.cut over M.DEF. Switch: rules/features.json runtime_off "cut".
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua

local M = { P = nil, CFG = nil, S = nil, E = nil, nlog = 0, once = {}, off = false, last = nil,
            up = {}, fought = {}, done_mem = {}, retry = {}, kill = {}, walk = {}, treat = {}, pwalk = {}, popt = nil, kill_fail = 0, no_harvest = false,
            skips = {}, stats = { candidates = 0, harvest_order = 0, harvest = 0, amputate = 0, treat_order = 0, treat_ok = 0, player = 0 } }

M.DEF = {
  enabled = true,
  scan_s = 3, see_r = 6000,            -- only characters this close to a player character (what can be seen)
  fight_s = 90, up_s = 120,            -- squad fought within fight_s; the victim stood within up_s
  cand_max = 3, retry_s = 9, forget_s = 600,
  cut_r = 80, walk_r = 600, walk_s = 40,
  cooldown_h = 24, day_cap = 3, done_max = 150,
  -- harvest (death)
  harvest = true, chance_harvest = 0.25, harvest_max_bounty = 4000, poor_money = 1000,
  broker_r = 12000, broker_mult = 3, broker_log = 3,   -- a Flesh Broker town (params.cut.broker_towns, generated) is a buyer: the harvest chance rises up to x broker_mult at the town, to x1 at broker_r
  cats_items = { ["54546-Newwworld.mod"] = 1, ["54549-Newwworld.mod"] = 25 },   -- Pocket Change: Cats (value 1) and String of Cats (value 25) in the inventory count as money for the poor test
  kill_s = 60, credit_r = 200,
  kill_fail_max = 2,
  organs = { "10-HarvestOrgans.mod", "11-HarvestOrgans.mod", "12-HarvestOrgans.mod", "13-HarvestOrgans.mod" },
  -- maim (hunters, slavers)
  maim = true, chance_maim = 0.5, maim_min_bounty = 10000, maim_skill_gap = 20, arm_share = 0.15,
  -- feast (cannibals, skin bandits)
  feast = true, chance_feast = 0.2, feast_races = {   -- eaters of the living: Cannibal, Cannibal Skav; Fogmen (Deadhive Worker, Soldier, Prince); Fishmen (Fishman, Alpha, King)
    ["2603-gamedata.base"] = true, ["50523-rebirth.mod"] = true, ["42027-rebirth.mod"] = true, ["42031-rebirth.mod"] = true,
    ["18915-small_changes_otto.mod"] = true, ["55396-gamedata.base"] = true, ["1532523-rebirth.mod"] = true,
    ["1532524-rebirth.mod"] = true, ["1532526-Newwworld Plus.mod"] = true },
  settings_cfg = "C:/Program Files (x86)/Steam/steamapps/common/Kenshi/settings.cfg",
  blood_min = 0.8,                     -- amputation only above this share of the victim's full blood
  need_kit = { hunter = true, slaver = true },   -- these cut only with a medic kit at hand
  -- treatment of a prize
  treat = true, treat_classes = { hunter = true, slaver = true }, treat_min_bounty = 1000, treat_r = 600,
  treat_s = 180, treat_max_s = 900, treat_gap = 20, treat_orders = 4, treat_max = 4, bleed_eps = 0.0005,
  faction_class = { ["518-gamedata.base"] = "cannibal", ["1533721-Reactive World.mod"] = "cannibal",
                    ["18893-rebirth.mod"] = "cannibal", ["96359-rebirth.mod"] = "cannibal",
                    ["14508-gamedata.base"] = "hunter", ["54587-rebirth.mod"] = "slaver" },
  law_factions = { ["1083-gamedata.base"] = true, ["defaultEmpireFactionSID"] = true, ["11624-Dialogue (10).mod"] = true,
                   ["2607-gamedata.base"] = true, ["49356-rebirth.mod"] = true },
  -- player verb (menu entries of KMM_Native): the same option, blood and original-limb rules; a kit on the orderer
  player_cut = true, player_need_kit = true, player_body_tol = 6, player_orderer_tol = 250, player_walk_s = 60, player_opt_s = 20,
  say = true,
  log_max = 300,
}
M.SAY = {
  harvest = "Not worth hauling. Cut out what sells.",
  leg = "Too good to walk to the pay office on two legs. Take one.",
  arm = "That sword arm stays here.",
  feast = "Fresh meat. A piece for the road.",
  pkit = "I need a medical kit for that.",
  pblood = "He has lost too much blood for it.",
  pgone = "There is nothing left to take there.",
}
local TT_AID, TT_MOVE, TT_KILL = 25, 29, 134   -- TaskType FIRST_AID_ORDER, MOVE_CUS_ORDERED, KILL_CAGE_OCCUPANT
local ITEM_TYPE, FIRSTAID = 4, 1               -- itemType.ITEM, ItemFunction.ITEM_FIRSTAID
local LIMB_NAME = { [0] = "left arm", [1] = "right arm", [2] = "left leg", [3] = "right leg" }

local function cfg(k)
  local v = M.P and M.P[k]
  if v == nil then return M.DEF[k] end
  return v
end

local function dlog(msg)
  if M.nlog >= cfg("log_max") then return end
  M.nlog = M.nlog + 1
  local path = (M.CFG and M.CFG.params and M.CFG.params.guard and M.CFG.params.guard.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log")
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Cut] ", tostring(msg), "\n"); f:close() end
  if KenshiLua then pcall(function() KenshiLua.log("[KMM_Cut] " .. tostring(msg)) end) end
end

local function skip(why, who)   -- why a candidate was dropped: lines 1, 10, 100 per reason
  local n = (M.skips[why] or 0) + 1
  M.skips[why] = n; M.skip_last = why
  if n == 1 or n == 10 or n == 100 then dlog(string.format("skip: %s (%s) x%d", why, tostring(who), n)) end
end

local function gov()
  local g = rawget(_G, "KMM_Gov")
  if type(g) == "table" and type(g.probe_call) == "function" and type(g.snapshot) == "function" then return g end
end

local function ask(x, fn)   -- ok, value under the crash lock state/probe_<x>; the first success and failure are logged
  local g = gov()
  if not g then return false end
  local ok, v = g.probe_call(x, fn)
  if ok then
    if not M.once["ok" .. x] then M.once["ok" .. x] = true; dlog("probe " .. x .. ": ok") end
    return true, v
  end
  if not M.once["bad" .. x] then M.once["bad" .. x] = true; dlog("probe " .. x .. ": FAILED (" .. tostring(v) .. ")") end
  return false
end

local function init()
  if M.P then return true end
  local C = rawget(_G, "KMM_Conductor") or KMM_Conductor
  if not (C and C.cfg) then return false end
  local c = C.cfg()
  if not (c and c.params) then return false end
  M.CFG = c
  M.P = c.params.cut or {}
  dlog(string.format("loaded: enabled=%s harvest=%s maim=%s feast=%s treat=%s", tostring(cfg("enabled")), tostring(cfg("harvest")),
    tostring(cfg("maim")), tostring(cfg("feast")), tostring(cfg("treat"))))
  return true
end

local function key_of(ch)   -- hand:toString() (string handles in offline stubs)
  local h = ch:getHandle()
  if type(h) == "string" then return h end
  return h:toString()
end

local function rkey(r)
  local v = rawget(r, "hk")
  if v == nil then
    local ok, k = pcall(key_of, r.ch)
    v = (ok and type(k) == "string" and k ~= "") and k or false
    rawset(r, "hk", v)
  end
  return v
end

local function pos(ch)
  local p = ch:getPosition()
  return p.x or p[1], p.z or p[3]
end

local function dist(a, b)
  local ax, az = pos(a)
  local bx, bz = pos(b)
  return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2)
end

local function fid_of(ch)
  local f = ch:getFaction()
  local d = f and (f:getData() or f.data)
  return d and d.stringID
end

local function name_of(ch)
  local ok, n = pcall(function() return ch:getName() end)
  return ok and tostring(n) or "?"
end

-- engine reads ------------------------------------------------------------------------------------------------------------
local function victim_why(ch)   -- "ok" | why this one is never cut; nil = unreadable
  local ok, v = ask("cut_victim", function()
    if ch:isPlayerCharacter() or ch:isWithThePlayer() then return "player" end
    local fid = fid_of(ch)
    if fid == nil or fid == M.CFG.player_faction then return "player" end
    if ch:isUnique() then return "unique" end
    if ch:isAnimal() then return "animal" end
    if ch:isATrader() then return "trader" end
    local ap = ch:getPlatoon()
    if ap and ap:getIsTrader() then return "trader" end
    local race = ch:getRace()
    if not race or race.robot then return "robot" end
    return "ok"
  end)
  if not ok then return nil end
  if v ~= "ok" then return v end
  -- a squad on a contract job (hired, escorting) is somebody's: unreadable = excluded
  local okc, hired = ask("cut_contract", function()
    local ap = ch:getPlatoon()
    return (ap.me or ap):getBlackboard():hasContractJob() == true
  end)
  if not okc then return nil end
  return hired and "contract" or "ok"
end

local function cutter_why(ch, vfid)   -- "ok" | why this one does not cut or treat; nil = unreadable
  local ok, v = ask("cut_cutter", function()
    if ch:isPlayerCharacter() or ch:isWithThePlayer() then return "player" end
    local fid = fid_of(ch)
    if fid == nil or fid == M.CFG.player_faction then return "player" end
    if fid == vfid then return "own faction" end
    if cfg("law_factions")[fid] or ch:isLawEnforcement() then return "law" end
    if ch:isUnique() then return "unique" end
    if ch:isAnimal() then return "animal" end
    if ch:isATrader() then return "trader" end
    local ap = ch:getPlatoon()
    if ap and ap:getIsTrader() then return "trader" end
    local race = ch:getRace()
    if not race or race.robot then return "robot" end
    if ch:isDead() or ch:isDown() or ch:isUnconcious() then return "down" end
    if ch:isInCombatMode(true, true) then return "combat" end
    return "ok"
  end)
  if ok then return v end
end

local function lying(ch)   -- "ko" | "carried" | "caged" | "up" | "dead"; nil = unreadable
  local g = gov()
  local c
  if g and g.captive then c = g.captive(ch) end   -- R12: the one reader
  if not c then return nil end
  if c.dead then return "dead" end
  if c.carried then return "carried" end
  if c.carried == nil then return nil end   -- Cut acts on "ko": an unread flag is never "not held"
  local ok, awake = ask("cut_state", function() return not ch:isUnconcious() end)
  if not ok then return nil end
  if awake then return "up" end
  if c.caged == nil then return nil end
  return c.caged and "caged" or "ko"
end

local function winner_of(ch)   -- the engine's own "who beat me": character | nil (valid inside this tick only)
  local ok, w = ask("rout_defeater", function() local hd = ch.lastGuyWhoDefeatedMe; return hd and hd:getCharacter() or nil end)
  if ok then return w end
end

local function squad_of(w)   -- key, class
  local ok, ap = pcall(function() return w:getPlatoon() end)
  local me = ok and ap and (ap.me or ap)
  if not me then return nil end
  local okk, k = pcall(function() return me:getPlatoonStringID() end)
  if not (okk and type(k) == "string" and k ~= "") then return nil end
  local okt, tpl = ask("rout_template", function() local t = me.squadTemplate; return t and t.stringID end)
  local okp, pkg = ask("rout_pkg", function() return me:getBlackboard():getCurrentPackage().packageData.stringID end)
  local class
  local Sf = rawget(_G, "KMM_Self")
  if Sf and Sf.classify then
    local okc, c = pcall(Sf.classify, okt and tpl or nil, okp and pkg or nil)
    if okc then class = c end
  end
  if class == nil or class == "other" then
    local okf, fid = pcall(fid_of, w)
    class = (okf and fid and cfg("faction_class")[fid]) or "other"
  end
  return k, class
end

local function bounty_of(ch)
  local ok, v = ask("cut_bounty", function() return ch.crimes:getTotalBounty() end)
  if ok and type(v) == "number" then return v end
end

local function skill_of(ch)
  local ok, v = ask("cut_skill", function() return ch:getStats():getOverallSkillLevel_0_100() end)
  if ok and type(v) == "number" then return v end
end

local function money_of(w)   -- the squad's purse (Ownerships of the platoon)
  local ok, v = ask("cut_money", function() local ap = w:getPlatoon(); return (ap.me or ap):getOwnerships():getMoney() end)
  if ok and type(v) == "number" then return v end
end

local function cats_of(snap, wk)   -- cats worth of Cats items carried by the squad members (Inventory:getAllItems, getGameData().stringID, quantity: same reads as KMM_Self, Nemesis); nil = unreadable
  local items = cfg("cats_items")
  local total, read = 0, false
  for i, q in ipairs(snap and snap.by_pkey[wk] or {}) do
    if i > 12 then break end
    local ok, v = ask("cut_cats", function()
      local sum = 0
      for _, it in ipairs(q.ch:getInventory():getAllItems()) do
        local sid = it:getGameData().stringID
        local w = sid and items[sid]
        if w then sum = sum + w * (tonumber(it.quantity) or 1) end
      end
      return sum
    end)
    if ok and type(v) == "number" then total, read = total + v, true end
  end
  if read then return total end
end

local function dismember_never()   -- the player's own option: game object (getOptions, getOptionsHolder), else settings.cfg; unreadable -> treated as never
  local v, src
  -- getOptionsHolder first: it is the one that answers in game (30.11); getOptions is absent there and only a fallback
  for _, e in ipairs({ { "cut_option_b", "getOptionsHolder" }, { "cut_option_a", "getOptions" } }) do
    local ok, r = ask(e[1], function() local f = rawget(_G, e[2]); if type(f) ~= "function" then return nil end; return f().limbLossFrequency end)
    if ok and type(r) == "number" then v, src = r, e[2]; break end
  end
  if v == nil then
    local ok, r = pcall(function()
      local f = io.open(cfg("settings_cfg"), "r")
      if not f then return nil end
      local txt = f:read("*a"); f:close()
      return tonumber(txt:match("Dismemberment%s*=%s*(%-?%d+)"))
    end)
    if ok and type(r) == "number" then v, src = r, "settings.cfg" end
  end
  if not M.once.opt then
    M.once.opt = true
    dlog(v == nil and "dismemberment option unreadable: no amputation" or ("dismemberment option = " .. v .. " via " .. src .. (v == 0 and " (never): no amputation" or "")))
  end
  return v == nil or v == 0
end

local function limbs_whole(ch)   -- all four original (also the "once ever" that survives a reload); unreadable -> false
  local ok, v = ask("cut_limbs", function()
    local rl = ch:getMedical().robotLimbs
    if rl == nil then return true end
    for i = 0, 3 do
      local s = tonumber(rl:getState(i))
      if s == nil then error("limb state unreadable") end
      if s ~= 0 then return false end
    end
    return true
  end)
  return ok and v == true
end

local function medical(ch)   -- blood share, bleed rate, dying; nil = unreadable
  local ok, v = ask("cut_medical", function()
    local m = ch:getMedical()
    local max = m:getMaxBlood()
    if not (type(m.blood) == "number" and type(max) == "number" and max > 0) then error("no blood") end
    return { share = m.blood / max, blood = m.blood, bleed = tonumber(m.currentBleedRate) or 0,
             dying = m:isProbablyDying() or m:isInBloodlossTrauma() }
  end)
  if ok then return v end
end

local function has_kit(ch)
  local ok, v = ask("cut_medkit", function() return ch:getInventory():hasItemFunction(FIRSTAID) end)
  return ok and v == true
end

local function carrying(ch)
  local ok, v = ask("cut_carry", function() local h = ch:getCarryingObject(); return h ~= nil and h:isValid() == true end)
  return ok and v == true
end

local function say(ch, what)
  if cfg("say") then ask("cut_say", function() ch:say(M.SAY[what]) end) end
end

local function race_of(ch)   -- race stringID | nil
  local ok, v = ask("cut_race", function() return ch:getRace().data.stringID end)
  if ok and type(v) == "string" then return v end
end

local function feast_race(ch) local id = race_of(ch); return id ~= nil and cfg("feast_races")[id] == true end

-- the nearest member of squad wk that may act on the victim: record, distance; opt.kit: carries a medic kit; opt.free: carries nobody;
-- opt.feast: of a feasting race
local function nearest(snap, wk, vch, vfid, radius, opt)
  local best, bd
  for _, r in ipairs(snap.by_pkey[wk] or {}) do
    local okd, d = pcall(dist, r.ch, vch)
    if okd and d <= radius and (not bd or d < bd) and cutter_why(r.ch, vfid) == "ok"
       and (not opt.kit or has_kit(r.ch)) and (not opt.free or not carrying(r.ch)) and (not opt.feast or feast_race(r.ch)) then
      best, bd = r, d
    end
  end
  return best, bd
end

-- saved memory (travels with the game save through the conductor state) ----------------------------------------------------
local function store()
  local C = rawget(_G, "KMM_Conductor") or KMM_Conductor
  local ok, S = pcall(function() return C and C.state and C.state() end)
  if not (ok and type(S) == "table") then return nil end
  S.ext = S.ext or {}
  local O = S.ext.cut
  if type(O) ~= "table" then O = { v = 1 }; S.ext.cut = O end
  O.done = O.done or {}; O.sq = O.sq or {}; O.n = O.n or 0; O.day = O.day or -1
  return O, S
end

local function game_hours()
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if ok and type(h) == "number" then return h end
  local okd, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if okd and type(d) == "number" then return d * 24 end
end

local function caps_ok(O, wk, hours)
  local day = math.floor(hours / 24)
  if O.day ~= day then O.day, O.n = day, 0 end
  if O.n >= cfg("day_cap") then return false, "day cap" end
  local t = O.sq[wk]
  if t and hours >= t and hours - t < cfg("cooldown_h") then return false, "squad cooldown" end
  return true
end

local function spend(O, wk, vk, hours)   -- one act: day cap, squad cooldown, this victim never again
  O.n = O.n + 1
  O.sq[wk] = hours
  O.done[vk] = math.floor(hours / 24)
  for k, t in pairs(O.sq) do if hours - t >= cfg("cooldown_h") or hours < t then O.sq[k] = nil end end
  local n, old, od = 0, nil, nil
  for k, d in pairs(O.done) do n = n + 1; if not od or d < od then old, od = k, d end end
  if n > cfg("done_max") and old then O.done[old] = nil end
end

-- treatment of a prize ----------------------------------------------------------------------------------------------------
local function treat_add(vch, vk, vfid, wk, now, why, cut)
  if not cfg("treat") then return end
  local e = M.treat[vk]
  if e then if cut then e.cut, e.next, e.orders = true, now, 0 end return end
  local n = 0
  for _ in pairs(M.treat) do n = n + 1 end
  if n >= cfg("treat_max") and not cut then return end
  local okh, vh = pcall(function() return vch:getHandle() end)
  if not (okh and vh) then return end
  M.treat[vk] = { vh = vh, wk = wk, vfid = vfid, name = name_of(vch), t = now, till = now + cfg("treat_s"), next = now, orders = 0,
                  cut = cut or false }   -- ptr: hand
  dlog(string.format("treat watch: %s (%s) held by squad %s, %s", M.treat[vk].name, tostring(vfid), wk, why))
end

local function treat_one(vk, e, snap, now)
  local oke, vch = pcall(function() return e.vh:getCharacter() end)
  if not (oke and vch) then M.treat[vk] = nil; dlog("treat end: " .. e.name .. " gone"); return end
  local st = lying(vch)
  if st == "dead" then M.treat[vk] = nil; dlog(string.format("treat end: %s died after %d orders", e.name, e.orders)); return end
  if st == "up" then M.treat[vk] = nil; dlog(string.format("treat end: %s is conscious again after %d orders", e.name, e.orders)); return end   -- no orders on a waking enemy
  if victim_why(vch) ~= "ok" then M.treat[vk] = nil; return end
  local m = medical(vch)
  if not m then M.treat[vk] = nil; return end
  if st == "carried" then e.till = math.min(e.t + cfg("treat_max_s"), now + cfg("treat_s")) end
  local bleeding = m.bleed > cfg("bleed_eps")
  if e.orders > 0 and now - e.at >= 10 then
    if not e.checked then
      e.checked = true
      dlog(string.format("treat check: %s order %d, bleed %.4f -> %.4f, blood %.0f -> %.0f", e.name, e.orders, e.b0, m.bleed, e.bl0, m.blood))
    end
    if not bleeding then
      M.stats.treat_ok = M.stats.treat_ok + 1
      M.treat[vk] = nil
      dlog(string.format("treat ok: %s stopped bleeding after %d orders, blood %.0f", e.name, e.orders, m.blood))
      return
    end
  end
  if now > e.till then
    M.treat[vk] = nil
    dlog(string.format("treat end: %s after %.0f s, %d orders, bleed %.4f, blood %.0f", e.name, now - e.t, e.orders, m.bleed, m.blood))
    return
  end
  if now < e.next or not (bleeding or (e.cut and e.orders == 0)) then return end
  if e.orders >= cfg("treat_orders") then
    M.treat[vk] = nil
    dlog(string.format("treat no effect: %s still bleeds %.4f after %d orders, blood %.0f", e.name, m.bleed, e.orders, m.blood))
    return
  end
  e.next = now + cfg("treat_gap")
  local r = nearest(snap, e.wk, vch, e.vfid, cfg("treat_r"), { kit = true, free = true })
  if not r then skip("treat: no free medic with a kit", e.name); return end
  local ok = ask("cut_aid_order", function() r.ch:addOrder(nil, TT_AID, vch, false, true, vch:getPosition()) end)
  if not ok then return end
  e.orders, e.at, e.b0, e.bl0, e.checked = e.orders + 1, now, m.bleed, m.blood, false
  M.stats.treat_order = M.stats.treat_order + 1
  dlog(string.format("treat order %d: %s -> %s (%s), bleed %.4f, blood %.0f", e.orders, name_of(r.ch), e.name, st or "?", m.bleed, m.blood))
end

-- the harvest (kill order) ------------------------------------------------------------------------------------------------
local function cancel_order(cch)   -- a move order to where he stands replaces the kill order (move orders are proven in game)
  return ask("cut_move_order", function() cch:addOrder(nil, TT_MOVE, nil, false, true, cch:getPosition()) end)
end

local function kill_step(now)
  for vk, k in pairs(M.kill) do
    local ok, vch, cch = pcall(function() return k.vh:getCharacter(), k.ch_h:getCharacter() end)
    if not (ok and vch) then
      M.kill[vk] = nil
      dlog("harvest: " .. k.vname .. " gone, no organ")
    else
      local st = lying(vch)
      local okc, able = pcall(function() return cch and not (cch:isDead() or cch:isDown() or cch:isUnconcious()) end)
      able = okc and able and true or false
      if st == "dead" then
        M.kill[vk] = nil
        local okd, d = pcall(dist, cch, vch)
        if not (able and okd and d <= cfg("credit_r")) then
          dlog("harvest: " .. k.vname .. " died away from the cutter, no organ")
        else
          M.kill_fail = 0
          local list = cfg("organs")
          local sid = list[math.random(1, #list)]
          local okm, added = ask("cut_organ", function()
            local gw = getGameWorld()
            local gd = gw.gamedata:getData(sid, ITEM_TYPE)
            if not gd then error("no organ record " .. sid) end
            local item = gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
            if not item then error("createItem nil") end
            -- a full pack: the engine drops it at the cutter's feet, and destroys it if even that fails (no orphan item)
            return cch:getInventory():addItem(item, 1, true, true) == true
          end)
          if okm and added then
            M.stats.harvest = M.stats.harvest + 1
            dlog(string.format("harvest ok: %s died, organ %s to %s", k.vname, sid, k.cname))
          else
            dlog(string.format("harvest: %s died, organ %s not added (%s)", k.vname, sid, okm and "no room" or "call failed"))
          end
        end
      elseif st ~= "ko" or not able then
        M.kill[vk] = nil
        if able then cancel_order(cch) end
        dlog(string.format("harvest cancelled: %s is %s, cutter %s", k.vname, tostring(st), able and "stopped" or "not able"))
      elseif now > k.till or now < k.t then
        M.kill[vk] = nil
        cancel_order(cch)
        M.kill_fail = M.kill_fail + 1
        dlog(string.format("harvest no effect: %s alive %.0f s after the kill order to %s", k.vname, now - k.t, k.cname))
        if M.kill_fail >= cfg("kill_fail_max") then M.no_harvest = true; dlog("harvest off for this session: the kill order does nothing") end
      end
    end
  end
end

local function amputate_call(vch, limb)   -- the one amputate call (NPC cuts and the player's verb), under the crash lock cut_amputate
  return (ask("cut_amputate", function()
    local med = vch:getMedical()
    if not pcall(function() med:amputate(limb, true, { x = 0, y = 0, z = 0 }) end) then   -- a table is no Vector3: an engine one
      med:amputate(limb, true, vch:getMovementDirection())
    end
  end))
end

-- the act -----------------------------------------------------------------------------------------------------------------
-- p: { motive, vk, wk, vfid, class, bounty, limb }; vch / cch live in this tick only
local function act(p, vch, cch, O, hours, now)
  if p.motive == "harvest" then
    local okh, vh, ch_h = pcall(function() return vch:getHandle(), cch:getHandle() end)
    if not (okh and vh and ch_h) then return end
    local ok = ask("cut_kill_order", function() cch:addOrder(nil, TT_KILL, vch, false, true, vch:getPosition()) end)
    if not ok then M.no_harvest = true; dlog("harvest off for this session: the kill order call failed"); return end
    spend(O, p.wk, p.vk, hours)
    M.stats.harvest_order = M.stats.harvest_order + 1
    M.kill[p.vk] = { vh = vh, ch_h = ch_h, vname = name_of(vch), cname = name_of(cch), t = now, till = now + cfg("kill_s") }   -- ptr: hand
    dlog(string.format("harvest order: %s (%s squad %s) on %s (%s), bounty %d", name_of(cch), p.class, p.wk, name_of(vch), p.vfid, p.bounty))
    say(cch, "harvest")
    return
  end
  local m = medical(vch)
  if not m or m.dying or m.share < cfg("blood_min") then skip("amputate: blood too low", name_of(vch)); return end
  if not limbs_whole(vch) then skip("amputate: already short of a limb or unreadable", name_of(vch)); return end
  local limb, state = p.limb, nil
  say(cch, p.motive == "feast" and "feast" or (limb <= 1 and "arm" or "leg"))
  if not amputate_call(vch, limb) then return end
  spend(O, p.wk, p.vk, hours)
  pcall(function() state = tonumber(vch:getMedical().robotLimbs:getState(limb)) end)
  local after = medical(vch)
  M.stats.amputate = M.stats.amputate + 1
  dlog(string.format("amputate %s: %s took the %s of %s (%s), %s squad %s, bounty %d, blood %.0f -> %.0f, limb state %s",
    state == 1 and "ok" or "unconfirmed", name_of(cch), LIMB_NAME[limb], name_of(vch), p.vfid, p.class, p.wk, p.bounty, m.blood,
    after and after.blood or -1, tostring(state)))
  if cfg("treat_classes")[p.class] then treat_add(vch, p.vk, p.vfid, p.wk, now, "limb cut", true) end
end

local function walk_step(snap, O, hours, now)
  for vk, p in pairs(M.walk) do
    local ok, vch, cch = pcall(function() return p.vh:getCharacter(), p.ch_h:getCharacter() end)
    if not (ok and vch and cch) or now > p.till or now < p.t then
      M.walk[vk] = nil
      dlog("walk end: the cutter did not reach " .. p.vname)
    elseif lying(vch) ~= "ko" or victim_why(vch) ~= "ok" or cutter_why(cch, p.vfid) ~= "ok" then
      M.walk[vk] = nil
      dlog("walk end: " .. p.vname .. " or the cutter no longer fits")
    else
      local okd, d = pcall(dist, cch, vch)
      if okd and d <= cfg("cut_r") then
        M.walk[vk] = nil
        if caps_ok(O, p.wk, hours) and not (p.motive == "harvest" and next(M.kill) ~= nil) then act(p, vch, cch, O, hours, now) end
      end
    end
  end
end

-- one beaten NPC ------------------------------------------------------------------------------------------------------------
local function broker_k(vch)   -- harvest chance factor from the nearest broker town, town name; nil = no broker near or unreadable
  local list, info = cfg("broker_towns"), M.CFG and M.CFG.town_info
  if type(list) ~= "table" or type(info) ~= "table" then return nil end
  local okp, vx, vz = pcall(pos, vch)
  if not (okp and vx and vz) then return nil end
  local best, bt
  for _, sid in ipairs(list) do
    local i = info[sid]
    if i and i.x and i.z then
      local d = math.sqrt((i.x - vx) ^ 2 + (i.z - vz) ^ 2)
      if not best or d < best then best, bt = d, i.name or sid end
    end
  end
  local r = cfg("broker_r")
  if not best or best >= r then return nil end
  return 1 + (cfg("broker_mult") - 1) * (1 - best / r), bt
end

local function consider(r, vk, snap, O, hours, now)
  local vch = r.ch
  local function drop(why) M.done_mem[vk] = now; if why then skip(why, name_of(vch)) end end
  local vw = victim_why(vch)
  if vw == nil then return drop() end
  if vw ~= "ok" then return drop("victim " .. vw) end
  local st = lying(vch)
  if st ~= "ko" and st ~= "carried" then return end   -- not unconscious yet: look again
  local w = winner_of(vch)
  if not w then return end
  local okp, isp = pcall(function() return w:isPlayerCharacter() or w:isWithThePlayer() end)
  if not okp or isp then return drop("beaten by the player's side") end
  local vfid = r.fid
  local okf, wfid = pcall(fid_of, w)
  if not (vfid and okf and wfid) or wfid == vfid or wfid == M.CFG.player_faction then return drop("no foreign winner") end
  local ww = cutter_why(w, vfid)
  if ww ~= "ok" and ww ~= "down" and ww ~= "combat" then return drop("winner " .. tostring(ww)) end
  local wk, class = squad_of(w)
  if not wk or wk == r.pkey then return drop("no winner squad") end
  local deliver = cfg("treat_classes")[class]
  if class ~= "bandit" and class ~= "cannibal" and class ~= "hunter" and class ~= "slaver" then return drop("winner class " .. tostring(class)) end
  local bounty = bounty_of(vch)
  if not bounty then return drop() end
  if deliver and bounty >= cfg("treat_min_bounty") then treat_add(vch, vk, vfid, wk, now, "bounty " .. bounty, false) end
  if st == "carried" or O.done[vk] then return drop() end

  local motive
  if (class == "hunter" or class == "slaver") and cfg("maim") and bounty >= cfg("maim_min_bounty") then
    local sv, sw = skill_of(vch), skill_of(w)
    if sv and sw and sv - sw >= cfg("maim_skill_gap") then motive = "maim" end
  elseif class == "cannibal" and cfg("feast") then
    for _, q in ipairs(snap.by_pkey[wk] or {}) do   -- a Cannibal-race member must be in the squad (Fog raids, skin patrols, fishmen fall out)
      if feast_race(q.ch) then motive = "feast"; break end
    end
  elseif class == "bandit" and cfg("harvest") and not M.no_harvest and bounty <= cfg("harvest_max_bounty") then
    local money = money_of(w)
    if money and money < cfg("poor_money") then   -- Pocket Change purses are items, not money: a bandit carrying cats is not poor
      motive = "harvest"   -- the cats read waits until a free cutter is found (below): a look without a cutter reads no inventory
    end
  end
  if not motive then return drop("no motive (" .. class .. ")") end
  -- the winners are usually still fighting when a man falls: no free cutter (or medic kit) -> look again, no roll yet
  local cr, d = nearest(snap, wk, vch, vfid, cfg("walk_r"), { feast = motive == "feast" })
  if not cr then return skip(motive .. ": no free cutter near yet", name_of(vch)) end
  if motive == "harvest" then
    local cats = cats_of(snap, wk)
    if cats and (money_of(w) or 0) + cats >= cfg("poor_money") then M.stats.rich_cats = (M.stats.rich_cats or 0) + 1; return drop("no motive (" .. class .. ")") end
  end
  if motive ~= "harvest" and cfg("need_kit")[class] and not nearest(snap, wk, vch, vfid, cfg("treat_r"), { kit = true }) then
    return skip("amputate: no medic kit in the squad", name_of(vch))
  end
  M.stats.candidates = M.stats.candidates + 1
  M.done_mem[vk] = now   -- one roll for one defeat
  local chance = cfg("chance_" .. motive)
  if motive == "harvest" then
    local okb, k, town = pcall(broker_k, vch)
    if okb and k then
      chance = math.min(1, chance * k)
      M.stats.broker = (M.stats.broker or 0) + 1
      M.broker_n = M.broker_n or {}
      M.broker_n[town] = (M.broker_n[town] or 0) + 1
      if M.broker_n[town] <= cfg("broker_log") then dlog(string.format("cut: broker near %s motive x%.2f", tostring(town), k)) end
    end
  end
  if math.random() >= chance then return skip(motive .. ": chance", name_of(vch)) end
  local okc, why = caps_ok(O, wk, hours)
  if not okc then return skip(why, name_of(vch)) end
  for _, q in pairs(M.walk) do
    if q.wk == wk or (motive == "harvest" and q.motive == "harvest") then return skip("another cut under way", name_of(vch)) end
  end
  local limb
  if motive == "harvest" then
    if next(M.kill) ~= nil then return skip("harvest: one at a time", name_of(vch)) end
  else
    if dismember_never() then return skip("dismemberment off", name_of(vch)) end
    if not limbs_whole(vch) then return skip("amputate: already short of a limb or unreadable", name_of(vch)) end
    local m = medical(vch)
    if not m or m.dying or m.share < cfg("blood_min") then return skip("amputate: blood too low", name_of(vch)) end
    if motive == "feast" then limb = math.random(0, 3)
    elseif math.random() < cfg("arm_share") then limb = 1
    else limb = math.random(2, 3) end
  end
  local p = { motive = motive, vk = vk, wk = wk, vfid = vfid, class = class, bounty = bounty, limb = limb }
  if d <= cfg("cut_r") then return act(p, vch, cr.ch, O, hours, now) end
  local okh, vh, ch_h = pcall(function() return vch:getHandle(), cr.ch:getHandle() end)
  if not (okh and vh and ch_h) then return end
  if not ask("cut_walk_order", function() cr.ch:addOrder(nil, TT_MOVE, nil, false, true, vch:getPosition()) end) then return end
  p.vh, p.ch_h, p.vname, p.t, p.till = vh, ch_h, name_of(vch), now, now + cfg("walk_s")   -- ptr: hand
  M.walk[vk] = p
  dlog(string.format("walk: %s (%s squad %s) goes %.0f to %s for %s", name_of(cr.ch), class, wk, d, p.vname, motive))
end

-- scan ----------------------------------------------------------------------------------------------------------------------
-- the player's verb ---------------------------------------------------------------------------------------------------------
local function native()
  local n = rawget(_G, "KMM_Native")
  if type(n) == "table" and type(n.limb_take) == "function" and type(n.limb_menu) == "function" then return n end
end

local function limb_state(ch, limb)   -- 0 original, 1 stump, other = machine part; nil = unreadable
  local ok, v = ask("cut_limbs", function()
    local rl = ch:getMedical().robotLimbs
    if rl == nil then return 0 end
    local st = tonumber(rl:getState(limb))
    if st == nil then error("limb state unreadable") end
    return st
  end)
  if ok then return v end
end

local function downed_person(ch)   -- true | false, why; nil = unreadable
  local ok, v = ask("cut_pvictim", function()
    if ch:isDead() then return "dead" end
    if not ch:isUnconcious() then return "up" end
    if ch:isAnimal() then return "animal" end
    local race = ch:getRace()
    if not race or race.robot then return "robot" end
    return "ok"
  end)
  if not ok then return nil end
  return v == "ok", v
end

-- the player's own characters and the snapshot rows: the nearest to (x, z) within tol. skip: hand key to leave out; awake: only a
-- conscious one (the orderer)
local function find_near(snap, x, z, tol, own_only, skip, awake)
  local best, bd = nil, tol * tol
  local function try_one(ch, cx, cz)
    local d = (cx - x) ^ 2 + (cz - z) ^ 2
    if d > bd then return end
    if skip then
      local okk, k = pcall(key_of, ch)
      if not okk or k == skip then return end
    end
    if awake then
      local ok, up = ask("cut_state", function() return not ch:isUnconcious() and not ch:isDead() end)
      if not (ok and up) then return end
    end
    best, bd = ch, d
  end
  local okp, pcs = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
  if okp and pcs then
    for _, c in pairs(pcs) do
      local ok, cx, cz = pcall(pos, c)
      if ok and cx then try_one(c, cx, cz) end
    end
  end
  if not own_only and snap and snap.list then
    for _, r in ipairs(snap.list) do
      if r.ch and not r.dead and r.x then try_one(r.ch, r.x, r.z) end
    end
  end
  return best
end

local function publish_option(now)   -- the plugin shows the limb entries only while dismemberment is allowed
  if M.popt and now >= M.popt and now - M.popt < cfg("player_opt_s") then return end
  M.popt = now
  local n = native()
  if not n then return end
  local on = cfg("player_cut") and not dismember_never()
  pcall(n.limb_menu, on == true)
end

-- the cut itself: the option, the person, the limb, the kit and the blood are read now; false = nothing was done (reason logged, said)
local function player_cut(vch, cch, limb)
  local vn = name_of(vch)
  if dismember_never() then dlog("player cut refused: dismemberment off (" .. vn .. ")"); return false end
  local okd, why = downed_person(vch)
  if okd ~= true then dlog("player cut refused: " .. vn .. " " .. tostring(okd == nil and "unreadable" or why)); return false end
  local st = limb_state(vch, limb)
  if st ~= 0 then dlog("player cut refused: " .. LIMB_NAME[limb] .. " of " .. vn .. " is not original (state " .. tostring(st) .. ")"); say(cch, "pgone"); return false end
  if cfg("player_need_kit") and not has_kit(cch) then dlog("player cut refused: " .. name_of(cch) .. " carries no medical kit"); say(cch, "pkit"); return false end
  local m = medical(vch)
  if not m or m.dying or m.share < cfg("blood_min") then dlog("player cut refused: blood too low or unreadable (" .. vn .. ")"); say(cch, "pblood"); return false end
  if not amputate_call(vch, limb) then dlog("player cut: the amputate call failed (" .. vn .. ")"); return false end
  local after, state = medical(vch), nil
  pcall(function() state = tonumber(vch:getMedical().robotLimbs:getState(limb)) end)
  M.stats.player = M.stats.player + 1
  dlog(string.format("amputate %s: player verb, %s took the %s of %s (%s), blood %.0f -> %.0f, limb state %s",
    state == 1 and "ok" or "unconfirmed", name_of(cch), LIMB_NAME[limb], vn, tostring(fid_of(vch)), m.blood, after and after.blood or -1, tostring(state)))
  return true
end

local function player_step(snap, now)
  publish_option(now)
  for seq, p in pairs(M.pwalk) do   -- orderers on their way to a body
    local ok, vch, cch = pcall(function() return p.vh:getCharacter(), p.ch_h:getCharacter() end)
    if not (ok and vch and cch) or now > p.till or now < p.t then
      M.pwalk[seq] = nil; dlog("player cut: " .. p.cname .. " did not reach " .. p.vname)
    else
      local okd, d = pcall(dist, cch, vch)
      if okd and d <= cfg("cut_r") then M.pwalk[seq] = nil; player_cut(vch, cch, p.limb) end
    end
  end
  local n = native()   -- new menu clicks queued by the plugin
  if not (n and cfg("player_cut")) then return end
  for _ = 1, 4 do
    local okq, q = pcall(n.limb_take)
    if not (okq and type(q) == "table") then return end
    local vch = find_near(snap, q.vx, q.vz, cfg("player_body_tol"), false, nil)
    local okk, vkey = false, nil
    if vch then okk, vkey = pcall(key_of, vch) end
    local cch = vch and find_near(snap, q.ox, q.oz, cfg("player_orderer_tol"), true, okk and vkey or nil, true)
    if not (vch and cch and LIMB_NAME[q.limb]) then
      dlog(string.format("player cut %d: %s not found (%.0f %.0f)", q.seq, vch and "orderer" or "body", q.vx, q.vz))
    else
      local okd, d = pcall(dist, cch, vch)
      if okd and d > cfg("cut_r") then
        local okh, vh, ch_h = pcall(function() return vch:getHandle(), cch:getHandle() end)
        if okh and vh and ch_h and ask("cut_walk_order", function() cch:addOrder(nil, TT_MOVE, nil, false, true, vch:getPosition()) end) then
          M.pwalk[q.seq] = { vh = vh, ch_h = ch_h, vname = name_of(vch), cname = name_of(cch), limb = q.limb, t = now, till = now + cfg("player_walk_s") }
          dlog(string.format("player cut %d: %s walks %.0f to %s for the %s", q.seq, name_of(cch), d, name_of(vch), LIMB_NAME[q.limb]))
        end
      else
        player_cut(vch, cch, q.limb)
      end
    end
  end
end

local function reset()
  M.up, M.fought, M.done_mem, M.retry, M.kill, M.walk, M.treat, M.pwalk = {}, {}, {}, {}, {}, {}, {}, {}
end

local function prune(now)
  local f = cfg("forget_s")
  for k, t in pairs(M.up) do if now - t > cfg("up_s") or now < t then M.up[k] = nil end end
  for k, t in pairs(M.fought) do if now - t > cfg("fight_s") or now < t then M.fought[k] = nil end end
  for k, t in pairs(M.done_mem) do if now - t > f or now < t then M.done_mem[k] = nil end end
  for k, t in pairs(M.retry) do if now >= t or t - now > f then M.retry[k] = nil end end
end

local function scan()
  if not init() or not cfg("enabled") then return end
  local g = gov()
  if not g then return end
  local O, S = store()
  if not O then return end
  local oke, ep = pcall(function() return g.epoch() end)
  ep = oke and ep or 0
  if M.S ~= nil and (S ~= M.S or ep ~= M.E) then reset() end
  M.S, M.E = S, ep
  local hours = game_hours()
  if not hours then return end
  local snap = g.snapshot(cfg("scan_s"))
  if not snap then return end
  local eyes = {}
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    local ok, x, z = pcall(pos, c)
    if ok and x and #eyes < 24 then eyes[#eyes + 1] = { x, z } end
  end
  if #eyes == 0 then return end
  local now = os.clock()
  prune(now)
  kill_step(now)
  walk_step(snap, O, hours, now)
  player_step(snap, now)

  local r2 = cfg("see_r") ^ 2
  local near = {}
  for _, r in ipairs(snap.list) do
    if r.pkey ~= "" and not r.dead then
      for _, e in ipairs(eyes) do
        if (r.x - e[1]) ^ 2 + (r.z - e[2]) ^ 2 <= r2 then near[#near + 1] = r; break end
      end
    end
  end
  local seen = {}
  for _, r in ipairs(near) do
    if not seen[r.pkey] and r.combat then seen[r.pkey] = true; M.fought[r.pkey] = now end
  end
  local left = cfg("cand_max")
  local pf = M.CFG.player_faction
  for _, r in ipairs(near) do
    if M.fought[r.pkey] and r.fid ~= pf then
      if not r.down then
        local k = rkey(r)
        if k then M.up[k] = now end
      elseif left > 0 then
        local k = rkey(r)
        if k and M.up[k] and not M.done_mem[k] and not M.retry[k] and not M.kill[k] and not M.walk[k] then
          left = left - 1
          M.retry[k] = now + cfg("retry_s")
          consider(r, k, snap, O, hours, now)
        end
      end
    end
  end
  for vk, e in pairs(M.treat) do treat_one(vk, e, snap, now) end
end

local function guarded(nm, fn)
  return function(...)
    if M.off then return end
    local g = rawget(_G, "KMM_Gov")
    local key = "KMM_Cut." .. nm
    if g and g.h_up then
      local ok, up = pcall(g.h_up, key)
      if ok and up == false then return end
    end
    local ok, err = pcall(fn, ...)
    if ok then
      if g and g.h_ok then pcall(g.h_ok, key) end
      return
    end
    local pause
    if g and g.h_fail then local okf, p = pcall(g.h_fail, key, err); if okf then pause = p end end
    if type(pause) ~= "number" then M.off = true end
    dlog(nm .. " failed" .. (type(pause) == "number" and (", retry in " .. pause .. " s: ") or ", off until restart: ") .. tostring(err))
  end
end
local g_scan = guarded("scan", scan)

local function tick()
  local now = os.clock()
  local period = cfg("scan_s")
  if M.last and now >= M.last and now - M.last < period then return end
  M.last = now
  g_scan()
end

if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function(...) if _G.KMM_Gov then return KMM_Gov.run("cut", tick, ...) end end)) end

-- PUBLISH: each init script runs in its own sandbox
rawset(_G, "KMM_Cut", { stats = function() return M.stats end, _tick = function() tick() end, _M = M })
