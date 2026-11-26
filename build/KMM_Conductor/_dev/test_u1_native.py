"""Offline test U1 (KMM_Traces): отряды Traces — родные отряды движка. Ванильный AI_PACKAGE под вид (Blackboard:replaceAIPackage),
постоянный отряд только для каравана с грузом / беженцев по плану (лимит nat_persist_max), отпуск по сроку, сироты, фолбэк на прежнее
(нет blackboard/ключа/isPersistentSquad -> временный отряд и свой деспавн), заявка T.request с пакетом по тегу до on_spawn.
python -I -X utf8 build/KMM_Conductor/_dev/test_u1_native.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import re
import sys
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_u1_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
TMPD = "''' + TMP + r'''"
N, FAILS = 0, {}
local function MAIN()
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what; print("FAIL " .. what) end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.0005; FIRE("GameWorld::charsUpdate", {}) end end
local function pump(n) for _ = 1, n do CLOCK = CLOCK + 100; ticks(2) end end
local C = KMM_Conductor
local function skeys(t) local k = {}; for x in pairs(t) do k[#k + 1] = x end; table.sort(k); return k end
C.reset()
local CF = C.cfg().params
CF.guard.debug_log = TMPD .. "/debug.log"
local TP = CF.traces
TP.first_hour_traces = 0; TP.arrive_enabled = false; TP.max_per_day = 1000; TP.max_queue = 1000; TP.wx_enabled = false
if CF.roads then CF.roads.ambient = false; CF.roads.scouts = false; CF.roads.max_live = 1000 end
local function dbg() local f = io.open(TMPD .. "/debug.log", "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function cnt(s, pat) local n = 0; for _ in s:gmatch(pat) do n = n + 1 end; return n end

-- движок: богатый платун (blackboard с пакетом, постоянный флаг), списки платунов фракции
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
SP, SPC, UNL = {}, {}, {}
BB_FAIL, KEYFAIL, PERSIST_LIE, PLAIN = false, false, false, false
local function rich(key)
  local p = PLATOON(key)
  p.bb = { name = "template" }
  function p.bb:replaceAIPackage(gd) if BB_FAIL then error("engine refused package") end; self.pkg = gd.stringID; self.pkt = gd.t; self.name = "pkg " .. gd.stringID end
  function p.bb:getCurrentAIPackageName() return self.name end
  function p:getBlackboard() return p.bb end
  p.persist, p.nset = false, 0
  function p:setPersistentSquad(v) p.persist = v; p.nset = p.nset + 1 end
  function p:isPersistentSquad() if PERSIST_LIE then return false end; return p.persist end
  if KEYFAIL then function p:getPlatoonStringID() return "" end end
  return p
end
local gw0 = getGameWorld
function getGameWorld()
  local g = gw0(); local orig = g.theFactory.createRandomSquad
  g.theFactory.createRandomSquad = function(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, mult, sqt, rf)
    orig(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, mult, sqt, rf)
    local n = #SPAWNS
    if PLAIN then return { spawned = true } end   -- прежняя заглушка: ни blackboard, ни ключа
    local pl = rich("u" .. n)
    SP[n] = { pl = pl, perm = perm, ttown = ttown, target = target, fid = f.id }
    local ch = MKCH("um" .. n, f.id, pos.x, pos.z, { platoon = "u" .. n })
    CHARS[#CHARS + 1] = ch; SPC[n] = ch
    return pl
  end
  return g
end

-- город, фракция с тирами/беженцами/живым караваном и враг
local T, TX, TZ, F, E
for _, sid in ipairs(skeys(C.cfg().town_info)) do
  local I = C.cfg().town_info[sid]
  for _, fid in ipairs(skeys(C.state().F)) do
    local f = C.state().F[fid]
    if not T and f.alive and not f.player and f.towns[sid] and I.x and tr.live_caravans[fid] and tr.factions[fid] and tr.factions[fid].refugees
       and next(tr.factions[fid].tiers or {}) then T, TX, TZ, F = sid, I.x, I.z, fid end
  end
end
for _, fid in ipairs(skeys(C.state().F)) do local f = C.state().F[fid]; if not E and f.alive and not f.player and fid ~= F then E = fid end end
check(T and F and E, "найдены город, фракция и враг")
local function plist(loaded) local o = {}; for _, k in ipairs(skeys(PLATOONS)) do local p = PLATOONS[k]; if p.persist and (p.loaded or false) == loaded then o[#o + 1] = p end end; return o end
for _, id in ipairs({ F, E }) do local fo = FAC(id); fo.getActivePlatoons = function() return plist(true) end; fo.getUnloadedPlatoons = function() return plist(false) end end
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
ticks(5)
local NT = KMM_Traces
local function nat() local n, L = NT.native(); return n, L end

-- 0) T-007: колонна войны встаёт у стен города-цели (центр берётся у самого города, не у подсказки заявки), без targetTown, постоянная, пакет 5201
do
  local keep = PCS[1]
  local info = C.cfg().town_info[T]
  local tcalls = 0
  FAC(E).warMgr = { getNearestTown = function(self, p)   -- настоящий город-цель: своё имя и центр; hasGates/getRadius нет -> радиус по типу
    return { getName = function() return info.name end, getPosition = function() tcalls = tcalls + 1; return { x = TX, y = 0, z = TZ } end }
  end }
  TP.column_at_gate = true
  local function case(label, px, hx, hz, want_dist)
    PCS = { MKCH(label, C.cfg().player_faction or "player", px, TZ, { player = true, platoon = "player_squad" }) }; CHARS = { PCS[1] }
    local g0 = #SPAWNS
    NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 1, tx = hx, tz = hz, why = "raid" }); pump(3)
    check(#SPAWNS >= g0 + 1, "T-007 " .. label .. ": колонна заспавнена, не брошена (" .. (#SPAWNS - g0) .. ")")
    local sp, ch = SP[g0 + 1], SPC[g0 + 1]
    check(sp and sp.pl and sp.pl.bb and sp.pl.bb.pkg == "5201-gamedata.base", "T-007 " .. label .. ": патруль 5201")
    check(sp and sp.ttown == nil, "T-007 " .. label .. ": без targetTown")
    if ch then
      local pos = ch:getPosition()
      local dc, dp = math.sqrt((pos.x - TX) ^ 2 + (pos.z - TZ) ^ 2), math.sqrt((pos.x - px) ^ 2 + (pos.z - TZ) ^ 2)
      local dh = math.sqrt((pos.x - hx) ^ 2 + (pos.z - hz) ^ 2)
      check(dp >= 3400, "T-007 " .. label .. ": спавн вне видимости игрока (" .. math.floor(dp) .. ")")
      check(dc > 900, "T-007 " .. label .. ": не в центре города (" .. math.floor(dc) .. ")")
      if want_dist then check(dc <= want_dist, "T-007 " .. label .. ": у стен города-цели, а не у точки заявки (" .. math.floor(dc) .. " vs подсказка " .. math.floor(dh) .. ")") end
    end
    local n0, L0 = nat(); n0.pkg, n0.persist = 0, 0; for i = #L0, 1, -1 do if L0[i].kind == "col:column" then table.remove(L0, i) end end
  end
  case("B2 подсказка заявки не центр", TX + 5200, TX + 20000, TZ + 20000, 7500)   -- tx,tz != центр города: точка у ГОРОДА-цели
  check(tcalls > 0, "T-007 центр города прочитан у самого города (getPosition)")
  case("B3 игрок внутри города", TX + 200, TX + 20000, TZ + 20000, 7500)         -- у ворот всё видно: пояс вокруг стен
  case("B3 игрок далеко (вне окна)", TX + 30000, TX, TZ, nil)                     -- колонна не отбрасывается: линия от игрока к воротам
  -- T-007 review: the real centre is far from every player character -> hasGates / getPositionOutsideTownGates are not called (no crash risk for unloaded towns)
  local hg, pg = 0, 0
  FAC(E).warMgr = { getNearestTown = function(self, p)
    return { getName = function() return "FarTown" end, getPosition = function() return { x = TX + 60000, y = 0, z = TZ } end, getRadius = function() return 900 end,
             hasGates = function() hg = hg + 1; return true end, getPositionOutsideTownGates = function() pg = pg + 1; return { x = TX, y = 0, z = TZ } end }
  end }
  PCS = { MKCH("Near", C.cfg().player_faction or "player", TX + 5200, TZ, { player = true, platoon = "player_squad" }) }; CHARS = { PCS[1] }
  NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 1, tx = TX, tz = TZ, why = "raid" }); pump(3)
  check(hg == 0 and pg == 0, "T-007 far centre: hasGates/getPositionOutsideTownGates not called (" .. hg .. "/" .. pg .. ")")
  do local n0, L0 = nat(); n0.pkg, n0.persist = 0, 0; for i = #L0, 1, -1 do if L0[i].kind == "col:column" then table.remove(L0, i) end end end
  -- T-007 review: column pool full -> the column waits on a game-day timer (not the 20 s retries)
  local _, Lp = nat(); local added = {}
  for i = 1, 8 do Lp[#Lp + 1] = { k = "colfill" .. i, f = F, kind = "col:column", d = 0, pool = "col", t = "TPL" }; added[i] = Lp[#Lp] end
  local g1 = #SPAWNS
  NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 2, tx = TX, tz = TZ, why = "raid" }); pump(3)
  local waiting
  for _, j in ipairs(NT.queue()) do if j.kind == "column" and j.ev == 2 then waiting = j end end
  check(#SPAWNS == g1 and waiting and waiting.day_at and waiting.gname and waiting.gname:find("col pool full", 1, true), "T-007 col pool full: the column waits on a day timer (" .. tostring(waiting and waiting.gname) .. ")")
  local n1 = waiting and waiting.tries or 0
  pump(5)
  check(waiting and (waiting.tries or 0) == n1, "T-007 col pool full: no 20 s retries while the day timer runs")
  for i = #Lp, 1, -1 do if tostring(Lp[i].k):find("^colfill") then table.remove(Lp, i) end end
  for _, j in ipairs(NT.queue()) do if j.kind == "column" then j.day_at = 1e9 end end   -- the waiting column must not spawn in later cases
  FAC(E).warMgr = nil; FAC(E); FACS[E] = nil
  PCS = { keep }; CHARS = { keep }
  TP.column_at_gate = false   -- прежние проверки ниже — путь «к городу-цели»
end
-- 1) колонна на врага: пакет «travel to target town», цель-город фабрики; не постоянная
local s0 = #SPAWNS
NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 1, tx = TX, tz = TZ, why = "raid" })
pump(3)
check(#SPAWNS >= s0 + 2, "колонна заспавнена (" .. (#SPAWNS - s0) .. ")")
local c1 = SP[s0 + 1]
check(c1 and c1.pl.bb.pkg == "14545-gamedata.base" and c1.pl.bb.pkt == 72, "колонна: ванильный AI_PACKAGE travel to target town (тип 72)")
check(c1 and c1.ttown ~= nil and c1.perm == false, "колонна: цель-город у фабрики, временный отряд")
check(c1 and c1.pl.nset == 0, "колонна не делается постоянной")
local n1 = nat()
check(n1.pkg >= 2 and n1.persist == 0, "счётчик пакетов (" .. n1.pkg .. ")")
check(dbg():find("native column " .. F .. ": pkg ok 14545-gamedata.base (current pkg 14545-gamedata.base)", 1, true), "маркер native column в debug.log")

-- 2) караван по плану дорог: пакет шаблона сохраняется, отряд постоянный, ключ в реестре сейва
local rp0, rd0, ra0 = C.road_plan, C.road_depart, C.road_arrive
local ARRIVED = {}
C.road_plan = function(kind, fid, opt) if kind == "caravan" or (kind == "courier" and COURIER_ON) then return { fid = F, from = T, to = T, id = nil } end; return rp0(kind, fid, opt) end
C.road_depart = function(plan) return "rid" .. #SPAWNS end
C.road_arrive = function(id, how) ARRIVED[#ARRIVED + 1] = id end
local s1 = #SPAWNS
-- город назначения тестового плана тот же, что и у игрока: случайная точка спавна могла лечь в arrive_radius и путник
-- «прибывал» до проверок (шатание теста); прибытие проверяется в разделе 3 явно
local RR = C.cfg().params.roads
local ar0 = RR and RR.arrive_radius
if RR then RR.arrive_radius = 1 end
NT._enqueue({ kind = "trader", why = "ambient", ev = 0 })
pump(2)
local k1 = SP[s1 + 1]
check(k1 and k1.pl.bb.pkg == nil, "караван: свой ванильный пакет торговца не заменён")
check(k1 and k1.pl.persist == true, "караван: постоянный отряд ядра")
local _, L1 = nat()
check(#L1 == 1 and L1[1].k == "u" .. (s1 + 1) and L1[1].f == F and L1[1].kind == "caravan", "реестр: ключ платуна, фракция, вид")
check(C.state().ext.traces_nat.L == L1, "реестр живёт в состоянии дирижёра (сейв)")
local tv; for _, t in ipairs(NT.travelers()) do if t.key == "u" .. (s1 + 1) then tv = t end end
check(tv and tv.nat == true, "путник помечен: ведёт ядро")
check(dbg():find("native caravan " .. F .. ": persistent ok key u" .. (s1 + 1) .. " (1/4)", 1, true), "маркер persistent ok")

-- 3) прибытие ведомого ядром: зачёт без своего деспавна
if tv then
  local pos = SPC[s1 + 1]:getPosition(); tv.tx, tv.tz = pos.x, pos.z
  pump(2)
  check(not SPC[s1 + 1]:isDead(), "прибыл: не убит нашим деспавном (ведёт ядро)")
  check(#ARRIVED >= 1, "прибыл: числа зачтены в дирижёре")
  check(nat().arrive >= 1, "счётчик arrive")
end

-- 4) лимит постоянных: persist_max
TP.nat_persist_max = 2
NT._enqueue({ kind = "trader", why = "ambient", ev = 0 }); pump(2)
NT._enqueue({ kind = "trader", why = "ambient", ev = 0 }); pump(2)
local _, L2 = nat()
check(#L2 == 2, "лимит постоянных соблюдён (" .. #L2 .. ")")
check(SP[#SPAWNS].pl.persist == false and dbg():find("persistent FAIL cap 2 - temporary squad as before", 1, true), "сверх лимита: временный отряд + маркер")
local tl; for _, t in ipairs(NT.travelers()) do if t.key == "u" .. #SPAWNS then tl = t end end
check(tl and not tl.nat, "сверх лимита: путник на прежнем деспавне")
TP.nat_persist_max = 10
if RR then RR.arrive_radius = ar0 end

-- 5) ключ не прочитан -> не постоянный (setPersistentSquad не звали); isPersistentSquad ложь -> флаг снят
KEYFAIL = true
NT._enqueue({ kind = "trader", why = "ambient", ev = 0 }); pump(2)
KEYFAIL = false
check(SP[#SPAWNS].pl.nset == 0 and dbg():find("persistent FAIL no platoon key", 1, true), "нет ключа: отряд не делается постоянным")
PERSIST_LIE = true
NT._enqueue({ kind = "trader", why = "ambient", ev = 0 }); pump(2)
PERSIST_LIE = false
local pl5 = SP[#SPAWNS].pl
check(pl5.persist == false and pl5.nset == 2 and dbg():find("persistent FAIL isPersistentSquad false", 1, true), "isPersistentSquad ложь: полупостоянный снят")
local _, L5 = nat(); check(#L5 == 2, "реестр не пополнился сбоями (" .. #L5 .. ")")
C.road_plan, C.road_depart, C.road_arrive = rp0, rd0, ra0

-- 5b) H4: временный отряд под пакетом ядра после прибытия вне видимости убирается, как раньше (не копится у игрока)
local s5 = #SPAWNS
COURIER_ON = true
NT._enqueue({ kind = "courier", fid = F, why = "tribute", ev = 0 }); pump(2)
COURIER_ON = false
local cc = SP[s5 + 1]
check(cc and cc.pl.bb.pkg == "14545-gamedata.base" and cc.pl.persist == false, "гонец: пакет ядра, временный")
local tc; for _, t in ipairs(NT.travelers()) do if t.key == "u" .. (s5 + 1) then tc = t end end
if tc then
  local pos = SPC[s5 + 1]:getPosition(); tc.tx, tc.tz = pos.x, pos.z
  local na = NT.stats().arrived or 0
  pump(2)
  check(SPC[s5 + 1]:isDead() and (NT.stats().arrived or 0) > na, "временный под пакетом: прибыл вне видимости -> тихий деспавн + зачёт")
else check(false, "гонец числится путником") end

-- 6) фолбэк: движок отверг пакет / нет blackboard -> прежнее поведение, маркер FAIL
BB_FAIL = true
local s6 = #SPAWNS
NT._enqueue({ kind = "garrison", fid = F, ev = 2, tx = TX, tz = TZ, why = "revolt" }); pump(2)
BB_FAIL = false
check(#SPAWNS > s6 and SP[s6 + 1].pl.bb.pkg == nil and dbg():find("native garrison " .. F .. ": pkg FAIL 14545-gamedata.base: replaceAIPackage failed - template package as before", 1, true), "пакет отвергнут: маркер FAIL, пакет шаблона")
PLAIN = true
local f0 = nat().pkg_fail
NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 3, tx = TX, tz = TZ, why = "raid" }); pump(2)
PLAIN = false
check(nat().pkg_fail >= f0 + 2 and dbg():find("pkg FAIL 14545-gamedata.base: no blackboard", 1, true), "прежняя заглушка без blackboard: FAIL, спавн не сломан")
check(next(NT.disabled()) == nil, "ни одна функция Traces не выключилась")

-- 7) рейд на базу и охотники: пакет «Assault target squad» с целью-персонажем игрока
local s7 = #SPAWNS
C.state().base = { known = true, x = TX + 2500, z = TZ }
NT._enqueue({ kind = "base_raid", fid = E, enemy = "player", ev = 4, tx = TX, tz = TZ, why = "base_raid", day = 0 }); pump(3)
local b7 = SP[s7 + 1]
check(b7 and b7.pl.bb.pkg == "2957-gamedata.base" and b7.target ~= nil, "рейд на базу: Assault target squad, AItarget = игрок")
do   -- review 2 R6: the fallback raid squads are persistent in the module pool; case 9 below counts own travellers only
  local _, L7 = nat(); local nb = 0
  for i = #L7, 1, -1 do if L7[i].kind == "ext:base_raid" then nb = nb + 1; table.remove(L7, i) end end
  check(nb == 2, "рейд на базу: два постоянных отряда в пуле модулей (" .. nb .. ")")
end

-- 8) заявка T.request: пакет по тегу ставится до on_spawn (заказчик может поставить свой поверх)
local seen
local okr = NT.request({ tag = "siege_besiegers", fid = F, shift = 0, n = 1, size = 3, to_fid = E, to_x = TX, to_z = TZ,
                         on_spawn = function(pls) seen = pls[1] and pls[1].bb and pls[1].bb.pkg end })
pump(3)
check(okr and seen == "5201-gamedata.base", "T.request siege_besiegers: patrol (T-007) до on_spawn (" .. tostring(seen) .. ")")
local seen2
NT.request({ tag = "veteran", fid = F, shift = 0, n = 1, size = 2, to_fid = F, to_x = TX, to_z = TZ, on_spawn = function(pls) seen2 = pls[1] and pls[1].bb and (pls[1].bb.pkg or "none") end })
pump(3)
check(seen2 == "none", "T.request без пакета по тегу: пакет шаблона (" .. tostring(seen2) .. ")")

-- 8b) живые временные под пакетом ядра у игрока считаются по снимку: при nat_live_max новых некритичных спавнов нет
pump(1)
local _, _, _, alive = NT.native()
check((alive or 0) >= 2, "живые временные под пакетом у игрока посчитаны (" .. tostring(alive) .. ")")
TP.nat_live_max = alive
local s8 = #SPAWNS
NT._enqueue({ kind = "column", fid = F, enemy = E, ev = 9, tx = TX, tz = TZ, why = "raid" }); pump(3)
check(#SPAWNS == s8, "лимит живых: колонна ждёт в очереди")
TP.nat_live_max = 100; pump(3)
check(#SPAWNS > s8, "лимит снят: колонна вышла")

-- 9) реестр: до срока держит; срок вышел — отпуск только загруженного; погиб/исчез — место сразу; сирота — только без списков фракции
local _, L9 = nat()
check(#L9 == 2, "в реестре 2 постоянных (" .. #L9 .. ")")
local x1, x2 = L9[1], L9[2]
local p1, p2 = PLATOONS[x1.k], PLATOONS[x2.k]
NT._native_step(); NT._native_step()
check(#L9 == 2 and p1.persist and p2.persist, "до срока не отпускаются (выгружены, живы)")
local S = C.state(); S.last_day = (S.last_day or 0) + 4
NT._native_step()
check(p1.persist == true and #L9 == 2 and L9[2].k == x1.k and L9[2].due and dbg():find("native release caravan key " .. x1.k .. " deferred", 1, true), "срок вышел, но выгружен: не отпускается, ждёт подгрузки")
p1.loaded = true
NT._native_step(); NT._native_step()
check(p1.persist == false and #L9 == 1 and dbg():find("native release caravan key " .. x1.k .. " after", 1, true), "подгрузился: отпущен (снова временный)")
p2.isDead = true
NT._native_step()
check(#L9 == 0 and dbg():find("squad is dead - slot freed", 1, true), "погиб: место в лимите сразу свободно")
local R = C.state().ext.traces_nat
R.L[1] = { k = "ghost1", f = F, kind = "caravan", d = S.last_day }
local fe = FAC(E); fe.getActivePlatoons = function() error("no lists") end; fe.getUnloadedPlatoons = function() error("no lists") end
R.L[2] = { k = "ghost2", f = E, kind = "refugees", d = S.last_day }
for _ = 1, 6 do NT._native_step() end
check(#R.L == 1 and R.L[1].k == "ghost2" and dbg():find("native lost caravan key ghost1", 1, true), "фракция есть, ключа нет 3 раза: место сразу свободно")
S.last_day = S.last_day + 40
NT._native_step()
check(#R.L == 0 and dbg():find("native orphan dropped refugees key ghost2", 1, true), "списки фракции недоступны: сирота до orph_days")
NT._native_step(); check(true, "пустой реестр: шаг без ошибки")

-- 9b) T-003 review S6: the engine reused our key for another squad (other template): not ours -> misses -> slot freed, the squad untouched
local px = rich("reused1"); px.persist = true; px.loaded = true; px.squadTemplate = { stringID = "TPL_OTHER" }
R.L[1] = { k = "reused1", f = F, kind = "ext:fate", d = S.last_day, keep = true, pool = "keep", t = "TPL_OURS" }
for _ = 1, 4 do NT._native_step() end
check(#R.L == 0 and px.persist == true and dbg():find("key reused1 reused by the engine", 1, true) and dbg():find("native lost ext:fate key reused1", 1, true),
      "S6: reused key is a miss, the vanilla squad keeps its persistence")
local py = rich("same1"); py.persist = true; py.loaded = true; py.squadTemplate = { stringID = "TPL_OURS" }
R.L[1] = { k = "same1", f = F, kind = "ext:fate", d = S.last_day, keep = true, pool = "keep", t = "TPL_OURS" }
NT._native_step()
check(#R.L == 1 and R.L[1].k == "same1", "S6: same key and template: still ours")
check(NT.unkeep("same1") == true and R.L[1].keep == nil and R.L[1].pool == "ext", "S2: unkeep moves the squad to the ext pool")
R.L[1] = nil
-- 9b2) T-015 L2: the engine renumbered a platoon key: the entry follows by template + leader name; the old key stays an alias for its owner;
-- a squad that is really gone is still dropped as lost
do
  local pk = rich("rk1"); pk.persist = true; pk.loaded = true; pk.squadTemplate = { stringID = "TPL_RK" }
  pk.leader = MKCH("Herdmaster", F, 10, 10, { platoon = "rk1" })
  local pz = rich("rk9"); pz.persist = true; pz.loaded = true; pz.squadTemplate = { stringID = "TPL_RK" }   -- same template, another leader
  pz.leader = MKCH("Stranger", F, 20, 20, { platoon = "rk9" })
  R.L[1] = { k = "rk1", f = F, kind = "ext:herd", d = S.last_day, keep = true, pool = "keep", t = "TPL_RK" }
  CLOCK = CLOCK + 100; NT._native_step()
  check(R.L[1] and R.L[1].ln == "Herdmaster", "T-015 L2: the leader's name is read once the squad is loaded")
  -- T-015 L2 review: a vanilla herd of the same template and leader name (not persistent) is never taken; the stamp of the throttle is not saved
  local pv = rich("rk7"); pv.persist = false; pv.loaded = true; pv.squadTemplate = { stringID = "TPL_RK" }
  pv.leader = MKCH("Herdmaster", F, 30, 30, { platoon = "rk7" })
  local foF = FAC(F); local ga0 = foF.getActivePlatoons
  foF.getActivePlatoons = function() local l = ga0(); table.insert(l, 1, pv); return l end
  R.L[1].rk = 1e9   -- an older save kept an os.clock stamp from a longer-running process: it must not hold the rekey off
  pk.getPlatoonStringID = function() return "rk2" end
  CLOCK = CLOCK + 100; NT._native_step()
  foF.getActivePlatoons = ga0
  check(#R.L == 1 and R.L[1].k == "rk2" and dbg():find("native rekey ext:herd: rk1 -> rk2", 1, true), "T-015 L2: renumbered key found by template + leader name, entry rekeyed")
  check(R.L[1].rk == nil, "T-015 L2 review: the rekey stamp is runtime only (not in the saved entry)")
  check(R.L[1].k ~= "rk7", "T-015 L2 review: a non-persistent vanilla squad with the same template and leader name is not taken")
  check(pk.persist == true and not dbg():find("native lost ext:herd key rk1", 1, true), "T-015 L2: the squad stays persistent, no lost line")
  local fp, fl, fs = NT.find("rk1")
  check(fp == pk and fl == true and fs == "ok" and NT.persistent("rk1") and NT.persistent("rk2"), "T-015 L2: the old key still finds the entry for its owner (alias)")
  -- the squad dies without a trace: three misses and the forced look finds nothing -> lost, slot free
  pk.persist = false
  for _ = 1, 4 do CLOCK = CLOCK + 100; NT._native_step() end
  check(#R.L == 0 and dbg():find("native lost ext:herd key rk2", 1, true), "T-015 L2: a vanished squad is still dropped as lost")
  pz.persist = false
  pv.persist = false
end

-- 9b3) T-015 L2 review: the leader's name is read for every entry that lacks it (not only the head of the rotation); round-robin due entries on one
-- faction index per step; an older entry without day stamps is not kept for ever; the unloaded give-up has its own probe and spares a held squad
do
  local pa = rich("ln_a"); pa.persist = true; pa.loaded = true; pa.squadTemplate = { stringID = "TPL_LN" }
  pa.leader = MKCH("Alpha Herd", F, 10, 10, { platoon = "ln_a" })
  local pb = rich("ln_b"); pb.persist = true; pb.loaded = true; pb.squadTemplate = { stringID = "TPL_LN" }
  pb.leader = MKCH("Beta Herd", F, 20, 20, { platoon = "ln_b" })
  R.L = { { k = "ln_a", f = F, kind = "ext:herd", d = S.last_day, keep = true, pool = "keep", t = "TPL_LN", ln = "Alpha Herd" },
          { k = "ln_b", f = F, kind = "ext:herd", d = S.last_day, keep = true, pool = "keep", t = "TPL_LN" } }
  CLOCK = CLOCK + 100; NT._native_step()
  local lnb; for _, e in ipairs(R.L) do if e.k == "ln_b" then lnb = e.ln end end
  check(lnb == "Beta Herd", "T-015 L2 review: the leader name of a non-head entry is read in the same step")
  pa.persist = false; pb.persist = false

  -- round-robin: six released entries that are in no list are looked at 3 per step (one index per faction per step)
  R.L = {}
  for i = 1, 6 do R.L[i] = { k = "gh" .. i, f = F, kind = "ext:fate", d = S.last_day, rel = true, rel_d = S.last_day, pool = "ext" } end
  local foF, nact, nunl = FAC(F), 0, 0
  local ga, gu = foF.getActivePlatoons, foF.getUnloadedPlatoons
  foF.getActivePlatoons = function() nact = nact + 1; return ga() end
  foF.getUnloadedPlatoons = function() nunl = nunl + 1; return gu() end
  CLOCK = CLOCK + 100; NT._native_step()
  local m1 = 0; for _, e in ipairs(R.L) do if (e.miss or 0) == 1 then m1 = m1 + 1 end end
  check(m1 == 3 and nact <= 2 and nunl <= 2, "T-015 L2 review: 3 due entries per step, faction lists read once for the step (" .. m1 .. " looked at, lists " .. nact .. "/" .. nunl .. ")")
  CLOCK = CLOCK + 100; NT._native_step()
  m1 = 0; for _, e in ipairs(R.L) do if (e.miss or 0) == 1 then m1 = m1 + 1 end end
  check(m1 == 6, "T-015 L2 review: the next step takes the other three (round-robin, " .. m1 .. ")")
  foF.getActivePlatoons, foF.getUnloadedPlatoons = ga, gu
  R.L = {}

  -- an older entry (rel, no rel_d) gets its clock started; an unloaded one is given up after due_days under its own probe key
  local LOCKS = {}
  local pu = rich("old_rel"); pu.persist = true; pu.loaded = false
  function pu:setPersistentSquad(v)
    for _, nm in ipairs({ "persist", "persist_unloaded" }) do
      local f = io.open("C:/KenshiModMap/state/probe_" .. nm .. ".lock", "r"); if f then f:close(); LOCKS[#LOCKS + 1] = nm end
    end
    pu.persist = v
  end
  R.L = { { k = "old_rel", f = F, kind = "ext:fate", d = S.last_day, rel = true, pool = "ext" } }
  CLOCK = CLOCK + 100; NT._native_step()
  check(#R.L == 1 and R.L[1].rel_d ~= nil and pu.persist == true, "T-015 L2 review: an entry without rel_d gets the stamp, is kept within due_days")
  pu.imprisoned = true
  S.last_day = S.last_day + 25; CLOCK = CLOCK + 100; NT._native_step()
  check(#R.L == 1 and pu.persist == true and dbg():find("held while unloaded", 1, true), "T-015 L2 review: a held unloaded squad is not given up")
  pu.imprisoned = false
  S.last_day = S.last_day + 25; CLOCK = CLOCK + 100; NT._native_step()
  check(#R.L == 0 and pu.persist == false and #LOCKS == 1 and LOCKS[1] == "persist_unloaded",
        "T-015 L2 review: given up under its own first-call probe (persist_unloaded), slot freed (" .. table.concat(LOCKS, ",") .. ")")
  pu.persist = false
end

-- 9c) review S3: a persistent request is refused while its pool is full (no temporary squad at the player)
TP.nat_ext_persist_max = 0
local s9 = (NT.stats().by_tag or {}).siege_defenders or 0
check(NT.request({ tag = "siege_defenders", fid = F, shift = 0, n = 1, size = 2, to_fid = F, to_x = TX, to_z = TZ, persist = true }) == false
      and dbg():find("ext siege_defenders refused: persistent pool ext full", 1, true), "S3: full ext pool -> request refused")
pump(3)
check(((NT.stats().by_tag or {}).siege_defenders or 0) == s9, "S3: nothing spawned")
TP.nat_ext_persist_max = nil

-- 9d) T-004: module pools in the one registry: claim / find / rekey / release / pool_free / free, request{pool}, one pool line per change
do
  local R4 = C.state().ext.traces_nat
  R4.L = {}
  local u0, c0 = NT.pool_free("outlaws")
  local un, cn = NT.pool_free("nemesis"); local ur, cr = NT.pool_free("recruit")
  check(u0 == 0 and c0 == 12 and cn == 6 and cr == 6, "T-004: module pool caps default to the former module caps (12/6/6)")
  TP.nat_nemesis_max = 2
  local _, cn2 = NT.pool_free("nemesis")
  check(cn2 == 2, "T-004: nat_<pool>_max overrides the cap")
  TP.nat_nemesis_max = nil
  local m1, m2 = rich("mod1"), rich("mod2"); m1.loaded, m2.loaded = true, true
  local k1, why1 = NT.claim(m1, F, "nemesis_npc", "nemesis")
  check(k1 == "mod1" and m1.persist == true and NT.persistent("mod1"), "T-004: claim -> key, squad persistent, registered")
  check(NT.claim(m1, F, "nemesis_npc", "nemesis") == "mod1" and #R4.L == 1, "T-004: a second claim of the same squad is the same entry")
  check(NT.claim(rich("x"), F, "x", "ext") == nil and NT.claim(rich("x"), F, "x", "nosuch") == nil, "T-004: claim takes module pools only")
  fe = FAC(F); fe.getActivePlatoons = function() return plist(true) end
  local fp, floaded, fst = NT.find("mod1")
  check(fp == m1 and floaded == true and fst == "ok", "T-004: find -> platoon, loaded, ok")
  local np1, _, nst = NT.find("nosuch")
  check(np1 == nil and nst == "gone", "T-004: unknown key -> gone")
  m1.key = "mod1b"; function m1:getPlatoonStringID() return "mod1b" end
  local _, _, mst = NT.find("mod1")
  check(mst == "miss" and NT.rekey("mod1", "mod1b") == true and NT.persistent("mod1b") and not NT.persistent("mod1"), "T-004: key changed -> miss, rekey follows")
  check(NT.rekey("nosuch", "y") == false, "T-004: rekey of an unknown key refused")
  local used, cap = NT.pool_free("nemesis")
  check(used == 1 and cap == 6, "T-004: pool_free used/cap")
  -- pool full: claim refused, no temporary squad instead
  TP.nat_nemesis_max = 1
  local k2, why2 = NT.claim(m2, F, "nemesis_npc", "nemesis")
  check(k2 == nil and tostring(why2):find("cap", 1, true) and m2.persist == false, "T-004: a full pool refuses the claim (" .. tostring(why2) .. ")")
  TP.nat_nemesis_max = nil
  -- request{pool}: refused when the pool is full, unknown pool refused, a module pool entry is kept (no release by age)
  TP.nat_outlaws_max = 0
  check(NT.request({ tag = "outlaw", fid = F, shift = 0, n = 1, size = 2, to_fid = F, to_x = TX, to_z = TZ, pool = "outlaws" }) == false
        and dbg():find("ext outlaw refused: persistent pool outlaws full", 1, true), "T-004: request{pool} refused while the pool is full")
  TP.nat_outlaws_max = nil
  check(NT.request({ tag = "outlaw", fid = F, shift = 0, n = 1, size = 2, to_fid = F, to_x = TX, to_z = TZ, pool = "nosuch" }) == false, "T-004: unknown pool refused")
  local gk, gp
  local okq = NT.request({ tag = "outlaw", fid = F, shift = 0, n = 1, size = 2, to_fid = F, to_x = TX, to_z = TZ, pool = "outlaws",
                           on_spawn = function(pls, _, _, keys) gp, gk = pls[1], keys and keys[1] end })
  pump(3)
  check(okq and gk and gp and gp.persist == true and NT.persistent(gk), "T-004: request{pool} spawn -> key in on_spawn, squad persistent in the registry")
  check(dbg():find("(outlaws 1/12", 1, true), "T-004: the spawn line names the pool and its fill")
  -- the age limit does not touch module pools
  local S4 = C.state(); S4.last_day = (S4.last_day or 0) + 10
  for _ = 1, 4 do NT._native_step() end
  check(m1.persist == true and NT.persistent("mod1b") and gp.persist == true, "T-004: module pool entries are not released by age")
  -- release: now when loaded; held squad stays; unloaded -> due, released on load
  m1.imprisoned = true
  check(NT.release("mod1b") == true and m1.persist == true and NT.persistent("mod1b"), "T-004: release of a held squad is deferred (a member in a cage)")
  m1.imprisoned = false
  NT._native_step(); NT._native_step(); NT._native_step()
  check(m1.persist == false and not NT.persistent("mod1b"), "T-004: cage open -> the registry pass releases it")
  gp.loaded = false
  check(NT.release(gk) == true and gp.persist == true and NT.persistent(gk), "T-004: release of an unloaded squad waits (due)")
  gp.loaded = true
  for _ = 1, 3 do NT._native_step() end
  check(gp.persist == false and not NT.persistent(gk), "T-004: loaded -> released and removed")
  check(NT.release("nosuch") == false, "T-004: release of an unknown key -> false")
  -- lost / dead entries are told to the owner by state
  R4.L[#R4.L + 1] = { k = "dd1", f = F, kind = "nemesis_npc", d = S4.last_day, pool = "nemesis" }
  PLATOONS.dd1 = nil
  local dd = rich("dd1"); dd.persist = true; dd.loaded = true; dd.isDead = true
  NT._native_step()
  local _, _, dst = NT.find("dd1")
  check(dst == "dead" and not NT.persistent("dd1"), "T-004: a dead squad left the registry, the owner learns it by state")
  R4.L[#R4.L + 1] = { k = "ll1", f = F, kind = "nemesis_npc", d = S4.last_day, pool = "nemesis" }
  for _ = 1, 4 do NT._native_step() end
  local _, _, lst = NT.find("ll1")
  check(lst == "lost", "T-004: a lost key is told as lost (" .. tostring(lst) .. ")")
  -- free: a platoon without an entry
  local fr = rich("free1"); fr.persist = true
  check(NT.free(fr) == true and fr.persist == false, "T-004: free makes an unregistered platoon temporary")
  -- one pool line per change
  check(dbg():find("pool outlaws ", 1, true) and dbg():find("pool nemesis ", 1, true), "T-004: debug.log has pool <name> used/cap lines")
  R4.L = {}
end

-- T-015 L2: NAT.walled reads a cached list (squared radii), refreshed rarely or when a gate read changes a radius
do
  local ti = C.cfg().town_info
  local wt
  for _, sid in ipairs(skeys(ti)) do local t = ti[sid]; if t.x and (t.type == nil or t.type == 1 or t.type == 2 or t.type == 3 or t.type == 5 or t.type == 6 or t.type == 7) then wt = t; break end end
  check(wt ~= nil, "T-015 L2: a walled town exists in the data")
  if wt then
    local r = KMM_C_INT and KMM_C_INT.town_walls_r(wt) or 1500
    check(NT.walled(wt.x, wt.z) == true, "T-015 L2: the town centre is inside the walls")
    check(NT.walled(wt.x + r + 50, wt.z) == true, "T-015 L2: the walls radius + 100 margin")
    local fx, fz = wt.x + 5000000, wt.z + 5000000
    check(NT.walled(fx, fz) == false, "T-015 L2: a far point is outside")
    local r0 = wt.r
    wt.r = 9000000
    check(NT.walled(fx, fz) == false, "T-015 L2: the list is cached, a changed radius is not re-read at once")
    CLOCK = CLOCK + 700
    check(NT.walled(fx, fz) == true, "T-015 L2: the list is refreshed after the refresh period")
    wt.r = r0; CLOCK = CLOCK + 700
    check(NT.walled(fx, fz) == false, "T-015 L2: and refreshed back")
  end
end

-- 10) смена мира: реестр — в новом состоянии, старые ключи не тянутся
C.reset()
local _, L10 = nat()
check(#L10 == 0, "новое состояние дирижёра: реестр пуст")
check(next(NT.disabled()) == nil, "Traces жив после всех сценариев")
local log = dbg()
check(cnt(log, "native ") >= 10, "маркеры native в debug.log (" .. cnt(log, "native ") .. ")")
print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
end
local okm, em = xpcall(MAIN, debug.traceback)
if not okm then error(em, 0) end
''', "test")
print("OK")
