"""Offline test KMM_Herds: the far world (40 days: events, store glut, state size), materialisation near the player (limit 3, cooldown), self-disable. python -I -X utf8 build/KMM_Conductor/_dev/test_herds.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_herds_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Predators.lua", encoding="utf-8").read(), "KMM_Predators.lua")
run(open(B + r"\KMM_Herds.lua", encoding="utf-8").read(), "KMM_Herds.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
TP.bounty = { enabled = false }
local H, T = KMM_Herds, KMM_Traces
local pf = C.cfg().player_faction
PCS = {}; CHARS = {}
local ch = MKCH("PC1", pf or "player", 0, 0, { player = true, platoon = "player_squad" })
PCS[1] = ch; CHARS[1] = ch
local function pump(n, dday) for i = 1, n do CLOCK = CLOCK + 80; DAYV = DAYV + (dday or 0.0001); FIRE("GameWorld::charsUpdate", {}) end end
-- 1. data
local ok0 = pcall(function() H.tick() end)
DAYV = 5; pump(3)
local D = H.data()
check(D and #D.herds >= 6 and #D.herds <= 14, "herds 6..14: " .. tostring(D and #D.herds))
check(not H.disabled(), "not disabled after start")
local e = C.state().ext and C.state().ext.herds
check(e and e.h and next(e.h) ~= nil, "ext.herds created lazily")
-- 2. the far world: 40 days, without the player near; the town store
PCS[1].pos = nil
local function setpos(x, z) ch.getPosition = function() return { x = x, y = 0, z = z } end end
setpos(9e6, 9e6)
local stock = C.stock_state()
stock.towns = stock.towns or {}
for _, t in ipairs(C.towns()) do stock.towns[t.sid] = { q = { food = 8, lux = 8 }, tn = { food = 10, lux = 10 }, lv = { food = 0.8, lux = 0.8 } } end
local nstock = 0
for sid, s in pairs(stock and stock.towns or {}) do nstock = nstock + 1 end
local counts = {}
local before = #C.state().events
for d = 1, 40 do DAYV = 5 + d; pump(2, 0.0001) end
for i = before + 1, #C.state().events do local ev = C.state().events[i]; counts[ev.type] = (counts[ev.type] or 0) + 1 end
check(not (counts.herd_move or counts.herd_pred or counts.herd_hunt or counts.herd_glut), "far model days: no herd news")
check((H.stats().silent or 0) >= 8, "model moves counted: " .. tostring(H.stats().silent))
check(not H.disabled(), "not disabled after 40 days")
local moved = 0
for _, s2 in pairs(stock.towns) do if math.abs(s2.q.food - 8) > 0.001 then moved = moved + 1 end end
check(H.stats().glut == 0 and moved == 0, "no group, no cheaper meat: " .. moved)
local ser = C.serialize()
local es = C.state().ext.herds
local sz = #(function(v) local out = {}; local function w(x) if type(x) == "table" then for k, y in pairs(x) do out[#out + 1] = tostring(k); w(y) end else out[#out + 1] = tostring(x) end end; w(v); return table.concat(out) end)(es)
check(sz < 20000, "ext.herds size " .. sz)
check(type(ser) == "string" and ser:find("herds", 1, true), "ext.herds in serialized state")
-- 3. materialisation: the player at the herd of the first group
local h1 = D.herds[1]
-- we move the other herds far away: in real regions neighbouring herds may end up within near_r of h1, we check one herd
for i = 2, #D.herds do for _, w in ipairs(D.herds[i].route) do w.x = w.x + 9e6 end end
local day = DAYV
local hx, hz = H.pos(h1.id, day)
setpos(hx, hz)
local n0 = #SPAWNS
local hb0 = (T.stats().by_tag or {}).herd or 0   -- herds at (0,0) could have reached the player already in step 2 (real regions)
local gl0 = H.stats().glut
for k = 1, 5 do pump(30, 0.00001) end
local got = {}
for i = n0 + 1, #SPAWNS do got[#got + 1] = SPAWNS[i].fid .. "|" .. tostring(SPAWNS[i].sid) end
check(#SPAWNS > n0, "spawned near player: " .. #SPAWNS - n0)
local ng = 0; for tg, n in pairs((KMM_Traces.stats().by_tag) or {}) do if tostring(tg):sub(1, 4) == "herd" then ng = ng + n end end
check(ng <= 3, "<= 3 herd groups at once: " .. ng .. " (spawn calls " .. (#SPAWNS - n0) .. ", incl. Traces own)")
local herd_ok = false
for i = n0 + 1, #SPAWNS do if SPAWNS[i].fid == D.species[h1.species].fid then herd_ok = true end end
check(herd_ok, "herd species squad spawned: " .. table.concat(got, ","))
check(((T.stats().by_tag or {}).herd or 0) - hb0 == 1, "by_tag herd +1: " .. tostring(((T.stats().by_tag or {}).herd or 0) - hb0))
-- cooldown: once more on the same day nothing new from the same herd
local n1 = #SPAWNS
pump(40, 0.00001)
local again = 0
for i = n1 + 1, #SPAWNS do if SPAWNS[i].fid == D.species[h1.species].fid and (T.stats().by_tag or {}).herd - hb0 > 1 then again = again + 1 end end
check(((T.stats().by_tag or {}).herd or 0) - hb0 == 1, "cooldown: herd still +1: " .. tostring(((T.stats().by_tag or {}).herd or 0) - hb0))
check(#C.state().ext.herds.live <= 3, "live <= 3: " .. #C.state().ext.herds.live)
-- 3b. T-003: the herd's orders are persistent and do not target the player; a predator pack on the trail goes for a weak NPC squad, without prey - no pack
local JOBS = {}
local realreq = T.request
T.request = function(job) JOBS[#JOBS + 1] = job; return realreq(job) end
local herd_jobs = 0
for _, j in ipairs(JOBS) do if j.tag == "herd" then herd_jobs = herd_jobs + 1 end end
local hp
for _, hh in ipairs(D.herds) do if hh.pred and D.species[hh.pred] then hp = hh; break end end
check(hp ~= nil, "a herd with a predator species")
local e3 = C.state().ext.herds; e3.live = {}; e3.gcd = -1e9
for _, st in pairs(e3.h) do st.cd_herd = 1e9; st.cd_hunt = 1e9; st.cd_pred = nil end   -- only the pack may come now
local px, pz = H.pos(hp.id, DAYV - D.params.pred_delay)
setpos(px, pz)
local realprey = T.prey
T.prey = function() return nil end
pump(5, 0.00001)
local packs = 0; for _, j in ipairs(JOBS) do if j.tag == "herd_pred" then packs = packs + 1 end end
check(packs == 0 and H.stats().no_prey >= 1, "no weak squad near the trail -> no pack: " .. packs)
for _, st in pairs(e3.h) do st.cd_pred = nil end
PREYH = { toString = function() return "prey-hand" end }
T.prey = function(x, z, r, maxn, skip) return PREYH, { fid = "x", pkey = "k1", n = 3, standing = 1, d = 500 } end
pump(5, 0.00001)
local pj; for _, j in ipairs(JOBS) do if j.tag == "herd_pred" then pj = j end end
check(pj and pj.target_handle == PREYH and pj.pkg == "assault" and pj.persist == true and pj.target == nil,
      "pack goes after the prey with the vanilla assault package, persistent, not at the player")
check(H.stats().pred >= 1, "pred stat")
for _, j in ipairs(JOBS) do if j.target == "player" then check(false, "nobody aims at the player: " .. tostring(j.tag)) end end
T.prey = realprey
-- 3c. news and glut only for a spawned persistent group
do
  local ALIVE, rp = { k1 = true }, T.persistent
  T.persistent = function(k) return ALIVE[k] == true end
  local function herd_events() local out = {}; for _, ev in ipairs(C.state().events) do if tostring(ev.type):sub(1, 5) == "herd_" then out[#out + 1] = ev end end; return out end
  local got1
  T.request = function(j) got1 = j; return true end
  local function order()
    local e = C.state().ext.herds; e.live, e.bands, e.gcd, e.evd = {}, {}, -1e9, -1
    for _, st in pairs(e.h) do st.cd_herd, st.cd_hunt, st.cd_pred = 1e9, 1e9, 1e9 end
    e.h[h1.id].cd_herd = nil
    local x, z = H.pos(h1.id, DAYV); setpos(x, z)
    got1 = nil; H._materialize(DAYV)
    return e, x, z
  end
  local n0 = #herd_events()
  local e, x, z = order()
  check(got1 and got1.on_spawn and #herd_events() == n0, "a queued request tells nothing yet")
  got1.on_spawn({ {} }, x, z, {})
  check(#herd_events() == n0, "a temporary squad: no news")
  got1.on_spawn({ {} }, x, z, { "k1" })
  local ev = herd_events()[n0 + 1]
  check(ev and ev.type == "herd_move" and ev.squad == "k1", "spawned persistent herd: news with its platoon key")
  local function arrive()   -- to the waypoint the group walked to
    local g0 = H.stats().glut
    for _, b in ipairs(e.bands) do
      local N = #h1.route
      local t = (b.a + D.params.stay / 2) / N * D.params.cycle_days - (h1.off or 0)
      for _, s2 in pairs(stock.towns) do s2.q.food, s2.q.lux = 8, 8 end
      H._daily(t)
    end
    return H.stats().glut - g0
  end
  if #e.bands == 0 then   -- spawned at the waypoint: the glut came at once or there is no market in range
    check(true, "arrived at spawn")
  else
    ALIVE.k1 = nil
    check(arrive() == 0 and #e.bands == 0, "a lost group brings no meat")
    ALIVE.k1 = true
    e = order(); got1.on_spawn({ {} }, x, z, { "k1" })
    local had = #e.bands
    local d = arrive()
    check(had == 0 or (#e.bands == 0 and d <= 1), "a living group settles at its waypoint: " .. d)
  end
  T.persistent = rp
end
T.request = realreq
-- review 2 R5: the real T.prey skips animals and squads not hostile to the hunter faction (conductor rel < 0 or engine isEnemy)
do
  local function mk(an) local h = { toString = function() return "h" end }; return { ch = { isAnimal = function() return an end, getHandle = function() return h end } } end
  local function sq(fid, x, an) local a, b = mk(an), mk(an); a.fid, a.x, a.z = fid, x, 0; b.fid, b.x, b.z, b.down = fid, x, 0, true; return { a, b } end
  local G0 = rawget(_G, "KMM_Gov")
  local SN = { by_pkey = { beast = sq("fBeast", 100, true), friend = sq("fFriend", 200, false), foe = sq("fFoe", 900, false) } }
  rawset(_G, "KMM_Gov", { snapshot = function() return SN end })
  local rel0 = C.rel
  C.rel = function(a, b) if b == "fFoe" then return -60 end return 20 end
  local h, info = T.prey(0, 0, 5000, 2, { fHunter = true })
  check(h and info and info.pkey == "foe", "prey: animals and friends skipped, the hostile squad is taken: " .. tostring(info and info.pkey))
  C.rel = function() return 20 end
  local h2 = T.prey(0, 0, 5000, 2, { fHunter = true })
  check(h2 == nil, "prey: nobody hostile to the hunter -> none")
  local h3, i3 = T.prey(0, 0, 5000, 2, nil)
  check(h3 and i3.pkey == "friend", "prey without a hunter faction: the nearest weak human squad")
  C.rel = rel0
  rawset(_G, "KMM_Gov", G0)
end
-- 4. self-disable: a broken Traces.request
local oldreq = T.request
T.request = function() error("boom") end
H.reset(); local e2 = C.state().ext.herds; e2.live = {}; e2.gcd = -1e9
for _, st in pairs(e2.h) do st.cd_herd = nil; st.cd_pred = nil; st.cd_hunt = nil end
pump(40, 0.00001)
check(H.disabled(), "self-disable on error")
T.request = oldreq
RESULT = #FAILS == 0 and ("OK " .. N .. " events=" .. (counts.herd_move or 0) .. "/" .. (counts.herd_pred or 0) .. "/" .. (counts.herd_hunt or 0) .. "/" .. (counts.herd_glut or 0) .. " glut=" .. tostring(gl0) .. " stocktowns=" .. nstock .. " size=" .. sz) or ("FAIL: " .. table.concat(FAILS, "; "))
''', "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
