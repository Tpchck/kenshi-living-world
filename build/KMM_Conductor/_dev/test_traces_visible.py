"""Офлайн-тест видимых событий KMM_Traces (trade_for/refugees/relic_salvage/smuggle_run → отряд рядом с игроком).
python -I -X utf8 build/KMM_Conductor/_dev/test_traces_visible.py → «OK n checks», код 1 при провале. Заглушки — из tools/test/test_runtime.py."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import sys
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_vis_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.001; FIRE("GameWorld::charsUpdate", {}) end end
function vs() local t = 0; for k, v in pairs(KMM_Traces.stats().by_kind) do if k:sub(1, 1) == "v" then t = t + v end end; return t end
local C = KMM_Conductor
C.reset()
if C.cfg().vassals then C.cfg().vassals.markets = {} end
for k, t in pairs(C.state().treaties or {}) do if t.seed then C.state().treaties[k] = nil end end   -- и стартовые присяги   -- VASSALS: сделки чёрных рынков (свои караваны) проверяет test_vassals.py
C.cfg().params.traces.first_hour_traces = 0; C.cfg().params.traces.arrive_enabled = false
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
check(next(tr.live_caravans or {}) ~= nil, "traces.json: live_caravans есть")
-- город с фракцией, у которой есть живой караван и беженцы
local T, TX, TZ, OWN
for sid, I in pairs(C.cfg().town_info) do
  for fid, f in pairs(C.state().F) do
    if f.alive and f.towns[sid] and tr.live_caravans[fid] and tr.factions[fid] and tr.factions[fid].refugees and I.x then T, TX, TZ, OWN = sid, I.x, I.z, fid end
  end
  if T then break end
end
check(T ~= nil, "найден город для теста")
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
ticks(5)   -- инициализация, подписка
local s0 = vs()
-- 1) событие рядом → один спавн
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = T, town_name = "T", cat = "food" })
ticks(3)
check(vs() == s0 + 1, "trade_for рядом: один спавн (" .. tostring(vs() - s0) .. ")")
check(KMM_Traces.stats().by_kind.vcaravan == 1, "тип vcaravan")
local sp = SPAWNS[#SPAWNS]
local live = tr.live_caravans[OWN]
local capped = tr.place_cap and tr.place_cap.templates and tr.place_cap.templates[live]
check(sp and (sp.sid == live or sp.sid == capped), "шаблон — живой караван фракции с учетом городского комплекта")
check(not (tr.dead and false) and tr.live_caravans[OWN] ~= nil, "наш караван не из dead_caravan_sids")
local isdead = false; for _, d in ipairs(tr.dead_caravan_sids) do if d == tr.live_caravans[OWN] then isdead = true end end
check(not isdead, "живой караван не в dead_caravan_sids (caravan_lost работает)")
-- 2) дубль не спавнится; лимит 60 с
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = T, town_name = "T", cat = "food" })
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "T", n = 5, why = "famine" })
ticks(5)
check(vs() == s0 + 1, "лимит: не чаще 1 на 60 с (в паузе)")
ticks(100)
check(vs() == s0 + 2 and KMM_Traces.stats().by_kind.vrefugees == 1, "refugees после паузы; дубль trade_for не спавнится")
-- 4) smuggle_run и relic_salvage
C.emit({ type = "smuggle_run", a = OWN, town_sid = T, town_name = "T", cat = "x" })
ticks(100)
check(KMM_Traces.stats().by_kind.vsmuggle == 1, "smuggle_run: T0-отряд")
C.emit({ type = "relic_salvage", a = OWN, town_sid = T, town_name = "T" })
ticks(100)
check(KMM_Traces.stats().by_kind.vexpedition == 1, "relic_salvage: отряд у города/руин")
-- 5) лимит живых 4
C.cfg().town_info.fake1 = { x = TX + 100, z = TZ }; C.cfg().town_info.fake2 = { x = TX + 200, z = TZ }
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = "fake1", town_name = "T2", cat = "ore" })
C.emit({ type = "refugees", a = OWN, town_sid = "fake2", town_name = "T2", n = 3, why = "z" })
ticks(200)
check(vs() == s0 + 4, "не более 4 живых наших отрядов (" .. tostring(vs() - s0) .. ")")
-- 6) далеко → ничего
PCS[1] = MKCH("Nameless", C.cfg().player_faction or "player", TX + 90000, TZ, { player = true, platoon = "player_squad" }); CHARS[1] = PCS[1]
local s1 = vs()
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "Far", n = 3, why = "x" })
ticks(100)
check(vs() == s1, "далеко: ничего")
-- 7) персонажей нет → ничего и без ошибок
PCS = {}; CHARS = {}
C.emit({ type = "refugees", a = OWN, town_sid = T, town_name = "None", n = 3, why = "y" })
ticks(100)
check(vs() == s1 and next(KMM_Traces.disabled()) == nil, "персонажей нет: ничего, ничего не отключено")
-- 8) сбой API отключает только visible
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }; CHARS = { PCS[1] }
CLOCK = CLOCK + 2000   -- TTL живых истёк
C.cfg().params.roads = C.cfg().params.roads or {}; C.cfg().params.roads.tribute = false   -- сборщики дани сами кладут курьера в очередь следов в том же такте
C.cfg().params.traces.radius = 0   -- события мира (колонны) не идут в общую очередь: их спавн сбоил бы свой переключатель spawn
DAYV = DAYV + 1; ticks(3)   -- новый день: дневной бюджет Traces (max_per_day) не съеден колоннами мировых событий, их число случайно
local TQ = KMM_Traces.queue(); for i = #TQ, 1, -1 do table.remove(TQ, i) end   -- следы, что смена дня и прежние разделы оставили в очереди
-- сбой только у шаблона видимого каравана: задания общей очереди (других модулей и той же фракции идут в том же такте) не должны ронять свой переключатель spawn
local FT = getGameWorld().theFactory; local ORIG_CRS = FT.createRandomSquad
FT.createRandomSquad = function(self, f, ...)
  local gd = select(5, ...)
  if FAIL_SPAWN and not (gd and (gd.stringID == live or gd.stringID == capped)) then FAIL_SPAWN = false; local r = { pcall(ORIG_CRS, self, f, ...) }; FAIL_SPAWN = true; if not r[1] then error(r[2], 0) end; return unpack(r, 2) end
  return ORIG_CRS(self, f, ...)
end
FAIL_SPAWN = true
C.emit({ type = "trade_for", a = OWN, b = OWN, town_sid = "fake1", town_name = "T3", cat = "x" })
for _ = 1, 100 do CLOCK = CLOCK + 1; KMM_Traces._tick(); if KMM_Traces.disabled().visible then break end end   -- такт только Traces: мировая симуляция Conductor не подкидывает чужих заданий в очередь
FAIL_SPAWN = false
local d = KMM_Traces.disabled()
check(d.visible == true, "сбой спавна отключил visible")
check(d.tick == nil and d.spawn == nil and d.caravan_lost == nil and d.events == nil, "остальные функции живы")
FAIL_SPAWN = false; FT.createRandomSquad = ORIG_CRS
print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
