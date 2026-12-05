"""World cycle proof (docs/ideas/world-cycle.md section 3): the real Conductor population, Stock store model and Tempo death decision over two game years for every town, at hunger pace 1 and 8, with shocks. python -I -X utf8 build/KMM_Conductor/_dev/test_world_cycle.py -> OK + bands."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import tempfile

DLL = _lh.DLL
TB = KMM_ROOT + "/build/KMM_Tempo/scripts/init"
SB = (KMM_ROOT + "/build/KMM_Stock/scripts").replace("\\", "/")
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_famine_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
run("math.randomseed(20261113)", "seed")
# the engine's string hash is seeded per run, so pairs() order differs run to run and the seeded draws land on other factions: iterate in key order (test only)
run(r'''
do
  local rawpairs, tsort, tostr, ty = pairs, table.sort, tostring, type
  function pairs(t)
    if ty(t) ~= "table" or getmetatable(t) then return rawpairs(t) end
    local ks, n = {}, 0
    for k in rawpairs(t) do n = n + 1; ks[n] = k end
    tsort(ks, function(a, b) local ta, tb = ty(a), ty(b); if ta ~= tb then return ta < tb end; if ta == "string" or ta == "number" then return a < b end; return tostr(a) < tostr(b) end)
    local i = 0
    return function() while i < n do i = i + 1; local k = ks[i]; local v = t[k]; if v ~= nil then return k, v end end end
  end
end
''', "det_pairs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(TB + "/kmm_tempo.lua", encoding="utf-8").read(), "kmm_tempo.lua")
import sys
DAYS = int(os.environ.get("CYCLE_DAYS", "730"))
run(r'''
SB = "''' + SB + r'''"
DAYS = ''' + str(DAYS) + r'''
package.path = SB .. "/?.lua;" .. package.path
local M = dofile(SB .. "/kmm_stock_model.lua")
local C = KMM_Conductor
local T = KMM_Tempo
local function skeys(t) local k = {}; for x in pairs(t) do k[#k + 1] = x end; table.sort(k); return k end
local NLOAD = 12   -- residents per town the death decision looks at (worst case: every town is loaded)
local function once(pace, seed)
  local deaths_hook = 0
  math.randomseed(seed)
  C.reset()
  local CF = C.cfg().params
  CF.traces.first_hour_traces = 0; CF.traces.arrive_enabled = false; CF.ws_slice = 1e9; CF.rng_fixed = true
  CF.first_tick_days = nil; CF.first_event_after_days = 1e9
  C.advance(1)
  local S = C.state()
  C.stock_state()
  M.init(S.stock, S, C.cfg())
  -- as in the game: KMM_Stock (spend/add of the real model) is bound to the same S.stock the model uses
  rawset(_G, "KMM_Stock", { spend = function(t, c, u) return M.spend(S.stock, t, c, u) end, add = function(t, c, u) return M.add(S.stock, t, c, u) end })
  local HG = T._hg
  HG.deaths, HG.fdeaths, HG.fcount, HG.deaths_day, HG.stats = {}, {}, {}, 0, { starved = 0, death_brake = 0 }
  HG.pace, HG.pace_n = pace, 99
  local cfg = T.cfg
  local own = {}
  local function owners() own = {}; for fid, f in pairs(S.F) do if f.alive and not f.player then for t in pairs(f.towns) do own[t] = fid end end end end
  local towns = skeys(C.cfg().town_info)
  local base_pop, below, back_ok, back_bad = {}, {}, 0, 0
  local worlds, mindeaths, shock = {}, 0, {}
  local maxday_world, maxday_town, dead_total = 0, 0, 0
  local recov_days = {}
  local function world_pop() local p, p0 = 0, 0; for _, t in ipairs(towns) do local tw = S.town[t]; if type(tw) == "table" and tw.pop and own[t] then p = p + tw.pop; p0 = p0 + tw.pop0 end end; return p, p0 end
  local famine_region, sacked, cut_from, cut_to = nil, nil, 200, 320
  local emitted = 0
  local rd = CF.roads
  for d = 2, DAYS do
    owners()
    -- shocks
    if d == 100 and not sacked then   -- a sacked farm town: the richest food producer of a faction changes hands
      local best, bq
      for _, t in ipairs(towns) do local s = S.stock.towns[t]; if s and own[t] and (not bq or s.q.food > bq) then best, bq = t, s.q.food end end
      local a = own[best]; local b
      for _, fid in ipairs(skeys(S.F)) do if fid ~= a and S.F[fid].alive and not S.F[fid].player then b = fid; break end end
      if best and b then S.F[a].towns[best] = nil; S.F[b].towns[best] = true; sacked = best end
    end
    rd.caravans = not (d >= cut_from and d < cut_to)   -- a war cuts the caravan roads
    if d == 300 then   -- a famine region: the nearest 14 towns to one centre lose most of their food
      local c = towns[math.floor(#towns / 3)]; local I = C.cfg().town_info[c]
      local list = {}
      for _, t in ipairs(towns) do local J = C.cfg().town_info[t]; if J.x and I.x then list[#list + 1] = { t, (J.x - I.x) ^ 2 + (J.z - I.z) ^ 2 } end end
      table.sort(list, function(x, y) return x[2] < y[2] end)
      famine_region = {}
      for i = 1, math.min(14, #list) do local s = S.stock.towns[list[i][1]]; if s then s.q.food = s.q.food * 0.05; s.lv.food = s.q.food / s.tn.food; famine_region[#famine_region + 1] = list[i][1] end end
    end
    C.advance(d)
    owners()
    for t in pairs(below) do if not own[t] then below[t] = nil end end
    M.day(S.stock, S, d, function(ev) if ev and ev.type then pcall(C.emit, ev) end end)
    -- Tempo: meals and the death decision for the residents of every town (worst case, all loaded)
    HG.deaths_day = 0
    local fc = {}
    for _, t in ipairs(towns) do local tw = S.town[t]; local f = own[t]; if f and type(tw) == "table" and tw.pop then fc[f] = (fc[f] or 0) + math.floor(NLOAD * tw.pop / tw.pop0 + 0.5) end end
    HG.fcount = fc
    local dtotal = 0
    for _, t in ipairs(towns) do
      local tw, f, s = S.town[t], own[t], S.stock.towns[t]
      if f and type(tw) == "table" and tw.pop and s and s.tn and s.tn.food and s.tn.food > 0 then
        base_pop[t] = base_pop[t] or tw.pop0
        local n = math.floor(NLOAD * tw.pop / tw.pop0 + 0.5)
        local q = s.q.food
        if q / s.tn.food >= cfg.meal_store_floor then
          C.stock_spend(t, "food", math.min(cfg.meal_day_share, n * 0.75 * cfg.meal_share))
          s.short_d = 0
        else
          s.short_d = (s.short_d or 0) + 1
          local grace = T.grace_hours(pace, q, s.tn.food, false)
          if grace <= 24 * s.short_d then
            for _ = 1, n do
              local why, dz, df = T.death_brake(t, f, false, d)
              if why then HG.stats.death_brake = HG.stats.death_brake + 1; break end
              dz.n = dz.n + 1; if df then df.n = df.n + 1 end; HG.deaths_day = HG.deaths_day + 1
              pcall(C.emit, { type = "hunger_starved", fid = f, town_sid = t, town_name = t })
              dtotal = dtotal + 1
            end
          end
        end
        local r = tw.pop / tw.pop0
        if r < 0.5 then
          if not below[t] then below[t] = { d = d, p0 = tw.pop } end
        elseif below[t] then recov_days[#recov_days + 1] = d - below[t].d; below[t] = nil end
        local dz = HG.deaths[t]; if dz and dz.day == d and dz.n > maxday_town then maxday_town = dz.n end
      end
    end
    dead_total = dead_total + dtotal
    if dtotal > maxday_world then maxday_world = dtotal end
    if d % 30 == 0 then local p, p0 = world_pop(); worlds[#worlds + 1] = p / p0 end
  end
  do local ty = {}; for _, e in ipairs(S.events) do ty[e.type] = (ty[e.type] or 0) + 1 end; local out = {}; for k, v in pairs(ty) do out[#out + 1] = k .. '=' .. v end; table.sort(out); print('  events ' .. table.concat(out, ' ')) end
  local p, p0 = world_pop()
  local minr, nbelow, sumfac = 9, 0, {}
  for _, t in ipairs(towns) do local tw = S.town[t]; if own[t] and type(tw) == "table" and tw.pop then local r = tw.pop / tw.pop0; if r < minr then minr = r end; if r < 0.5 then nbelow = nbelow + 1 end end end
  local stuck, maxrec = 0, 0
  for t, b in pairs(below) do if DAYS - b.d >= 180 and S.town[t].pop <= b.p0 + 0.5 then stuck = stuck + 1 end; if os.getenv and false then end; local ss, tw = S.stock.towns[t], S.town[t]; local I = C.cfg().town_info[t]; print(string.format('  stuck %s kind=%s type=%s own=%s pop=%.2f food lv=%.2f since d%d', t, tostring(I.kind), tostring(I.type), tostring(own[t]), tw.pop / tw.pop0, ss.lv.food, b.d)) end
  for _, x in ipairs(recov_days) do if x > maxrec then maxrec = x end end
  local s = string.format("pace %d seed %d: world pop %.3f of base at end; monthly min %.3f max %.3f; first90 %.3f last90 %.3f; deaths %d (S.stats.hunger_deaths %s) max/day world %d town %d; towns under 0.5 now %d (stuck %d) min ratio %.2f; recoveries %d longest %d d; brakes %d",
    pace, seed, p / p0, math.min(table.unpack(worlds)), math.max(table.unpack(worlds)), (worlds[1] + worlds[2] + worlds[3]) / 3, (worlds[#worlds] + worlds[#worlds - 1] + worlds[#worlds - 2]) / 3,
    dead_total, tostring(S.stats.hunger_deaths), maxday_world, maxday_town, nbelow, stuck, minr, #recov_days, maxrec, HG.stats.death_brake)
  print("CYCLE " .. s)
  if tonumber(S.stats.hunger_deaths or 0) ~= dead_total then print('FAIL hunger deaths not all in the population model') ; error('hook') end
  return { end_ = p / p0, f90 = (worlds[1] + worlds[2] + worlds[3]) / 3, l90 = (worlds[#worlds] + worlds[#worlds - 1] + worlds[#worlds - 2]) / 3, mw = maxday_world, mt = maxday_town, stuck = stuck, maxrec = maxrec, minr = minr }
end
local bad = {}
for _, pace in ipairs({ 1, 8 }) do
  local r = once(pace, 20261129 + pace)
  if r.l90 < r.f90 * 0.85 then bad[#bad + 1] = "pace " .. pace .. ": steady fall " .. r.f90 .. " -> " .. r.l90 end
  if r.mw > T.cfg.death_cap_day or r.mt > T.cfg.death_cap_town then bad[#bad + 1] = "pace " .. pace .. ": caps broken" end
  if r.stuck > 2 then bad[#bad + 1] = "pace " .. pace .. ": " .. r.stuck .. " towns still under 0.5 after 180 days without gain (a chronic-deficit town may rest at the brake, at most 2)" end
  if r.minr < 0.25 - 1e-6 then bad[#bad + 1] = "pace " .. pace .. ": floor 0.25 broken " .. r.minr end
end
for _, b in ipairs(bad) do print("FAIL " .. b) end
if #bad > 0 then error("cycle fails: " .. #bad) end
''', "cycle")
print("OK")
