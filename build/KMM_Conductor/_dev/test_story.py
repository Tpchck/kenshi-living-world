"""Офлайн-тест STORY (акты мира) дирижёра (LuaJIT из KenshiLua, без игры).
python -I -X utf8 build/KMM_Conductor/_dev/test_story.py   → «OK n checks», код 1 при провале.
Пути C:/KenshiModMap/logs/ перенаправлены во временную папку."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import sys
import tempfile

DLL = _lh.DLL
SCRIPT = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Conductor.lua")
TMP = tempfile.mkdtemp(prefix="kmm_story_").replace("\\", "/")
# params come from the tracked rules (not from a possibly stale build output): the merged file goes to TMP
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "build")); import conductor_data as _cd  # noqa: E402,E702
open(TMP + "/conductor.json", "wb").write(_cd.dumps(_cd.load()).encode("utf-8"))

L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st, settop=True)


run(f'''
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "{TMP}/"):gsub("^C:/KenshiModMap/state/", "{TMP}/"):gsub("^C:/KenshiModMap/build/KMM_Conductor/conductor.json$", "{TMP}/conductor.json"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", "{TMP}/"); return __rr(p) end
KenshiLua = {{ log = function(s) end }}
Events = {{ h = {{}} }}
function Events.on(n, f) Events.h[n] = f end
function getGameWorld() error("no game") end
function getPlayerInterface() error("no game") end
''', "stubs")
for _f in sorted(__import__("glob").glob(SCRIPT.replace("KMM_Conductor.lua", "KMM_Conductor*.lua"))): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(r'''
N, FAILS = 0, {}
local function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
local CFG = C.cfg()
local P = CFG.params
local base_raid = P.utility.weights.raid.expansion
local base_inc = P.chaos.incursion_chance
math.randomseed(11)
C.reset(); C.story_reset()
local d = 0
local function adv(n) for _ = 1, n do C.advance(d); d = d + 1 end end
adv(3)
local st = C.story_state()
check(type(st) == "table" and st.act == CFG.params.story.start, "story starts in start act")
check(#st.hist == 1, "hist has first act")
-- квiет: множитель chaos.incursion_chance = 0.5 с силой k
local k = st.k.quiet
check(math.abs(P.chaos.incursion_chance - base_inc * (1 + (0.5 - 1) * k)) < 1e-9, "quiet act scales chaos.incursion_chance")
adv(2)
check(math.abs(P.chaos.incursion_chance - base_inc * (1 + (0.5 - 1) * k)) < 1e-9, "apply is idempotent (no compounding)")
-- принудительный переход по году: прыжок на 3 года
d = 200; adv(2)
check(st.act ~= "quiet", "act changed after 200 days (state: " .. tostring(st.act) .. ")")
check(#st.hist >= 2, "transition recorded")
local ev = false
for _, e in ipairs(C.state().events) do if tostring(e.type):find("^story_") then ev = true end end
check(ev, "story_<act> event in journal")
-- сейв: состояние переживает сериализацию (она у дирижёра общая) и не ломает базу
local snapshot_act = st.act
-- самоотключение: ломаем S.F, тик падает -> база восстановлена, дальше тишина
local sF = C.state().F
C.state().next_tick = 1e9   -- T-015 L3: the world step (first tick day 1.5) would hit the broken S.F first; only the story tick must fail here
C.state().F = nil
adv(2)
C.state().F = sF
check(P.utility.weights.raid.expansion == base_raid and P.chaos.incursion_chance == base_inc, "base restored after story failure")
local act_after = C.story_state().act
adv(40)
check(C.story_state().act == act_after and P.chaos.incursion_chance == base_inc, "story stays off after failure")
-- выключатель
C.story_reset(); P.story.enabled = false; C.reset(); adv(3)
check(C.story_state() == nil and P.chaos.incursion_chance == base_inc, "enabled=false: no story state, params untouched")
P.story.enabled = true

------------------------------------------------------------------ ОБОРОТЫ: синтетический мир (метрики подменены, дирижёр не шагает)
local KC = rawget(_G, "KMM_C_INT")
local Y = P.story.cycle
local REAL_METRICS = KC.story_metrics
local SYN = {}
local function syn_flat() SYN = { ore_stress = 1, ore_crisis = false, ore_fracture = false, forged = false, know = 0.5, comp = 80, heat = 1, hs = 0.1, ci = 1 } end
KC.story_metrics = function(c) local m = {}; for k, v in pairs(SYN) do m[k] = v end; m.year = (KC.DAY or 0) / 365; return m end
local function fresh() C.story_reset(); C.reset(); KC.S.story = nil end
local function run_days(d0, d1, f) for dd = d0, d1 do KC.DAY = dd; if f then f(dd) end; KC.STORY.tick(dd) end end
local function is_crisis(a) for _, x in ipairs(Y.crises) do if x == a then return true end end; return false end
local function cycles_ok(stx, tag)   -- каждый законченный оборот: start -> rise -> кризис ... -> recover, длина в min..max лет
  local ok, why = true, ""
  for i, r in ipairs(stx.cycles) do
    local p = r.path
    if p[1] ~= P.story.start or p[2] ~= Y.rise or not is_crisis(p[3]) or p[#p] ~= Y.recover then ok = false; why = why .. " path" .. i .. "=" .. table.concat(p, ">") end
    if r.len < 365 * Y.min_years - 1 or r.len > 365 * Y.max_years + 1 then ok = false; why = why .. " len" .. i .. "=" .. r.len end
  end
  check(ok, tag .. ": cycle structure and length min..max years" .. why)
end
local function first_crises(stx) local out = {}; for i, r in ipairs(stx.cycles) do out[i] = r.cr[1] end; return out end

-- 1) ровный мир, 10 лет: обороты идут, возвращаются к началу, повтор того же кризиса подряд гасится
fresh(); syn_flat(); math.randomseed(5)
run_days(0, 365 * 10)
local s1 = C.story_state()
check(not KC.STORY.off, "flat: story alive")
check(#s1.cycles >= 5, "flat: >= 5 full cycles in 10 years (got " .. #s1.cycles .. ")")
cycles_ok(s1, "flat")
local fc = first_crises(s1)
local rep, kinds = 0, {}
for i = 1, #fc do kinds[fc[i]] = true; if i > 1 and fc[i] == fc[i - 1] then rep = rep + 1 end end
local nk = 0; for _ in pairs(kinds) do nk = nk + 1 end
print("flat cycles: " .. table.concat(fc, ",") .. " | len " .. (function() local t = {}; for i, r in ipairs(s1.cycles) do t[i] = string.format("%.2f", r.len / 365) end; return table.concat(t, ",") end)())
check(rep == 0, "flat: no same opening crisis twice in a row (" .. table.concat(fc, ",") .. ")")
check(nk >= 2, "flat: >= 2 different crises over cycles")
local nq = 0
for _, e in ipairs(C.state().events) do if e.type == "story_" .. P.story.start and e.cycle then nq = nq + 1 end end
check(nq >= #s1.cycles, "flat: story_" .. P.story.start .. " event on each return to the start (" .. nq .. ")")
check(s1.cur.n == #s1.cycles + 1, "flat: cycle counter = finished + 1")
-- идемпотентность внутри нового оборота: параметр = база x множитель фазы (сила k x kx оборота)
if s1.act == P.story.start then
  local kk = math.max(0.4, math.min(1.6, s1.k[s1.act] * (s1.cur.kx[s1.act] or 1)))
  check(math.abs(P.chaos.incursion_chance - base_inc * (1 + (0.5 - 1) * kk)) < 1e-9, "flat: start multiplier from base in a later cycle")
else
  local inc = P.chaos.incursion_chance; run_days(365 * 10 + 1, 365 * 10 + 3)
  check(P.chaos.incursion_chance == inc, "flat: daily re-apply does not compound")
end

-- 2) изношенный мир с дрейфом (компоненты 90 -> 5, знание и жар растут, руда дорожает) + всплеск в Охоте каждого оборота:
--    ветвь следует за всплеском (адаптация), и на 3-м..5-м обороте ветки всё ещё разные
local PLAN = { "famine", "night", "twilight", "night", "famine", "twilight" }
local SPIKE = { famine = 0, night = 0, twilight = 0 }
fresh(); syn_flat(); math.randomseed(9)
local wear = 0
run_days(0, 365 * 9, function(dd)
  local y = dd / 365
  local st = KC.S.story
  local n = st and st.cur and st.cur.n or 1
  local want = (st and st.act == Y.rise) and PLAN[n] or nil
  for k in pairs(SPIKE) do SPIKE[k] = (k == want) and math.min(1, SPIKE[k] + 1 / 90) or math.max(0, SPIKE[k] - 1 / 200) end
  if SPIKE.twilight > 0 then wear = wear + 0.12 * SPIKE.twilight end
  SYN.comp = math.max(5, 90 - 3.2 * y) - wear + 0.002 * dd % 3
  SYN.know = 0.4 + 0.08 * y
  SYN.ore_stress = (0.8 + 0.25 * y) * (1 + 0.9 * SPIKE.famine)
  SYN.heat = math.floor(0.2 * y + 4 * SPIKE.night)
  SYN.ci = 0.8 + 0.06 * y + 0.9 * SPIKE.night
  SYN.hs = math.min(1, SYN.heat / 12)
  if wear > 0 and SPIKE.twilight == 0 then wear = math.max(0, wear - 0.03) end
end)
local s2 = C.story_state()
check(not KC.STORY.off, "drift: story alive")
check(#s2.cycles >= 5, "drift: >= 5 full cycles in 9 years (got " .. #s2.cycles .. ")")
cycles_ok(s2, "drift")
local f2 = first_crises(s2)
print("drift cycles: " .. table.concat(f2, ",") .. " | paths " .. (function() local t = {}; for i, r in ipairs(s2.cycles) do t[i] = table.concat(r.path, ">") .. string.format(" %.2fy", r.len / 365) end; return table.concat(t, " ; ") end)())
local follow = 0
for i = 1, math.min(5, #f2) do if f2[i] == PLAN[i] then follow = follow + 1 end end
check(follow == math.min(5, #f2), "drift: crisis follows the world (" .. table.concat(f2, ",") .. " vs " .. table.concat(PLAN, ",", 1, 5) .. ")")
check(f2[3] ~= f2[4] and f2[3] ~= nil and f2[4] ~= nil, "drift: cycles 3 and 4 open with different crises")
local late = {}; for i = 3, #f2 do late[f2[i]] = true end
local nl = 0; for _ in pairs(late) do nl = nl + 1 end
check(nl == 3, "drift: all three branches still reachable from cycle 3 on")
local night_after = false
for _, r in ipairs(s2.cycles) do
  for i, a in ipairs(r.path) do if a == "night" and r.path[i + 1] == Y.after_act then night_after = true end end
end
check(night_after, "drift: night is followed by the after phase (heavy crisis)")
local post_night = false
for i = 2, #s2.cycles do
  for _, a in ipairs(s2.cycles[i - 1].cr) do if a == "night" then post_night = true end end
end
check(post_night, "drift: some cycle came after a night (recovery mods exercised)")

-- 2b) pace of one campaign: the first quiet ends within 60..110 days, the hunt and a crisis come in the first months
local function timing(seed, press)
  fresh(); syn_flat(); math.randomseed(seed)
  local ent = {}   -- day of entering each phase of the first cycle
  run_days(0, 400, function(dd)
    local stx = KC.S.story
    if press and dd >= 60 then SYN.ore_stress = 1 + math.min(1, (dd - 60) / 90) end   -- ore pressure grows from day 60
    if stx and stx.act and ent[stx.act] == nil then ent[stx.act] = dd end
  end)
  return ent
end
for _, sd in ipairs({ 1, 2, 3, 4, 5 }) do
  local e0 = timing(sd, false)
  local q = e0[Y.rise]
  check(q ~= nil and q >= 60 and q <= 110, "timing: first quiet ends within 60..110 days (seed " .. sd .. ", got " .. tostring(q) .. ")")
  local e1 = timing(sd, true)
  local cr
  for _, a in ipairs(Y.crises) do if e1[a] and (not cr or e1[a] < cr) then cr = e1[a] end end
  check(cr ~= nil and cr <= 240, "timing: a crisis starts before day 240 under pressure (seed " .. sd .. ", got " .. tostring(cr) .. ")")
  check(e1[Y.rise] ~= nil and e1[Y.rise] <= 120, "timing: hunt phase starts by day 120 (seed " .. sd .. ", got " .. tostring(e1[Y.rise]) .. ")")
end

-- 3) сейвы: старое состояние (до оборотов), финал «ashes», мусор в полях, сериализация, нет params.story.cycle
fresh(); syn_flat(); math.randomseed(3)
KC.S.story = { act = "twilight", since = 1700, shift = 0.3, hk = 1.1, k = { quiet = 1, scramble = 1, famine = 1, twilight = 1, night = 1, forge = 1, ashes = 1 },
               hist = { { "quiet", 0 }, { "scramble", 700 }, { "famine", 1300 }, { "twilight", 1700 } }, last = 1800, m = { y = 4.9 } }
run_days(1801, 1801 + 365 * 3)
local s3 = C.story_state()
check(not KC.STORY.off, "old save: story alive")
check(#s3.cycles >= 1 and s3.cycles[1].path[1] == "quiet" and s3.cycles[1].cr[1] == "famine", "old save: cycle 1 rebuilt from hist and closed")
check(s3.cur.n >= 2, "old save: returned to start, new cycle")
fresh(); syn_flat()
KC.S.story = { act = "ashes", since = 4600, shift = 0, hk = 1, k = {}, hist = { { "quiet", 0 }, { "forge", 3600 }, { "ashes", 4600 } }, last = 4700 }
run_days(4701, 4701 + 365)
check(not KC.STORY.off and C.story_state().cur.n >= 2, "old final ashes: goes on to a new cycle")
fresh(); syn_flat()
KC.S.story = { act = "gone_act", k = "x", hist = 5, cycles = "y", cur = 7, e = "z", pt = "w", since = "?" }
run_days(10, 25)
check(not KC.STORY.off and C.story_state().act == P.story.start, "garbage state: restarts at start, no error")
local ser = KC.serialize(KC.S.story)
local back = KC.deserialize(ser)
check(type(back) == "table" and back.act == C.story_state().act and back.cur.n == C.story_state().cur.n, "state survives serialize/deserialize")
KC.S.story = back; back.cur.future_field = { a = 1 }; back.future_top = 5
run_days(26, 400)
check(not KC.STORY.off, "unknown extra fields are ignored")
local saved_cycle = P.story.cycle
P.story.cycle = nil
fresh(); syn_flat()
run_days(0, 365 * 3)
check(not KC.STORY.off and #C.story_state().cycles >= 1 and #C.story_state().cycles[1].cr >= 1, "no params.story.cycle (old config): defaults still cycle through a crisis")
P.story.cycle = saved_cycle
KC.story_metrics = REAL_METRICS
-- T-015 L3: first world step on day 1-2, first big event soon after, events biased toward the player's region
C.reset(); C.advance(0)
check(P.first_tick_days and P.first_tick_days <= 2 and KC.S.next_tick <= 2, "first world step on day 1-2 (next_tick " .. tostring(KC.S.next_tick) .. ")")
check(P.first_event_after_days <= 3 and KC.S.next_event <= 3, "first big event within 3 days (next_event " .. tostring(KC.S.next_event) .. ")")
check(P.interval.base_days + P.interval.jitter_days <= 30, "big events at most every 30 days")
local ran = 0
local real_ws = KC.world_step
KC.world_step = function(day, staged) ran = ran + 1; return real_ws(day, staged) end
C.advance(1); check(ran == 0, "no world step before the first tick")
C.advance(2); check(ran == 1, "first world step ran on day 2")
C.advance(6.6); check(ran == 2, "second world step tick_days later")
KC.world_step = real_ws
KC.DAY = 10; KC.PPOS = { x = 1000, z = 2000, day = 10 }
local R = P.player_region
check(math.abs(KC.region_w(1000, 2000, 4) - 4) < 1e-9, "region weight at the player = full multiplier")
check(KC.region_w(1000 + R.radius, 2000, 4) == 1 and KC.region_w(1000 + 3 * R.radius, 2000, 4) == 1, "region weight 1 outside radius")
local mid = KC.region_w(1000 + R.radius / 2, 2000, 4)
check(math.abs(mid - 2.5) < 1e-9, "region weight falls linearly (" .. tostring(mid) .. ")")
check(KC.region_w(nil, nil, 4) == 1, "region weight 1 without coordinates")
R.enabled = false; check(KC.region_w(1000, 2000, 4) == 1, "enabled=false: no bias"); R.enabled = true
KC.PPOS = nil; KC.DAY = 50
check(KC.region_w(1000, 2000, 4) == 1, "no player position (no squad): weight 1")
-- the big event picks towns near the player far more often
local near_sid, far_sid
for _, c in ipairs(CFG.towns or {}) do
  local ti = CFG.town_info[c.town_sid]
  if c.enabled and ti and ti.x then if not near_sid then near_sid = c.town_sid else local a = CFG.town_info[near_sid]; if math.sqrt((ti.x - a.x) ^ 2 + (ti.z - a.z) ^ 2) > 3 * R.radius then far_sid = c.town_sid; break end end end
end
check(near_sid and far_sid, "two pairs far apart found for the event bias test")
if near_sid and far_sid then
  -- share of events in the player's region with the bias on against the same run with it off (attacker power already weights the pool)
  local ti = CFG.town_info[near_sid]
  local function near(sid) local t = CFG.town_info[sid]; return t and t.x and ((t.x - ti.x) ^ 2 + (t.z - ti.z) ^ 2) <= R.radius ^ 2 end
  local function share(on)
    local en, eall = 0, 0
    local sub = KC.subscribe("*", function(ev) if ev.town_sid and CFG.town_info[ev.town_sid] then eall = eall + 1; if near(ev.town_sid) then en = en + 1 end end end)
    R.enabled = on
    math.randomseed(17)
    for i = 1, 800 do
      C.reset(); KC.DAY = 10; KC.PPOS = { x = ti.x, z = ti.z, day = 10 }
      pcall(KC.major_event, 10)
    end
    KC.unsubscribe(sub)
    return en, eall
  end
  local n0, a0 = share(false)
  local n1, a1 = share(true)
  R.enabled = true
  check(a0 > 40 and a1 > 40, "big events happen in the bias test (" .. a0 .. ", " .. a1 .. ")")
  check(a0 > 0 and a1 > 0 and n1 / a1 > n0 / a0, string.format("big events fall in the player's region more often with the bias (%d/%d) than without (%d/%d)", n1, a1, n0, a0))
end
KC.PPOS = nil
C.story_reset(); C.reset()
print(N .. " checks")
if #FAILS > 0 then print("FAILS: " .. table.concat(FAILS, "; ")); error("story test failed") end
''', "test")
print("OK")
