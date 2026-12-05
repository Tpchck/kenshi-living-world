"""Offline test KMM_Deeds: callback FactionRelations::affectRelations -> aggregate -> deed event on the conductor bus.
Hook registration from the first tick, NPC<->NPC (the heaviest deed, coordinates and town), dedup per day, the player (attacked does not
duplicate player_raid, capture/help does), foreign factions skipped, caps, callback flood, call cost, self-disable.
Y1: the witnessed field (details in test_y1_witness.py).
python -I -X utf8 build/KMM_Conductor/_dev/test_deeds.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile, time

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_deeds_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


def gstr(name):
    L.lua_getfield(st, -10002, name.encode())
    v = L.lua_tolstring(st, -1, None)
    L.lua_settop(st, 0)
    return v.decode("utf-8", "replace") if v else ""


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run("KMM_Conductor.cfg().params.runtime_off = {}", "runtime_off cleared")   # modules under test run even when the build switches them off
run(open(B + r"\KMM_Gov.lua", encoding="utf-8").read(), "KMM_Gov.lua")
run(open(B + r"\KMM_Deeds.lua", encoding="utf-8").read(), "KMM_Deeds.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
C = KMM_Conductor
C.reset()
DD = KMM_Deeds
local CFG = C.cfg()
PF = CFG.player_faction
local ks = {}
for fid in pairs(CFG.factions) do if fid ~= PF then ks[#ks + 1] = fid end end
table.sort(ks)
FA, FB, FX = ks[1], ks[2], ks[3]
-- the player stands in a town (the first by sid with coordinates)
local sids = {}
for sid, t in pairs(CFG.town_info) do if t.x then sids[#sids + 1] = sid end end
table.sort(sids)
TSID = sids[1]
local T0 = CFG.town_info[TSID]
PCS = { MKCH("PC1", PF, T0.x + 50, T0.z, { player = true, platoon = "player_squad" }) }; CHARS = { PCS[1] }
GOT = {}
C.subscribe("deed", function(ev) GOT[#GOT + 1] = ev end)
DAYV = 10
function pump(n) for i = 1, n do CLOCK = CLOCK + 11; FIRE("GameWorld::charsUpdate", {}) end end
function RAW(victim, doer, et) FIRE("FactionRelations::affectRelations", { me = FAC(victim) }, FAC(doer), et, 1) end
function REL(victim, doer, et, k, mult) KMM_C_INT.note_hit(doer, victim); for i = 1, (k or 1) do FIRE("FactionRelations::affectRelations", { me = FAC(victim) }, FAC(doer), et, mult or 1) end end
function deeds_in_state() local n = 0; for _, e in ipairs(C.state().events) do if e.type == "deed" then n = n + 1 end end; return n end
''', "setup")
run(r'''
-- Every in-wall NPC hit refreshes the Deeds correlation window before the once-per-day brawl dedupe.
do
  local pst = KMM_C_INT.PST
  local town
  for _, t in pairs(C.cfg().town_info) do
    if t.x and pst.in_walls(t.x, t.z, t.x, t.z) then town = t; break end
  end
  check(town ~= nil, "walled town exists for NPC deed test")
  if town then
    local old_clock, old_seen, old_walls, old_last = os.clock, pst.brawl_seen, pst.walls, pst.brawl_last
    local now = 100
    os.clock = function() return now end
    pst.brawl_seen, pst.walls, pst.brawl_last = {}, {}, 0
    local function npc(fid)
      return {
        getFaction = function() return FAC(fid) end,
        getPosition = function() return { x = town.x, y = 0, z = town.z } end,
      }
    end
    local victim, attacker = npc(FB), npc(FA)
    pst.brawl(victim, attacker)
    local lo, hi = FA, FB
    if lo > hi then lo, hi = hi, lo end
    local key = lo .. "|" .. hi
    local first = pst.walls[key]
    now = 200
    pst.brawl(victim, attacker)
    local latest = pst.walls[key]
    check(first and latest and latest.t == now and DD._D.in_walls({ a = lo, b = hi, t1 = now }, 10, nil, nil, false) == town.name,
      "repeated in-wall NPC hit refreshes the Deeds timestamp before daily dedupe")
    os.clock, pst.brawl_seen, pst.walls, pst.brawl_last = old_clock, old_seen, old_walls, old_last
  end
end
-- 1. the hook registers when the file loads (T-001 H), a tick does not add a second
check(Events.h["FactionRelations::affectRelations"] and #Events.h["FactionRelations::affectRelations"] == 1, "hook registered at load (T-001 H)")
pump(1)
check(Events.h["FactionRelations::affectRelations"] and #Events.h["FactionRelations::affectRelations"] == 1, "first tick does not register a second hook")
pump(1)
check(#Events.h["FactionRelations::affectRelations"] == 1, "hook registered once")
-- 2. NPC <-> NPC: FA attacked (1) x5 and killed (4) x2 people of FB -> one deed event, kind killed, at the player's town
REL(FB, FA, 1, 5, 0.5); REL(FB, FA, 4, 2)
check(#GOT == 0, "no emit inside callback")
pump(1)
local e = GOT[1]
check(#GOT == 1, "one deed after flush: " .. #GOT)
check(e and e.kind == "killed" and e.tone == "harm" and e.a == FA and e.b == FB, "kind/a/b: " .. tostring(e and e.kind) .. " " .. tostring(e and e.a))
check(e and e.n == 7 and e.w == 4.5 and e.aggressive == true and e.counts == "attacked:5 killed:2", "n/w/counts: " .. tostring(e and e.n) .. " " .. tostring(e and e.w) .. " " .. tostring(e and e.counts))
check(e and not e.by_player and not e.to_player and e.witnessed == nil, "npc deed (no witness field, Y1)")
check(e and e.x and e.z and e.town_sid == TSID and e.town_name and e.text:find(e.town_name, 1, true), "place: " .. tostring(e and e.town_sid) .. " " .. tostring(e and e.text))
check(e and e.text:find(C.name(FA), 1, true) and e.text:find(C.name(FB), 1, true), "text names: " .. tostring(e and e.text))
check(e and e.id and deeds_in_state() == 1 and e.attacker == C.name(FA), "in conductor journal (S.events) with attacker name")
-- 3. the same on the same day is a duplicate; another kind of deed is new; a new day is again
REL(FB, FA, 4, 3); pump(1)
check(#GOT == 1 and DD.stats().dup == 1, "same day same kind deduped")
REL(FB, FA, 12, 1); pump(1)
check(#GOT == 2 and GOT[2].kind == "captured", "other kind same day -> new event")
DAYV = 11; REL(FB, FA, 4, 1); pump(1)
check(#GOT == 3 and GOT[3].kind == "killed", "next day -> new event")
-- 4. help is a separate tone of the same pair
REL(FB, FA, 7, 2); REL(FB, FA, 8, 1); pump(1)
check(#GOT == 4 and GOT[4].tone == "help" and GOT[4].kind == "aided" and GOT[4].text:find("fought beside", 1, true), "help deed: " .. tostring(GOT[4] and GOT[4].kind))
-- 5. only a skirmish (attacked) among NPCs: a counter, no event
local m0 = DD.stats().minor
REL(FX, FA, 0, 4); pump(1)
check(#GOT == 4 and DD.stats().minor == m0 + 1, "npc attacked-only skipped")
-- 6. player: an attack is already the conductor's player_raid (not duplicated); capture is a by_player event
REL(FB, PF, 1, 3); pump(1)
check(#GOT == 4, "player attacked-only not emitted (player_raid covers it)")
REL(FB, PF, 12, 1); REL(FB, PF, 1, 2); pump(1)
local p = GOT[5]
check(p and p.by_player == true and p.kind == "captured" and p.a == PF and p.b == FB and p.text:find("^The Nameless took people of"), "player capture: " .. tostring(p and p.text))
check(p and p.witnessed == false and p.witness_src == "none", "Y1: nobody around the player -> unseen: " .. tostring(p and p.witnessed))
-- an NPC helped the player: to_player
REL(PF, FX, 7, 1); pump(1)
local q = GOT[6]
check(q and q.to_player == true and q.kind == "aided" and q.a == FX and q.b == PF and q.text:find("the Nameless", 1, true), "to_player aid: " .. tostring(q and q.text))
check(q and q.witnessed == true, "Y1: to_player witnessed")
-- 7. factions outside the conductor model are skipped
local f0 = DD.stats().foreign
REL("zz-unknown.mod", FA, 4, 2); pump(1)
check(#GOT == 6 and DD.stats().foreign == f0 + 1, "foreign faction skipped")
-- 8. garbage in arguments: no faction / unknown code / same faction, no errors
FIRE("FactionRelations::affectRelations", {}, FAC(FA), 4, 1)
FIRE("FactionRelations::affectRelations", nil, nil, nil, nil)
FIRE("FactionRelations::affectRelations", { me = { getData = function() error("bad faction") end } }, FAC(FA), 4, 1)
REL(FA, FA, 4, 1); REL(FB, FA, 99, 1)
pump(1)
check(#GOT == 6 and DD.stats().unknown >= 4 and DD.stats().same >= 1, "garbage args tolerated: unknown=" .. DD.stats().unknown)
check(next(DD.disabled()) == nil, "not disabled by garbage")
''', "flow")
run(r'''
-- 8b. sum overload of affectRelations: the point count comes in the same argument as FactionEvent
do
  KMM_C_INT.hits = {}; DAYV = 15
  local g0, u0 = #GOT, DD.stats().unbacked
  for _, v in ipairs({ -5, 2.5, 25 }) do RAW(FB, FA, v) end   -- not a FactionEvent kind
  for _, v in ipairs({ 1, 4, 6, 12 }) do RAW(FB, FA, v) end    -- looks like harm, but there was no fight
  RAW(FX, FB, 10)                                             -- looks like help, but there was no fight
  pump(1)
  check(#GOT == g0 and DD.stats().unbacked == u0 + 2, "amount calls without a fight make no deed: " .. (#GOT - g0) .. " " .. DD.stats().unbacked)
  KMM_C_INT.note_hit(FA, FX); RAW(FB, FA, 4); pump(1)
  check(#GOT == g0, "a fight with a third side does not back harm")
  os.clock, KMM_OLD = function() return CLOCK - 500 end, os.clock; KMM_C_INT.note_hit(FA, FB); os.clock = KMM_OLD
  RAW(FB, FA, 4); pump(1)
  check(#GOT == g0, "a stale hit does not back harm")
  -- a real blow through the conductor hook, recorded after the callback but before the window reset
  RAW(FB, FA, 4)
  local function npc(fid) return { getFaction = function() return FAC(fid) end, getPosition = function() return { x = 0, y = 0, z = 0 } end, isPlayerCharacter = function() return false end } end
  KMM_C_INT.PST.brawl_last = -1e9
  KMM_C_INT.on_hit(npc(FB), nil, nil, npc(FA))
  check(DD.fought(FA, FB, 0) and not DD.fought(FB, FA, 0), "hit hook records the directed pair")
  pump(1)
  check(#GOT == g0 + 1 and GOT[#GOT].kind == "killed", "a real hit backs the deed")
  KMM_C_INT.hits = {}
  KMM_C_INT.on_hit(npc(FB), nil, nil, PCS[1])
  check(DD.fought(PF, FB, 0), "player hit recorded")
  KMM_C_INT.hits = {}
  KMM_C_INT.on_hit(PCS[1], nil, nil, npc(FA))
  check(DD.fought(FA, PF, 0), "hit on the player recorded")
  while #GOT > g0 do table.remove(GOT) end
end
-- 9. NPC cap per day and callback flood
DAYV = 20
local ks = {}
for fid in pairs(C.cfg().factions) do if fid ~= PF then ks[#ks + 1] = fid end end
table.sort(ks)
local g0 = #GOT
for i = 1, 20 do REL(ks[i + 3], ks[i + 4], 4, 1) end
pump(1)
check(#GOT - g0 == 8 and DD.stats().capped >= 12, "npc_day cap 8: " .. (#GOT - g0) .. " capped " .. DD.stats().capped)
local d0, k0 = DD.stats().dropped, DD.stats().kept
CLOCK = CLOCK + 0.5   -- one second of os.clock
for i = 1, 1000 do REL(ks[(i % 90) + 1], ks[((i * 7) % 90) + 2], 4, 1) end
check(DD.stats().kept - k0 <= 300 and DD.stats().dropped - d0 >= 700, "flood capped per second: kept " .. (DD.stats().kept - k0) .. " dropped " .. (DD.stats().dropped - d0))
check(DD.stats().pending <= 64, "window keys capped: " .. DD.stats().pending)
pump(1)
check(DD.stats().pending == 0, "window flushed")
-- the state in the save is small
local X = DD.today()
local nseen = 0; for _ in pairs(X.seen) do nseen = nseen + 1 end
check(nseen <= 8 + 16 and type(C.serialize()) == "string" and C.serialize():find("deeds", 1, true), "ext.deeds in save, seen " .. nseen)
''', "caps")
# callback cost: 20000 calls (without reset) in real time
run(r'''CLOCK = CLOCK + 100; DD._D.C = nil; DD._D.DEF.max_calls_s = 1e9''', "prep")
t0 = time.perf_counter()
run(r'''for i = 1, 20000 do REL(FB, FA, 4, 1) end''', "cost")
per_call_us = (time.perf_counter() - t0) / 20000 * 1e6
run(r'''DD._D.DEF.max_calls_s = 300''', "restore")
t0 = time.perf_counter()
run(r'''pump(1)''', "flush")
flush_ms = (time.perf_counter() - t0) * 1000
run(r'''
-- 9b. T-010 (7): the Bridge ripple calls (KMM_Bridge.busy) are not deeds of the player
do
  local D0 = DD._D
  local br = false
  rawset(_G, "KMM_Bridge", { busy = function() return br end })
  local c0, a0 = D0.st.calls, D0.nagg
  br = true; REL(FB, FA, 4, 1); REL(FB, FA, 4, 1)
  check(D0.st.calls == c0 and D0.nagg == a0 and (D0.st.bridge or 0) == 2, "bridge ripple calls skipped, not counted as deeds")
  br = false; REL(FB, FA, 4, 1)
  check(D0.st.calls == c0 + 1, "same call outside the ripple is a deed again")
  rawset(_G, "KMM_Bridge", nil)
  D0.agg, D0.nagg = {}, 0
end
-- 10. a callback failure turns off only the callback; a tick failure, the module
local D = DD._D
local k4 = D.KIND[4]
D.KIND[4] = { "killed", "harm", nil }   -- comparison with nil -> error in the callback
REL(FB, FA, 6, 1); REL(FB, FA, 4, 1)
check(DD.disabled().deeds_hook == true and not D.off, "hook error disables hook only")
D.KIND[4] = k4
D.agg, D.nagg = {}, 0
local g0 = #GOT
REL(FB, FA, 6, 1); pump(1)
check(#GOT == g0, "hook stays off until restart")
D.hook_off = false
local cfg0 = C.cfg
C.cfg = function() error("boom") end
REL(FB, FA, 6, 1); pump(1)
C.cfg = cfg0
check(D.off == true and DD.disabled().deeds == true, "tick error disables module")
local lg = io.open("TMPDIR/deeds.log", "r"); local s = lg and lg:read("*a") or ""; if lg then lg:close() end
check(s:find("affectRelations hook registered", 1, true) and s:find("witness: notifyCrimeWitnessed hook registered", 1, true) and s:find("first callback:", 1, true) and s:find("deed: killed", 1, true)
      and (s:find("disabled until restart", 1, true) or s:find("failed, retry in", 1, true)), "log markers")
-- late events and the engine record (late_s, by_record)
do
  local m = DD._D
  m.off, m.off_p, m.hook_off, m.hook_off_p = false, nil, false, nil   -- the self-switch-off scenario above left the module off
  local function fresh_day() DAYV = DAYV + 1; KMM_C_INT.hits = {} end
  local function old_hit(a, b, ago) os.clock, KMM_OLD = function() return CLOCK - ago end, os.clock; KMM_C_INT.note_hit(a, b); os.clock = KMM_OLD end
  fresh_day(); old_hit(FA, FB, 500); local g = #GOT; RAW(FB, FA, 12); pump(1)
  check(#GOT == g + 1 and GOT[#GOT].kind == "captured", "a capture 500 s after the last blow is still a deed")
  fresh_day(); old_hit(FA, FB, 500); g = #GOT; RAW(FB, FA, 4); pump(1)
  check(#GOT == g, "a direct kill keeps the short window")
  fresh_day(); g = #GOT
  local T1 = C.cfg().town_info[TSID]
  local winner = MKCH("W1", FA, T1.x + 60, T1.z, { platoon = "w_sq" })
  local loser = MKCH("L1", FB, T1.x + 70, T1.z, { platoon = "l_sq" })
  loser.isDown = function() return true end
  loser.lastGuyWhoDefeatedMe = { getCharacter = function() return winner end }
  CHARS = { PCS[1], loser, winner }
  CLOCK = CLOCK + 60; RAW(FB, FA, 2); pump(1)
  check(#GOT == g + 1 and GOT[#GOT].kind == "defeated", "no blow, but the engine record names the winner: " .. (#GOT - g))
  check(DD.stats().by_record >= 1, "counted as backed by record")
  fresh_day(); g = #GOT
  loser.lastGuyWhoDefeatedMe = { getCharacter = function() return PCS[1] end }
  CLOCK = CLOCK + 60; RAW(FB, FA, 2); pump(1)
  check(#GOT == g, "a record naming another faction backs nothing")
  fresh_day(); g = #GOT
  loser.lastGuyWhoDefeatedMe = { getCharacter = function() return winner end }
  winner.getPosition = function() return { x = T1.x + 90000, y = 0, z = T1.z } end
  CLOCK = CLOCK + 60; RAW(FB, FA, 2); pump(1)
  check(#GOT == g, "a stale record (winner far away) backs nothing")
  fresh_day(); g = #GOT; old_hit(FA, FX, 500); RAW(FB, FA, 9); pump(1)
  check(#GOT == g, "help keeps the doer's side on the short window")
  fresh_day(); old_hit(FA, FB, 10); local E = KMM_Gov.epoch; KMM_Gov.epoch = function() return 41 end; pump(1)
  KMM_C_INT.note_hit(FA, FB); KMM_Gov.epoch = function() return 42 end; pump(1)
  check(not DD.fought(FA, FB, -1e9), "a new load epoch drops the old blows")
  KMM_Gov.epoch = E; pump(1)
  CHARS = { PCS[1] }
end
-- witness search: victims take no slot; a downed victim who is up again tells the deed once
do
  local T2 = C.cfg().town_info[TSID]
  local function mk(nm, fid, dx, down, aware)
    local ch = MKCH(nm, fid, T2.x + 50 + dx, T2.z, { platoon = "sq_" .. nm })
    ch.isDown = function() return ch.DOWN and true or false end
    ch.DOWN = down
    if down then ch.lastGuyWhoDefeatedMe = { getCharacter = function() return PCS[1] end } end
    ch.getSensoryData = function() return { amIAwareOfThisGuy = function(self, who, need) return aware and who:isPlayerCharacter() or false end } end
    return ch
  end
  local function fresh_day() DAYV = DAYV + 1; KMM_C_INT.hits = {} end
  fresh_day()
  local list = { PCS[1] }
  for i = 1, 9 do list[#list + 1] = mk("vic" .. i, FB, 20 + i * 10, true, false) end   -- nine downed victims, nearest to the player
  list[#list + 1] = mk("friend", FB, 600, false, true)                                  -- a friend of the victims who watched
  CHARS = list; KMM_Gov.snapshot_reset()
  local g = #GOT
  REL(FB, PF, 2, 3); pump(2)
  check(#GOT == g + 1 and GOT[#GOT].witnessed == true and GOT[#GOT].witness_src == "sense", "victims take no witness slot, the friend is heard: " .. tostring(GOT[#GOT] and GOT[#GOT].witnessed))
  fresh_day()
  local lone = mk("lone", FB, 100, true, false)
  CHARS = { PCS[1], lone }; KMM_Gov.snapshot_reset()
  g = #GOT
  REL(FB, PF, 12, 1); pump(3)
  check(#GOT == g + 1 and GOT[#GOT].witnessed == false and DD.stats().vic_mark == 1, "lone downed victim: unseen, remembered: " .. tostring(DD.stats().vic_mark))
  g = #GOT
  lone.DOWN = false; KMM_Gov.snapshot_reset(); pump(2)
  check(#GOT == g + 1 and GOT[#GOT].witnessed == true and GOT[#GOT].witness_src == "victim" and GOT[#GOT].kind == "captured" and DD.stats().vic_tell == 1, "woken victim tells the deed: " .. #GOT .. " " .. tostring(GOT[#GOT].witness_src))
  g = #GOT
  KMM_Gov.snapshot_reset(); pump(2)
  check(#GOT == g and DD.stats().vic_tell == 1, "told once")
  -- a victim who stays down past the window is forgotten
  fresh_day()
  local sleeper = mk("sleeper", FB, 100, true, false)
  CHARS = { PCS[1], sleeper }; KMM_Gov.snapshot_reset()
  REL(FB, PF, 2, 1); pump(3)
  check(DD._D.nvic == 1, "sleeper remembered")
  DAYV = DAYV + 3; sleeper.DOWN = false; KMM_Gov.snapshot_reset(); pump(2)
  check(DD._D.nvic == 0 and DD.stats().vic_tell == 1, "expired victim tells nothing")
  CHARS = { PCS[1] }
end
RESULT = #FAILS == 0 and ("OK " .. N .. " checks, deeds=" .. #GOT) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "disable")
r = gstr("RESULT")
budget_ok = per_call_us < 30 and flush_ms < 15
print(r, f"| callback {per_call_us:.1f} us/call, flush {flush_ms:.2f} ms")
if not budget_ok:
    print("FAIL: cost over budget")
sys.exit(0 if r.startswith("OK") and budget_ok else 1)
