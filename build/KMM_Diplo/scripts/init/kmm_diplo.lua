-- KMM_Diplo - the player's diplomacy through dialogues (stream DIPLO, 2026-11-12; wave 3 - 2026-11-19).
-- The conversation "KMM Diplomacy" (data of KMM_Diplo.mod) is available with faction leaders, diplomats and chiefs and is open while the
-- speaking player character has "Envoy's Seal". The dialogue -> Lua channel: the KenshiLua dialogue bridge ("run lua script" on the lines
-- → scripts/dialogue/kmm_diplo_line.lua → KMM_Diplo.on_line).
-- Wave 3 (docs/architecture.md): there is no conductor model anymore. The faction's decision is an interest estimate from vanilla relations
-- (FactionRelations, read only) and faction data (strength, neighbours - kmm_diplo_data.lua from rules/conductor.json): relations,
-- threat of a strong hostile neighbour, common enemy, weakness/strength against the player's squad, the player's money, nagging.
-- Kinds: non-aggression, trade, alliance, tribute demand. The outcome changes relations by the vanilla effect of the line (DA_AFFECT_RELATIONS,
-- rules/streams/diplo.json rel_effects), money - DA_TAKE_MONEY/DA_GIVE_MONEY; Lua writes nothing into relations.
-- The faction's answer is a "twin" line by a reserved condition (interception of Dialogue::_checkCondition, codes dec_*);
-- the interception is silent/off - item tokens on the condition "target has item". State (cooldowns) - per session.
-- World conditions (S4): the town where the player stands - its owner is hostile to the player (vanilla relations) / the town is captured (the owner in the engine
-- is not the one in the data); duel_open - for the challenge conversation.
-- X3 (duel challenge): to the leaders of Q1 rival squads near the player (KMM_Gov snapshot, seeker templates from the data) a challenge
-- conversation (EV_PLAYER_TALK_TO_ME) is added at runtime, open by the code duel_open. The leader's answer (duel_accept / duel_refuse) is decided by Lua:
-- cooldown per leader, a coward (much weaker by the core's overall skill), in a town - refusal. Acceptance - the vanilla data effects
-- DA_FLAG_TEMP_ENEMY + DA_ATTACK_CHASE_FOREVER. The tick (once per second, only during a duel) watches isDead/isDown/isUnconcious:
-- victory / kill / defeat / draw / cancelled. After the outcome enmity is removed by the vanilla clearTempEnemyStatus from the whole squad of
-- the leader (on defeat - after the looting window duel_loot_s). Skill growth - the vanilla XP curve. Markers: DUEL offer/ask/start/end/clear.
-- Fail-safe: lazy start after the player's characters appear; each function in pcall, the first error disables only it
-- (KMM_Gov health registry), the reason -> C:/KenshiModMap/logs/debug.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local TAG = "[KMM_Diplo] "
local ITEM_TYPE = 4          -- itemType.ITEM
local DIALOGUE_TYPE = 18     -- itemType.DIALOGUE
local T_TARGET = 1           -- TalkerEnum.T_TARGET
local KINDS = { nonaggression = true, trade = true, alliance = true, tribute = true }
local TOKEN_KEYS = { "accept", "refuse", "counter_s", "counter_l" }
local KIND_TEXT = { nonaggression = "non-aggression pact", trade = "trade agreement", alliance = "alliance", tribute = "demand for tribute" }
local WORLD_CODES = { "owner_hostile", "owner_captured" }
local CONV_CODES = { "dec_accept", "dec_refuse", "dec_counter_s", "dec_counter_l" }

local D, P                    -- data (kmm_diplo_data.lua) and its params
local DISABLED = {}
local CUR = nil               -- current conversation: { hn, hp (handles of the leader and the player character), fid, at, tok }
local PENDING = nil           -- last decision: { fid, kind, outcome, U, why, at, tok }
local QUEUE = {}              -- confirmed outcomes -> messages and cooldowns in the tick
local GIVEN = {}              -- issued tokens: { hp (handle of the player character), key, at }
local DS = { cool = {}, asked = {}, duel = { cd = {} } }   -- per session; reset at a save load
local GEN = 0                 -- world generation: +1 at a save load and at a new load gate epoch (the previous world is not touched)
local EPOCH = nil             -- T-017: the load gate epoch (KMM_Gov.epoch) in which the conversation and duel handles were taken
local stats = { decisions = 0, applied = 0, tokens = 0, by_outcome = {} }
-- S4: condition interception. WV[code] = true/false - the only thing the hot path reads.
local WV = {}
local HK = { on = false, live = false, reg = false, cond = -1, lo = 1, hi = 0, base = 0, n = 0, fail = 0, asked = {}, logged = {},
             calls = 0, cond_n = 0, ctype = nil, vtype = nil, stat_sig = nil, stat_t = -1e9, sig = nil }
-- X3: duel. dk: leader handle -> record; keys: keys of squads to which the conversation was already added (per world generation); cur: the active duel
-- T-017 trace (01.12): rec (dk, ask.rec, cur.rec) is { n = name, key = handle string } only, no engine object; ask/cur keep hn/hp
-- (handles, values) and pk (platoon string key), resolved by fresh() each use; a new epoch or a load drops all of it (new_world).
local X3 = { dk = {}, keys = {}, cur = nil, ask = nil, gen = 0, gd = nil, rv = nil, rf = nil,
             stats = { offers = 0, asks = 0, starts = 0, won = 0, lost = 0, void = 0 } }

local function log(msg) msg = TAG .. tostring(msg); if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end end
local function dlog(msg)
  local path = (P and P.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log")
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Diplo] ", tostring(msg), "\n"); f:close() end
  log(msg)
end
-- HEALTH: refusals go into the KMM_Gov registry (keys KMM_Diplo.<mechanic>): pause 60/300/1800 s and retry; without Gov - until restart.
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local DISABLED_P, RETRY = {}, {}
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
  if g then local ok, r = pcall(g.h_fail, "KMM_Diplo." .. nm, err); if ok and type(r) == "number" then p = r end end
  if p then DISABLED_P[nm] = "KMM_Diplo." .. nm end
  dlog(nm .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err))
end
local function go_ok(nm) if RETRY[nm] then RETRY[nm] = nil; local g = HG(); if g then pcall(g.h_ok, "KMM_Diplo." .. nm) end end end
local function guarded(nm, fn)
  return function(...)
    if is_down(nm) then return end
    local ok, r = pcall(fn, ...)
    if not ok then go_down(nm, r); return nil end
    go_ok(nm)
    return r
  end
end
local function clamp(x, a, b) if x < a then return a elseif x > b then return b end return x end

---------------------------------------------------------------------------------------------- data and core
local function load_data()
  local ok, d = pcall(require, "kmm_diplo_data")
  if ok and type(d) == "table" then return d end
  for _, p in ipairs({ "C:/Program Files (x86)/Steam/steamapps/common/Kenshi/mods/KMM_Diplo/scripts/kmm_diplo_data.lua",
                       KMM_ROOT("C:/KenshiModMap/build/KMM_Diplo/scripts/kmm_diplo_data.lua") }) do
    local f = loadfile(p)
    if f then local ok2, d2 = pcall(f); if ok2 and type(d2) == "table" then return d2 end end
  end
  return nil
end
local function PF() return D and D.player_faction end
local function known_name(n)
  return type(n) == "string" and n ~= "" and not n:find("%.mod$") and not n:find("%.base$") and not n:find("^%d+%-[%w_]+%.")
end
local function fname(fid)   -- engine/FCS name first, then the model name, else a phrase (never a raw sid; T-011 A1). Diplo stays free of the conductor (test_diplo)
  local ok, n = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid):getName() end)
  if ok and known_name(n) then return n end
  local f = D and D.factions and D.factions[fid]
  if f and known_name(f.name) then return f.name end
  return "a faction"
end
local function day()   -- engine game days
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  return (ok and type(d) == "number" and d == d) and d or 0
end
local function fobj(fid)   -- a core faction; nil - not in the world
  if not fid then return nil end
  local ok, f = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid) end)
  return ok and f or nil
end
local function vrel(a, b)   -- vanilla attitude of a to b (-100..100); nil - the core did not answer
  local fa, fb = fobj(a), fobj(b)
  if not (fa and fb) then return nil end
  local ok, v = pcall(function() return fa.relations:getFactionRelation(fb) end)
  if ok and type(v) == "number" and v == v then return v end
  return nil
end

---------------------------------------------------------------------------------------------- interest estimate (a pure function)
-- ctx = { pf, rel = function(a, b), alive = function(fid), factions = D.factions, nchars, money, asked = n requests in cooldown, jitter }
local function evaluate(prm, fid, kind, ctx)
  local pf, rel, F = ctx.pf, ctx.rel, ctx.factions or {}
  if not KINDS[kind] then return "refuse", -1, "unknown proposal" end
  if fid == pf or not F[fid] or not ctx.alive(fid) then return "refuse", -1, "no such power" end
  local r = rel(fid, pf) or 0
  local fp = F[fid].strength or 0
  local pp = (ctx.nchars or 1) * (prm.player_power_per_char or 4)
  local ratio = fp / math.max(1, pp)
  local radius = prm.threat_radius or 180000
  local thr = 0
  for _, e in ipairs(F[fid].near or {}) do
    local o = e[1]
    if e[2] <= radius and o ~= pf and F[o] and ctx.alive(o) and (rel(fid, o) or 0) <= -30 and (F[o].strength or 0) > fp then
      thr = thr + (F[o].strength or 0) / math.max(1, fp)
    end
  end
  local ncommon = 0
  for x in pairs(F) do
    if x ~= fid and x ~= pf and (rel(fid, x) or 0) <= -50 and (rel(pf, x) or 0) <= -50 and ctx.alive(x) then ncommon = ncommon + 1 end
  end
  local R = r / 100
  local x = {
    rel = R,
    weak = clamp((1 / math.max(0.01, ratio) - 1) / 1.5, 0, 1),   -- they are weaker than the player's squad
    strong = clamp((ratio - 1) / 3, 0, 1),                         -- they are stronger
    threat = clamp(thr / 3, 0, 1),
    common = math.min(1, ncommon / 2),
    richp = clamp((ctx.money or 0) / (prm.rich_player_cats or 20000), 0, 1),
  }
  local W, base
  if kind == "nonaggression" then
    base = 0.30 - ((r <= -60) and 0.25 or 0)
    W = { rel = 0.45, threat = 0.30, weak = 0.30, common = 0.15, strong = -0.10 }
  elseif kind == "trade" then
    base = 0.35 - ((r <= -30) and 0.5 or 0)
    W = { rel = 0.35, richp = 0.30 }
  elseif kind == "alliance" then
    base = -0.15 - ((r < 10) and 0.40 or 0)
    W = { rel = 0.50, common = 0.40, threat = 0.25, weak = 0.10 }
  else                                 -- tribute: a one-time tribute to the player
    base = -0.25 - 0.20 * math.max(0, -R)
    W = { weak = 0.90, threat = 0.25 }
  end
  local U, parts = base, {}
  for k, w in pairs(W) do
    local c = w * (x[k] or 0)
    U = U + c
    if c ~= 0 then parts[#parts + 1] = { k, c } end
  end
  U = U - (prm.pester_penalty or 0.12) * (ctx.asked or 0) + (ctx.jitter or 0)
  table.sort(parts, function(a, b) if math.abs(a[2]) ~= math.abs(b[2]) then return math.abs(a[2]) > math.abs(b[2]) end return a[1] < b[1] end)
  local why = {}
  for i = 1, math.min(3, #parts) do why[#why + 1] = string.format("%s%+.2f", parts[i][1], parts[i][2]) end
  why = table.concat(why, " ")
  if U >= (prm.accept or 0.55) then return "accept", U, why end
  if (D and D.counter_kinds or {})[kind] and U >= (prm.counter or 0.32) then
    local tier = ((prm.accept or 0.55) - U <= (prm.counter_large_gap or 0.12)) and "counter_s" or "counter_l"
    return tier, U, why
  end
  return "refuse", U, why
end

---------------------------------------------------------------------------------------------- game engine: characters and items
-- T-017: between ticks we keep only handles (values); the Character is taken anew before a call. pcall does not catch an access
-- to an object freed by the engine.
local function handle_of(ch) local ok, h = pcall(function() return ch:getHandle() end); return ok and h or nil end
local function fresh(hd) local ok, c = pcall(function() if hd and hd:isValid() then return hd:getCharacter() end end); return ok and c or nil end
local function player_chars()
  local out = {}
  pcall(function() for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do out[#out + 1] = c end end)
  return out
end
local function is_player(ch) local ok, v = pcall(function() return ch:isPlayerCharacter() end); return ok and v end
local function fid_of(ch)
  local f = ch:getFaction(); local gd = f and (f:getData() or f.data)
  return gd and gd.stringID
end
local function pos(ch) local p = ch:getPosition(); return p.x or p[1], p.z or p[3] end
local function dist(a, b) local ax, az = pos(a); local bx, bz = pos(b); return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end
local GD = {}
local function gd_item(sid)
  if not GD[sid] then
    GD[sid] = getGameWorld().gamedata:getData(sid, ITEM_TYPE)
    if not GD[sid] then error("getData(ITEM) nil for " .. tostring(sid)) end
  end
  return GD[sid]
end
local function has_item(ch, sid) return ch:getInventory():getItem(gd_item(sid)) ~= nil end
local function give_item(ch, sid)
  local item = getGameWorld().theFactory:createItem(gd_item(sid), nil, nil, nil, -1, nil)
  if not item then error("createItem nil for " .. sid) end
  return ch:getInventory():addItem(item, 1, false, true)
end
local function take_item(ch, sid)
  local inv, n = ch:getInventory(), 0
  for _ = 1, 5 do
    local it = inv:getItem(gd_item(sid))
    if not it then break end
    inv:removeItemAutoDestroy(it, 1); n = n + 1
  end
  return n
end
local function clear_tokens(ch)
  for _, k in ipairs(TOKEN_KEYS) do take_item(ch, D.items[k]) end
end
local function give_token(ch, key)
  give_item(ch, D.items[key])
  GIVEN[#GIVEN + 1] = { hp = handle_of(ch), key = key, at = os.clock() }
  stats.tokens = stats.tokens + 1
end
-- the player's money: PlayerInterface has no getOwnerships (BindingsReference) - we take it from a live player character
local function player_money()
  for _, pc in ipairs(player_chars()) do
    local okd, dead = pcall(function() return pc:isDead() end)
    if not (okd and dead == true) then
      for _, get in ipairs({ function() return pc:getOwnerships():getMoney() end, function() return pc:getMoney() end,
                             function() return pc:getPlatoon().me:getOwnerships():getMoney() end }) do
        local ok, m = pcall(get)
        if ok and type(m) == "number" and m == m then return m end
      end
    end
  end
  return 0
end
local function message(text) pcall(function() getGameWorld():showPlayerAMessage_withLog(text, true) end); log("message: " .. text) end

---------------------------------------------------------------------------------------------- S4: world conditions
local function code_of(name) return D and D.world and D.world.codes and D.world.codes[name] end
local function wset(name, v) local c = code_of(name); if c then WV[c] = v and true or false end end
local function cond_mode() return HK.on and HK.live and not DISABLED.cond and HK.fail < ((P and P.cond_fail_max) or 1) end
local function conv_clear() for _, k in ipairs(CONV_CODES) do wset(k, false) end end
local function code_name(c)
  for k, v in pairs((D and D.world and D.world.codes) or {}) do if v == c then return k end end
  return "?"
end

-- hot path (each condition check at each speaker): only comparisons and reading WV, no engine calls.
-- 30.11: Dialogue::_checkCondition comes also from a worker thread -> the hook with { workerThread = true }; the handler reads only the arguments and
-- its own tables (WV, HK), changes nothing in the game. LOAD GATE: the HK.loading flag is updated by the main thread (tick), not by KMM_Gov.busy() (an engine read).
local function on_check(_, cname, _, val)
  HK.live = true
  HK.calls = HK.calls + 1
  if HK.calls == 1 then dlog("DIPLO_COND first call reached Lua (registered with workerThread)") end
  if HK.loading then return nil end   -- LOAD GATE: vanilla while loading
  if type(cname) ~= "number" then   -- the bindings promise an integer (BindingsReference "Enums"); otherwise - remember the type for the report and try a number
    HK.ctype = HK.ctype or type(cname)
    cname = tonumber(cname)
  end
  if type(val) ~= "number" then HK.vtype = HK.vtype or type(val); val = tonumber(val) end
  if cname == HK.cond then HK.cond_n = HK.cond_n + 1 end
  if cname ~= HK.cond or type(val) ~= "number" or val < HK.lo or val > HK.hi then return nil end
  local c = val - HK.base
  HK.n = HK.n + 1
  if HK.asked[c] == nil then HK.asked[c] = (WV[c] == true) end
  return WV[c] == true
end

local function hook_register()   -- from init: the table of codes from the data, interception - once per session
  local w = D.world
  if not (w and w.codes and w.cond and w.base) or P.world_conditions == false then return end
  local mx = 0
  for _, c in pairs(w.codes) do if c > mx then mx = c end end
  HK.cond, HK.base, HK.lo, HK.hi = w.cond, w.base, w.base + 1, w.base + mx
  HK.on = true
  if not HK.reg and Events and Events.on then
    Events.on("Dialogue::_checkCondition", guarded("cond", on_check), { workerThread = true })
    HK.reg = true
    dlog(string.format("DIPLO_COND hook registered: condition %d, codes %d..%d", HK.cond, HK.lo, HK.hi))
  end
end

local function player_town()   -- the town where the player character stands: sid and the current owner in the engine
  local pcs = player_chars()
  for i = 1, math.min(#pcs, 8) do
    local ok, t, o = pcall(function()
      local tw = pcs[i]:getCurrentTownLocation()
      if not tw then return nil end
      local gd = tw:getGameData() or tw.data
      local f = tw:getFaction(); local fd = f and (f:getData() or f.data)
      return gd and gd.stringID, fd and fd.stringID
    end)
    if ok and t then return t, o end
  end
  return nil, nil
end

local function world_refresh()   -- once per world_refresh_seconds: the player's town -> WV (core read only)
  if not HK.on then return end
  local pf = PF()
  if not pf then return end
  local f = {}
  local tsid, owner = player_town()
  if tsid and owner then
    if owner ~= pf then f.owner_hostile = (vrel(owner, pf) or 0) <= (P.hostile_rel or -40) end
    local o0 = D.town_owner and D.town_owner[tsid]
    f.owner_captured = o0 ~= nil and owner ~= o0
  end
  wset("duel_open", X3.cur == nil and P.duel ~= false and not DISABLED.duel_step)
  local on = {}
  for _, k in ipairs(WORLD_CODES) do wset(k, f[k]); if f[k] then on[#on + 1] = k end end
  local sig = tostring(tsid) .. "|" .. table.concat(on, ",")
  if sig ~= HK.sig then
    HK.sig = sig
    dlog(string.format("DIPLO_WORLD town=%s owner=%s flags=%s", tostring(tsid or "none"), tostring(owner or "-"), (#on > 0) and table.concat(on, ",") or "-"))
  end
  if HK.live and not HK.logged.live then HK.logged.live = true; dlog("DIPLO_COND hook live: reserved world codes answered by table; envoy tokens off") end
  for c, a in pairs(HK.asked) do
    if not HK.logged[c] then HK.logged[c] = true; dlog(string.format("DIPLO_COND asked %s (code %d) -> %s", code_name(c), c, tostring(a))) end
  end
  local nowS = os.clock()   -- interception counters: "the condition does not reach the check" (reserved=0 at calls>0) or "the argument type is wrong"
  local ssig = string.format("%d|%d|%s|%s", HK.cond_n > 0 and 1 or 0, HK.n > 0 and 1 or 0, tostring(HK.ctype), tostring(HK.vtype))
  if HK.live and (ssig ~= HK.stat_sig or nowS - HK.stat_t >= ((P and P.cond_stats_seconds) or 600)) then
    HK.stat_sig, HK.stat_t = ssig, nowS
    local na = 0; for _ in pairs(HK.asked) do na = na + 1 end
    dlog(string.format("DIPLO_COND stats: calls=%d cond6=%d reserved=%d asked_codes=%d cname_type=%s val_type=%s", HK.calls, HK.cond_n, HK.n, na,
      HK.ctype or "number", HK.vtype or "number"))
  end
  local now = os.clock()   -- conversation codes do not outlive the conversation
  if PENDING and now - PENDING.at > (P.token_ttl_seconds or 90) then conv_clear() end
  if CUR and now - CUR.at > 600 then conv_clear(); CUR = nil end
end

---------------------------------------------------------------------------------------------- outcomes: message and cooldown
-- relations and money were already changed by the vanilla effects of the line (data); here - only the conversation memory for the session
local function apply(q)
  local fid, kind, out = q.fid, q.kind, q.outcome
  if not (fid and KINDS[kind]) then return end
  local key = fid .. "|" .. kind
  stats.applied = stats.applied + 1
  stats.by_outcome[out] = (stats.by_outcome[out] or 0) + 1
  if out == "paid" and tonumber(q.cats) then   -- ECONOMY MAP 3: the cats the player paid arm the taker (Conductor model wealth)
    local C = rawget(_G, "KMM_Conductor")
    if type(C) == "table" and C.pay_credit then pcall(C.pay_credit, fid, tonumber(q.cats), "diplo " .. tostring(kind)) end
  end
  if (out == "accept" or out == "paid") and kind ~= "tribute" then
    DS.asked[key], DS.cool[key] = nil, nil
    message(string.format("%s agreed to the %s.", fname(fid), KIND_TEXT[kind] or kind))
  elseif out == "accept" and kind == "tribute" then
    DS.cool[key] = day()
    message(string.format("%s paid tribute rather than fight.", fname(fid)))
  elseif out == "refuse" or out == "declined" then
    DS.cool[key] = day()
    DS.asked[key] = (DS.asked[key] or 0) + 1
  end
end

local function decide(fid, kind)
  local key = fid .. "|" .. kind
  local asked = 0
  if DS.cool[key] and day() - DS.cool[key] < (P.refuse_cooldown_days or 10) then asked = (DS.asked[key] or 1) end
  local j = (P.jitter or 0) > 0 and (math.random() * 2 - 1) * P.jitter or 0
  local out, U, why = evaluate(P, fid, kind, { pf = PF(), rel = vrel, alive = function(f) return fobj(f) ~= nil end, factions = D.factions,
                                               nchars = math.max(1, #player_chars()), money = player_money(), asked = asked, jitter = j })
  stats.decisions = stats.decisions + 1
  dlog(string.format("decision %s (%s) %s → %s U=%.2f [%s]", fname(fid), tostring(fid), kind, out, U, why))
  return out, U, why
end

---------------------------------------------------------------------------------------------- X3: duel challenge
local function hstr(ch) local ok, h = pcall(function() local hd = ch:getHandle(); return hd and hd:toString() end); return (ok and type(h) == "string") and h or nil end
local function pkey_of(ch)   -- platoon key (as f_plat in KMM_Gov): the leader's squad is found in a fresh snapshot by it
  local ok, k = pcall(function() local ap = ch:getPlatoon(); local me = ap and (ap.me or ap); return me and me:getPlatoonStringID() end)
  return (ok and type(k) == "string" and k ~= "") and k or nil
end
local function in_town(ch) local ok, t = pcall(function() return ch:getCurrentTownLocation() end); return ok and t ~= nil end
local function down_of(ch)   -- nil - standing; "down" - knockout; "dead"; "gone" - the pointer is not readable
  local ok, v = pcall(function()
    if ch:isDead() then return "dead" end
    if ch:isDown() or ch:isUnconcious() then return "down" end
    return false
  end)
  if not ok then return "gone" end
  return v or nil
end
local function skill_of(ch) local ok, v = pcall(function() return ch:getStats():getOverallSkillLevel_0_100() end); return (ok and type(v) == "number") and v or nil end
local function name_of(ch) local ok, v = pcall(function() return ch:getName() end); return (ok and type(v) == "string" and v ~= "") and v or nil end
local function duel_codes_clear() wset("duel_accept", false); wset("duel_refuse", false) end

function X3.drop(why)
  if X3.cur and why then log("DUEL dropped: " .. why) end
  X3.cur, X3.ask = nil, nil
end

function X3.has_conv(dl, e)   -- the challenge conversation is already in the event's list (added in this session or came from the save)
  local lst = dl:getConversationList(e)
  if not lst then return false end
  local sid = X3.gd.stringID
  for _, ln in ipairs(lst.conversationChoices) do
    local g = ln and ln.data
    if g ~= nil and (g == X3.gd or (sid ~= nil and g.stringID == sid)) then return true end
  end
  return false
end

function X3.offer(leader, key, rec)   -- the challenge conversation to a leader: one key per leader (hand:toString), no duplicates in the conversation list
  X3.keys[key] = true
  local h = hstr(leader)
  if not h or X3.dk[h] then return end
  if not X3.gd then
    X3.gd = getGameWorld().gamedata:getData(D.world.duel_dialogue, DIALOGUE_TYPE)
    if not X3.gd then error("getData(DIALOGUE) nil for " .. tostring(D.world.duel_dialogue)) end
  end
  local added = 0
  local ok, err = pcall(function()
    local dl = leader.dialogue
    for _, e in ipairs(D.world.duel_events or { 1 }) do
      if not X3.has_conv(dl, e) then dl:addConversation(X3.gd, e); added = added + 1 end
    end
  end)
  if ok then
    rec.key = h
    X3.dk[h] = rec
    if added > 0 then
      X3.stats.offers = X3.stats.offers + 1
      log(string.format("DUEL offer added: %s", tostring(rec.n)))
    else
      log(string.format("DUEL offer kept: %s already has it", tostring(rec.n)))
    end
  else
    log("DUEL addConversation failed for " .. tostring(rec.n) .. ": " .. tostring(err))
  end
end

function X3.scan()   -- once per world_refresh_seconds: Q1 rival squads and KMM_Fates hero squads (T-003) near the player
  local w = D.world
  if not (HK.on and w and w.duel_dialogue and P.duel ~= false) then return end
  if X3.gen ~= GEN then   -- another world: pointers of the previous one are not touched, keys and the duel are reset
    X3.drop("world changed")
    X3.gen, X3.keys, X3.dk = GEN, {}, {}
  end
  local G = rawget(_G, "KMM_Gov")
  if not (type(G) == "table" and G.snapshot) then return end
  if X3.rv == nil then   -- seeker squad templates (data): not bar/traders/guild mercenaries
    X3.rv = {}
    for _, sid in ipairs((D.duel and D.duel.prospectors) or {}) do X3.rv[sid] = true end
    if next(X3.rv) == nil then X3.rv = false; log("DUEL no prospector templates: Q1 squads by duel.rival_factions only") end
  end
  if not X3.rf then X3.rf = {}; for _, f in ipairs((D.duel and D.duel.rival_factions) or {}) do X3.rf[f] = true end end
  local okn, snap = pcall(G.snapshot, P.world_refresh_seconds or 4)
  if not (okn and type(snap) == "table" and type(snap.list) == "table") then return end
  local pc = player_chars()[1]
  if not pc then return end
  local okp, px, pz = pcall(pos, pc)
  if not (okp and px) then return end
  local r2, n = (P.duel_scan_r or 6000) ^ 2, 0
  local F_ = rawget(_G, "KMM_Fates")   -- T-003: hero platoons (key -> name) receive the challenge, like rival squads
  local okf, FK = pcall(function() return type(F_) == "table" and F_.keys and F_.keys() or nil end)
  if not (okf and type(FK) == "table") then FK = nil end
  for _, rec in ipairs(snap.list) do
    local key = "q|" .. tostring(rec.pkey)
    if rec.pkey and rec.pkey ~= "" and rec.x and not rec.dead and not X3.keys[key] and (rec.x - px) ^ 2 + (rec.z - pz) ^ 2 <= r2
       and ((FK and FK[rec.pkey]) or (X3.rv and X3.rv[rec.tsid or ""]) or (not X3.rv and rec.fid and X3.rf[rec.fid])) then
      X3.keys[key] = true
      if not (rec.trader or rec.town) then   -- traders and squads in a town (bar, hire) receive no challenge
        local okg, leader = pcall(function() return rec.pl:getSquadLeader() end)
        if okg and leader then X3.offer(leader, key, { n = (FK and FK[rec.pkey]) or name_of(leader) or "a drifter" }) end
      end
      n = n + 1
      if n >= (P.duel_scan_max or 4) then break end
    end
  end
end

-- N8 desk: the NPC's own vanilla nerve (CharStats MANLINESS, read only, pcall) moves the coward gap; scale assumed 0..100, else ignored
local function nerve_of(ch)
  local ok, v = pcall(function() return ch:getStats().MANLINESS end)
  if ok and type(v) == "number" and v >= 0 and v <= 100 then return v end
end

function X3.on_ask(npc, pc)   -- the player threw a challenge: the leader decides (cooldown, coward, town), the answer - by a line on a condition
  duel_codes_clear()
  local rec = npc and X3.dk[hstr(npc) or ""]
  local why
  local sl, sp = npc and skill_of(npc), pc and skill_of(pc)
  local diff = (sl and sp) and (sl - sp) or 0
  local nerve = npc and nerve_of(npc)
  local gap = (P.duel_coward_gap or 15) + (nerve and clamp((nerve - 50) * (P.duel_nerve_k or 0.2), -10, 10) or 0)
  if not (rec and pc) then why = "unknown leader"
  elseif X3.cur then why = "duel already on"
  elseif DISABLED.duel_step then why = "duel off"
  elseif in_town(pc) or in_town(npc) then why = "in town"   -- the guards and the town will interfere: a duel only in the field
  elseif DS.duel.cd[rec.key] and day() - DS.duel.cd[rec.key] < (P.duel_cd_days or 3) then why = "cooldown"
  elseif diff < -gap then why = "coward" end
  X3.stats.asks = X3.stats.asks + 1
  if why then
    wset("duel_refuse", true); X3.ask = nil
  else
    wset("duel_accept", true)
    X3.ask = { hn = handle_of(npc), hp = handle_of(pc), rec = rec, diff = diff, at = os.clock() }
  end
  log(string.format("DUEL ask %s: diff %+.0f -> %s", tostring(rec and rec.n), diff, why and ("refuse, " .. why) or "accept"))
  log(string.format("desk: Diplo asked %s -> %s (own nerve %s, coward gap %.1f)", tostring(rec and rec.n), why and "refuse" or "accept", nerve and string.format("%.0f", nerve) or "unread", gap))
end

function X3.on_start(npc, pc)   -- the leader accepted: temporary enmity is already set by the line effect (data)
  local a = X3.ask
  duel_codes_clear(); X3.ask = nil
  if not (a and os.clock() - a.at <= (P.duel_ask_ttl_s or 60)) then log("DUEL start without ask: ignored"); return end
  npc, pc = npc or fresh(a.hn), pc or fresh(a.hp)
  local okf, fid = pcall(fid_of, npc)
  X3.cur = { hn = handle_of(npc), hp = handle_of(pc), pk = pkey_of(npc), rec = a.rec, diff = a.diff, t0 = os.clock(),
             fid = okf and fid or nil, gen = GEN }
  wset("duel_open", false)
  DS.duel.cd[a.rec.key] = day()
  X3.stats.starts = X3.stats.starts + 1
  log(string.format("DUEL start: %s (faction %s), skill diff %+.0f", tostring(a.rec.n), tostring(X3.cur.fid), a.diff))
end

function X3.clear(d, npc)   -- remove temporary enmity the vanilla way from the leader's whole squad: clearTempEnemyStatus in both directions + reThinkCurrentAIAction
  local squad, seen = {}, {}
  local function add(c) if c and not seen[c] then seen[c] = true; squad[#squad + 1] = c end end
  add(npc)   -- the leader of this tick (X3.step), nil - not readable
  local G = rawget(_G, "KMM_Gov")
  if d.pk and type(G) == "table" and G.snapshot then   -- squad mates: only from a fresh snapshot (the engine's live set)
    local ok, snap = pcall(G.snapshot, P.world_refresh_seconds or 4)
    local b = ok and type(snap) == "table" and type(snap.by_pkey) == "table" and snap.by_pkey[d.pk]
    if type(b) == "table" then for _, r in ipairs(b) do add(rawget(r, "ch")) end end
  end
  local n, m = 0, 0
  for _, pc in ipairs(player_chars()) do
    for _, c in ipairs(squad) do
      if pcall(function() c:clearTempEnemyStatus(pc) end) and c == npc then n = n + 1 end
      pcall(function() pc:clearTempEnemyStatus(c) end)
    end
  end
  for _, c in ipairs(squad) do if pcall(function() c:reThinkCurrentAIAction() end) then m = m + 1 end end   -- chase/fight by a new evaluation
  log(string.format("DUEL clear: temp enemy status cleared for %d player characters, squad %d, rethink %d (%s)", n, #squad, m, tostring(d.rec.n)))
end

function X3.finish(d, outcome, npc, pc)
  local now = os.clock()
  local helpers = 0
  if outcome == "won" or outcome == "won_kill" then
    for _, c in ipairs(player_chars()) do
      if c ~= pc and not down_of(c) then local ok, dd = pcall(dist, c, npc); if ok and dd <= (P.duel_help_r or 800) then helpers = helpers + 1 end end
    end
  end
  local n, strong = tostring(d.rec.n), (d.diff or 0) >= (P.duel_strong_diff or 8)
  local text, key
  if outcome == "won" then
    key = "won"
    text = string.format("You challenged %s to a duel and put them in the dirt%s.", n,
      helpers > 0 and ", though not alone: your crew joined in" or (strong and (", though " .. n .. " was the better fighter") or ", one on one"))
  elseif outcome == "won_kill" then
    key = "won"
    text = string.format("You challenged %s to a duel and killed them.", n)
  elseif outcome == "lost" then
    key = "lost"
    text = string.format("%s took up your challenge and left you in the dirt, purse emptied.", n)
  end
  if key then
    X3.stats[key] = X3.stats[key] + 1
    message(text)
  else
    X3.stats.void = X3.stats.void + 1
  end
  log(string.format("DUEL end: %s -> %s (diff %+.0f, helpers %d, %.0f s)", n, outcome, d.diff or 0, helpers, now - d.t0))
  if outcome == "lost" then d.phase, d.t_end = "loot", now + (P.duel_loot_s or 45)   -- vanilla looting by the winner, then the world
  else X3.clear(d, npc); X3.cur = nil end
end

function X3.step()   -- once per second, only during an active duel
  local d = X3.cur
  if not d then return end
  if d.gen ~= GEN then X3.drop("world changed"); return end
  local now = os.clock()
  local npc, pc = fresh(d.hn), fresh(d.hp)   -- only fresh ones from a handle, they are not in the duel table
  if d.phase == "loot" then
    if now >= d.t_end then X3.clear(d, npc); X3.cur = nil end
    return
  end
  local ln, pn = "gone", "gone"
  if npc then ln = down_of(npc) end
  if pc then pn = down_of(pc) end
  local out
  if ln == "gone" or pn == "gone" then out = "void"
  elseif ln == "dead" then out = "won_kill"
  elseif ln and pn then out = "draw"
  elseif ln then out = "won"
  elseif pn then out = "lost"
  elseif now - d.t0 > (P.duel_timeout_s or 240) then out = "void"
  else
    local ok, dd = pcall(dist, npc, pc)
    if not ok or dd > (P.duel_leash or 6000) then out = "void" end
  end
  if out then X3.finish(d, out, npc, pc) end
end

---------------------------------------------------------------------------------------------- another world (T-017)
local function new_world(why)   -- the duel, conversation and tokens of the previous world are forgotten
  GEN = GEN + 1; X3.drop(why); X3.keys, X3.dk = {}, {}
  GIVEN, CUR, PENDING = {}, nil, nil
  GD, X3.gd = {}, nil   -- cached GameData pointers are not assumed to survive a world reload; one getData call refills them
  conv_clear(); duel_codes_clear()
end
local function world_sync()   -- a new load gate epoch (world reload without loadFromSerialise) - another world
  local ep = 0
  pcall(function() ep = rawget(_G, "KMM_Gov").epoch() end)
  if EPOCH ~= nil and ep ~= EPOCH then
    local hands = {}
    local function add(h) if h then hands[#hands + 1] = h end end
    for _, t in ipairs({ X3.cur or false, X3.ask or false, CUR or false }) do if t then add(t.hn); add(t.hp) end end
    for _, g in ipairs(GIVEN) do add(g.hp) end
    pcall(function() rawget(_G, "KMM_Gov").held_report(hands) end)
    new_world("new world epoch")
  end
  EPOCH = ep
end

---------------------------------------------------------------------------------------------- dialogue bridge
local function resolve_speakers(dlg, line)
  local oka, a = pcall(function() return dlg.me end)
  if not oka then a = nil end
  local okb, b = pcall(function() return dlg:getSpeaker(T_TARGET, line, false) end)
  if not okb then b = nil end
  local npc, pc
  if a and is_player(a) then pc, npc = a, b else npc, pc = a, b end
  if pc and not is_player(pc) then pc = nil end
  if npc and is_player(npc) then npc = nil end
  if CUR and os.clock() - CUR.at < 600 then npc = npc or fresh(CUR.hn); pc = pc or fresh(CUR.hp) end
  if not pc and npc then   -- the player character nearest to the interlocutor
    local best, bd = nil, nil
    for _, c in ipairs(player_chars()) do local d = dist(c, npc); if not bd or d < bd then best, bd = c, d end end
    pc = best
  end
  return npc, pc
end

local function on_open(dlg, line)
  local npc, pc = resolve_speakers(dlg, line)
  if not (npc and pc) then error("open: speakers not resolved") end
  CUR = { hn = handle_of(npc), hp = handle_of(pc), fid = fid_of(npc), at = os.clock(), tok = not cond_mode() }
  clear_tokens(pc)
  conv_clear()
end

local function on_propose(dlg, line, kind)
  local npc, pc = resolve_speakers(dlg, line)
  local fid = (npc and fid_of(npc)) or (CUR and CUR.fid)
  if not (pc and fid) then error("propose: no faction/player character") end
  local out, U, why = decide(fid, kind)
  PENDING = { fid = fid, kind = kind, outcome = out, U = U, why = why, at = os.clock(), tok = not cond_mode() }
  conv_clear()
  if PENDING.tok then
    for _, k in ipairs(TOKEN_KEYS) do take_item(pc, D.items[k]) end
    give_token(pc, out)
  else
    wset("dec_" .. out, true)   -- the faction's answer turns on its "twin" line through the condition interception
    stats.by_cond = (stats.by_cond or 0) + 1
  end
end

local function on_commit(dlg, line, meta)
  local npc, pc = resolve_speakers(dlg, line)
  local fid = (npc and fid_of(npc)) or (CUR and CUR.fid)
  QUEUE[#QUEUE + 1] = { fid = fid, kind = meta.kind, outcome = meta.outcome, cats = meta.cats }
  conv_clear()
  if PENDING and not PENDING.tok then PENDING.at = -1e9 end
  local tok = (PENDING and PENDING.tok) or (CUR and CUR.tok) or not cond_mode()
  if pc and tok then for _, k in ipairs(TOKEN_KEYS) do take_item(pc, D.items[k]) end end
end

local function on_deferred(m)   -- "not today": with an answer by condition this means the twin did not sound -> back to tokens
  if PENDING and not PENDING.tok and os.clock() - PENDING.at < 120 then
    HK.fail = HK.fail + 1
    dlog(string.format("DIPLO_COND fallback: reply by condition not shown (%s, %s) -> envoy tokens again this session", tostring(m.kind), tostring(PENDING.outcome)))
  end
end

local g_line = guarded("dialogue", function(dlg, line)
  if not D then return end
  world_sync()
  local sid = line:getStringID()
  local m = D.lines[sid]
  if not m then return end
  if m.role == "open" then on_open(dlg, line)
  elseif m.role == "propose" then on_propose(dlg, line, m.kind)
  elseif m.role == "commit" then on_commit(dlg, line, m)
  elseif m.role == "deferred" then on_deferred(m)
  elseif m.role == "close" then local _, pc = resolve_speakers(dlg, line); conv_clear(); if pc then clear_tokens(pc) end; CUR = nil
  elseif m.role == "duel_ask" then X3.on_ask(resolve_speakers(dlg, line))
  elseif m.role == "duel_start" then X3.on_start(resolve_speakers(dlg, line))
  elseif m.role == "duel_refused" then duel_codes_clear(); X3.ask = nil end
end)

---------------------------------------------------------------------------------------------- tick
local function token_sweep()   -- tokens must not outlive the conversation
  local now, keep = os.clock(), {}
  for _, g in ipairs(GIVEN) do
    if now - g.at >= (P.token_ttl_seconds or 90) then local pc = fresh(g.hp); if pc then pcall(take_item, pc, D.items[g.key]) end
    else keep[#keep + 1] = g end
  end
  GIVEN = keep
end

local function give_seal()
  if P.give_seal == false then return end
  local pcs = player_chars()
  for _, pc in ipairs(pcs) do if has_item(pc, D.items.seal) then return end end
  if pcs[1] then give_item(pcs[1], D.items.seal); dlog("Envoy's Seal given to the first player character") end
end

local g_apply = guarded("apply", function() while #QUEUE > 0 do apply(table.remove(QUEUE, 1)) end end)
local g_sweep = guarded("tokens", token_sweep)
local g_seal = guarded("seal", give_seal)
local g_hook = guarded("cond_init", hook_register)
local g_world = guarded("world", world_refresh)
local g_dscan = guarded("duel_scan", function() X3.scan() end)
local g_dstep = guarded("duel_step", function()   -- a tick error: the duel is reset, the tick is switched off
  local ok, err = pcall(X3.step)
  if not ok then X3.drop("step error"); error(err, 0) end
end)

local seen_at, ready, t_fast, t_slow, t_world = nil, false, 0, 0, 0
local function init()
  if ready then return true end
  if #player_chars() == 0 then seen_at = nil; return false end   -- lazy start: only after the player's characters appear
  local now = os.clock()
  seen_at = seen_at or now
  P = P or { start_delay_seconds = 5 }
  if now - seen_at < (P.start_delay_seconds or 5) then return false end
  if not (D and D.factions) then D = load_data() end   -- an offline test may have substituted data through _set_data
  if not D then error("kmm_diplo_data.lua not found") end
  if not (D.player_faction and D.factions) then error("kmm_diplo_data.lua has no faction data") end
  P = D.params or {}
  ready = true
  local n = 0; for _ in pairs(D.envoys or {}) do n = n + 1 end
  dlog(string.format("started: %d envoys, vanilla relations", n))
  g_seal()
  g_hook()
  return true
end
local g_init = guarded("init", init)

local function tick()
  do local GVb = rawget(_G, "KMM_Gov"); HK.loading = (GVb and GVb.busy and GVb.busy()) and true or false end
  world_sync()
  if not g_init() then return end
  local now = os.clock()
  if now - t_fast >= 1 then t_fast = now; g_apply(); if X3.cur then g_dstep() end end
  if now - t_slow >= 5 then t_slow = now; g_sweep() end
  if now - t_world >= (P.world_refresh_seconds or 4) then t_world = now; g_world(); g_dscan() end
end

if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function(...) local G = rawget(_G, "KMM_Gov"); if G and G.run then return G.run("diplo", tick, ...) else return tick(...) end end)) end
-- save loaded: the duel, cooldowns and conversations of the previous world are forgotten (handles/pointers of the previous one are not touched)
if Events and Events.on then Events.on("PlayerInterface::loadFromSerialise", guarded("duel_load", function()
  new_world("save loaded"); DS = { cool = {}, asked = {}, duel = { cd = {} } }
end)) end

local API = {
  on_line = function(dlg, line) g_line(dlg, line) end,
  evaluate = evaluate,                      -- pure estimate (offline tests, console)
  decide = function(fid, kind) return decide(fid, kind) end,
  queue = function() return QUEUE end,
  stats = function() return stats end,
  disabled = function() return DISABLED end,
  ready = function() return ready end,
  _tick = function() tick() end,
  _set_data = function(d) D = d; P = d.params or P end,
  _money = function() return player_money() end,   -- offline test: the player's money through a character
  world = function() return WV end,            -- S4: world condition flags (code -> bool), read only
  hook = function() return HK end,             -- S4: interception state (live, n, fail, asked)
  cond_mode = function() return cond_mode() end,
  _check = function(...) return on_check(...) end,   -- offline test of the hot path
  duel = function() return X3.cur end,                     -- X3: active duel { npc, pc, rec = { n, key }, fid, diff, t0 } or nil
  duel_stats = function() return X3.stats end,
}
KMM_Diplo = API
rawset(_G, "KMM_Diplo", API)
