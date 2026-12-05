-- KMM_Probe (2026-11-15): in-game self-check of the modules. STRICTLY read-only.
-- There are no separate test runs of the game: the start of each session becomes the test. start_s seconds after the player gets
-- characters (save load or new game), the module checks once the engine calls the build's mechanics stand on,
-- and writes one line per probe to logs/probe.log:
--   <date time> PROBE <name> ok|fail|absent|off <value or reason>   (off: module switched off by config, runtime_off)
--   <date time> PROBE summary ok=N fail=M absent=K pass=P ms=<sum> slow=<name>:<ms> off=O
-- repeat_s seconds later a second pass - only probes with warm (they depend on warm-up: message window, conductor model, zones,
-- module self-disable). After that it stays silent until the next load (PlayerInterface::loadFromSerialise).
-- What it must not do: spawn, createItem, addItem, addMessage, say, setRelation, write engine fields, write to the save. Only reads
-- and the presence of methods (addMessage, addItem, addSmell - it checks that the method exists, it is never called).
-- Each probe under its own pcall: an error in one -> its line is "fail", the rest go on. Probes run in portions over frames
-- (per_frame probes or frame_ms ms per frame), one log write per frame.
-- Crash guard (pcall does not catch a native crash): before a probe with engine calls its name is written to state/probe_kmmprobe.lock, afterwards
-- the lock is deleted. A lock at start = the previous session crashed in this probe -> state/probe_kmmprobe_<name>.off, the probe is skipped
-- for good (a fail line with the reason; delete the .off and the probe is on again). The module writes nothing to the save.
-- Reading: tools/session_report.py, section "Self-check" (fail/absent, comparison with the previous session).
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local P = {
  cfg = {
    start_s = 20,        -- real-time s after the player's characters appear until the first pass
    repeat_s = 300,      -- s after the first pass until the second (warm)
    check_s = 1,         -- how often to check while waiting whether player characters exist
    per_frame = 2,       -- at most this many probes per frame
    frame_ms = 3,        -- and no longer than this (after the first probe of the frame)
    max_pcs = 8,         -- player characters per probe
    max_items = 40,      -- items per price probe
    scan_r = 3000,       -- building scan radius (ore, ruins), as in KMM_Ore
    scan_max = 80,
    list_cap = 5000,     -- count limit of getCharacterUpdateList
    log = KMM_ROOT("C:/KenshiModMap/logs/probe.log"),
    sdir = KMM_ROOT("C:/KenshiModMap/state/"),
  },
  phase = "wait", pass = 0, t_chk = -1e9, t_seen = nil, t_next = nil, q = nil, qi = 1,
  res = {}, cnt = nil, buf = {}, offc = {}, lock_checked = false, dead = false, loads = 0, scan = nil, ms = 0, slow = nil,
}

local function clean(s)
  s = string.gsub(tostring(s), "[\r\n\t]", " ")
  if #s > 220 then s = s:sub(1, 217) .. "..." end
  return s
end
local function stamp() return os.date("%Y-%m-%d %H:%M:%S") end
function P.flush()
  if #P.buf == 0 then return end
  local lines = table.concat(P.buf, "\n") .. "\n"
  P.buf = {}
  pcall(function()
    local fh = io.open(P.cfg.log, "a")
    if fh then fh:write(lines); fh:close() end
  end)
end
function P.emit(name, st, val)
  P.buf[#P.buf + 1] = stamp() .. " PROBE " .. name .. " " .. st .. " " .. clean(val)
end
local function guarded(nm, fn)
  return function(...)
    if P.dead then return end
    local ok, err = pcall(fn, ...)
    if not ok then
      P.dead = true
      P.emit("internal", "fail", nm .. ": " .. tostring(err) .. " -> probe module off until restart")
      P.flush()
    end
  end
end

---------------------------------------------------------------------------------------------- read helpers
-- live player characters (a fresh list for each probe: pointers are not kept between frames)
local function pcs(max)
  local out = {}
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    if #out >= (max or P.cfg.max_pcs) then break end
    local okd, dead = pcall(function() return c:isDead() end)
    if okd and dead == false then out[#out + 1] = c end
  end
  return out
end
local function first_pc() return pcs(1)[1] end
local function xyz(c)
  local p = c:getPosition()
  return { x = p.x, y = p.y, z = p.z }
end
local function mod(name) local m = rawget(_G, name); return type(m) == "table" and m or nil end
local function num(v) return type(v) == "number" and v or nil end

-- building scan around a player character (one per pass; only numbers and strings are kept, the buffer is cleared at once)
function P.do_scan()
  if P.scan and P.scan.pass == P.pass then return P.scan end
  local lk = rawget(_G, "lektor")
  if not (lk and lk.new) then P.scan = { pass = P.pass, absent = "no lektor in _G (getObjectsWithinSphere needs a lektor buffer)" }; return P.scan end
  local pc = first_pc()
  if not pc then P.scan = { pass = P.pass, absent = "no player character" }; return P.scan end
  if not P.lbuf then P.lbuf = lk.new("RootObject*") end   -- one buffer per session (ContainersReference)
  local S = { pass = P.pass, n = 0, prod = 0, mining = 0, tpl = {}, fac = 0, nofac = 0, cont = 0, cont_free = 0, shops = 0, errs = 0, inv = 0, isc = 0, fstuff = 0 }
  local RR, C = mod("KMM_RelicRace"), mod("KMM_Conductor")
  local rule = RR and RR.ruin_rule
  local okpf, pf = pcall(function() return C.cfg().player_faction end)
  if not okpf then pf = nil end
  S.cont_held, S.cont_player, S.rule_errs, S.rule = 0, 0, 0, rule and "relicrace" or "absent"
  local buf = P.lbuf
  buf:clear()
  local ok, err = pcall(function()
        -- 6 arguments, as in KMM_Ore/KMM_RelicRace: the first is the output buffer, skipped in BindingsReference (ledger 2.1 item 9, game-verified)
    getGameWorld():getObjectsWithinSphere(buf, pc:getPosition(), P.cfg.scan_r, 0, P.cfg.scan_max, nil)   -- 0 = itemType.BUILDING
    for _, o in ipairs(buf) do
      local okb, b = pcall(function() return o:getHandle():getBuilding() end)
      if okb and b then
        S.n = S.n + 1
        local okp, pb = pcall(function() return b:getProductionBuilding() end)
        if okp and pb then
          S.prod = S.prod + 1
          local okl, lv = pcall(function() return pb._resourceMiningLevel end)   -- field, read only
          if okl and num(lv) and lv > 0 then
            S.mining = S.mining + 1
            if #S.tpl < 3 then
              local okg, sid = pcall(function() return b:getGameData().stringID end)
              if okg and type(sid) == "string" then S.tpl[#S.tpl + 1] = sid end
            end
          end
        end
        local okf, hf = pcall(function() return b:hasFaction() end)
        if okf and hf == true then S.fac = S.fac + 1 elseif okf and hf == false then S.nofac = S.nofac + 1 else S.errs = S.errs + 1 end
        local oks, shop = pcall(function() return b:isAShop() end)
        if oks and shop == true then S.shops = S.shops + 1 end
                -- T-001 H: crate = inventory and (isAContainer or storage getFunctionStuff), as in KMM_RelicRace; counters inv/isc/fstuff - root of containers=0
        local oki, cont = pcall(function()
          local inv = b:getInventory()
          if not inv then return false end
          S.inv = S.inv + 1
          local c1 = inv:isAContainer() == true
          if c1 then S.isc = S.isc + 1 end
          local okf, fs = pcall(function() return b:getFunctionStuff() end)
          local c2 = okf and fs ~= nil and not (okp and pb)   -- storage, not a workbench (pb - getProductionBuilding above)
          if c2 then S.fstuff = S.fstuff + 1 end
          return c1 or c2
        end)
        if oki and cont == true and not (oks and shop == true) then
          S.cont = S.cont + 1
          -- R10: "free" is KMM_RelicRace's own answer (settlement type, then holders of model towns), not just "no faction"
          local own
          if rule then local okr, o_ = pcall(rule, b, pf); if okr then own = o_ else S.rule_errs = S.rule_errs + 1 end end
          if own == false then S.cont_free = S.cont_free + 1 elseif own == true then S.cont_held = S.cont_held + 1
          elseif own == "player" then S.cont_player = S.cont_player + 1 end
        end
      end
    end
  end)
  buf:clear()
  if not ok then S.err = tostring(err) end
  P.scan = S
  return S
end

---------------------------------------------------------------------------------------------- probes
-- { name, function -> (ok|fail|absent, value), warm = second pass too, lock = crash guard (engine calls) }
local PROBES = {}
local function add(name, fn, warm, lock) PROBES[#PROBES + 1] = { name = name, fn = fn, warm = warm and true or false, lock = lock ~= false } end
-- module switched off by config (runtime_off; T-001 F: defined before the first probe, nemesis_worth/squad_template call it too): not a failure
local function gov_off(name)
  local G = rawget(_G, "KMM_Gov")
  local ok, v = pcall(function() return G and G.off and G.off(name) end)
  return ok and v == true
end


-- all mechanics: list of player characters (getAllPlayerCharacters, isDead, getName)
add("players", function()
  local n, alive, nm = 0, 0, nil
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    n = n + 1
    if n <= P.cfg.max_pcs then
      local okd, dead = pcall(function() return c:isDead() end)
      if okd and dead == false then
        alive = alive + 1
        if not nm then local okn, s = pcall(function() return c:getName() end); nm = okn and s or nil end
      end
    end
  end
  if n == 0 then return "fail", "getAllPlayerCharacters() is empty" end
  return "ok", string.format("n=%d alive=%d first=%s", n, alive, tostring(nm))
end)

-- Nemesis.worth / contempt / Traces "beggar" gate: core money (Character:getMoney, fallback Ownerships of the platoon)
add("money", function()
  local pc = first_pc()
  if not pc then return "absent", "no live player character" end
  local okc, cm = pcall(function() return pc:getMoney() end)
  local okp, pm = pcall(function() return pc:getPlatoon().me:getOwnerships():getMoney() end)
  local own = (okp and num(pm)) and tostring(pm) or ("n/a: " .. tostring(pm))
  if okc and num(cm) then return "ok", string.format("money=%d via=Character:getMoney ownerships=%s", cm, own) end
  if okp and num(pm) then return "ok", string.format("money=%d via=Ownerships (Character:getMoney: %s)", pm, tostring(cm)) end
  return "fail", "Character:getMoney: " .. tostring(cm) .. "; Ownerships:getMoney: " .. tostring(pm)
end)

-- Nemesis.worth: price of own items (InventoryItemBase:getValueAll, fallback getValueSingle x quantity)
add("item_value", function()
  local n, all, single, sum, err = 0, 0, 0, 0, nil
  for _, pc in ipairs(pcs()) do
    if n >= P.cfg.max_items then break end
    local ok, e = pcall(function()
      for _, it in ipairs(pc:getInventory():getAllItems()) do
        if n >= P.cfg.max_items then break end
        n = n + 1
        local okv, v = pcall(function() return it:getValueAll(false) end)
        if okv and num(v) then all = all + 1; sum = sum + v
        else
          err = err or tostring(v)
          local oks, s = pcall(function() return it:getValueSingle(false) * (tonumber(it.quantity) or 1) end)
          if oks and num(s) then single = single + 1; sum = sum + s end
        end
      end
    end)
    if not ok then err = err or tostring(e) end
  end
  if n == 0 then return err and "fail" or "absent", err and ("inventory unreadable: " .. err) or "no items on player characters" end
  local txt = string.format("items=%d getValueAll=%d getValueSingle=%d gear=%d", n, all, single, math.floor(sum))
  if all == n then return "ok", txt end
  if all + single == n then return "ok", txt .. " (fallback single: " .. tostring(err) .. ")" end
  return "fail", txt .. " unread=" .. (n - all - single) .. ": " .. tostring(err)
end)

-- Nemesis.worth itself (what contempt, Traces and Herds see)
add("nemesis_worth", function()
  if gov_off("nemesis") then return "off", "runtime_off (config)" end
  local NM = mod("KMM_Nemesis")
  if not (NM and type(NM.worth) == "function") then return "absent", "KMM_Nemesis.worth missing" end
  local C = mod("KMM_Conductor")
  local S = C and C.state and C.state()
    -- worth() reads the nickname from the Nemesis slot in the conductor model and creates the slot if missing: we do not call it before the first Nemesis tick
  if not (type(S) == "table" and type(S.ext) == "table" and S.ext.nemesis ~= nil) then return "absent", "Nemesis state slot not created yet" end
  local W = NM.worth()
  if type(W) ~= "table" then return "fail", "worth() returned nil (error inside N.worth)" end
  if W.money == nil then return "fail", "money unread: " .. tostring(W.txt) end
  return "ok", tostring(W.txt)
end, true)

-- Nemesis chronicle and Rumors journal: ManagementScreen.getSingleton() and the presence of addMessage (addMessage itself is not called)
add("management_screen", function()
  local MS = rawget(_G, "ManagementScreen")
  if MS == nil then return "absent", "no ManagementScreen class in _G" end
  local ms = MS.getSingleton()
  if not ms then return "fail", "ManagementScreen.getSingleton() = nil (window not created)" end
  local am = ms.addMessage
  local col = rawget(_G, "MessageLogColor")
  local okc, c0 = pcall(function() return col and col.ML_NORMAL end)
  if am == nil then return "fail", "singleton ok, addMessage missing" end
  return "ok", "singleton ok, addMessage=" .. type(am) .. " MessageLogColor=" .. ((okc and c0 ~= nil) and "yes" or "no")
end, true)

-- Nemesis reverse memory "who put you down": field Character.lastGuyWhoDefeatedMe (hand) -> getCharacter
add("defeated_by", function()
  local read, set, who, err = 0, 0, nil, nil
  for _, pc in ipairs(pcs()) do
    local okw, hd = pcall(function() return pc.lastGuyWhoDefeatedMe end)
    local werr = (not okw) and hd or nil   -- on a pcall error this is the error text, not a hand
    if okw then
      read = read + 1
      if hd ~= nil then
        local okn, isn = pcall(function() return hd:isNull() end)
        if okn and isn == false then
          set = set + 1
          if not who then
            local okc, nm = pcall(function() local ch = hd:getCharacter(); return ch and ch:getName() end)
            who = okc and nm or nil
          end
        elseif not okn then err = err or tostring(isn) end
      end
    else err = err or tostring(werr) end
  end
  if read == 0 then return err and "fail" or "absent", err or "no live player character" end
  return "ok", string.format("read=%d set=%d who=%s%s", read, set, tostring(who or "-"), err and (" note: " .. err) or "")
end)

-- hunger: Outlaws (theft weight when hungry), Nemesis (went down from hunger), Self: MedicalSystem isReallyHungry/isHungerKO/hunger
add("medical", function()
  local n, hungry, hko, hmin, miss = 0, 0, 0, nil, {}
  for _, pc in ipairs(pcs()) do
    local okm, med = pcall(function() return pc:getMedical() end)
    if okm and med then
      n = n + 1
      local ok1, v1 = pcall(function() return med:isReallyHungry() end)
      if ok1 and type(v1) == "boolean" then if v1 then hungry = hungry + 1 end else miss.isReallyHungry = tostring(v1) end
      local ok2, v2 = pcall(function() return med:isHungerKO() end)
      if ok2 and type(v2) == "boolean" then if v2 then hko = hko + 1 end else miss.isHungerKO = tostring(v2) end
      local ok3, v3 = pcall(function() return med.hunger end)
      if ok3 and num(v3) then hmin = math.min(hmin or v3, v3) else miss.hunger = tostring(v3) end
    else miss.getMedical = tostring(med) end
  end
  local keys = {}
  for k, v in pairs(miss) do keys[#keys + 1] = k .. "(" .. v .. ")" end
  table.sort(keys)
  if n == 0 then return next(miss) and "fail" or "absent", next(miss) and table.concat(keys, " ") or "no live player character" end
  local txt = string.format("n=%d reallyHungry=%d hungerKO=%d hunger_min=%s", n, hungry, hko, hmin and string.format("%.0f", hmin) or "?")
  if #keys > 0 then return "fail", txt .. " unread: " .. table.concat(keys, " ") end
  return "ok", txt
end)

-- Self/Gov/Town/Nemesis: Character:isInCombatMode(melee, ranged)
add("combat_mode", function()
  local n, inc, err = 0, 0, nil
  for _, pc in ipairs(pcs()) do
    local ok, v = pcall(function() return pc:isInCombatMode(true, true) end)
    if ok and v ~= nil then n = n + 1; if v then inc = inc + 1 end else err = err or tostring(v) end
  end
  if n == 0 then return err and "fail" or "absent", err or "no live player character" end
  return "ok", string.format("n=%d in_combat=%d", n, inc)
end)

-- Traces/Sync/Outlaws spawn: squad template KMM_Traces.tier_pick -> gamedata:getData(sid, SQUAD_TEMPLATE); createRandomSquad is NOT called
add("squad_template", function()
  if gov_off("traces") then return "off", "runtime_off (config)" end
  local T, C = mod("KMM_Traces"), mod("KMM_Conductor")
  if not (T and type(T.tier_pick) == "function") then return "absent", "KMM_Traces.tier_pick missing" end
  local S = C and C.state and C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return "absent", "conductor state not loaded" end
  local ids = {}
  for fid, f in pairs(S.F) do if type(f) == "table" and f.alive and not f.player then ids[#ids + 1] = tostring(fid) end end
  table.sort(ids)
  local ts = type(T.tier_stats) == "function" and T.tier_stats() or nil
  local p0 = type(ts) == "table" and ts.picks or nil
  local picked = {}
  for _, fid in ipairs(ids) do
    if #picked >= 3 then break end
    local oks, sid, tier = pcall(T.tier_pick, fid, 0)
    if oks and type(sid) == "string" and sid ~= "" then picked[#picked + 1] = { fid, sid, tostring(tier) } end
  end
  if p0 then ts.picks = p0 end   -- the Traces pick counter is not shifted by the probe
  if #picked == 0 then return "fail", "tier_pick gave no squad sid for " .. #ids .. " live factions" end
  local gd0 = getGameWorld().gamedata
  local good, bad = {}, {}
  for _, e in ipairs(picked) do
    local okd, gd = pcall(function() return gd0:getData(e[2], 52) end)   -- 52 = itemType.SQUAD_TEMPLATE (as in Traces)
    if okd and gd ~= nil then good[#good + 1] = e[1] .. ":" .. e[3] .. ":" .. e[2]
    else bad[#bad + 1] = e[1] .. ":" .. e[2] .. (okd and "=nil" or ("=" .. tostring(gd))) end
  end
  if #bad > 0 then return "fail", "getData(sid, 52) nil -> createRandomSquad would get nil #6: " .. table.concat(bad, ",") .. (#good > 0 and (" ok: " .. table.concat(good, ",")) or "") end
  return "ok", "templates found: " .. table.concat(good, ",")
end, true)

-- Gov snapshot, Nemesis/RelicRace "leader still alive": getCharacterUpdateList and :has (without dereference)
add("update_list", function()
  local set = getGameWorld():getCharacterUpdateList()
  if set == nil then return "fail", "getCharacterUpdateList() = nil" end
  local n = 0
  for _ in pairs(set) do n = n + 1; if n >= P.cfg.list_cap then break end end
  local pc = first_pc()
  if not pc then return "ok", string.format("n=%d has=not checked (no live player character)", n) end
  local okh, has = pcall(function() return set:has(pc) end)
  if not okh then return "fail", string.format("n=%d has(): %s", n, tostring(has)) end
  if has ~= true then return "fail", string.format("n=%d has(player)=%s (expected true)", n, tostring(has)) end
  return "ok", string.format("n=%d has(player)=true", n)
end, true)

-- L18 (town heat): the flag a fence's platoon carries, _iBuyStolenGoods. Reads it on one resident trader (field of the platoon, then of its .me)
-- and writes THE SAME value back once under the shared crash lock (KMM_Gov.probe_call "stolen_flag"): the one write of the probe set, no change
-- to the game. The sign `PROBE fence_flag ok field=platoon|me type=boolean value=... rewrite=ok` clears the town heat flip (KMM_Town fence_flip).
add("fence_flag", function()
  local set = getGameWorld():getCharacterUpdateList()
  if set == nil then return "fail", "getCharacterUpdateList() = nil" end
  local n, ch = 0, nil
  for c in pairs(set) do
    n = n + 1
    if n > P.cfg.list_cap then break end
    local ok, is = pcall(function() return not c:isDead() and c:isATrader() and c:isResident() and not c:isPlayerCharacter() end)
    if ok and is then ch = c; break end
  end
  if not ch then return "absent", "no resident trader loaded (n=" .. n .. ")" end
  local okp, p = pcall(function() return ch:getPlatoon() end)
  if not (okp and p) then return "fail", "getPlatoon: " .. tostring(p) end
  local function rd(h) local ok, v = pcall(function() return h._iBuyStolenGoods end); return ok and v or nil end
  local holder, field, v = p, "platoon", rd(p)
  if type(v) ~= "boolean" then
    local okm, m = pcall(function() return p.me end)
    local mv = okm and m and rd(m) or nil
    if type(mv) == "boolean" then holder, field, v = m, "me", mv end
  end
  if type(v) ~= "boolean" then return "fail", string.format("_iBuyStolenGoods unreadable: platoon=%s type=%s", tostring(rd(p)), type(v)) end
  local G = rawget(_G, "KMM_Gov")
  if not (G and G.probe_call) then return "fail", string.format("field=%s value=%s, no KMM_Gov.probe_call for the rewrite", field, tostring(v)) end
  local okw, res = G.probe_call("stolen_flag", function() holder._iBuyStolenGoods = v; return rd(holder) end)
  if not okw then return "fail", string.format("field=%s value=%s rewrite: %s", field, tostring(v), tostring(res)) end
  return "ok", string.format("field=%s type=boolean value=%s rewrite=%s", field, tostring(v), res == v and "ok" or ("read back " .. tostring(res)))
end)

-- Nemesis.worth, Traces bounty hunters: Character.crimes (BountyManager) getTotalBounty, _getHighestBountyFaction
add("bounty", function()
  local n, total, hi, err = 0, 0, nil, nil
  for _, pc in ipairs(pcs()) do
    local okb, b = pcall(function() local bm = pc.crimes; return bm:getTotalBounty() end)
    if okb and num(b) then
      n = n + 1; total = total + b
      if b > 0 and not hi then
        local okf, fid = pcall(function()
          local bm = pc.crimes
          local hf = bm:_getHighestBountyFaction()
          local gd = hf and (hf.data or hf:getData())
          return gd and gd.stringID
        end)
        hi = okf and fid or ("? " .. tostring(fid))
      end
    else err = err or tostring(b) end
  end
  if n == 0 then return err and "fail" or "absent", err or "no live player character" end
  return "ok", string.format("n=%d total=%d highest=%s", n, total, tostring(hi or "-"))
end)

-- all modules: game time getTimeStamp_inGameHours():getTotalDays()
add("game_time", function()
  local tod = getGameWorld():getTimeStamp_inGameHours()
  local d = tod:getTotalDays()
  if not num(d) then return "fail", "getTotalDays() = " .. type(d) end
  return "ok", string.format("days=%.2f", d)
end)

add("campaign_factions", function()
  if gov_off("conductor") then return "off", "runtime_off (config)" end
  local C = mod("KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return "absent", "conductor state not loaded" end
  local ok, facs = pcall(function() return getGameWorld().factionMgr:getAllFactions() end)
  if not ok then return "fail", "getAllFactions error; fallback=KC.S.F: " .. tostring(facs) end
  if not facs then return "fail", "getAllFactions returned nil; fallback=KC.S.F" end
  local seen, count, identified = {}, 0, 0
  local oki, err = pcall(function()
    for _, fo in pairs(facs) do
      count = count + 1
      local okf, fid = pcall(function() local gd = fo:getData() or fo.data; return gd and gd.stringID end)
      if okf and type(fid) == "string" then seen[fid] = true; identified = identified + 1 end
    end
  end)
  if not oki then return "fail", "getAllFactions iteration error; fallback=KC.S.F: " .. tostring(err) end
  local fallback = 0
  for fid in pairs(S.F) do if fid ~= (C.cfg().player_faction or "") and not seen[fid] then fallback = fallback + 1 end end
  return "ok", string.format("getAllFactions=%d identified=%d fallback=KC.S.F:%d", count, identified, fallback)
end, true)

-- T-010 (13): read-only probe for FactionRelations:getFactionRelation and delta-only relsync (never calls setRelation)
add("faction_relations", function()
  if gov_off("conductor") then return "off", "runtime_off (config)" end
  local C = mod("KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return "absent", "conductor state not loaded" end
  local fm = getGameWorld().factionMgr
  if not (fm and fm.getFactionByStringID) then return "absent", "factionMgr.getFactionByStringID missing" end
  local ids = {}
  for fid, f in pairs(S.F) do if type(f) == "table" and f.alive and not f.player then ids[#ids + 1] = tostring(fid) end end
  table.sort(ids)
  if #ids < 2 then return "absent", "fewer than 2 live factions" end
  local reads, samples, err = 0, {}, nil
  for i = 1, math.min(3, #ids - 1) do
    local a, b = ids[i], ids[i + 1]
    local oka, fa = pcall(function() return fm:getFactionByStringID(a) end)
    local okb, fb = pcall(function() return fm:getFactionByStringID(b) end)
    if oka and okb and fa and fb and fa.relations and fb.relations then
      local ok1, v1 = pcall(function() return fa.relations:getFactionRelation(fb) end)
      local ok2, v2 = pcall(function() return fb.relations:getFactionRelation(fa) end)
      if ok1 and ok2 and num(v1) and num(v2) then
        reads = reads + 1
        samples[#samples + 1] = string.format("%.0f/%.0f", v1, v2)
      else
        err = err or tostring(not ok1 and v1 or v2)
      end
    end
  end
  if reads == 0 then return err and "fail" or "absent", err or "getFactionRelation unreadable" end
  local rs = C.relsync_stats and C.relsync_stats() or {}
  return "ok", string.format("reads=%d sample=[%s] delta=%d abs=%d skip=%d aligned=%d",
    reads, table.concat(samples, ","), rs.dwr or 0, rs.awr or 0, rs.skip or 0, rs.aligned or 0)
end, true)

-- T-010 (20): read-only probe for FactionWarMgr.myTowns, TownBase:getFaction, Town.replacementTown and LINKN/capture-news state
add("town_owners", function()
  if gov_off("conductor") then return "off", "runtime_off (config)" end
  local C = mod("KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return "absent", "conductor state not loaded" end
  local fm = getGameWorld().factionMgr
  if not (fm and fm.getFactionByStringID) then return "absent", "factionMgr.getFactionByStringID missing" end
  local ids = {}
  for fid, f in pairs(S.F) do
    if type(f) == "table" and f.alive and not f.player and type(f.towns) == "table" and next(f.towns) ~= nil then
      ids[#ids + 1] = tostring(fid)
    end
  end
  table.sort(ids)
  local checked, towns, fac_ok, repl_ok, sample, err, repl_err = 0, 0, 0, 0, nil, nil, nil
  for i = 1, math.min(4, #ids) do
    local fid = ids[i]
    local okf, fo = pcall(function() return fm:getFactionByStringID(fid) end)
    local okl, list = false, nil
    if okf and fo then okl, list = pcall(function() return fo.warMgr and fo.warMgr.myTowns end) end
    if okl and list ~= nil then
      local okn, n = pcall(function() return #list end)
      if okn and num(n) then
        checked = checked + 1; towns = towns + n
        if n > 0 then
          for j = 1, math.min(n, 8) do
            if repl_ok > 0 then break end
            local okt, t = pcall(function() return list[j] end)
            if okt and t then
              local okg, sid = pcall(function() local gd = t:getGameData() or t.data; return gd and gd.stringID end)
              local oko, ofid = pcall(function() local f = t:getFaction(); local gd = f and (f:getData() or f.data); return gd and gd.stringID end)
              if oko and type(ofid) == "string" then fac_ok = fac_ok + 1 end
              local okr, tw, repl = pcall(function()
                local tw = t:isTown()
                return tw, tw and tw.replacementTown and tw.replacementTown.stringID or "-"
              end)
              if okr and tw ~= nil then repl_ok = repl_ok + 1
              elseif not okr then repl_err = repl_err or tostring(tw) end
              if not sample then sample = string.format("%s:fac=%s:repl=%s", tostring(okg and sid or "?"),
                tostring(oko and ofid or "-"), tostring(okr and repl or "-")) end
            elseif not okt then
              repl_err = repl_err or tostring(t)
            end
          end
        end
      else
        err = err or tostring(n)
      end
    end
  end
  if checked == 0 then return err and "fail" or "absent", err or "FactionWarMgr.myTowns unavailable" end
  if towns > 0 and fac_ok == 0 then return "fail", "TownBase:getFaction unreadable" end
  if towns > 0 and repl_ok == 0 then
    if repl_err then return "fail", "Town:isTown/replacementTown error: " .. repl_err end
    return "absent", "no Town sample (isTown returned nil)"
  end
  local ws = C.ws_stats and C.ws_stats() or {}
  local R = mod("KMM_Rumors")
  local cskip = (R and type(R.vstat) == "table" and R.vstat.cap_skip) or 0
  return "ok", string.format("fac=%d myTowns=%d getFaction=%d repl=%d sample=%s ws_active=%s ws_applied=%d no_var=%d cap_skip=%d",
    checked, towns, fac_ok, repl_ok, tostring(sample or "-"), tostring(ws.active == true), ws.applied_now or 0, ws.no_variant or 0, cskip)
end, true)

-- conductor model raised from a save/new game
add("world_model", function()
  if gov_off("conductor") then return "off", "runtime_off (config)" end
  local C = mod("KMM_Conductor")
  if not (C and C.state) then return "absent", "KMM_Conductor missing" end
  local S = C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return "fail", "KMM_Conductor.state() not loaded" end
  local n, alive = 0, 0
  for _, f in pairs(S.F) do n = n + 1; if type(f) == "table" and f.alive then alive = alive + 1 end end
  return "ok", string.format("factions=%d alive=%d day=%s events=%d", n, alive, tostring(C.day and C.day() or S.last_day), #(S.events or {}))
end, true, false)

-- RelicRace ruin survey ("free containers 0, owned 123"): player buildings with/without faction, non-shop containers
add("ruin_containers", function()
  local S = P.do_scan()
  if S.absent then return "absent", S.absent end
  if S.err then return "fail", "getObjectsWithinSphere scan: " .. S.err end
  return "ok", string.format("buildings=%d faction=%d no_faction=%d containers=%d free_containers=%d shops=%d inv=%d isAContainer=%d storage=%d rule=%s held=%d player=%d rule_err=%d%s", S.n, S.fac, S.nofac, S.cont, S.cont_free, S.shops,
    S.inv, S.isc, S.fstuff, S.rule, S.cont_held, S.cont_player, S.rule_errs,
    S.errs > 0 and (" hasFaction_err=" .. S.errs) or "")
end, true)

-- T-003 Veterans: bar gates from traces.json, the ws hook of the plugin is up and accepts these states (read only: no ws_set)
add("veterans_gate", function()
  if gov_off("veterans") then return "off", "runtime_off (config)" end
  local V = mod("KMM_Veterans")
  if not (V and V.gates) then return "absent", "KMM_Veterans missing" end
  local g = V.gates()
  if type(g) ~= "table" then return "fail", "traces.json has no veteran_ws" end
  local n, own, open, first = 0, 0, 0, nil
  local NV = mod("KMM_Native")
  for _, ws in pairs(g) do
    n = n + 1; first = first or ws
    if NV and NV.is_own_ws and NV.is_own_ws(ws) then own = own + 1 end
    if NV and NV.ws_get and NV.ws_get(ws) == true then open = open + 1 end
  end
  if n == 0 then return "fail", "no gates" end
  if not (NV and NV.available) then return "absent", "KMM_Native ws hook not available, gates=" .. n end
  if own < n then return "fail", string.format("gates=%d own=%d (ws_set refuses the rest, e.g. %s)", n, own, tostring(first)) end
  -- review S8: the gate works only if the engine asks the plugin about our states (hits) when it rolls a bar squad
  local okst, stt = pcall(function() return NV.stats and NV.stats() end)
  local hits = okst and type(stt) == "table" and tonumber(stt.hits) or -1
  local unm = okst and type(stt) == "table" and tonumber(stt.unmapped_calls) or -1
  return "ok", string.format("gates=%d own=%d open=%d hits=%d unmapped=%d", n, own, open, hits, unm)
end, true, false)

-- T-003 Predators (P2): the ambush holds the road through the engine squad job (Blackboard:addSquadJob, Y4); read only:
-- the method is there on the player's squad blackboard (no call). No smell probe: addSmell is gone with the smell.
add("ambush_squadjob", function()
  if gov_off("predators") then return "off", "runtime_off (config)" end
  local Pr = mod("KMM_Predators")
  if not Pr then return "absent", "KMM_Predators missing" end
  local c = first_pc()
  if not c then return "absent", "no player character" end
  local okb, bb = pcall(function() local ap = c:getPlatoon(); local pl = ap and ap.me; return pl and pl:getBlackboard() end)
  if not (okb and bb) then return "absent", "no squad blackboard" end
  local okm, fn = pcall(function() return bb.addSquadJob end)
  local okc, cl = pcall(function() return bb.clearAllTheJobs end)
  -- review 2 R7: by default the road is held by the own package (Pr.P.hold_package) through replaceAIPackage
  local P = Pr.P or {}
  if P.squadjob ~= true then
    local okr, rp = pcall(function() return bb.replaceAIPackage end)
    local gd
    pcall(function() gd = getGameWorld().gamedata:getData(P.hold_package, 72) end)
    if not (okr and rp ~= nil) then return "fail", "Blackboard.replaceAIPackage missing (ambush falls back to addOrder)" end
    if not gd or type(gd) == "string" then return "fail", "hold package " .. tostring(P.hold_package) .. " not in game data (ambush falls back to addOrder)" end
    return "ok", string.format("hold package %s loaded, replaceAIPackage=yes (squad job off)", tostring(P.hold_package))
  end
  if not (okm and fn ~= nil) then return "fail", "Blackboard.addSquadJob missing (ambush falls back to addOrder)" end
  return "ok", string.format("addSquadJob=yes clearAllTheJobs=%s", (okc and cl ~= nil) and "yes" or "no")
end, true, false)

-- T-003 Herds (P2): KMM_Traces.prey reads the NPC snapshot and a handle (read only, no spawn): weak NPC squads near the player
add("prey_scan", function()
  if gov_off("herds") then return "off", "runtime_off (config)" end
  local T = mod("KMM_Traces")
  if not (T and T.prey) then return "absent", "KMM_Traces.prey missing" end
  local c = first_pc()
  if not c then return "absent", "no player character" end
  local p = xyz(c)
  local h, info = T.prey(p.x, p.z, 20000, 2, nil)
  if not h then return "ok", "no weak NPC squad within 20000" end
  return "ok", string.format("weak squad %s of %s: %d/%d standing at %d", tostring(info and info.pkey), tostring(info and info.fid),
    info and info.standing or -1, info and info.n or -1, info and info.d or -1)
end, true)

-- T-003 shelter (P1): the town lookup KMM_Self uses after runAway (read only, no squad touched): the nearest town of the owner
-- nearest to the player in the conductor model, through that owner's FactionWarMgr:getNearestTown; plus the shelter counters and
-- the crash locks of the two new calls (state/probe_shelter_town, probe_shelter_target).
add("shelter_town", function()
  if gov_off("self") then return "off", "runtime_off (config)" end
  local S, C = mod("KMM_Self"), mod("KMM_Conductor")
  if not (S and S.stats) then return "absent", "KMM_Self missing" end
  if not (C and C.towns) then return "absent", "conductor towns missing" end
  local c = first_pc()
  if not c then return "absent", "no player character" end
  local p = xyz(c)
  local best, bd
  for _, i in ipairs(C.towns()) do
    if i.owner and i.x and i.z then
      local d = math.sqrt((i.x - p.x) ^ 2 + (i.z - p.z) ^ 2)
      if not bd or d < bd then best, bd = i, d end
    end
  end
  if not best then return "absent", "no owned town in the model" end
  local t = getGameWorld().factionMgr:getFactionByStringID(best.owner).warMgr:getNearestTown({ x = best.x, y = 0, z = best.z })
  local G = mod("KMM_Gov")
  local locks = (G and G.probe_ok) and string.format("town=%s target=%s", tostring(G.probe_ok("shelter_town")), tostring(G.probe_ok("shelter_target"))) or "no Gov.probe_ok"
  local st = S.stats()
  local cnt = string.format("shelter=%s none=%s fail=%s", tostring(st.shelter), tostring(st.shelter_none), tostring(st.shelter_fail))
  if not t then return "fail", string.format("getNearestTown of %s at %s gave nil; %s; %s", tostring(best.owner), tostring(best.name), cnt, locks) end
  local okn, nm = pcall(function() return t.name end)
  local okt, ty = pcall(function() return t.townType end)
  return "ok", string.format("%s -> %s (type %s, model %s at %.0f); %s; %s", tostring(best.owner), tostring(okn and nm), tostring(okt and ty),
    tostring(best.name), bd, cnt, locks)
end, true)

-- T-003 hunters (P1, stream relics hunters): loaded NPC squads near the player whose current vanilla package is a hunter one
-- (read only: Gov snapshot + Blackboard:getCurrentAIPackageName per platoon, at most 60 platoons)
local HUNT_PKG = { ["manhunters patrol"] = true, ["Slaver deliver to nearest depot"] = true, ["Cannibal patrol map (short range)"] = true,
                   ["Patrol map (short range) LOOTING"] = true, ["Patrol map reavers"] = true }
add("hunters_near", function()
  local G = mod("KMM_Gov")
  if not (G and G.snapshot) then return "absent", "KMM_Gov.snapshot missing" end
  local c = first_pc()
  if not c then return "absent", "no player character" end
  local p = xyz(c)
  local snap = G.snapshot(3.5)
  if type(snap) ~= "table" or type(snap.list) ~= "table" then
    local st = G.snapshot_stats and G.snapshot_stats() or {}
    return "fail", "no NPC snapshot: " .. tostring(st.last_err)
  end
  local seen, n, hunt, names = {}, 0, 0, {}
  for _, r in ipairs(snap.list) do
    local k = r.pkey
    if k and k ~= "" and not seen[k] and r.pl and r.x and (r.x - p.x) ^ 2 + (r.z - p.z) ^ 2 <= 8000 ^ 2 and n < 60 then
      seen[k] = true; n = n + 1
      local ok, nm = pcall(function() return r.pl:getBlackboard():getCurrentAIPackageName() end)
      if ok and HUNT_PKG[tostring(nm)] then hunt = hunt + 1; names[tostring(nm)] = (names[tostring(nm)] or 0) + 1 end
    end
  end
  local parts = {}
  for k, v in pairs(names) do parts[#parts + 1] = k .. "=" .. v end
  table.sort(parts)
  return "ok", string.format("squads=%d hunters=%d within 8000 [%s]", n, hunt, table.concat(parts, ", "))
end, true)

-- KMM_Town crafts/carriers ("carrier addItem failed"): the inventory and factory APIs exist (nothing is called);
-- T-003: carriers with a walk order reach the trader (walks/arrived from KMM_Town.stats)
add("carrier_api", function()
  local pc = first_pc()
  if not pc then return "absent", "no live player character" end
  local inv = pc:getInventory()
  if inv == nil then return "fail", "Character:getInventory() = nil" end
  local miss = {}
  for _, k in ipairs({ "addItem", "tryAddItem", "getItem", "removeItemDontDestroy_returnsItem", "getAllItems" }) do
    local okk, v = pcall(function() return inv[k] end)
    if not (okk and v ~= nil) then miss[#miss + 1] = "Inventory." .. k end
  end
  local okf, cf = pcall(function() local fa = getGameWorld().theFactory; return fa and fa.createItem end)
  if not (okf and cf ~= nil) then miss[#miss + 1] = "theFactory.createItem" end
  local TW = mod("KMM_Town")
  local tst = ""
  if TW and type(TW.status) == "function" then local oks, s = pcall(TW.status); tst = " town: " .. (oks and tostring(s) or ("status error " .. tostring(s))) end
  if TW and type(TW.stats) == "function" then   -- T-003: carriers walk on foot; orders exist but nobody arrives - a lever without effect
    local okw, s = pcall(TW.stats)
    if okw and type(s) == "table" and (s.walks or 0) >= 4 and (s.arrived or 0) == 0 then
      return "fail", string.format("porters ordered to walk never reached a trader: walks=%d arrived=%d timeout=%d (MOVE_CUS_ORDERED without effect?)",
        s.walks or 0, s.arrived or 0, s.walk_timeout or 0) .. tst
    end
  end
  if #miss > 0 then return "fail", "missing " .. table.concat(miss, ",") .. tst end
  return "ok", "Inventory addItem/tryAddItem/getItem/removeItemDontDestroy_returnsItem present, createItem present (not called)" .. tst
end, true)

-- KMM_Ore: what the engine sees - production buildings with _resourceMiningLevel near a player character (no writes)
add("ore_nodes", function()
  local S = P.do_scan()
  if S.absent then return "absent", S.absent end
  if S.err then return "fail", "getObjectsWithinSphere scan: " .. S.err end
  return "ok", string.format("buildings=%d production=%d mining=%d tpl=%s r=%d", S.n, S.prod, S.mining, #S.tpl > 0 and table.concat(S.tpl, ",") or "-", P.cfg.scan_r)
end, true)

-- conductor journal for the last game day
add("journal", function()
  if gov_off("conductor") then return "off", "runtime_off (config)" end
  local C = mod("KMM_Conductor")
  local S = C and C.state and C.state()
  if type(S) ~= "table" then return "absent", "conductor state not loaded" end
  local day = num(C.day and C.day()) or num(S.last_day) or 0
  local R = mod("KMM_Rumors")   -- T-003: how many of them went into rumours (say/merged)
  local idx
  if R and type(R.fn) == "table" and type(R.fn.told) == "function" then local okt, t = pcall(R.fn.told); idx = okt and type(t) == "table" and t or nil end
  local n, told, all = 0, 0, 0
  for _, ev in ipairs(S.events or {}) do
    all = all + 1
    if type(ev) == "table" and num(ev.day) and ev.day >= day - 1 then
      n = n + 1
      local v = idx and idx[tostring(ev.id)]
      if v == "say" or v == "merged" then told = told + 1 end
    end
  end
  local jn = (R and type(R.vstat) == "table") and R.vstat.journal or nil
  return "ok", string.format("day=%.1f events_24h=%d total=%d rumored=%s rumors_journal=%s", day, n, all, idx and tostring(told) or "n/a (no KMM_Rumors)", tostring(jn or "n/a"))
end, true, false)

-- mechanic health registry of the core (KMM_Gov.health_list: pause/retry instead of "off until restart"): how many mechanics, which are not ok and why
add("health_registry", function()
  local G = mod("KMM_Gov")
  if not (G and type(G.health_list) == "function") then return "absent", "KMM_Gov.health_list missing (no health registry)" end
  local list = G.health_list()
  if type(list) ~= "table" then return "fail", "health_list() returned " .. type(list) end
  local n, cnt, bad = 0, { ok = 0, pause = 0, retry = 0, off = 0 }, {}
  for _, r in ipairs(list) do
    if type(r) == "table" then
      n = n + 1
      local s = tostring(r.state)
      cnt[s] = (cnt[s] or 0) + 1
      if s ~= "ok" and #bad < 6 then
        bad[#bad + 1] = string.format("%s=%s(%s, fails=%s): %s", tostring(r.key), s, tostring(r.reason or "-"), tostring(r.total or r.fails or 0), clean(r.err or "-"):sub(1, 60))
      end
    end
  end
  local txt = string.format("mechanics=%d ok=%d pause=%d retry=%d off=%d", n, cnt.ok, cnt.pause, cnt.retry, cnt.off)
  if cnt.off > 0 or cnt.pause > 0 then return "fail", txt .. " | " .. table.concat(bad, "; ") end
  if #bad > 0 then return "ok", txt .. " | " .. table.concat(bad, "; ") end
  return "ok", txt
end, true, false)

-- are the modules alive: global, disabled(), *off* flags (self-disable by error), the reason if the module keeps one
-- (T-003 returned those removed in wave 1 on 18.11: Fates, Herds, Veterans, Predators, Rumors, Town, Ore)
local MODS = { "KMM_Conductor", "KMM_Gov", "KMM_Traces", "KMM_Self", "KMM_Nemesis", "KMM_Outlaws", "KMM_Deeds",
               "KMM_RelicRace", "KMM_RecruitRace", "KMM_Siege", "KMM_Diplo", "KMM_Stock", "KMM_Tempo", "KMM_Elite", "KMM_Native",
               "KMM_Veterans", "KMM_Fates", "KMM_Herds", "KMM_Predators", "KMM_Rumors", "KMM_Town" }   -- KMM_Ore retired 26.11 (T-016 step 5)
local function off_flags(m)
  local out, seen = {}, {}
  local function put(s) if not seen[s] then seen[s] = true; out[#out + 1] = s end end
  if type(m.disabled) == "function" then
    local d = m.disabled()
    if type(d) == "table" then
      for k, v in pairs(d) do if v then put(tostring(k) .. (type(v) == "string" and ("(" .. v .. ")") or "")) end end
    elseif d == true then put("disabled")
    elseif type(d) == "string" and d ~= "" then put("disabled(" .. d .. ")") end
  elseif m.disabled == true then put("disabled") end
  for _, inner in ipairs({ m, rawget(m, "_M"), rawget(m, "_N"), rawget(m, "_D") }) do
    if type(inner) == "table" then
      for k, v in pairs(inner) do
        if type(k) == "string" and v == true and (k == "off" or k:sub(-4) == "_off" or k:sub(-3) == "Off") then put(k) end
        if type(k) == "string" and k == "last_err" and type(v) == "string" then put("last_err(" .. v .. ")") end
      end
    end
  end
  table.sort(out)
  return out
end
for _, name in ipairs(MODS) do
  add("mod_" .. name:gsub("^KMM_", ""), function()
    local m = rawget(_G, name)
    if m == nil then return "absent", "not loaded (no global " .. name .. ")" end
    if type(m) ~= "table" then return "fail", "global " .. name .. " is " .. type(m) end
    if rawget(m, "retired") == true then return "ok", "retired by design" end
    local G = rawget(_G, "KMM_Gov")   -- switched off by config (runtime_off of wave ARCH): not a failure
    local okg, gv = pcall(function() return G and G.off and G.off(string.lower((name:gsub("^KMM_", "")))) end)
    if okg and gv == true then return "off", "runtime_off (config)" end
    local off = off_flags(m)
    if #off > 0 then return "fail", "self-disabled: " .. table.concat(off, ",") end
    return "ok", "loaded, nothing disabled"
  end, true, false)
end

---------------------------------------------------------------------------------------------- crash guard
local function lock_path() return P.cfg.sdir .. "probe_kmmprobe.lock" end
local function off_path(name) return P.cfg.sdir .. "probe_kmmprobe_" .. name .. ".off" end
function P.check_lock()   -- once per session: a lock from the previous session = it crashed in this probe
  if P.lock_checked then return end
  P.lock_checked = true
  pcall(function()
    local fh = io.open(lock_path(), "r")
    if not fh then return end
    local name = (fh:read("*l") or ""):match("^%s*([%w_]+)") or "?"
    fh:close()
    local o = io.open(off_path(name), "w")
    if o then o:write("disabled: previous session crashed during probe ", name); o:close() end
    os.remove(lock_path())
    P.offc[name] = true
  end)
end
function P.is_off(name)
  local v = P.offc[name]
  if v == nil then
    v = false
    pcall(function() local fh = io.open(off_path(name), "r"); if fh then fh:close(); v = true end end)
    P.offc[name] = v
  end
  return v
end

---------------------------------------------------------------------------------------------- execution
function P.run_one(pr)
  if pr.lock and P.is_off(pr.name) then
    P.emit(pr.name, "fail", "skipped: the game crashed during this probe in an earlier session (state/probe_kmmprobe_" .. pr.name .. ".off; delete it to retry)")
    P.cnt.fail = P.cnt.fail + 1; P.res[pr.name] = "fail"
    return
  end
  if pr.lock then pcall(function() local fh = io.open(lock_path(), "w"); if fh then fh:write(pr.name); fh:close() end end) end
  local t0 = os.clock()
  local ok, st, val = pcall(pr.fn)
  local dt = (os.clock() - t0) * 1000
  if pr.lock then pcall(os.remove, lock_path()) end
  if not ok then st, val = "fail", "error: " .. tostring(st)
  elseif st ~= "ok" and st ~= "fail" and st ~= "absent" and st ~= "off" then st, val = "fail", "probe returned " .. tostring(st) end
  if val == nil then val = "-" end
  P.emit(pr.name, st, val)
  P.cnt[st] = P.cnt[st] + 1
  P.res[pr.name] = st
  P.ms = P.ms + dt
  if not P.slow or dt > P.slow[2] then P.slow = { pr.name, dt } end
end
function P.start_pass(n)
  P.check_lock()
  P.pass = n
  P.q, P.qi = {}, 1
  for _, pr in ipairs(PROBES) do if n == 1 or pr.warm then P.q[#P.q + 1] = pr end end
  P.cnt = { ok = 0, fail = 0, absent = 0, off = 0 }
  P.ms, P.slow, P.scan = 0, nil, nil
  P.phase = "run"
end
function P.step()   -- a portion of probes for this frame
  local t0 = os.clock()
  local k = 0
  while P.qi <= #P.q do
    P.run_one(P.q[P.qi])
    P.qi = P.qi + 1
    k = k + 1
    if k >= P.cfg.per_frame or (os.clock() - t0) * 1000 >= P.cfg.frame_ms then break end
  end
  if P.qi > #P.q then
    P.buf[#P.buf + 1] = string.format("%s PROBE summary ok=%d fail=%d absent=%d pass=%d ms=%.1f slow=%s off=%d", stamp(), P.cnt.ok, P.cnt.fail, P.cnt.absent,
      P.pass, P.ms, P.slow and string.format("%s:%.1f", P.slow[1], P.slow[2]) or "-", P.cnt.off)
    P.q = nil
    if P.pass == 1 then P.phase, P.t_next = "between", os.clock() + P.cfg.repeat_s else P.phase = "done" end
  end
  P.flush()
end
function P.tick()
  local ph = P.phase
  if ph == "done" then return end
  if ph == "run" then return P.step() end
  local now = os.clock()
  if ph == "between" then
    if now >= P.t_next then P.start_pass(2); P.step() end
    return
  end
  if ph == "wait" then
    if now - P.t_chk < P.cfg.check_s then return end
    P.t_chk = now
    local okp, pc = pcall(first_pc)
    if okp and pc then P.phase, P.t_seen = "delay", now end
    return
  end
  if ph == "delay" and now - P.t_seen >= P.cfg.start_s then P.start_pass(1); P.step() end
end
function P.on_load()   -- save load: wait for characters again, two passes
  P.loads = P.loads + 1
  P.phase, P.pass, P.q, P.t_chk, P.t_seen, P.t_next, P.scan, P.buf = "wait", 0, nil, -1e9, nil, nil, nil, {}
end

KMM_Probe = {
  cfg = function() return P.cfg end,
  results = function() return P.res end,          -- name -> ok|fail|absent (last pass)
  phase = function() return P.phase, P.pass end,
  names = function() local o = {}; for i, pr in ipairs(PROBES) do o[i] = pr.name end; return o end,
  disabled = function() return P.dead and { probe = true } or {} end,
  _P = P,
  _probes = PROBES,
}

if rawget(_G, "Events") and Events.on then
  Events.on("GameWorld::charsUpdate", guarded("tick", function() local GVb = rawget(_G, "KMM_Gov"); if GVb and GVb.busy and GVb.busy() then return end; P.tick() end))
  Events.on("PlayerInterface::loadFromSerialise", guarded("load", function() P.on_load(); pcall(function() rawget(_G, "KMM_Gov").world_loaded_by_event("probe") end) end))
  local WLs = rawget(_G, "KMM_WorldLoaded") or { subs = {}, ev = {}, n = 0 }; rawset(_G, "KMM_WorldLoaded", WLs)   -- R1: shared list, called by KMM_Gov once per world epoch
  WLs.subs[#WLs.subs + 1] = { name = "probe", fn = function() P.on_load() end }   -- R1
end

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Probe ~= nil then rawset(_G, "KMM_Probe", KMM_Probe) end
