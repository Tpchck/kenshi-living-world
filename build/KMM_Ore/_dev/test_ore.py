"""Офлайн-тест KMM_Ore v3 на LuaJIT из KenshiLua (lua51.dll) с заглушками API игры. Без игры, без сети, < 5 с.
cd build/KMM_Ore/_dev && python -I -X utf8 ../../../tools/test/log_sandbox.py test_ore.py
Пути C:/KenshiModMap/logs/ перенаправляются во временную папку — реальные логи не трогаются.
Тесты не зависят от порядка обхода таблиц (проверяются множества и суммы)."""
import ctypes
import os
import sys
import tempfile

sys.path.append(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
sys.path.append(os.path.join(KMM_ROOT, "tools", "test"))
import lua_harness as _lh  # noqa: E402  (T-002 step 11)

_FWD = KMM_ROOT.replace("\\", "/")
SCRIPT = _FWD + "/build/KMM_Ore/scripts/init/kmm_ore.lua"
CONFIG = _FWD + "/build/KMM_Ore/scripts/ore_config.lua"
TEMPLATES = _FWD + "/build/KMM_Ore/scripts/ore_templates.lua"
SCRIPTS_DIR = _FWD + "/build/KMM_Ore/scripts"

STUBS = r"""
TMP = "%(tmp)s"
OPEN_LOG, LOGS, REG, PM, NM = {}, {}, {}, {}, {}
API_CALLS, BODY_CALLS, BREAK, SEED, REGION_BREAK, REGION = 0, 0, false, 777, false, 0.5
local real_open = io.open
io.open = function(p, m)
  OPEN_LOG[#OPEN_LOG + 1] = tostring(p) .. "|" .. tostring(m)
  p = tostring(p):gsub("^C:/KenshiModMap/logs/", TMP .. "/")
  return real_open(p, m)
end
function read_tmp(name) local f = real_open(TMP .. "/" .. name, "r"); if not f then return nil end; local s = f:read("*a"); f:close(); return s end
CLOCK, DAY = 100, 10.0
os.clock = function() return CLOCK end
package.path = "%(scripts)s/?.lua;" .. package.path
KenshiLua = { log = function(s) LOGS[#LOGS + 1] = s end }
Events = { h = {}, n = 0 }
function Events.on(name, f) Events.n = Events.n + 1; Events.h[name] = f; REG[#REG + 1] = name; return Events.n end
function Events.off(id) end
-- мир: здания для getObjectsWithinSphere
BUILDINGS = {}
local ts = { getTotalDays = function() return DAY end }
local gw = { getTimeStamp_inGameHours = function() return ts end }
SPHERES = {}
function gw:getObjectsWithinSphere(buf, pos, r, typ, maxn, skip)
  SPHERES[#SPHERES + 1] = { x = pos.x, z = pos.z, r = r, maxn = maxn }
  for _, b in ipairs(BUILDINGS) do
    if (b.x - pos.x) ^ 2 + (b.z - pos.z) ^ 2 <= r * r and #buf < maxn then buf[#buf + 1] = { getHandle = function() return b.h end } end
  end
end
function getGameWorld() API_CALLS = API_CALLS + 1; return gw end
lektor = { new = function(t) local o = {}; function o:clear() for i = #self, 1, -1 do self[i] = nil end end; return o end }
PCS = {}
local pi = { getAllPlayerCharacters = function() return PCS end }
function getPlayerInterface() API_CALLS = API_CALLS + 1; return pi end
WORLDS = {}
function world_state() local S = WORLDS[SEED]; if not S then S = { seed = { r = SEED } }; WORLDS[SEED] = S end; return S end
KMM_Conductor = {
  state = function() return world_state() end,
  cfg = function() return { player_faction = "204-gamedata.base" } end,
  region_ore = function(x, z) if REGION_BREAK then error("region_ore boom") end; return REGION end,
  player_mined = function(a, x, z) PM[#PM + 1] = a end,
  npc_mined = function(a, x, z) NM[#NM + 1] = a; return a end,
}
function nm_sum() local s = 0; for _, a in ipairs(NM) do s = s + a end; return s end
-- T-008: loaded NPCs of the KMM_Gov snapshot (town workers, camp slaves); install_gov() switches the snapshot on
NPCS = {}
function install_gov() KMM_Gov = { snapshot = function(ttl) return { list = NPCS } end, run = function(n, f, ...) return f(...) end } end
function mknpc(hs, x, z, task, hand, slave, fid)
  local c = { hs = hs, x = x, z = z, task = task, hand = hand, slave = slave }
  function c:getBody()
    BODY_CALLS = BODY_CALLS + 1
    local me = self
    return { getCurrentAction = function()
      if not me.task then return nil end
      return { key = function() return me.task end, subject = me.hand }
    end }
  end
  function c:isSlave() return self.slave and 1 or 0 end
  function c:isPlayerCharacter() return false end
  function c:getHandle() local s = self.hs; return { toString = function() return s end } end
  local r = { ch = c, x = x, z = z, h = hs, fid = fid or "npc-faction", dead = false }
  NPCS[#NPCS + 1] = r
  return c, r
end
function pm_sum() local s = 0; for _, a in ipairs(PM) do s = s + a end; return s end
-- узел: Building (b) с ProductionBuilding (pb). Методы RootObjectBase — у Building; у pb поле уровня, состояние и стороны машины
-- (T-008): currentOperators (множество hand -> true, как std::set в KenshiLua: pairs даёт элемент ключом), getOccupant, выход.
NB = 0
function mkhand(s, ch) return { s = s, ch = ch, toString = function(self) return self.s end, isValid = function() return true end,
                                getCharacter = function(self) return self.ch end } end
function mknode(sid, x, z, lvl, opt)
  opt = opt or {}
  local pb = { _resourceMiningLevel = lvl, productionState = opt.state or 2, currentOperators = opt.ops, out = 0, occ = nil }
  function pb:getOccupant() return self.occ end
  function pb:getCurrentProductionQuantity() return self.out end
  local b = { pb = pb, sid = sid, x = x, z = z, name = opt.name or "Iron", player = opt.player or false, power = opt.power ~= false, funcs = opt.funcs,
              faction = opt.faction and { data = { stringID = opt.faction } } or nil }
  function b:getProductionBuilding() return self.pb end
  function b:getBuildingClass() return 4 end   -- BuildingClassType integer (EnumsReference: 4 = BCTYPE_PRODUCTION)
  function b:getGameData()
    local me = self
    local gd = { stringID = self.sid, name = self.name }
    function gd:getListSize(n) return me.funcs and #me.funcs or 0 end
    function gd:getFromList(n, i) return me.funcs and me.funcs[i + 1] end
    return gd
  end
  function b:getPosition() return { x = self.x, y = 0, z = self.z } end
  function b:getName() return self.name end
  function b:setName(n) self.name = n end
  function b:isThePlayer() return self.player end
  function b:getFaction() return self.faction end
  function b:isPowerOn() return self.power end
  function b:isBroken() return false end
  NB = NB + 1
  local h = { b = b, s = "B" .. NB }
  function h:isValid() return not self.b.gone end
  function h:getBuilding() if self.b.gone then return nil end; return self.b end
  function h:toString() return self.s end
  b.h = h
  function b:getHandle() return self.h end
  BUILDINGS[#BUILDINGS + 1] = b
  return pb, h, b
end
function mkchar(name, x, z, hand, task, field)
  local c = { name = name, x = x, z = z, hand = hand, task = task or 87, field = field or "subject" }
  function c:getHandle() local s = self.name; return { toString = function() return s end } end
  function c:getPosition() return { x = self.x, y = 0, z = self.z } end
  function c:getOrdersReciever() return self.receiver end
  function c:getBody()
    BODY_CALLS = BODY_CALLS + 1
    if BREAK then error("getBody: binding changed") end
    local ch = self
    return { getCurrentAction = function()
      if not ch.hand then return nil end
      local a = { key = function() return ch.task end }
      a[ch.field] = ch.hand
      return a
    end }
  end
  return c
end
function mktask(task, hand, field)
  local t = { key = function() return task end }
  t[field or "subject"] = hand
  return t
end
function TICK(n, dclock, dday)
  for _ = 1, n do
    CLOCK = CLOCK + (dclock or 1); DAY = DAY + (dday or 0.01)
    Events.h["GameWorld::charsUpdate"]({})
  end
end
function count(t) local k = 0; for _ in pairs(t) do k = k + 1 end; return k end
function first(t) for k, v in pairs(t) do return v, k end end
function hasnode(prefix) for k, v in pairs(KMM_Ore.nodes()) do if k:sub(1, #prefix) == prefix then return v end end end
"""


class Lua:
    def __init__(self, tmp):
        self.L, self.st = _lh.open_lua()
        self.L.lua_close.argtypes = [ctypes.c_void_p]
        self.run(STUBS % {"tmp": tmp, "scripts": SCRIPTS_DIR}, "stubs")

    def run(self, code, name="chunk"):
        rc = self.L.luaL_loadstring(self.st, code.encode("utf-8")) or self.L.lua_pcall(self.st, 0, 0, 0)
        if rc:
            msg = self.L.lua_tolstring(self.st, -1, None)
            self.L.lua_settop(self.st, 0)
            raise AssertionError(f"{name}: {msg.decode('utf-8', 'replace') if msg else rc}")

    def load_module(self):
        self.run(f'dofile("{SCRIPT}")', "load kmm_ore.lua")

    def close(self):
        self.L.lua_close(self.st)


def compile_only(path):
    L, st = _lh.open_lua()
    L.lua_close.argtypes = [ctypes.c_void_p]
    rc = L.luaL_loadfile(st, path.encode("utf-8"))
    msg = L.lua_tolstring(st, -1, None) if rc else None
    L.lua_close(st)
    if rc:
        raise AssertionError(f"syntax {path}: {msg.decode('utf-8', 'replace')}")


RESULTS = []
CASES = []


def case(name):
    def deco(fn):
        def wrapped():
            tmp = tempfile.mkdtemp(prefix="kmm_ore_").replace("\\", "/")
            lua = Lua(tmp)
            try:
                fn(lua, tmp)
                RESULTS.append((name, True, ""))
            except AssertionError as e:
                RESULTS.append((name, False, str(e)))
            finally:
                lua.close()
        wrapped.__name__ = fn.__name__
        CASES.append(wrapped)
        return wrapped
    return deco


@case("syntax: kmm_ore.lua, ore_config.lua, ore_templates.lua компилируются (LuaJIT KenshiLua)")
def t_syntax(lua, tmp):
    compile_only(SCRIPT)
    compile_only(CONFIG)
    compile_only(TEMPLATES)


@case("загрузка модуля: только charsUpdate, ни I/O, ни API игры")
def t_load(lua, tmp):
    lua.load_module()
    lua.run("""
      assert(#REG == 1 and REG[1] == "GameWorld::charsUpdate", "registered: " .. table.concat(REG, ","))
      assert(#OPEN_LOG == 0, "io.open at load: " .. table.concat(OPEN_LOG, ";"))
      assert(API_CALLS == 0, "game API called at load: " .. API_CALLS)
      assert(KMM_Ore and KMM_Ore.tick and KMM_Ore.status, "KMM_Ore table")
      assert(package.loaded.ore_config == nil and package.loaded.ore_templates == nil, "config read at load")
    """)


@case("загрузка сейва, персонажей ещё нет: ничего не происходит")
def t_no_chars(lua, tmp):
    lua.load_module()
    lua.run("""
      PCS = {}
      TICK(300, 1, 0.01)
      assert(BODY_CALLS == 0, "body calls")
      assert(#OPEN_LOG == 0, "io: " .. table.concat(OPEN_LOG, ";"))
      assert(KMM_Ore._rt.ready == false and KMM_Ore._rt.world == nil, "not ready")
      assert(count(KMM_Ore.disabled()) == 0, "nothing disabled")
    """)


@case("истощение: R0 класса, уровень = base*(R/R0)^k*жила региона, подпись, файл, узлы в состоянии мира, порции в мир")
def t_happy(lua, tmp):
    lua.load_module()
    lua.run("""
      PB, H, B = mknode("14521-rebirth.mod", 1000, 2000, 1.0)
      PCS = { mkchar("A", 1010, 2010, H), mkchar("B", 5000, 5000, nil) }
      TICK(5, 1, 0.01)
      assert(BODY_CALLS == 0, "worked before delay: " .. BODY_CALLS)
      TICK(10, 1, 0.01)
      assert(KMM_Ore._rt.ready, "ready after delay")
      TICK(200, 1, 0.05)    -- ~10 игровых суток, шахтёр всё время на узле
      local s = first(KMM_Ore.nodes())
      assert(s, "node created")
      assert(math.abs(s.R0 - 400) < 1e-6, "R0 = class R0 (region is live, not baked in): " .. s.R0)
      assert(s.R < s.R0 and s.hours > 100, "depleted: R=" .. s.R .. " hours=" .. s.hours)
      local want = math.max(0.02, (math.max(0, s.R) / s.R0) ^ 1.5) * 0.5
      assert(math.abs(PB._resourceMiningLevel - want) < 1e-3, "level " .. PB._resourceMiningLevel .. " want " .. want)
      assert(string.find(B.name, "^Iron %[ore left %d+%% vein 50%%%]$"), "label: " .. tostring(B.name))
      assert(WORLDS[777].ore_nodes == KMM_Ore.nodes(), "nodes live in conductor state (saved with the game)")
      assert(#PM > 0 and #PM <= 10 * 24 / 2 + 2, "fed in portions (2 game hours), not per poll: " .. #PM)
      assert(math.abs(pm_sum() - 0.25 * s.hours) < 0.25 * 2 * 1.0 + 1e-6, "fed = 0.25 * hours (minus last portion): " .. pm_sum() .. " vs " .. s.hours)
      local st = read_tmp("ore_nodes_w777.tsv"); assert(st and st:find("14521%-rebirth%.mod@1000,2000"), "fallback state file")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("NEW node") and ol:find("MINE ") and ol:find("source=save%(new%)"), "ore.log: " .. ol)
      assert(count(KMM_Ore.disabled()) == 0, "nothing disabled")
    """)


@case("цель по currentSubTarget и мод-бур из ore_templates (Soulbody) считаются")
def t_subtarget(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h1 = mknode("14521-rebirth.mod", 0, 0, 1.0)
      local _, h2 = mknode("5008195-Soulbody.mod", 9000, 9000, 0.8, { name = "SC Iron Ore Drill red" })
      PCS = { mkchar("A", 0, 0, h1, 87, "currentSubTarget"), mkchar("B", 9000, 9000, h2, 87) }
      TICK(100, 1, 0.05)
      assert(hasnode("14521-rebirth.mod@") and hasnode("14521-rebirth.mod@").hours > 0, "subtarget node worked")
      local d = hasnode("5008195-Soulbody.mod@"); assert(d and d.cls == "mine" and d.res == "iron", "mod drill as mine")
    """)


@case("далеко от узла / haul / камень: труд не считается; CHAIN пишет стадии обрыва")
def t_filters(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h1 = mknode("14521-rebirth.mod", 0, 0, 1.0)
      local _, h2 = mknode("campfire-x", 0, 0, 1.0, { name = "Campfire" })
      PCS = { mkchar("far", 5000, 5000, h1), mkchar("haul", 0, 0, h1, 113), mkchar("fire", 0, 0, h2) }
      TICK(100, 1, 0.05)
      assert(KMM_Ore._rt.ready and BODY_CALLS > 0, "polled")
      assert(count(KMM_Ore.nodes()) == 0, "no nodes")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("CHAIN [^\\n]*far=%d+[^\\n]*not_ore=%d+[^\\n]*task_other=%d+"), "chain line: " .. ol)
      assert(ol:find("SKIP template campfire%-x"), "non-ore production skipped once")
    """)


@case("B7: 189 считается; 221/190 pretend — нет, но SKIP task один раз")
def t_b7_tasks(lua, tmp):
    lua.load_module()
    lua.run("""
      local pb1, h1 = mknode("14521-rebirth.mod", 0, 0, 1.0)
      local pb2, h2 = mknode("42248-gamedata.base", 9000, 9000, 1.0)
      PCS = { mkchar("slave", 0, 0, h1, 189), mkchar("pretend", 9000, 9000, h2, 221) }
      TICK(100, 1, 0.05)
      assert(count(KMM_Ore.nodes()) == 1, "only the 189 node: " .. count(KMM_Ore.nodes()))
      local s = first(KMM_Ore.nodes()); assert(s.tpl == "14521-rebirth.mod" and s.R < s.R0, "189 depletes")
      assert(pb2._resourceMiningLevel == 1.0, "pretend node untouched")
      local ol = read_tmp("ore.log") or ""
      local _, n = ol:gsub("SKIP task=221 at ore node 42248%-gamedata%.base", ""); assert(n == 1, "skip logged once: " .. n)
    """)


@case("приказ игрока на рудный узел: подписка после старта, TaskType учится (LEARN), затем считается")
def t_learn(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("42249-gamedata.base", 0, 0, 1.0, { name = "Copper" })
      PCS = { mkchar("A", 0, 0, h, 77) }
      TICK(40, 1, 0.05)
      assert(count(KMM_Ore.nodes()) == 0, "unknown task not counted")
      local f = Events.h["PlayerInterface::newPlayerTaskSelectedCharacters"]
      assert(f, "order hook registered lazily: " .. table.concat(REG, ","))
      f({}, 77, h, nil, { x = 0, y = 0, z = 0 }, false)
      assert(KMM_Ore.learned()[77], "learned 77")
      TICK(60, 1, 0.05)
      local s = first(KMM_Ore.nodes()); assert(s and s.res == "copper" and s.hours > 0, "now counted")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("LEARN task=77") and ol:find("ORDER task=77 node=42249%-gamedata%.base"), "markers: " .. ol)
    """)


@case("запасная классификация по функциональности шаблона (LEARN template)")
def t_funcs(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("31337-newmod.mod", 0, 0, 1.0, { name = "Big Iron Drill", funcs = { "x", "1869-gamedata.base" } })
      PCS = { mkchar("A", 0, 0, h, 87) }
      TICK(100, 1, 0.05)
      local s = hasnode("31337-newmod.mod@"); assert(s and s.cls == "mine" and s.res == "iron", "learned template")
      assert((read_tmp("ore.log") or ""):find("LEARN template 31337%-newmod%.mod"), "marker")
    """)


@case("автобур игрока под питанием: AUTO-часы без шахтёра; без питания, чужой или с шахтёром — нет двойного счёта")
def t_auto(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, _, b1 = mknode("2098-gamedata.base", 100, 0, 1.0, { name = "Ore Drill III", player = true })
      local _, _, b2 = mknode("5008199-Soulbody.mod", 200, 0, 1.0, { name = "SC Auto", player = true, power = false })
      local _, _, b3 = mknode("5008200-Soulbody.mod", 300, 0, 1.0, { name = "SC Auto", player = false })
      PCS = { mkchar("idle", 0, 0, nil) }
      for _ = 1, 40 do TICK(30, 1, 0.01) end   -- 40 сканов по 30 с, ~12 игровых суток
      local s1 = hasnode("2098-gamedata.base@"); assert(s1 and s1.hours > 100, "auto hours: " .. tostring(s1 and s1.hours))
      local s2 = hasnode("5008199-Soulbody.mod@"); assert(s2 and s2.hours == 0, "unpowered: no hours")
      assert(not hasnode("5008200-Soulbody.mod@"), "npc drill not ours")
      assert(KMM_Ore.stats().auto_hours > 100 and KMM_Ore.stats().work_hours == 0, "auto only")
      assert((read_tmp("ore.log") or ""):find("AUTO 2098"), "AUTO marker")
    """)


@case("жила региона живая: падение region_ore снижает уровень узла после обновления")
def t_region(lua, tmp):
    lua.load_module()
    lua.run("""
      local pb, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(40, 1, 0.01)
      local l1 = pb._resourceMiningLevel
      REGION = 0.1
      TICK(60, 1, 0.01)   -- > 6 игровых часов
      local l2 = pb._resourceMiningLevel
      assert(l2 < l1 * 0.5, "region drop lowers level: " .. l1 .. " -> " .. l2)
      local s = first(KMM_Ore.nodes())
      assert(math.abs(l2 - math.max(0.02, (s.R / s.R0) ^ 1.5) * 0.2) < 1e-3, "floor 0.2 of vein: " .. l2)
    """)


@case("ORE4: движок пересчитал поле (загрузка/достройка): чужое значение = новая base, наш множитель пишется снова")
def t_rebase(lua, tmp):
    lua.load_module()
    lua.run("""
      local pb, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(80, 1, 0.02)
      local s = first(KMM_Ore.nodes())
      assert(s and s.base == 1.0 and s.lw and math.abs(pb._resourceMiningLevel - s.lw) < 1e-9, "last write remembered in the node")
      local l1 = pb._resourceMiningLevel
      assert(l1 < 1.0, "cut applied: " .. l1)
      pb._resourceMiningLevel = 0.6     -- setupMiningResourceLevel: terrain value of the spot
      TICK(5, 1, 0.02)
      assert(math.abs(s.base - 0.6) < 1e-9, "engine value adopted as base: " .. tostring(s.base))
      assert(math.abs(pb._resourceMiningLevel - 0.6 * l1) < 0.02, "cut re-applied on the new base: " .. pb._resourceMiningLevel)
      local b2 = s.base
      TICK(20, 1, 0.02)
      assert(s.base == b2, "own writes are never taken for the engine's (no compounding)")
      assert(KMM_Ore.ore_kind("14521-rebirth.mod") == "iron" and KMM_Ore.ore_kind("2098-gamedata.base") == "iron"
             and KMM_Ore.ore_kind("56977-Copper drill.mod") == "copper" and KMM_Ore.ore_kind("nope") == nil, "ore_kind lookup")
    """)


@case("порции: не больше chars_per_poll персонажей за опрос")
def t_portions(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = {}; for i = 1, 10 do PCS[i] = mkchar("c" .. i, 0, 0, h) end
      TICK(20, 1, 0.01)
      assert(KMM_Ore._rt.ready, "ready")
      local b0 = BODY_CALLS; TICK(1, 1, 0.01); assert(BODY_CALLS - b0 == 4, "per poll " .. (BODY_CALLS - b0))
      b0 = BODY_CALLS; TICK(5, 0.2, 0.001); assert(BODY_CALLS - b0 <= 4, "rate limit " .. (BODY_CALLS - b0))
    """)


@case("ошибка API: поток отключается, причина в debug.log, исключение наружу не выходит")
def t_api_error(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(20, 1, 0.01)
      BREAK = true
      TICK(5, 1, 0.01)
      assert(KMM_Ore.disabled().tick, "tick disabled")
      local d = read_tmp("debug.log"); assert(d and d:find("%[KMM_Ore%] tick disabled until restart: .*getBody"), "debug.log: " .. tostring(d))
      local b0 = BODY_CALLS; BREAK = false; TICK(50, 1, 0.01)
      assert(BODY_CALLS == b0, "stays off for the session")
      KMM_Ore.tick()
    """)


@case("ошибка скана (T-015 L3: оба вызова сферы под pcall): тик живёт, ошибка в логе один раз, труд персонажей считается")
def t_scan_error(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      getGameWorld = function() local gw = { getTimeStamp_inGameHours = function() return { getTotalDays = function() return DAY end } end }
        function gw:getObjectsWithinSphere() error("sphere boom") end; return gw end
      TICK(100, 1, 0.05)
      local d = KMM_Ore.disabled(); assert(not d.tick and not d.scan, "the failing sphere call is caught on the spot, nothing disabled")
      assert(first(KMM_Ore.nodes()).hours > 0, "char work counted")
      TICK(100, 1, 0.05)
      local ol = read_tmp("ore.log") or ""
      local _, n = ol:gsub("TASK API scan_sphere failed", "")
      assert(n == 1, "sphere failure logged once: " .. n)
    """)


@case("ошибка getGameWorld/getPlayerInterface: ждём, без исключения")
def t_world_missing(lua, tmp):
    lua.load_module()
    lua.run("""
      getPlayerInterface = function() error("no interface in main menu") end
      TICK(50, 1, 0.01)
      getPlayerInterface = function() return nil end
      TICK(50, 1, 0.01)
      assert(not KMM_Ore._rt.ready and count(KMM_Ore.disabled()) == 0, "waiting, nothing disabled")
    """)


@case("ошибка дирижёра: отключается только связь, истощение работает (жила = 1)")
def t_conductor_error(lua, tmp):
    lua.load_module()
    lua.run("""
      REGION_BREAK = true
      local pb, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(100, 1, 0.05)
      local d = KMM_Ore.disabled()
      assert(d.conductor_link and not d.tick, "only link disabled")
      local s = first(KMM_Ore.nodes()); assert(s and math.abs(s.R0 - 400) < 1e-6 and s.R < 400, "full R0 and depletion")
      assert(pb._resourceMiningLevel < 1.0, "level written")
    """)


@case("ore_enabled = false: тик сразу выходит")
def t_disabled(lua, tmp):
    lua.run("""
      local c = dofile("%s"); c.ore_enabled = false; package.loaded.ore_config = c
    """ % CONFIG)
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      local a0 = API_CALLS
      TICK(100, 1, 0.05)
      assert(API_CALLS == a0 and BODY_CALLS == 0 and #OPEN_LOG == 0, "no API/IO")
    """)


@case("tick_source = conductor: свой обработчик молчит, KMM_Ore.tick() работает")
def t_conductor_source(lua, tmp):
    lua.run("""
      local c = dofile("%s"); c.tick_source = "conductor"; package.loaded.ore_config = c
    """ % CONFIG)
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(100, 1, 0.05)
      assert(BODY_CALLS == 0, "own handler idle")
      for _ = 1, 100 do CLOCK = CLOCK + 1; DAY = DAY + 0.05; KMM_Ore.tick(); Events.h["GameWorld::charsUpdate"]({}) end
      assert(BODY_CALLS > 0 and count(KMM_Ore.nodes()) == 1, "worked via conductor call")
    """)


@case("загрузка сейва того же мира: узлы берутся из нового состояния дирижёра (откат вместе с сейвом)")
def t_reload_same_world(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(100, 1, 0.05)
      local R1 = first(KMM_Ore.nodes()).R
      -- игрок загрузил более ранний сейв того же мира: дирижёр отдал новую таблицу состояния со старыми узлами
      WORLDS[777] = { seed = { r = 777 }, ore_nodes = { ["14521-rebirth.mod@0,0"] = { cls = "surface", tpl = "14521-rebirth.mod", R = 390, R0 = 400, base = 1, last_day = DAY, hours = 10, recent = 0 } } }
      TICK(3, 1, 0.01)
      local s = KMM_Ore.nodes()["14521-rebirth.mod@0,0"]
      assert(KMM_Ore.nodes() == WORLDS[777].ore_nodes and s.R > R1 and s.R <= 390, "rolled back with the save: " .. s.R .. " vs " .. R1)
    """)


@case("старый сейв без S.ore_nodes: импорт из файла мира; смена мира — своё состояние")
def t_worlds(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(100, 1, 0.05)
      SEED = 888
      PCS = {}; TICK(5, 1, 0.01)
      PCS = { mkchar("A", 0, 0, h) }; TICK(30, 1, 0.01)
      assert(KMM_Ore._rt.world == "w888", "new world")
      assert(read_tmp("ore_nodes_w777.tsv"), "old world saved to file")
    """)
    lua.close()
    lua2 = Lua(tmp)                 # новая сессия игры: тот же мир 777, состояние дирижёра без ore_nodes (сейв до v3)
    lua.st = lua2.st
    lua2.load_module()
    lua2.run("""
      local _, h = mknode("14521-rebirth.mod", 0, 0, 1.0)
      PCS = { mkchar("A", 0, 0, h) }
      TICK(12, 1, 0.01)
      local s = first(KMM_Ore.nodes())
      assert(s and s.R < s.R0, "imported depleted node")
      assert(WORLDS[777].ore_nodes == KMM_Ore.nodes(), "now in conductor state")
      assert((read_tmp("ore.log") or ""):find("source=file%->save"), "import marker")
    """)


@case("сводка S.base.ore пишется, только если база игрока уже известна")
def t_summary(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, h = mknode("14521-rebirth.mod", 50, 60, 1.0)
      PCS = { mkchar("A", 50, 60, h) }
      TICK(100, 1, 0.05)
      assert(world_state().base == nil, "no base created")
      world_state().base = { known = true, x = 0, z = 0, value = 40 }
      for _ = 1, 3 do TICK(61, 1, 0.01) end
      local o = world_state().base.ore
      assert(o and o.active == 1 and o.recent > 0 and o.x == 50 and o.z == 60, "summary: " .. tostring(o and o.active))
    """)


@case("T-003 nodes=0: цель — поле с ProductionBuilding (subject — стол, currentSubTarget — узел); узел без pb черпает жилу без записи уровня")
def t_target_production(lua, tmp):
    lua.load_module()
    lua.run("""
      local pb1, h1 = mknode("14521-rebirth.mod", 0, 0, 1.0)
      local _, ht, bt = mknode("table-x", 5, 5, 1.0); bt.pb = nil; bt.name = "Table"
      local _, h2, b2 = mknode("14521-rebirth.mod", 9000, 9000, 1.0); b2.pb = nil
      local A = mkchar("A", 0, 0, ht, 87)
      function A:getBody() return { getCurrentAction = function() return { key = function() return 87 end, subject = ht, currentSubTarget = h1 } end } end
      local B = mkchar("B", 9000, 9000, h2, 87)
      local C = mkchar("C", 5, 5, ht, 87)
      PCS = { A, B, C }
      TICK(200, 1, 0.05)
      local n1 = hasnode("14521-rebirth.mod@0,0"); assert(n1 and n1.hours > 0, "subject is a table, currentSubTarget is the node: node worked")
      assert(pb1._resourceMiningLevel < 1.0, "level written on the production node: " .. pb1._resourceMiningLevel)
      local n2 = hasnode("14521-rebirth.mod@9000,9000"); assert(n2 and n2.hours > 0 and n2.R < n2.R0, "ore node without pb: work counted")
      assert(n2.base == -1, "ore node without pb: no level base")
      assert(pm_sum() > 0, "the world vein got the player work")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("NOPB ore node 14521%-rebirth%.mod"), "NOPB line: " .. ol)
      assert(ol:find("SKIP target table%-x %(Table%) task=87 field=subject"), "SKIP line names the non-production target: " .. ol)
      local k = 0; for _ in ol:gmatch("SKIP target table%-x") do k = k + 1 end; assert(k == 1, "once per template: " .. k)
      assert(count(KMM_Ore.disabled()) == 0, "nothing disabled")
    """)


@case("T-008: чужой тип задачи проверяется по персонажам, а не три раза на сессию; CHAIN: workers и at_node")
def t_foreign_budget(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, hfar = mknode("14521-rebirth.mod", 9000, 9000, 1.0)
      local _, hnear = mknode("42248-gamedata.base", 0, 0, 1.0)
      PCS = { mkchar("a", 0, 0, hfar, 113), mkchar("b", 0, 0, hfar, 113), mkchar("c", 0, 0, hfar, 113),
              mkchar("d", 0, 0, hfar, 113), mkchar("e", 0, 0, hnear, 113), mkchar("w", 0, 0, hnear, 87) }
      TICK(100, 1, 0.05)
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("SKIP task=113 at ore node 42248%-gamedata%.base"), "5th char of a foreign type still inspected: " .. ol)
      assert(ol:find("CHAIN [^\\n]*workers=1 at_node=1"), "chain line has workers/at_node: " .. ol)
    """)


@case("T-008 step 2: work Tasker target is found behind movement action 29")
def t_work_task_target(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, htable, btable = mknode("table-x", 0, 0, 1.0, { name = "Table" }); btable.pb = nil
      local _, hmine = mknode("2056-gamedata.base", 0, 0, 1.0, { name = "Ore Mine" })
      local A = mkchar("miner", 0, 0, htable, 29)
      local job = mktask(87, htable); job.currentSubTarget = hmine
      A.receiver = { permajobs = { job }, jobs = {} }
      local _, hmine2 = mknode("2056-gamedata.base", 2000, 0, 1.0, { name = "Ore Mine II" })
      local B = mkchar("ordered-miner", 2000, 0, hmine2, 31)
      B.receiver = { orders = {
        getFirstTask = function() return mktask(87, hmine2) end,
        getSecondTask = function() return nil end,
        getLastTask = function() return nil end,
      }, permajobs = {}, jobs = {} }
      PCS = { A, B }
      TICK(100, 1, 0.05)
      local s = hasnode("2056-gamedata.base@")
      assert(s and s.hours > 0, "mining work is counted from the permajob target")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("LINK worker=miner who=player via=permajobs%[1%] action=29 task=87 field=currentSubTarget building_class=4 %-> node=2056%-gamedata%.base@0,0 class=mine res=iron"),
        "permajob worker-to-node trace: " .. ol)
      assert(ol:find("LINK worker=ordered%-miner who=player via=orders%.getFirstTask action=31 task=87 field=subject building_class=4 %-> node=2056%-gamedata%.base@2000,0 class=mine res=iron"),
        "order worker-to-node trace: " .. ol)
      assert(ol:find("CHAIN [^\\n]*nodes=2 mines=2 linked=2 workers=2"), "chain reports the loaded mines: " .. ol)
    """)


@case("T-008 step 2: town miners and camp slaves (KMM_Gov snapshot, pretend labour) link to loaded mines; nodes, town vein, level")
def t_npc_miners(lua, tmp):
    lua.load_module()
    lua.run("""
      install_gov()
      local pbi, hiron = mknode("2056-gamedata.base", 1000, 0, 1.0, { name = "Ore Mine" })            -- town iron mine
      local pbs, hstone = mknode("1509-gamedata.base", -1000, 0, 1.0, { name = "Stone Mine" })       -- slave camp stone mine
      local _, hfar = mknode("2094-gamedata.base", 60000, 0, 1.0, { name = "Ore Mine II" })         -- not loaded near the squad
      PCS = { mkchar("me", 0, 0, nil) }                                                                -- the player stands idle in town
      mknpc("t1", 1010, 0, 221, hiron); mknpc("t2", 990, 5, 87, hiron)                                 -- town crew: pretend + real
      mknpc("s1", -1005, 0, 190, hstone, true); mknpc("s2", -995, 0, 189, hstone, true)                -- camp slaves
      mknpc("guard", 1000, 30, 4, hiron)                                                               -- a guard fighting near the mine
      mknpc("far", 30000, 0, 189, hfar)                                                                -- far from every loaded mine
      TICK(400, 1, 0.01)
      local ni, ns = hasnode("2056-gamedata.base@"), hasnode("1509-gamedata.base@")
      assert(ni and (ni.npc or 0) > 0 and ns and (ns.npc or 0) > 0, "both mines worked by NPCs: " .. tostring(ni and ni.npc) .. " / " .. tostring(ns and ns.npc))
      assert(ns.res == "stone" and ni.res == "iron", "stone mine is a node of its own resource")
      assert(not hasnode("2094-gamedata.base@"), "a mine not loaded around the squad stays out")
      assert((ni.hours or 0) == 0 and pm_sum() == 0, "NPC labour is not the player's (no recent, no player_mined)")
      assert(nm_sum() > 0, "town vein drawn through npc_mined")
      assert(math.abs(nm_sum() - 0.25 * ni.npc) <= 0.25 * 2 * 2 + 1e-6, "only iron feeds the world vein: " .. nm_sum() .. " vs " .. ni.npc)
      assert(ni.R == ni.R0 and ns.R == ns.R0, "NPC hours leave the node R (the player's ledger): " .. ni.R)
      assert(pbi._resourceMiningLevel < 1.0, "level follows the region vein on the NPC mine: " .. pbi._resourceMiningLevel)
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("LINK worker=s1 who=slave via=task:190 field=subject faction=npc%-faction %-> node=1509%-gamedata%.base@%-1000,0 class=mine res=stone"), "slave link: " .. ol)
      assert(ol:find("LINK worker=t1 who=npc via=task:221") and ol:find("LINK worker=t2 who=npc via=task:87"), "town crew links")
      assert(not ol:find("LINK worker=guard") and not ol:find("LINK worker=far"), "no guard, no far NPC")
      assert(ol:find("CHAIN [^\\n]*nodes=2 mines=2 linked=2 workers=4 at_node=0 player=0 npc=2 slave=2 via=task:%d+[^\\n]*npc_tasks=[^\\n]*api=[^\\n]*snap:ok"), "chain: " .. ol)
      assert(KMM_Ore.is_miner("s1") and KMM_Ore.is_miner("t1") and not KMM_Ore.is_miner("guard"), "is_miner for KMM_Town")
      assert(count(KMM_Ore.disabled()) == 0, "nothing disabled")
    """)


@case("T-008 step 2: the mine's operator set names workers (engine side); the same NPC through his task is counted once")
def t_operators(lua, tmp):
    lua.load_module()
    lua.run("""
      install_gov()
      local slave = { isPlayerCharacter = function() return false end, isSlave = function() return 1 end }
      local hs1 = mkhand("s1", slave)
      local ops = { [hs1] = true }
      local pb, h = mknode("1509-gamedata.base", 500, 0, 1.0, { name = "Stone Mine", ops = ops })
      PCS = { mkchar("me", 0, 0, nil) }
      mknpc("s1", 505, 0, 190, h, true)
      local d0 = DAY
      TICK(300, 1, 0.01)
      local n = hasnode("1509-gamedata.base@")
      local elapsed = (DAY - d0) * 24
      assert(n and (n.npc or 0) > elapsed * 0.5, "worked by the operator: " .. tostring(n and n.npc) .. " of " .. elapsed)
      assert(n.npc <= elapsed + 1e-6, "one man, one clock (operators + task): " .. n.npc .. " > " .. elapsed)
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("API operators ok: slave s1 at 1509%-gamedata%.base@500,0"), "first operator read is the in-game sign: " .. ol)
      assert(ol:find("LINK worker=s1 who=slave via=operators %-> node=1509"), "operator link: " .. ol)
    """)


@case("T-008 step 2: production growth with nobody named counts one worker-equivalent; occupant is a worker")
def t_output(lua, tmp):
    lua.load_module()
    lua.run("""
      local pb, h = mknode("2056-gamedata.base", 500, 0, 1.0, { name = "Ore Mine" })
      local pb2, h2 = mknode("2094-gamedata.base", -500, 0, 1.0, { name = "Ore Mine II" })
      pb2.occ = mkhand("o1", { isPlayerCharacter = function() return false end, isSlave = function() return 0 end })
      function pb:getCurrentProductionQuantity() self.out = self.out + 0.2; return self.out end
      PCS = { mkchar("me", 0, 0, nil) }
      TICK(300, 1, 0.01)
      local n = hasnode("2056-gamedata.base@"); assert(n and (n.npc or 0) > 0, "output growth counted")
      local n2 = hasnode("2094-gamedata.base@"); assert(n2 and (n2.npc or 0) > 0, "occupant counted")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("API output ok") and ol:find("via=output") and ol:find("API occupant ok: o1"), "signs: " .. ol)
      assert(ol:find("CHAIN [^\\n]*mines=2 linked=1 "), "linked= counts only the mine with a named worker (not output growth): " .. ol)
    """)


@case("T-008 review: a dormant permajob does not count while the player fights; a far job does not mask the near order; stone counts locally")
def t_dormant_and_far(lua, tmp):
    lua.load_module()
    lua.run("""
      local _, hmine = mknode("2056-gamedata.base", 0, 0, 1.0, { name = "Ore Mine" })
      local A = mkchar("fighter", 0, 0, nil, 4)
      A.receiver = { permajobs = { mktask(87, hmine) }, jobs = {} }
      function A:getBody() return { getCurrentAction = function() return { key = function() return 4 end } end } end
      local _, hfar = mknode("2094-gamedata.base", 9000, 0, 1.0, { name = "Ore Mine II" })
      local _, hnear = mknode("2056-gamedata.base", 3000, 0, 1.0, { name = "Ore Mine" })
      local B = mkchar("walker", 3000, 0, nil, 29)
      function B:getBody() return { getCurrentAction = function() return { key = function() return 29 end } end } end
      B.receiver = { permajobs = {}, jobs = {}, getPermajobCount = function(self) return 2 end,
                     getPermajobData = function(self, i) if i == 0 then return mktask(87, hfar) end; return mktask(87, hnear) end }
      local _, hstone = mknode("42250-gamedata.base", -3000, 0, 1.0, { name = "Stone Resource" })
      PCS = { A, B, mkchar("digger", -3000, 0, hstone, 87) }
      TICK(200, 1, 0.05)
      assert(not hasnode("2056-gamedata.base@0,0"), "fighting: the permajob mine is not worked")
      local n = hasnode("2056-gamedata.base@3000,0"); assert(n and n.hours > 0, "near job behind a far one is worked")
      assert(not hasnode("2094-gamedata.base@"), "far job not worked")
      local st = hasnode("42250-gamedata.base@"); assert(st and st.res == "stone" and st.hours > 0 and st.R < st.R0, "stone node depletes")
      assert(pm_sum() > 0, "iron fed")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("via=permajobs%[2%]"), "bound permajob accessor used: " .. ol)
    """)


@case("T-008 review S2: NPC labour next to a mine that names no mine says what it names, once per task type")
def t_npc_miss(lua, tmp):
    lua.load_module()
    lua.run("""
      install_gov()
      local _, hmine = mknode("2056-gamedata.base", 1000, 0, 1.0, { name = "Ore Mine" })
      local _, htable, btable = mknode("table-x", 1010, 0, 1.0, { name = "Table" }); btable.pb = nil
      PCS = { mkchar("me", 0, 0, nil) }
      mknpc("p1", 1005, 0, 221, htable); mknpc("p2", 995, 0, 221, htable)
      TICK(200, 1, 0.01)
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("NPC task=221 near mine 2056%-gamedata%.base@1000,0: subject=4/table%-x currentSubTarget=nil"), "miss line: " .. ol)
      local k = 0; for _ in ol:gmatch("NPC task=221 near mine") do k = k + 1 end; assert(k == 1, "once per task type: " .. k)
      assert(not hasnode("table-x"), "no node for the table")
    """)


@case("T-008 review: a natural node without ProductionBuilding (scan skips it) is registered through a probed NPC's labour; NPC hours leave its R")
def t_natural_probe(lua, tmp):
    lua.load_module()
    lua.run("""
      install_gov()
      local _, hnat, bnat = mknode("42250-gamedata.base", 2000, 2000, 1.0, { name = "Stone Resource" }); bnat.pb = nil
      PCS = { mkchar("me", 0, 0, nil) }
      mknpc("d1", 2005, 2000, 189, hnat, true)
      mknpc("idle", 100, 0, 1, nil)
      TICK(300, 1, 0.01)
      local n = hasnode("42250-gamedata.base@2000,2000")
      assert(n and (n.npc or 0) > 0 and n.R == n.R0 and n.base == -1, "natural node worked by the slave, R is the player's ledger")
      local ol = read_tmp("ore.log") or ""
      assert(ol:find("LINK worker=d1 who=slave via=task:189"), "probe link: " .. ol)
      assert(nm_sum() == 0, "stone feeds no conductor vein")
    """)


@case("T-008 review S4: a scan is four sub-spheres of at most scan_part_max objects, one per scan poll; a mine 2000 off the squad is found")
def t_scan_split(lua, tmp):
    lua.load_module()
    lua.run("""
      for i = 1, 600 do mknode("hut-" .. i, (i % 30) * 40, math.floor(i / 30) * 40, 1.0, { name = "Hut" }) end
      local pb, h = mknode("2056-gamedata.base", -1700, -1700, 1.0, { name = "Ore Mine" })
      PCS = { mkchar("me", 0, 0, nil) }
      TICK(200, 1, 0.01)
      assert(#SPHERES >= 4, "spheres: " .. #SPHERES)
      local quad = {}
      for _, sp in ipairs(SPHERES) do
        assert(sp.maxn <= 400 and sp.r <= 1500, "sub-sphere bounds: " .. sp.maxn .. " " .. sp.r)
        quad[(sp.x > 0 and "E" or "W") .. (sp.z > 0 and "N" or "S")] = true
      end
      assert(quad.EN and quad.WN and quad.WS and quad.ES, "four directions")
      assert(KMM_Ore.status():find("mines=1 "), "the far-corner mine is registered: " .. KMM_Ore.status())
      assert(KMM_Ore.status():find("scan_full=[1-9]"), "a full sub-sphere is counted: " .. KMM_Ore.status())
    """)


@case("T-008 review: the label [ore left] goes on the player's or an unowned node, never on a town's mine the player works")
def t_label_owner(lua, tmp):
    lua.load_module()
    lua.run("""
      local pown, hown, bown = mknode("2056-gamedata.base", 0, 0, 1.0, { name = "Ore Mine", faction = "town-faction" })
      local pfree, hfree, bfree = mknode("14521-rebirth.mod", 3000, 0, 1.0, { name = "Iron" })
      PCS = { mkchar("a", 0, 0, hown, 87), mkchar("b", 3000, 0, hfree, 87) }
      TICK(200, 1, 0.05)
      assert(hasnode("2056-gamedata.base@0,0").hours > 0 and hasnode("14521-rebirth.mod@3000,0").hours > 0, "both worked")
      assert(bown.name == "Ore Mine", "town's mine keeps its name: " .. bown.name)
      assert(bfree.name:find("%[ore left"), "unowned node labelled: " .. bfree.name)
      assert(pown._resourceMiningLevel == 1.0, "T-015 L3: a town's mine keeps its vanilla level (no field write): " .. tostring(pown._resourceMiningLevel))
      assert(pfree._resourceMiningLevel < 1.0, "an unowned node gets the depleted level: " .. tostring(pfree._resourceMiningLevel))
    """)


def main():
    if not os.path.exists(_lh.DLL):
        print("SKIP: lua51.dll KenshiLua не найден")
        return 1
    for c in CASES:
        c()
    bad = [r for r in RESULTS if not r[1]]
    for name, ok, msg in RESULTS:
        print(("OK   " if ok else "FAIL ") + name + ("" if ok else "\n     " + msg))
    print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
