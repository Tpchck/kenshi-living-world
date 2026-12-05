-- KMM_Conductor_Base: part of KMM_Conductor (world conductor), run by KC._BOOT in KMM_Conductor.lua
-- A part of the world conductor (KMM_Conductor.lua assembles the parts and registers events). Line 1 is ASCII: the chunk name in tests.
-- Here: utilities, JSON and serialization, files and config, world state, chronicle and event bus (emit/subscribe/bus),
-- treaties and obligations, economy and relic modes, the "town - leader" pair index.
-- The part's code runs not at file load but in KC._BOOT() in KC._PARTS order (as a single file would),
-- once all parts are loaded - the KenshiLua file load order does not matter.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local KC = rawget(_G, "KMM_C_INT")   -- shared namespace of the conductor parts (former locals of the main chunk: KC.<name>)
if type(KC) ~= "table" then KC = { _SEG = {} }; _G.KMM_C_INT = KC end
if KC._booted then KC._SEG, KC._booted = {}, false end   -- scripts reloaded: collect the parts again
KC._SEG.Base = function()
KC.TAG = "[KMM_Conductor] "
KC.STATE_KEY = "kmm_conductor_state"
KC.VERSION = 4
KC.MAX_EVENTS = 300

function KC.log(msg)
  msg = KC.TAG .. tostring(msg)
  if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end
end

---------------------------------------------------------------------------------------------- JSON (minimal)
KC.json = {}
do
  local function skip(s, i) return s:find("[^ \t\r\n]", i) or #s + 1 end
  local esc = { ['"'] = '"', ["\\"] = "\\", ["/"] = "/", b = "\b", f = "\f", n = "\n", r = "\r", t = "\t" }
  local parse
  local function parse_string(s, i)
    local out, n, j = {}, 0, i + 1
    while true do
      local k = s:find('["\\]', j)   -- fast path: next quote or backslash, the run before it is copied whole
      if not k then error("unterminated string") end
      if k > j then n = n + 1; out[n] = s:sub(j, k - 1) end
      if s:byte(k) == 34 then
        if n == 0 then return "", k + 1 elseif n == 1 then return out[1], k + 1 end
        return table.concat(out), k + 1
      end
      local e = s:sub(k + 1, k + 1)
      n = n + 1
      if e == "u" then
        local code = tonumber(s:sub(k + 2, k + 5), 16)
        if code < 0x80 then out[n] = string.char(code)
        elseif code < 0x800 then out[n] = string.char(0xC0 + math.floor(code / 64), 0x80 + code % 64)
        else out[n] = string.char(0xE0 + math.floor(code / 4096), 0x80 + math.floor(code / 64) % 64, 0x80 + code % 64) end
        j = k + 6
      else out[n] = esc[e] or e; j = k + 2 end
    end
  end
  parse = function(s, i)
    i = skip(s, i)
    local c = s:sub(i, i)
    if c == "{" then
      local t = {}
      i = skip(s, i + 1)
      if s:sub(i, i) == "}" then return t, i + 1 end
      while true do
        local k
        k, i = parse_string(s, skip(s, i))
        i = skip(s, i)
        if s:sub(i, i) ~= ":" then error("':' expected at " .. i) end
        t[k], i = parse(s, i + 1)
        i = skip(s, i)
        local d = s:sub(i, i)
        if d == "}" then return t, i + 1 end
        if d ~= "," then error("',' expected at " .. i) end
        i = i + 1
      end
    elseif c == "[" then
      local t = {}
      i = skip(s, i + 1)
      if s:sub(i, i) == "]" then return t, i + 1 end
      while true do
        t[#t + 1], i = parse(s, i)
        i = skip(s, i)
        local d = s:sub(i, i)
        if d == "]" then return t, i + 1 end
        if d ~= "," then error("',' expected at " .. i) end
        i = i + 1
      end
    elseif c == '"' then return parse_string(s, i)
    elseif s:sub(i, i + 3) == "true" then return true, i + 4
    elseif s:sub(i, i + 4) == "false" then return false, i + 5
    elseif s:sub(i, i + 3) == "null" then return nil, i + 4
    else
      local num = s:match("^-?%d+%.?%d*[eE]?[-+]?%d*", i)
      if not num or num == "" then error("bad json at " .. i) end
      return tonumber(num), i + #num
    end
  end
  function KC.json.decode(s) local v = parse(s, 1); return v end
end

---------------------------------------------------------------------------------------------- serialization
function KC.ser(v, out)
  local t = type(v)
  if t == "table" then
    out[#out + 1] = "{"
    for k, x in pairs(v) do out[#out + 1] = "["; KC.ser(k, out); out[#out + 1] = "]="; KC.ser(x, out); out[#out + 1] = "," end
    out[#out + 1] = "}"
  elseif t == "string" then out[#out + 1] = string.format("%q", v)
  elseif t == "number" then out[#out + 1] = (v ~= v or v == math.huge or v == -math.huge) and "0" or string.format("%.6g", v)   -- no inf/nan
  elseif t == "boolean" then out[#out + 1] = tostring(v)
  else out[#out + 1] = "nil" end
end
function KC.serialize(v) local out = {}; KC.ser(v, out); return table.concat(out) end
function KC.deserialize(s, quiet)   -- quiet: do not write the error, return it as the second value (there is a fallback path)
  if type(s) ~= "string" or s == "" then return nil end
    -- PARSER (2026-11-13): in game a load gave "none (index)" - the string from the save was read, but loadstring did not turn it into a table
    -- (in KenshiLua loadstring is apparently restricted; offline the same string loads). Own parsing of the ser() format without loadstring.
  local pos, n = 1, #s
  local val
  local function num_at(i)
    local tok = s:match("^[%-%+%.%w#%(%)]+", i)
    if not tok then error("number at " .. i) end
    local v = tonumber(tok)
    if v == nil then v = (tok:find("INF") or tok:find("inf")) and (tok:sub(1, 1) == "-" and -math.huge or math.huge) or 0 end
    return v, i + #tok
  end
  local function str_at(i)   -- Lua 5.1 %q format: backslash + (backslash, quote, newline, r, ddd)
    local buf, j = {}, i + 1
    while true do
      local k = s:find('[\\"]', j)
      if not k then error("unterminated string at " .. i) end
      buf[#buf + 1] = s:sub(j, k - 1)
      if s:sub(k, k) == '"' then return table.concat(buf), k + 1 end
      local c = s:sub(k + 1, k + 1)
      if c == "\n" then buf[#buf + 1] = "\n"; j = k + 2
      elseif c == "r" then buf[#buf + 1] = "\r"; j = k + 2
      elseif c == "n" then buf[#buf + 1] = "\n"; j = k + 2
      elseif c:match("%d") then local d = s:match("^%d%d?%d?", k + 1); buf[#buf + 1] = string.char(tonumber(d)); j = k + 1 + #d
      else buf[#buf + 1] = c; j = k + 2 end
    end
  end
  val = function(i)
    local c = s:sub(i, i)
    if c == "{" then
      local t = {}
      i = i + 1
      while s:sub(i, i) == "[" do
        local k, v
        k, i = val(i + 1)
        if s:sub(i, i + 1) ~= "]=" then error("']=' expected at " .. i) end
        v, i = val(i + 2)
        if k ~= nil then t[k] = v end
        if s:sub(i, i) == "," then i = i + 1 end
      end
      if s:sub(i, i) ~= "}" then error("'}' expected at " .. i) end
      return t, i + 1
    elseif c == '"' then return str_at(i)
    elseif s:sub(i, i + 3) == "true" then return true, i + 4
    elseif s:sub(i, i + 4) == "false" then return false, i + 5
    elseif s:sub(i, i + 2) == "nil" then return nil, i + 3
    else return num_at(i) end
  end
  local okp, v = pcall(function() local r = val(pos); return r end)
  if okp and type(v) == "table" then return v end
  local perr = v
  local LS = rawget(_G, "loadstring") or rawget(_G, "load")
  local f, lerr = nil, "absent"
  if LS then local okc, f1, e1 = pcall(LS, "return " .. s, "@kmm_conductor_state"); if okc then f, lerr = f1, e1 else lerr = f1 end end
  if f then
    pcall(setfenv, f, {})
    local ok, lv = pcall(f)
    if ok and type(lv) == "table" then return lv end
  end
  local msg = string.format("deserialize failed: len=%d head=%q parser=%s loadstring=%s", n, s:sub(1, 40), tostring(perr), tostring(lerr))
  if quiet then return nil, msg end
  KC.log(msg)
  return nil
end

---------------------------------------------------------------------------------------------- files and config
function KC.mod_root()
  local ok, chunk, msg = pcall(loadfile, "__kmm_conductor_probe__.lua")
  if not ok or chunk then return nil end
  local dir = tostring(msg):match("no file under%s+(.+)$")
  if not dir then return nil end
  dir = dir:gsub("\\", "/"):gsub("%s+$", ""):gsub("/+$", "")
  local root = dir:gsub("/scripts$", "")
  if root == dir then return nil end
  return root
end
function KC.read_file(path)
  local ok, f = pcall(io.open, path, "r")
  if not (ok and f) then return nil end
  local s = f:read("*a"); f:close(); return s
end
function KC.append_file(path, line)
  local ok, f = pcall(io.open, path, "a")
  if not (ok and f) then return false end
  f:write(line, "\n"); f:close(); return true
end

KC.CFG, KC.P, KC.ROOT, KC.TIERS = nil
KC.JSON_MEMO = KC.JSON_MEMO or {}   -- path -> decoded table; one decode per file per session, the table is shared: consumers never write into it (Traces keeps its own TR.dead set)
function KC.load_json(fname, fallback)
  local cands = {}
  if KC.ROOT then cands[#cands + 1] = KC.ROOT .. "/" .. fname end
  cands[#cands + 1] = fallback
  for _, p in ipairs(cands) do
    local m = KC.JSON_MEMO[p]
    if m then return m, p end
    local s = KC.read_file(p)
    if s then
      local t0 = os.clock()
      local ok, v = pcall(KC.json.decode, s)
      if ok and type(v) == "table" then
        KC.JSON_MEMO[p] = v
        KC.log(string.format("json decode %s: %.0f ms, %d bytes", fname, (os.clock() - t0) * 1000, #s))
        return v, p
      end
      KC.log(p .. " unreadable: " .. tostring(v))
    end
  end
  return nil
end

---------------------------------------------------------------------------------------------- state
KC.S = nil
function KC.count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
function KC.clamp(x, a, b) if x < a then return a elseif x > b then return b end return x end
function KC.game_day()
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d end
  return nil
end

KC.seed_world = nil   -- world seed (defined in the "world v2" block)
function KC.fresh_state()
  local s = { version = KC.VERSION, last_day = -1, next_tick = nil, next_event = nil, next_id = 1, events = {}, pending = {}, resolved = {},
              F = {}, rel = {}, treaties = {}, next_tid = 1, dirty_rel = {}, free = {},
              stats = { signed = 0, signed_by = {}, broken = {}, mobilized = 0, captures = 0, raids = 0, fell = 0, betrayals = 0,
                        dispatch = 0, gear = 0, help = 0, failed_help = 0 },
              dispatch_day = -1, dispatch_today = 0,
              stock = {}, town = {}, loot = {} }   -- slots of KMM_Stock (town stores) and KMM_Town (a town at work); they write them themselves
  for fid, f in pairs(KC.CFG.factions) do
    local towns = {}
    for _, t in ipairs(f.towns or {}) do towns[t] = true end
    s.F[fid] = { wealth = f.wealth, wealth0 = math.max(1, f.wealth), strength = f.strength, strength0 = f.strength, towns = towns,
                 towns0 = #(f.towns or {}), ambition = f.ambition, relic = f.relic, mode = f.relic and "focused" or nil, alive = true,
                 trigger_day = -1000, mode_since = 0, opp = {}, trust = {}, player = f.player, townless = f.townless, arch = f.arch }
    if f.sleeper then s.F[fid].alive = false; s.F[fid].sleeper = true end   -- sleeping fragment: waits for a split/warlord
    s.rel[fid] = {}
    for b, v in pairs(f.rel or {}) do s.rel[fid][b] = v end
  end
  if KC.seed_world then KC.seed_world(s) end
  if KC.CFG.vassals then   -- VASSALS: starting vassals and regional alliances by lore (rules/vassals.json); without a relations burst and events
    for _, x in ipairs(KC.CFG.vassals.seed or {}) do
      local A, B = s.F[x.a], s.F[x.b]
      if A and B and A.alive and B.alive then
        local id = s.next_tid; s.next_tid = id + 1
        s.treaties[id] = { id = id, type = x.t, a = x.a, b = x.b, since = 0, term = 100000, active = true, why = x.why, seed = true }
        local fl = ({ vassal = 40, military = 40, defense = 30, nonaggression = 10, trade = 10 })[x.t] or 10   -- long-standing oath/alliance: relations and trust
        for _, pr in ipairs({ { x.a, x.b }, { x.b, x.a } }) do
          s.rel[pr[1]] = s.rel[pr[1]] or {}
          s.rel[pr[1]][pr[2]] = math.max(s.rel[pr[1]][pr[2]] or 0, fl)
          s.F[pr[1]].trust[pr[2]] = math.max(s.F[pr[1]].trust[pr[2]] or 0, 40)
        end
        s.stats.seeded = (s.stats.seeded or 0) + 1
      end
    end
  end
  return s
end

-- Display name of a faction for texts the player sees (T-011 A1). One helper for every module: the engine/FCS name first (the
-- game's own word, e.g. "Canhead Exiles"), then the model name, else nil. A raw sid ("5007288-Soulbody.mod") is never a name.
KC.GENERIC_BAND = "a band"
local ENGINE_NAMES = {}
function KC.sid_like(s) return type(s) == "string" and (s:find("%.mod$") ~= nil or s:find("%.base$") ~= nil or s:find("^%d+%-[%w_]+%.") ~= nil) end
-- PLAYER TEXTS: the shared helpers for every module (also through KMM_Conductor.*; Rumors uses them too).
-- Readable: ASCII, Latin, Greek and Cyrillic (lead bytes up to 211: the player may name his people in Cyrillic) and punctuation U+2010..U+2027. The rest (CJK etc.) -> \1.
local function mark_unreadable(s)
  local r = s:gsub("[\194-\244][\128-\191]*", function(c)
    local a, b, d = c:byte(1, 3)
    if a <= 211 or (a == 226 and b == 128 and d and d >= 144 and d <= 167) then return c end
    return "\1"
  end)
  return (r:gsub("\1[%s\1]*\1", "\1"))
end
-- a display name (faction, town, person) without editor notes and stray spaces; nil for a raw sid or an unreadable name
function KC.clean_name(s)
  if type(s) ~= "string" or s == "?" or KC.sid_like(s) or mark_unreadable(s):find("\1", 1, true) then return nil end
  s = s:gsub("%s*%b()", ""):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
  if s == "" then return nil end
  return s
end
-- a name in the middle of a sentence: "The Holy Nation" -> "the Holy Nation"
function KC.mid(n) return type(n) == "string" and (n:gsub("^The ", "the ")) or n end
-- the last pass over a finished English text: "The" inside a sentence, doubled article, stray spaces, unreadable names
local PLACE_BEFORE = { to = true, near = true, toward = true, towards = true, from = true, at = true, ["in"] = true, ["for"] = true }
function KC.tidy(s)
  if type(s) ~= "string" then return s end
  s = mark_unreadable(s):gsub("([%a]+) \1", function(w) return w .. (PLACE_BEFORE[w:lower()] and " a town" or " someone") end)
  s = s:gsub("\1", "someone")   -- after "to", "near", "for" and the like it reads as a place, elsewhere as a person or a band
  s = s:gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
  s = s:gsub("%f[%a]([Tt]he) [Tt]he ", "%1 ")
  s = s:gsub("([%l,'] )The (%u)", "%1the %2")
  s = s:gsub(" ([,;:!?])", "%1"):gsub(" %.(%s)", ".%1"):gsub(" %.$", ".")
  return (s:gsub("^%l", string.upper))
end
function KC.name_known(fid)
  if fid == nil then return nil end
  local f = KC.CFG and KC.CFG.factions and KC.CFG.factions[fid]
  if f and fid == KC.CFG.player_faction and type(f.name) == "string" and f.name ~= "" then return f.name end
  local hit = ENGINE_NAMES[fid]
  if hit then return hit end
  local ok, n = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid):getName() end)
  n = ok and KC.clean_name(n) or nil
  if n then ENGINE_NAMES[fid] = n; return n end
  return f and KC.clean_name(f.name) or nil
end
-- the model (FCS snapshot) name for matching by name: never the display name, which follows the engine (T-011)
function KC.cfg_name(fid) local f = KC.CFG and KC.CFG.factions and KC.CFG.factions[fid]; return (f and type(f.name) == "string") and f.name or "" end
function KC.name(fid) return KC.name_known(fid) or KC.GENERIC_BAND end
-- "the Holy Nation" / "the Hive" / "a band": the article for mid-sentence use; a name that already starts with "The" is not doubled.
function KC.the(fid)
  local n = KC.name_known(fid)
  if not n then return KC.GENERIC_BAND end
  if n:find("^[Tt]he ") then return "the " .. n:sub(5) end
  return "the " .. n
end
-- plural of a faction name (United Cities, Reavers): for the verb. Names that end in "s" but not "ss" or "us" are plural.
function KC.plural(n) return type(n) == "string" and n:find("[^s]s$") ~= nil and not n:find("us$") and not n:find("is$") end
-- verb agreement with a faction name: KC.verb(fid, "has", "have"); KC.their(fid) = "its" / "their". An unnamed band is singular.
function KC.fplural(fid)
  local f = KC.CFG and KC.CFG.factions and KC.CFG.factions[fid]
  local n = KC.name_known(fid)
  if not n then return false end   -- an unnamed band is singular
  if f and type(f.plural) == "boolean" then return f.plural end
  return KC.plural(n)
end
function KC.verb(fid, sing, plur) return KC.fplural(fid) and plur or sing end
function KC.their(fid) return KC.fplural(fid) and "their" or "its" end
-- T-007: town wall radius - one source for measuring (in_town), Traces (a point at the walls) and later T-006: radius from the engine (getRadius(),
-- stored into the town_info.r record at the first read), otherwise by town type (params.walls_r_type, an estimate before the read), otherwise params.walls_r.
function KC.town_walls_r(info)
  if info and tonumber(info.r) and info.r > 0 then return info.r end
  local p = (KC.CFG and KC.CFG.params) or {}
  local bt = p.walls_r_type
  if info and info.type ~= nil and type(bt) == "table" and tonumber(bt[tostring(info.type)]) then return tonumber(bt[tostring(info.type)]) end
  return tonumber(p.walls_r) or 1500
end
KC.WALLED = { [1] = true, [2] = true, [3] = true, [5] = true, [6] = true, [7] = true }   -- TownType with town walls (the rest: camps, shelters, outposts)
function KC.rel(a, b) return (KC.S.rel[a] and KC.S.rel[a][b]) or 0 end
function KC.set_rel(a, b, v)
  v = KC.clamp(math.floor(v + 0.5), -100, 100)
  if not KC.S.rel[a] then KC.S.rel[a] = {} end
  if not KC.S.rel[b] then KC.S.rel[b] = {} end
  local old = KC.S.rel[a][b] or 0
  if old ~= v or (KC.S.rel[b][a] or 0) ~= v then
    -- T-010 (13): starting relations belong to data (KMM_Behavior); record the pre-change baseline once so rs_write applies only our delta
    if KC.GL and KC.GL.rs_key then
      KC.S.relq = KC.S.relq or {}
      local k = KC.GL.rs_key(a, b)
      if KC.S.relq[k] == nil then
        KC.S.relq[k] = (KC.GL.rs_target and KC.GL.rs_target(a, b, old)) or old
      end
    end
    KC.S.rel[a][b], KC.S.rel[b][a] = v, v
    KC.S.dirty_rel[a .. "|" .. b] = true
  end
end
function KC.add_rel(a, b, dv) KC.set_rel(a, b, KC.rel(a, b) + dv) end
function KC.trust(a, b) return (KC.S.F[a].trust[b] or 0) end
function KC.add_trust(a, b, dv)
  KC.S.F[a].trust[b] = KC.clamp((KC.S.F[a].trust[b] or 0) + dv, -100, 100)
  KC.S.F[b].trust[a] = KC.clamp((KC.S.F[b].trust[a] or 0) + dv, -100, 100)
end
function KC.ntowns(f) return KC.count(f.towns) end
-- town and holding (farms/outposts/camps/towers): TownType from the data (gen_conductor.py -> town_info)
function KC.is_city(t) local i = KC.CFG.town_info and KC.CFG.town_info[t]; return i and i.kind == "city" end
function KC.ncities(f) local n = 0; for t in pairs(f.towns) do if KC.is_city(t) then n = n + 1 end end; return n end
function KC.town_dist(a, b)
  local A, B = KC.CFG.town_info and KC.CFG.town_info[a], KC.CFG.town_info and KC.CFG.town_info[b]
  if not (A and B and A.x and B.x) then return 0 end
  return math.sqrt((A.x - B.x) ^ 2 + (A.z - B.z) ^ 2)
end
function KC.capital(fid)
  local f = KC.S.F[fid]
  local c = KC.CFG.factions[fid] and KC.CFG.factions[fid].capital
  if c and f.towns[c] then return c end
  for t in pairs(f.towns) do if KC.is_city(t) then return t end end   -- capital lost: the new one is any remaining city
  return nil
end
function KC.power(fid)
  local f = KC.S.F[fid]
  if not f or not f.alive then return 0 end
  local mo = 1
  if f.morale and f.morale < 1 then mo = 1 - (((KC.P.links2 or {}).self or {}).morale_pen or 0.15) * (1 - f.morale) end   -- LINKS2: squad defeats (Self) slightly dampen morale
  return f.strength * ((f.mode == "mobilized") and KC.P.relic.mobilized_strength_mult or 1) * mo
end
function KC.engine_weak(fid)   -- T-010 (23): the engine's verdict of KMM_Bridge (dead platoons of a gang) is the one measure of a weak gang; nil = the Bridge has none
  local BR = rawget(_G, "KMM_Bridge")
  if type(BR) ~= "table" or not BR.weak then return nil end
  local ok, w = pcall(BR.weak)
  if ok and type(w) == "table" and w[fid] ~= nil then return w[fid] == true end
  return nil
end
function KC.is_weak(vic, other, ratio)   -- vic is weak: the Bridge says so for the gangs it watches, the model power ratio for the rest
  local ew = KC.engine_weak(vic)
  if ew ~= nil then return ew end
  return KC.power(vic) < ratio * KC.power(other)
end
function KC.near(a, r)
  local out = {}
  local src = KC.CFG.factions[a] and KC.CFG.factions[a].near
  if (not src or #src == 0) and KC.S.F[a] and KC.S.F[a].proxy and KC.CFG.factions[KC.S.F[a].proxy] then src = KC.CFG.factions[KC.S.F[a].proxy].near end
  for _, e in ipairs(src or {}) do
    if e[2] <= r and KC.S.F[e[1]] and KC.S.F[e[1]].alive then out[#out + 1] = e[1] end
  end
  return out
end

---------------------------------------------------------------------------------------------- chronicle and event bus
KC.DAY = 0
KC.GL = {}   -- GOALS (faction goals, role of strongholds): block before world_step
function KC.GL.epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
-- HEALTH (2026-11-15): failures of conductor functions go into the KMM_Gov registry (key KMM_Conductor.<name>): pause 1/5/30 min and retry instead of
-- "until restart". The flag t[f] = true stays (everyone who checked it before reads it); the pause key lives in the side table HPK (we do not
-- breed fields in t: flag tables list "what is off"). The entry point calls h_live: pause expired -> flag cleared (nil), one attempt;
-- h_done after a successful attempt tells the registry ok. No Gov - the old "until restart".
KC.GL.HPK = setmetatable({}, { __mode = "k" })   -- [flag table] = { [flag] = registry key }
KC.GL.HTR = setmetatable({}, { __mode = "k" })   -- [flag table] = { [flag] = key } - an attempt after the pause is under way
function KC.GL.h_gov() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
function KC.GL.h_up(key) local g = KC.GL.h_gov(); if not g then return true end; local ok, r = pcall(g.h_up, key); return (not ok) or r ~= false end
function KC.GL.h_ok(key) local g = KC.GL.h_gov(); if g then pcall(g.h_ok, key) end end
function KC.GL.h_fail(key, err) local g = KC.GL.h_gov(); if not g then return nil end; local ok, r = pcall(g.h_fail, key, err); if ok then return r end end
function KC.GL.h_off(key, why, kind) local g = KC.GL.h_gov(); if g and type(g.h_off) == "function" then pcall(g.h_off, key, why, kind) end end
function KC.GL.hside(T, t) local m = T[t]; if not m then m = {}; T[t] = m end; return m end
-- refusal: t[f] = true; pause in the registry -> returns the pause seconds; otherwise nil (until restart)
function KC.GL.h_down(t, f, key, err)
  t[f] = true
  KC.GL.hside(KC.GL.HTR, t)[f] = nil
  local p = KC.GL.h_fail(key, err)
  KC.GL.hside(KC.GL.HPK, t)[f] = (type(p) == "number") and key or nil
  return (type(p) == "number") and p or nil
end
-- permanent (no API / crash guard / verdict): flag without a pause key
function KC.GL.h_forever(t, f, key, why, kind)
  t[f] = true
  KC.GL.hside(KC.GL.HPK, t)[f] = nil; KC.GL.hside(KC.GL.HTR, t)[f] = nil
  KC.GL.h_off(key, why, kind)
end
-- entry point: true = off now; pause expired -> flag cleared, attempt
function KC.GL.h_live(t, f)
  if not t[f] then return false end
  local m = KC.GL.HPK[t]
  local key = m and m[f]
  if key and KC.GL.h_up(key) then t[f] = nil; m[f] = nil; KC.GL.hside(KC.GL.HTR, t)[f] = key; return false end
  return true
end
-- an attempt after the pause passed: ok to the registry (cheap if there was no pause)
function KC.GL.h_done(t, f)
  local m = KC.GL.HTR[t]
  local key = m and m[f]
  if key then m[f] = nil; KC.GL.h_ok(key) end
end
-- refusal with a log entry: what - name for the line; logf - the log function
function KC.GL.h_bad(t, f, key, err, what, logf)
  local p = KC.GL.h_down(t, f, key, err)
  local msg = what .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err)
  pcall(logf or function(m) _G.KMM_Conductor.guard_log(m) end, msg)
  return p
end
function KC.chronicle_line(ev)
  local f = { string.format("%.2f", ev.day or 0), tostring(ev.id), ev.type, ev.town_sid or "", ev.town_name or "",
              ev.a and KC.name(ev.a) or "", ev.b and KC.name(ev.b) or "", ev.leader_sid or "", ev.leader_name or "", ev.status or "applied", ev.text or "" }
  for i = 1, #f do f[i] = tostring(f[i]):gsub("[\t\r\n]", " ") end
  KC.append_file(KC.P.chronicle_path or KMM_ROOT("C:/KenshiModMap/logs/chronicle.log"), table.concat(f, "\t"))
end

KC.bus = nil  -- forward
KC.REMNANTS, KC.start_succession = nil   -- forward (world v2)

-- bus subscribers: KMM_Conductor.subscribe(pattern, fn) -> id; pattern = exact type, a prefix with "*" ("stock_*", "town_*") or "*".
-- Each subscriber is called under its own pcall: the first error disables only it (reason -> logs/debug.log), emit does not break.
-- The scenario director will subscribe here (future; there is none now). The RECENT ring of the last events is also for it - nobody reads it yet.
KC.SUBS, KC.SUB_NEXT, KC.SUB_DEPTH = {}, 1, 0
KC.RECENT, KC.RECENT_MAX = {}, 64
function KC.sub_log(msg)
  local line = os.date("%Y-%m-%d %H:%M:%S") .. " [KMM_Conductor] " .. msg
  pcall(KC.append_file, (KC.P and KC.P.guard and KC.P.guard.debug_log) or KMM_ROOT("C:/KenshiModMap/logs/debug.log"), line)
  KC.log(msg)
end
function KC.sub_match(pat, t)
  if pat == "*" then return true end
  if pat:sub(-1) == "*" then return t:sub(1, #pat - 1) == pat:sub(1, -2) end
  return pat == t
end
function KC.notify(ev)
  if not ev.hook then   -- hook_* (KMM_Gov hookbus counters) reach subscribers only: no ring entry, so they never push real events out
    KC.RECENT[#KC.RECENT + 1] = ev
    if #KC.RECENT > KC.RECENT_MAX then table.remove(KC.RECENT, 1) end
  end
  if KC.SUB_DEPTH >= 4 then return end   -- a subscriber emits from a subscriber: deeper than 4 levels we do not deliver (loop protection)
  KC.SUB_DEPTH = KC.SUB_DEPTH + 1
  local t = tostring(ev.type)
  for i = 1, #KC.SUBS do
    local s = KC.SUBS[i]
    if s and not KC.GL.h_live(s, "off") and KC.sub_match(s.pattern, t) then
      local ok, err = pcall(s.fn, ev)
      if not ok then KC.GL.h_bad(s, "off", "KMM_Conductor.sub:" .. tostring(s.pattern) .. "#" .. tostring(s.id), err, string.format("subscriber #%d (%s)", s.id, s.pattern), KC.sub_log)
      else KC.GL.h_done(s, "off") end
    end
  end
  KC.SUB_DEPTH = KC.SUB_DEPTH - 1
end
function KC.subscribe(pattern, fn)
  if type(pattern) ~= "string" or pattern == "" or type(fn) ~= "function" then error("subscribe(pattern:string, fn:function)", 2) end
  local id = KC.SUB_NEXT; KC.SUB_NEXT = KC.SUB_NEXT + 1
  KC.SUBS[#KC.SUBS + 1] = { id = id, pattern = pattern, fn = fn }
  return id
end
function KC.unsubscribe(id)
  for i = #KC.SUBS, 1, -1 do if KC.SUBS[i].id == id then table.remove(KC.SUBS, i); return true end end
  return false
end

-- REV2 (revision of the vision, 2026-11-12): traitor reputation, opportunism at a collapse, caution of the weak, joint raids, outcome of a base raid.
-- Parameters P.rev2 (defaults set at registration); each link in r2safe: the first error disables only it.
KC.REV2_OFF = {}
function KC.R2() return (KC.P and KC.P.rev2) or {} end
function KC.r2safe(nm, fn, ...)
  if KC.GL.h_live(KC.REV2_OFF, nm) then return nil end
  local ok, a, b = pcall(fn, ...)
  if not ok then KC.GL.h_bad(KC.REV2_OFF, nm, "KMM_Conductor.rev2_" .. nm, a, "rev2 " .. nm, KC.sub_log); return nil end
  KC.GL.h_done(KC.REV2_OFF, nm)
  return a, b
end

-- the visible KMM_Town chain (every 30 s in the player's town): not written to the journal/chronicle/save, otherwise it would crowd out wars and treaties
KC.EPHEMERAL = { town_craft = true, town_haul = true, town_delivered = true, town_caravan_loaded = true,
                    rout = true, rout_fate = true,   -- every lost fight: bus and subscribers only, never the journal or the save
                    ws_applied = true, ws_cleared = true, ws_skip = true, town_alarm = true,
                    self_retreat = true, self_surrender_attempt = true,
                    traveler_arrived = true, raid_scout = true, courier = true,
                    goal_done = true, pilgrimage = true, stronghold_hire = true, recruited = true }   -- ROADS: travellers, scouts, couriers   -- Self: frequent events, bus only   -- ws_*: LINKN (bus and subscribers, no journal)
KC.WSL = {}   -- LINKN: town owner change -> a real town variant through KMM_Native (block below, before ensure_slots)
KC.WS_TRIG = { town_captured = true, revolt = true, town_rejoined = true, leader_killed = true, leader_captured = true }
KC.react_impl, KC.REACT_OFF = nil   -- CORE reactions (defined below)
function KC.emit(ev)   -- ev.type is required; stock_*/town_* (KMM_Stock/KMM_Town) go the same way: journal, chronicle.log, bus, subscribers
  if type(ev) ~= "table" or type(ev.type) ~= "string" then error("emit(ev): ev.type must be a string", 2) end
  ev.day = ev.day or KC.DAY
  if ev.hook then KC.notify(ev); return ev end   -- KMM_Gov hookbus: counters for subscribers, no journal, chronicle, save or reaction
  if type(ev.text) == "string" then ev.text = KC.tidy(ev.text) end   -- every module's event text goes through this one pass
  local nc = KC.P._ncur   -- a native campaign was started for this pair on this day: the event is marked native (no Traces column needed)
  if nc and nc.day == KC.DAY and ev.a == nc.a and ev.b == nc.b and ev.native == nil then ev.native = true end
  ev.attacker, ev.defender = ev.a and KC.name_known(ev.a) or "", ev.b and KC.name_known(ev.b) or ""   -- "" = no name: consumers keep their own fallback
  if KC.EPHEMERAL[ev.type] then KC.bus(ev); KC.notify(ev); return ev end   -- frequent events of the visible chain: bus and subscribers only
  ev.id = KC.S.next_id; KC.S.next_id = KC.S.next_id + 1
  KC.S.events[#KC.S.events + 1] = ev
  if #KC.S.events > KC.MAX_EVENTS then table.remove(KC.S.events, 1) end
  if KC.WAR then KC.WAR.on_emit(ev) end   -- war news waits for its mark in the save (Sync)
  KC.chronicle_line(ev)
  KC.bus(ev)
  KC.notify(ev)
  KC.RX = KC.RX or {}   -- HEALTH: reaction flag (KC.REACT_OFF mirrors it for old readers)
  if KC.react_impl and not KC.GL.h_live(KC.RX, "off") then
    KC.REACT_OFF = nil
    local okr, er = pcall(KC.react_impl, ev)
    if not okr then KC.GL.h_bad(KC.RX, "off", "KMM_Conductor.react", er, "react"); KC.REACT_OFF = true
    else KC.GL.h_done(KC.RX, "off") end
  end
  if ev.type == "hunger_starved" and KC.hunger_death then pcall(KC.hunger_death, ev) end
  if KC.WS_TRIG[ev.type] and KC.WSL.on_event then KC.WSL.on_event() end
  if KC.GL.hook then KC.GL.hook(ev) end   -- GOALS: danger around strongholds
  return ev
end

function KC.relic_trigger(fid, why)
  local f = KC.S.F[fid]
  if not (f and f.relic and f.alive) then return end
    -- a reply to their own aggression is not a cause (otherwise mobilization is eternal); a cause is what came from outside
  if (why == "attacked" or why == "lost_town") and KC.DAY - (f.last_war or -1000) < (KC.P.relic.retaliation_days or 30) then return end
  f.trigger_day = KC.DAY; f.trigger_why = why
end

-- treaties ------------------------------------------------------------------------------
function KC.treaty_between(a, b, ttype)
  for _, t in pairs(KC.S.treaties) do
    if t.active and ((t.a == a and t.b == b) or (t.a == b and t.b == a)) and (not ttype or t.type == ttype) then return t end
  end
end
function KC.allies_of(fid, types)
  local out = {}
  for _, t in pairs(KC.S.treaties) do
    if t.active and types[t.type] and (t.a == fid or t.b == fid) then out[#out + 1] = { t = t, other = (t.a == fid) and t.b or t.a } end
  end
  return out
end
function KC.GL.banned(a, b)   -- VASSALS: hard treaty ban: rebel <-> the state he rebelled against (and its vassals/allies), lore wars, chaos
  if KC.TR and (KC.TR.is_member(a) or KC.TR.is_member(b)) then return true end   -- T-012 step 5: cannibal tribes sign no pacts
  local V = KC.CFG.vassals
  if not V or not a or not b then return false end
  if not KC.GL.NA then
    KC.GL.NA, KC.GL.NA_CL = {}, {}
    for _, p in ipairs(V.never_ally or {}) do KC.GL.NA[p[1] .. "|" .. p[2]] = true; KC.GL.NA[p[2] .. "|" .. p[1]] = true end
    for _, c in ipairs(V.closure or {}) do local st = {}; for _, x in ipairs(c.against or {}) do st[x] = true end; KC.GL.NA_CL[c.rebel] = st end
  end
  if KC.GL.NA[a .. "|" .. b] then return true end
  for _, pr in ipairs({ { a, b }, { b, a } }) do
    local cl = KC.GL.NA_CL[pr[1]]
    if cl then   -- live closure: the other side is now in a military/defence/vassal treaty with the rebel's enemy
      for _, t in pairs(KC.S.treaties) do
        if t.active and t.type ~= "trade" and t.type ~= "nonaggression" and (t.a == pr[2] or t.b == pr[2]) and cl[(t.a == pr[2]) and t.b or t.a] then return true end
      end
    end
  end
  return false
end
function KC.sign(ttype, a, b, why)
  if KC.GL.banned(a, b) then KC.S.stats.pact_blocked = (KC.S.stats.pact_blocked or 0) + 1; return nil end
  local T = KC.P.treaties
  local t = { id = KC.S.next_tid, type = ttype, a = a, b = b, since = KC.DAY, term = KC.DAY + (T.term_days[ttype] or 360), active = true, why = why }
  KC.S.next_tid = KC.S.next_tid + 1
  KC.S.treaties[t.id] = t
  KC.add_rel(a, b, T.relation_on_sign[ttype] or 10)
  KC.S.dirty_rel[a .. "|" .. b] = true   -- NATIVE_MAP item 5: treaty flags are written into RelationData
  KC.S.stats.signed = KC.S.stats.signed + 1
  KC.S.stats.signed_by[ttype .. ": " .. why] = (KC.S.stats.signed_by[ttype .. ": " .. why] or 0) + 1
  KC.emit({ type = "treaty_signed", a = a, b = b, treaty = ttype, text = string.format("%s and %s sealed a %s pact (%s).", KC.name(a), KC.the(b), ttype, why) })
  return t
end
function KC.break_treaty(t, why, betrayer)
  if not t.active then return end
  t.active = false
  KC.S.stats.broken[why] = (KC.S.stats.broken[why] or 0) + 1
  if betrayer then
    local other = (t.a == betrayer) and t.b or t.a
    KC.S.F[other].trust[betrayer] = KC.clamp(KC.trust(other, betrayer) + KC.P.treaties.trust_betrayal, -100, 100)
    KC.add_rel(t.a, t.b, KC.P.treaties.relation_on_betrayal)
    KC.S.stats.betrayals = KC.S.stats.betrayals + 1
    KC.emit({ type = "betrayal", a = betrayer, b = other, treaty = t.type, text = string.format("%s betrayed %s and broke their %s pact (%s).", KC.name(betrayer), KC.name(other), t.type, why) })
  else
    KC.emit({ type = "treaty_broken", a = t.a, b = t.b, treaty = t.type, text = string.format("The %s pact between %s and %s has ended (%s).", t.type, KC.name(t.a), KC.the(t.b), why) })
  end
end

-- obligations: an ally was attacked -> help by strength and price, otherwise - non-fulfilment (trust down, the treaty may collapse)
function KC.obligations(victim, attacker)
  for _, e in ipairs(KC.allies_of(victim, { defense = true, military = true, vassal = true })) do
    local t, ally = e.t, e.other
    if ally ~= attacker and KC.S.F[ally].alive and KC.DAY - (t.last_help or -1000) >= (KC.P.treaties.help_cooldown_days or 30) then
      t.last_help = KC.DAY
      local cost = KC.P.treaties.help_cost * KC.S.F[ally].strength
      local can = KC.power(ally) > 0.5 * KC.power(attacker) or KC.S.F[ally].wealth > 3 * cost
      if can and KC.rel(ally, attacker) < 30 then
        KC.S.F[ally].strength = KC.S.F[ally].strength - cost
        KC.S.F[victim].strength = KC.S.F[victim].strength + cost * 0.8
        KC.S.F[attacker].strength = KC.S.F[attacker].strength - cost * 0.5
        KC.add_trust(ally, victim, KC.P.treaties.trust_fulfilled)
        KC.add_rel(ally, attacker, -10)
        KC.S.stats.help = KC.S.stats.help + 1
        KC.emit({ type = "ally_help", a = ally, b = victim, foe = attacker, text = string.format("%s honoured %s pact and sent help to %s against %s.", KC.name(ally), KC.their(ally), KC.the(victim), KC.the(attacker)) })   -- ptr: key (faction id)
        if KC.S.F[victim].player then KC.S.pending_dispatch = { ally = ally, enemy = attacker, why = "defend" } end
      else
        KC.S.stats.failed_help = KC.S.stats.failed_help + 1
        KC.S.F[victim].trust[ally] = KC.clamp(KC.trust(victim, ally) + KC.P.treaties.trust_unfulfilled, -100, 100)
        if KC.trust(victim, ally) < KC.P.treaties.min_trust and not (t.type == "vassal" and ally == t.b) then KC.break_treaty(t, "unfulfilled obligation", ally)   -- VASSALS: a vassal's weakness does not break the oath
        else KC.emit({ type = "ally_failed", a = ally, b = victim, text = string.format("%s did not come to the aid of %s.", KC.name(ally), KC.the(victim)) }) end   -- ptr: key (faction id)
      end
    end
  end
end

KC.bus = function(ev)
  local B = KC.P.bus
  if ev.type == "raid" or ev.type == "town_captured" or ev.type == "attack_repelled" or ev.type == "leader_killed" or ev.type == "leader_captured"
     or ev.type == "attack_on_player" or ev.type == "base_raid" or ev.type == "base_campaign" or ev.type == "joint_raid" then   -- U2: base_campaign = a raid by campaign
    local att, vic = ev.a, ev.b
    if not (att and vic and KC.S.F[att] and KC.S.F[vic]) then return end
    KC.relic_trigger(vic, "attacked")
    if ev.type == "town_captured" then KC.relic_trigger(vic, "lost_town") end
    if ev.type ~= "attack_repelled" then KC.obligations(vic, att) end
    for _, f in ipairs(KC.near(vic, B.radius)) do
      if f ~= att and f ~= vic then
        local F = KC.S.F[f]
        if KC.power(f) < KC.power(att) and KC.rel(f, att) < 0 then F.strength = F.strength * (1 - B.fear_strength_cost) end   -- fear: defence
        if KC.is_weak(vic, f, B.weak_ratio) and KC.rel(f, vic) < 0 then F.opp[vic] = KC.DAY + B.opportunism_days end -- opportunism
        if KC.rel(f, att) <= -50 and KC.rel(vic, att) <= -50 then KC.add_rel(f, vic, B.common_enemy_rel) end                 -- common enemy
      end
    end
    local chaos = KC.CFG.factions[att] and KC.CFG.factions[att].relic == "spread_chaos"
    for fid, F in pairs(KC.S.F) do   -- relic ones: a threat to their goal
      if F.relic and F.alive and fid ~= att then
        if (F.relic == "hunt_chaos" and chaos) or (F.relic == "hunt_xenos" and KC.CFG.factions[att].relic == "guard_tomb") then KC.relic_trigger(fid, "goal_threat") end
      end
    end
  elseif ev.type == "betrayal" then   -- REV2: the treaty breaker loses reputation among neighbours; the victim's allies are colder to him
    KC.r2safe("betrayal_rep", function()
      local R, bt, vic = KC.R2(), ev.a, ev.b
      if not (bt and vic and KC.S.F[bt] and KC.S.F[vic]) then return end
      for _, f in ipairs(KC.near(bt, B.radius)) do
        local F = KC.S.F[f]
        if f ~= bt and f ~= vic and F.alive and not F.player then
          if KC.treaty_between(f, bt) or KC.rel(f, bt) > -50 then F.trust[bt] = KC.clamp(KC.trust(f, bt) + (R.betrayal_trust or -10), -100, 100) end
          if KC.treaty_between(f, vic) then KC.add_rel(f, bt, R.betrayal_ally_rel or -8) end
        end
      end
      KC.S.stats.rep_hits = (KC.S.stats.rep_hits or 0) + 1
    end)
  elseif ev.type == "revolt" or ev.type == "faction_split" or ev.type == "warlord_rose" or ev.type == "succession_crisis" then
    KC.r2safe("weak_opportunism", function()   -- REV2: the collapse of a power is a cause for ill-wishers (opportunism, as after a raid)
      local vic = (ev.type == "succession_crisis") and ev.a or ev.b
      if not (vic and KC.S.F[vic] and KC.S.F[vic].alive) then return end
      for _, f in ipairs(KC.near(vic, B.radius)) do
        if f ~= vic and f ~= ev.a and not KC.S.F[f].player and KC.rel(f, vic) < 0 and KC.is_weak(vic, f, B.weak_ratio * 1.5) then
          KC.S.F[f].opp[vic] = KC.DAY + B.opportunism_days
        end
      end
    end)
  elseif ev.type == "chaos_cult" then
    for fid, F in pairs(KC.S.F) do if F.relic == "hunt_chaos" and F.alive then KC.relic_trigger(fid, "goal_threat") end end
  elseif ev.type == "player_raid" then
        -- the player's allies join his raid if it pays (hostile to the target and have strength)
    local X = ev.b
    for _, e in ipairs(KC.allies_of(ev.a, { defense = true, military = true, vassal = true })) do
      local al = e.other
      if KC.S.F[al].alive and KC.rel(al, X) <= -30 and KC.power(al) > 0.3 * KC.power(X) and not KC.S.pending_dispatch then
        KC.S.pending_dispatch = { ally = al, enemy = X, why = "join raid" }
        KC.S.stats.joined = (KC.S.stats.joined or 0) + 1
        KC.emit({ type = "ally_joins", a = al, b = X, text = string.format("%s sent fighters to join the Nameless against %s.", KC.name(al), KC.the(X)) })
        break
      end
    end
  elseif ev.type == "faction_fell" then
    if KC.REMNANTS then KC.REMNANTS(ev.a) end
    for _, e in ipairs(KC.allies_of(ev.a, { defense = true, military = true, vassal = true, trade = true })) do KC.relic_trigger(e.other, "crisis") end
    for fid, F in pairs(KC.S.F) do if F.relic == "spread_chaos" then KC.relic_trigger(fid, "crisis") end end   -- the collapse feeds Chaos
  end
end

---------------------------------------------------------------------------------------------- economy and modes
function KC.economy()
  local E = KC.P.economy
  local kt = (KC.P.tick_days or 5) / 5   -- strength regen and tribute keep their daily pace on a shorter tick
  for fid, f in pairs(KC.S.F) do
    if f.alive and not f.player then
      local nc = KC.ncities(f)
      local nh = KC.ntowns(f) - nc
      local income = nc * (E.income_city or 8) + nh * (E.income_holding or 2) + (f.relic and (E.relic_income or 10) or 1)
      income = income + 2 * #KC.allies_of(fid, { trade = true })
      if f.townless then income = income + ((KC.P.goals or {}).camp_income or 3) + (f.founded or 0) * ((KC.P.goals or {}).found_income or 1.5) end   -- GOALS: the camp feeds its own
      local upkeep = f.strength * E.upkeep_per_strength * ((f.mode == "mobilized") and E.mobilized_upkeep_mult or 1)
            -- against a snowball: each town costs more, the more towns and the farther from the capital
      local cap_t = KC.capital(fid)
      for t in pairs(f.towns) do
        if KC.is_city(t) then
          upkeep = upkeep + (E.city_upkeep_base or 2) * (1 + nc * (E.city_upkeep_scale or 0.08))
          if cap_t then upkeep = upkeep + (E.dist_upkeep or 3) * KC.town_dist(t, cap_t) / 100000 end
        end
      end
      f.wealth = f.wealth + (income - upkeep)   -- per tick, not scaled by kt: the acts (raid loot, trade, recruit) come every tick too, so a 2-day tick drains and pays 2.5x per day; scaling only the income left the factions poor and the refill at 0.5 (test_world_cycle)
      if f.townless and f.wealth > ((KC.P.goals or {}).wealth_cap or 320) then f.wealth = (KC.P.goals or {}).wealth_cap or 320 end
      if f.wealth < E.min_wealth then f.strength = f.strength + f.wealth * 0.5; f.wealth = E.min_wealth end
      if f.relic then f.strength = math.max(f.strength, (E.relic_floor or 0.5) * f.strength0 * (((f.components or 100) < ((KC.P.know or {}).weak_below or 12)) and 0.3 or (((f.components or 100) < 30) and 0.6 or 1))) end   -- relic ones are few but stubborn
      local nt = KC.ntowns(f)
      if f.towns0 > 0 or nt > 0 then   -- rise / decline (for rumours): +-2 towns from the start, announced once
        if nt >= f.towns0 + 2 and not f.rise_told then f.rise_told = true; KC.emit({ type = "faction_rise", a = fid, text = string.format("%s %s strong: %d towns now.", KC.name(fid), KC.verb(fid, "grows", "grow"), nt) }) end
        if nt <= f.towns0 - 2 and not f.decline_told then f.decline_told = true; KC.emit({ type = "faction_decline", a = fid, text = string.format("%s %s losing ground: %d towns left.", KC.name(fid), KC.verb(fid, "is", "are"), nt) }) end
      end
      local cap = 15 + f.wealth * E.strength_per_wealth * 0.1 + KC.ncities(f) * 10 + (KC.ntowns(f) - KC.ncities(f)) * 3
      if f.metal_cap then cap = math.min(cap, math.max(15, f.metal_cap)) end   -- an army cannot be armed without metal: demand falls -> equilibrium
      f.strength = math.max(0, f.strength + E.strength_regen * kt * (cap - f.strength))
      local broken_ = KC.ntowns(f) == 0 and f.towns0 > 0 and f.wealth < (E.collapse_wealth or 25) and f.strength < (E.collapse_share or 0.35) * f.strength0
      if f.townless and f.strength < ((KC.P.goals or {}).camp_floor or 0.4) * f.strength0 then f.strength = ((KC.P.goals or {}).camp_floor or 0.4) * f.strength0 end   -- GOALS: the camp is replenished, the homeless do not die out
      if (f.strength < E.collapse_strength or broken_) and KC.ntowns(f) == 0 and not f.relic and not f.townless then
        f.alive = false
        KC.S.stats.fell = KC.S.stats.fell + 1
        for _, t in pairs(KC.S.treaties) do if t.active and (t.a == fid or t.b == fid) then t.active = false end end
        -- the engine keeps the faction's people on the roads, so the news names what the model lost, and a faction that rises and falls again
        -- is not news a second time (the event is still sent: refugees and warlords follow it)
        local again = f.fell_told == true
        f.fell_told = true
        KC.emit({ type = "faction_fell", a = fid, again = again or nil,
                  text = again and "" or string.format("%s %s lost the last foothold: their bands scattered.", KC.name(fid), KC.verb(fid, "has", "have")) })
      end
    end
  end
  for _, t in pairs(KC.S.treaties) do   -- vassal tribute
    if t.active and t.type == "vassal" and KC.S.F[t.a].alive and KC.S.F[t.b].alive then
      local d = KC.S.F[t.b].wealth * KC.P.treaties.tribute_share * kt
      KC.S.F[t.b].wealth = KC.S.F[t.b].wealth - d
      KC.S.F[t.a].wealth = KC.S.F[t.a].wealth + d
    end
  end
end

function KC.relic_modes()
  local R = KC.P.relic
  for fid, f in pairs(KC.S.F) do
    if f.relic and f.alive then
      if f.mode == "focused" and KC.DAY - f.trigger_day <= R.trigger_memory_days then
        f.mode, f.mode_since = "mobilized", KC.DAY
        KC.S.stats.mobilized = KC.S.stats.mobilized + 1
        KC.emit({ type = "mobilized", a = fid, text = string.format("%s %s mobilised (%s). Their warbands now walk openly.", KC.name(fid), KC.verb(fid, "has", "have"), f.trigger_why or "?") })
      elseif f.mode == "mobilized" and KC.DAY - f.trigger_day > R.demobilize_after_days then
        f.mode, f.mode_since = "focused", KC.DAY
        KC.emit({ type = "demobilized", a = fid, text = string.format("%s %s withdrawn to their own concerns again.", KC.name(fid), KC.verb(fid, "has", "have")) })
      end
    end
  end
end

function KC.treaties_review()
  local T = KC.P.treaties
  for id, t in pairs(KC.S.treaties) do   -- AUDIT-B: inactive treaties older than a year are deleted (otherwise the save grows without limit)
    if not t.active then
      t.off = t.off or KC.DAY
      if KC.DAY - t.off > (T.prune_days or 360) then KC.S.treaties[id] = nil end
    end
  end
  for _, t in pairs(KC.S.treaties) do
    if t.active then
      if not (KC.S.F[t.a].alive and KC.S.F[t.b].alive) then t.active = false
      elseif KC.rel(t.a, t.b) < T.break_rel then KC.break_treaty(t, "interests diverged")
      elseif KC.DAY >= t.term then
        if KC.rel(t.a, t.b) >= 20 and KC.trust(t.a, t.b) >= 0 then t.term = KC.DAY + (T.term_days[t.type] or 360)
        else KC.break_treaty(t, "term expired") end
      end
    end
  end
  for _, f in pairs(KC.S.F) do   -- trust slowly returns to zero; distrust goes three times slower
    for o, v in pairs(f.trust) do
      if v > 0 then f.trust[o] = math.max(0, v - T.trust_decay_per_tick) elseif v < 0 then f.trust[o] = math.min(0, v + T.trust_decay_per_tick * 0.3) end
    end
  end
end

---------------------------------------------------------------------------------------------- actions (utility)
KC.PAIRS_BY_TOWN = {}
KC.TOWN_NAME = {}
KC.ROLE, KC.SITE, KC.ORIG_OWNER = {}, {}, {}
KC.TOTAL_CITIES = 0
function KC.pairs_index()
  for _, I in pairs(KC.CFG.town_info or {}) do if I.kind == "city" then KC.TOTAL_CITIES = KC.TOTAL_CITIES + 1 end end
  for fid, f in pairs(KC.CFG.factions) do for _, t in ipairs(f.towns or {}) do KC.ORIG_OWNER[t] = fid end end
  for k, list in pairs(KC.CFG.roles or {}) do KC.ROLE[k] = {}; for _, fid in ipairs(list) do KC.ROLE[k][fid] = true end end
  for _, k in ipairs({ "drugs", "drug_ban", "slavers", "slave_markets", "anti_slavers", "thieves", "fences", "technopriests" }) do KC.ROLE[k] = KC.ROLE[k] or {} end
  for _, st in ipairs(KC.CFG.sites or {}) do KC.SITE[st.sid] = st end
  for _, c in ipairs(KC.CFG.towns or {}) do
    KC.TOWN_NAME[c.town_sid] = c.town_name
    if c.enabled then KC.PAIRS_BY_TOWN[c.town_sid] = KC.PAIRS_BY_TOWN[c.town_sid] or {}; table.insert(KC.PAIRS_BY_TOWN[c.town_sid], c) end
  end
  for _, f in pairs(KC.CFG.factions) do
    for i, t in ipairs(f.towns or {}) do KC.TOWN_NAME[t] = KC.TOWN_NAME[t] or (f.town_names or {})[i] end
  end
end

function KC.leader_outcome(town_sid, attacker, defender)
  local list = KC.PAIRS_BY_TOWN[town_sid]
  if not list then return false end
  for _, c in ipairs(list) do
    if not KC.S.resolved[c.leader_sid] and not KC.S.pending[c.leader_sid] then
      local typ = (math.random() < KC.P.outcome.capture_share) and "leader_captured" or "leader_killed"
      local ev = KC.emit({ type = typ, a = attacker, b = defender, town_sid = c.town_sid, town_name = c.town_name, leader_sid = c.leader_sid,
                        leader_name = c.leader_name, status = "pending",
                        text = string.format("Word spreads that %s %s when %s struck at %s.", c.leader_name,
                          typ == "leader_killed" and "fell" or "was taken prisoner", KC.name(attacker), c.town_name) })
      KC.S.pending[c.leader_sid] = ev.id
      if KC.start_succession then KC.start_succession(defender, c.leader_name .. (typ == "leader_killed" and " fell" or " was captured"), c.leader_sid) end
      return true
    end
  end
  return false
end

function KC.FPOS(fid)   -- centre of a faction; for an activated fragment without own towns - the parent's centre
  local c = KC.CFG.factions[fid]
  if c and c.x then return c.x, c.z end
  local f = KC.S.F[fid]
  local pc = f and f.proxy and KC.CFG.factions[f.proxy]
  if pc and pc.x then return pc.x, pc.z end
  return nil
end
end
if KC._BOOT then KC._BOOT() end
