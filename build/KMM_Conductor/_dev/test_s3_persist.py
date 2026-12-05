"""S3 + T-004 offline test KMM_Outlaws/KMM_Nemesis: the gang/rival request carries pool outlaws, the persistent squad lives in the one KMM_Traces
registry (claim/find/rekey/release, FAIL -> temporary as before), vanilla AI_PACKAGE mission (replaceAIPackage: racket/roam/hunt), no duplicates on repeat
materialization (lookup by registry key / leader name in faction lists: unloaded -> wait + sync position, loaded -> adopt), lost (registry) -> spawn
again, release on death through the registry (held squad stays), pool cap (nat_outlaws_max),
double-bounty / world-change / repeat-meeting / unloaded-death guards; markers persistent adopt, package ok/FAIL; public exports for KMM_Fates.
python -I -X utf8 build/KMM_Conductor/_dev/test_s3_persist.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_s3_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261115)", "seed")
for f in [p.split(chr(92))[-1][:-4] for p in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua"))] + ["KMM_Gov", "KMM_Traces", "KMM_Outlaws", "KMM_Nemesis"]:
    run(open(B + "\\" + f + ".lua", encoding="utf-8").read(), f + ".lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.arrive_enabled = false; TP.bounty = { enabled = false }
local pf = C.cfg().player_faction or "player"
C.cfg().params.outlaws = { watch_s = 1e9, sdir = "TMPDIR/", spawn_p = 1, cd_h = 0, native_bounty = false }
local O_, M, NN = KMM_Outlaws, KMM_Outlaws._M, KMM_Nemesis._N
LOGS, NLOGS = {}, {}
M.log = function(m) LOGS[#LOGS + 1] = tostring(m) end
NN.log = function(m) NLOGS[#NLOGS + 1] = tostring(m) end
local function logged(s, t) for _, l in ipairs(t or LOGS) do if l:find(s, 1, true) then return true end end; return false end
local function nlogs(s) local n = 0; for _, l in ipairs(LOGS) do if l:find(s, 1, true) then n = n + 1 end end; return n end
PCS = {}; CHARS = {}
local pc = MKCH("PC1", pf, 0, 0, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
DAYV = 500; CLOCK = CLOCK + 100; FIRE("GameWorld::charsUpdate", {})
local S = C.state()
local D = M.data(C)
local O = M.O(S)
check(D and next(O.L) ~= nil, "outlaws state ready")
-- core world: faction squad lists, AI packages by sid
LISTS = {}   -- fid -> { act = {}, unl = {} }
local function lists(fid) LISTS[fid] = LISTS[fid] or { act = {}, unl = {} }; return LISTS[fid] end
PKG_OK = { ["5201-gamedata.base"] = true, ["2675-gamedata.base"] = true, ["2957-gamedata.base"] = true }
local NK = 0
function MKPL(opt)
  opt = opt or {}
  NK = NK + 1
  local leader = { name = "Nameless Raider", dead = false }
  function leader:setName(n) self.name = n end
  function leader:getName() return self.name end
  function leader:isDead() return self.dead end
  leader.bty = {}
  leader.crimes = { unfairAddToBounty = function(_, fo, amt) leader.bty[#leader.bty + 1] = { fo, amt } end,
                    getTotalBounty = function() local t = 0; for _, b in ipairs(leader.bty) do t = t + b[2] end; return t end,
                    getBountyRecognitionThreshold = function() return 500 end }
  local pl = { isDead = false, key = opt.key or ("plat_" .. NK), squadTemplate = { stringID = opt.template or ("template_" .. NK) },
               pers = false, pos = { x = 100, y = 0, z = 200 }, n = 4, pkgs = {}, cur = "Raiders default" }
  function pl:getSquadLeader() return leader end
  function pl:getActivePlatoon() if self.loaded == false then return nil end; return { setName = function() end } end
  function pl:getPlatoonStringID() return self.key end
  function pl:setPersistentSquad(on) if opt.nopersist then error("not bound") end; self.pers = on end
  function pl:isPersistentSquad() return self.pers end
  function pl:getPosition() return self.pos end
  function pl:getCharacterCount() return self.n end
  local board = {}
  function board.replaceAIPackage(_, gd) pl.pkgs[#pl.pkgs + 1] = gd.stringID; pl.cur = gd.stringID end
  function board.getCurrentAIPackageName() return pl.cur end
  function pl:getBlackboard() return board end
  pl.leader = leader
  IN_WORLD(pl, leader, "any", { x = 100, z = 200 })
  return pl
end
local old = getGameWorld
getGameWorld = function()
  local w = old()
  w.factionMgr = { getFactionByStringID = function(self, sid)
    local f = FAC(sid)
    f.getActivePlatoons = function() return lists(sid).act end
    f.getUnloadedPlatoons = function() return lists(sid).unl end
    return f end }
  w.gamedata = { getData = function(self, sid, t) if t == 72 and not PKG_OK[sid] then return nil end; return { stringID = sid, t = t } end }
  return w
end
-- KMM_Traces replaced: the request is recorded, the test does the spawn (on_spawn with our platoon)
REQ = {}
local T = { request = function(job) REQ[#REQ + 1] = job; return true end, near = function() return true end }
local hero; for _, o in ipairs(O_.wanted()) do if o.st == "a" and o.s and M.tier_sid(D, o.g, o.t) then hero = o; break end end
if not hero then for _, o in ipairs(O_.wanted()) do if o.st == "a" and M.tier_sid(D, o.g, o.t) then hero = o; break end end end
for k, o in pairs(O.L) do if o ~= hero then O.L[k] = nil end end
local cfg = M.cfg()
local function vis() M.pend = nil; M.vis(C, O, D, cfg, T) end
-- (1) first materialisation: permanent + package
vis()
check(#REQ == 1 and REQ[1].tag == "outlaw" and REQ[1].target == nil, "outlaw request issued")
local p1 = MKPL()
local TR = KMM_Traces
T.release = function(k) return TR.release(k) end
check(REQ[1].pool == "outlaws", "T-004: the gang request asks for the outlaws pool")
local k1 = TR.claim(p1, hero.g, "ext:outlaw", "outlaws")   -- what Traces does at spawn for request{pool}
REQ[1].on_spawn({ p1 }, 0, 0, { k1 })
check(p1.pers == true and hero.pk == p1.key and TR.persistent(p1.key), "squad persistent in the registry, key stored: " .. tostring(hero.pk))
local rq = REQ[1]
local live0 = M.live["o" .. hero.i]
local stale = MKPL()
local stale_key = TR.claim(stale, hero.g, "ext:outlaw", "outlaws")
lists(hero.g).act[#lists(hero.g).act + 1] = stale
O.L["o" .. hero.i] = nil; M.live["o" .. hero.i] = nil
rq.on_spawn({ stale }, 0, 0, { stale_key })
check(not M.live["o" .. hero.i] and not TR.persistent(stale_key) and stale.pers == false, "removed outlaw queued for spawn: no ghost live entry or leaked pool slot")
O.L["o" .. hero.i] = hero; M.live["o" .. hero.i] = live0
for i = #lists(hero.g).act, 1, -1 do if lists(hero.g).act[i] == stale then table.remove(lists(hero.g).act, i) end end
check(rq.ring ~= nil, "T-007: the scenario gang is a racket (the request carries a ring)")
if rq.ring then   -- T-007: racket outside: no targetTown; the ring point is outside the walls (>= radius + 500) toward the lair, the ring is small
  local d = math.sqrt((rq.ring.x - rq.ring.cx) ^ 2 + (rq.ring.z - rq.ring.cz) ^ 2)
  check(rq.to_fid == nil and d >= rq.ring.r + 499 and rq.ring.min == 0 and rq.ring.max <= 500, "T-007: racket ring outside the walls, no target town (d=" .. math.floor(d) .. ", r=" .. tostring(rq.ring.r) .. ")")
else
  check(rq.to_fid == nil, "T-007: a roaming gang has no target town either")
end
local kind = (REQ[1].to_fid or REQ[1].ring) and "racket" or "roam"
local want = kind == "racket" and "5201-gamedata.base" or "2675-gamedata.base"
check(p1.pkgs[1] == want and logged("package ok " .. kind .. " " .. want), "vanilla package " .. kind .. " applied")
check(M.live["o" .. hero.i] and M.live["o" .. hero.i].pk, "live entry marked persistent")
local function again() M.live = {}; M.adopt_t = {}; CLOCK = CLOCK + 120 end
-- (2) repeat encounter, the squad is unloaded (in the save): no new request, position from the core; 0 characters in an unloaded one is not a death (M4)
again(); hero.sp = -1000
p1.loaded = false; p1.pos = { x = 7777, y = 0, z = 8888 }; p1.n = 0
lists(hero.g).unl[1] = p1
vis()
check(#REQ == 1, "unloaded persistent squad: no duplicate spawn")
check(hero.x == 7777 and hero.z == 8888, "record position synced from engine squad")
check(not M.live["o" .. hero.i], "unloaded: not adopted as live")
check(O.L["o" .. hero.i] ~= nil and hero.pk == p1.key, "M4: unloaded squad with 0 characters is not declared dead")
p1.n = 4
-- (3) squad loaded nearby: pick-up without a spawn; H1: the core reward is already there - only the difference is reported
C.cfg().params.outlaws.native_bounty = true
p1.loaded = nil; p1.leader.name = "renamed by save"
p1.leader.bty = { { { id = hero.lf }, hero.b - 50 } }
lists(hero.g).unl[1] = nil; lists(hero.g).act[1] = p1
again(); vis()
check(#REQ == 1 and M.live["o" .. hero.i] and M.live["o" .. hero.i].key == p1.key and M.live["o" .. hero.i].pl == nil, "loaded persistent squad adopted, no new spawn")
check(p1.leader.name == hero.n and logged("persistent adopt " .. hero.n), "adopt marker + leader renamed")
check(#p1.leader.bty == 1, "H1: bounty already in engine (diff < 100) -> nothing added")
p1.leader.bty = { { { id = hero.lf }, 100 } }
again(); vis()
check(#p1.leader.bty == 2 and p1.leader.bty[2][2] == math.floor(hero.b - 100), "H1: adopt adds only the difference")
-- H1: the leader did not load in the pick-up frame -> watch dresses later, also only by the difference
local lead = p1.leader
again(); p1.leader = nil
p1.getSquadLeader = function(self) return self.leader end
lead.bty = { { { id = hero.lf }, hero.b } }
vis()
check(M.live["o" .. hero.i] and not M.live["o" .. hero.i].named, "leader not yet loaded at adopt")
p1.leader = lead
M.watch(C, O, D)
check(M.live["o" .. hero.i].named and #lead.bty == 1, "H1: watch dress of adopted squad does not double the bounty")
C.cfg().params.outlaws.native_bounty = false
-- (3b) the key changed (save): found by the leader name among the loaded
again()
p1.key = "new_key_after_load"
vis()
check(#REQ == 1 and M.live["o" .. hero.i] and hero.pk == "new_key_after_load", "found by leader name, key refreshed")
check(TR.persistent("new_key_after_load") and not TR.persistent("plat_1"), "T-004: the registry entry follows the new key (rekey)")
-- (4) H2: one miss is not a loss; lost is declared by the Traces registry after 3 misses, the record releases the key
lists(hero.g).act[1] = nil
again(); vis()
check(hero.pk == "new_key_after_load" and #REQ == 1, "H2: a miss keeps the key, no spawn")
TR._native_step(); TR._native_step()
again(); vis()
check(hero.pk ~= nil and #REQ == 1, "H2: two registry misses keep the key")
TR._native_step()
check(not TR.persistent("new_key_after_load"), "H2: the registry dropped the lost key after 3 misses")
again(); vis()
check(hero.pk == nil and #REQ == 2, "after lost: the record lets the key go, normal materialization again (same pass)")
-- (5) M5: method not linked -> FAIL, temporary (the field is not written around the core); package not in the data -> package FAIL
PKG_OK = {}
local p2 = MKPL({ nopersist = true })
local k2, why2 = TR.claim(p2, hero.g, "ext:outlaw", "outlaws")
check(k2 == nil and tostring(why2):find("setPersistentSquad failed", 1, true), "M5: claim FAIL -> temporary, no field bypass (" .. tostring(why2) .. ")")
REQ[2].on_spawn({ p2 }, 0, 0, {})
check(hero.pk == nil and p2._persistentSquad == nil, "M5: no key -> the record stays temporary")
check(logged("package FAIL") and #p2.pkgs == 0, "package FAIL when AI_PACKAGE data missing")
check(M.live["o" .. hero.i] and not M.live["o" .. hero.i].pk, "temporary squad still tracked as before")
PKG_OK = { ["5201-gamedata.base"] = true, ["2675-gamedata.base"] = true, ["2957-gamedata.base"] = true }
-- H2: the key is not readable -> do not make permanent
M.live = {}; hero.sp = -1000
vis()
local p3 = MKPL({ key = "" })
local k3, why3 = TR.claim(p3, hero.g, "ext:outlaw", "outlaws")
REQ[#REQ].on_spawn({ p3 }, 0, 0, { k3 })
check(k3 == nil and hero.pk == nil and p3.pers == false and tostring(why3):find("no platoon key", 1, true), "H2: no key -> not persistent")
-- (6) leader death: the squad is released (temporary again)
M.live = {}; hero.sp = -1000
vis()
local p4 = MKPL()
REQ[#REQ].on_spawn({ p4 }, 0, 0, { TR.claim(p4, hero.g, "ext:outlaw", "outlaws") })
check(hero.pk == p4.key, "persistent again")
lists(hero.g).act[1] = p4
local nm = hero.n
p4.leader.dead = true
M.watch(C, O, D)
check(O.L["o" .. hero.i] == nil and p4.pers == false and not TR.persistent(p4.key), "release on death through the registry")
lists(hero.g).act[1] = nil
-- T-010 (16) + T-004: a squad with a caged member stays persistent; the registry asks again and lets it go when the cage is open
local p7 = MKPL()
local k7 = TR.claim(p7, hero.g, "ext:outlaw", "outlaws")
lists(hero.g).act[1] = p7
p7.imprisoned = true
check(TR.release(k7) == true and p7.pers == true and TR.persistent(k7), "held squad (platoon flag imprisoned): release is refused, the entry stays")
TR._native_step()
check(p7.pers == true, "held squad: the registry pass keeps it")
p7.imprisoned = false
TR._native_step()
check(p7.pers == false and not TR.persistent(k7), "cage open: the registry releases the squad")
lists(hero.g).act[1] = nil
-- (7) Nemesis rival: target is the player, hunt package, marker and in nemesis.log; M2: pick-up does not repeat the encounter on the same day
local r = M.born(C, O, D, DAYV, hero.hr, hero.g)
r.pg = { deed = "spared", place = "Squin", day = DAYV, met = 1 }
for k, o in pairs(O.L) do if o ~= r then O.L[k] = nil end end
M.live = {}
local MEET = 0
local on0 = KMM_Nemesis.on_spawn
KMM_Nemesis.on_spawn = function(o, l) MEET = MEET + 1; return on0(o, l) end
vis()
local jr = REQ[#REQ]
check(jr.tag == "nemesis" and jr.target == "player", "rival request targets player")
local p5 = MKPL()
check(jr.pool == "outlaws", "T-004: the rival request asks for the outlaws pool")
jr.on_spawn({ p5 }, 0, 0, { TR.claim(p5, r.g, "ext:nemesis", "outlaws") })
check(r.pk == p5.key and p5.pkgs[1] == "2957-gamedata.base", "rival persistent + hunt package")
check(logged("package ok hunt", NLOGS), "package marker mirrored to nemesis.log")
check(MEET == 1, "spawn = one meeting")
lists(r.g).act[1] = p5
again(); vis(); again(); vis()
check(MEET == 1 and nlogs("persistent adopt " .. r.n) == 2, "M2: adopts on the same day are not new meetings")
DAYV = DAYV + 1
again(); vis()
check(MEET == 2, "M2: next day the returning rival meets again")
lists(r.g).act[1] = nil
-- limit: the outlaws pool of the Traces registry (nat_outlaws_max); full pool - claim refuses, no temporary squad in its place
for k, o in pairs(O.L) do if o ~= r then O.L[k] = nil end end
local r3 = M.born(C, O, D, DAYV, hero.hr, hero.g)
local used0, cap0 = TR.pool_free("outlaws")
check(cap0 == 12 and used0 >= 1, "T-004: pool outlaws, default cap 12 (used " .. tostring(used0) .. ")")
TP.nat_outlaws_max = used0
local p6 = MKPL()
local k6, why6 = TR.claim(p6, hero.g, "ext:outlaw", "outlaws")
check(k6 == nil and tostring(why6):find("cap", 1, true) and p6.pers == false, "T-004: a full pool refuses the claim (" .. tostring(why6) .. ")")
check(not (TR.request({ tag = "outlaw", fid = hero.g, sid = M.tier_sid(D, hero.g, 1), n = 1, pool = "outlaws" })), "T-004: a full pool refuses the request")
TP.nat_outlaws_max = nil
-- (8) Nemesis: a permanent rival does not teleport along the trail of the player
r.x, r.z = 1e7, 1e7
NN.day_step(M, O, D, C, S, DAYV + 1)
check(r.x == 1e7 and r.z == 1e7, "persistent rival is not relocated by our follow model")
-- (9) exports (lawful is read by Nemesis; add_bounty/native_bounty - for KMM_Fates, returned in T-003)
check(type(O_.add_bounty) == "function" and type(O_.native_bounty) == "function" and type(O_.lawful) == "function", "Outlaws exports")
check(type(KMM_Nemesis.remember) == "function", "Nemesis export remember")
check(type(O_.lawful(r3.g)) == "boolean", "lawful export returns boolean")
-- (10) H3: another save (new state table) -> pointers of the previous world are reset
M.live["o" .. r.i] = { key = p5.key, ep = M.epoch(), t = CLOCK, pk = true }
M.live_S = {}
O_._tick()
check(not (M.live["o" .. r.i] and M.live["o" .. r.i].key == p5.key), "H3: live squads reset on world change")
check(M.live_S == C.state() and logged("world changed"), "H3: marker world changed")
local old_key = "engine_reused_key"
local old_pl = MKPL({ key = old_key, template = "old-template" })
local reuse_key = TR.claim(old_pl, hero.g, "ext:outlaw", "outlaws")
local new_pl = MKPL({ key = old_key, template = "new-template" })
local new_key = TR.claim(new_pl, hero.g, "ext:outlaw", "outlaws")
lists(hero.g).act[#lists(hero.g).act + 1] = new_pl
local found, loaded, found_state = TR.find(new_key)
check(reuse_key == old_key and new_key == old_key and found == new_pl and loaded and found_state == "ok" and TR.persistent(new_key),
      "reused engine key: stale registry row replaced by the new platoon")
TR.release(new_key)
for i = #lists(hero.g).act, 1, -1 do if lists(hero.g).act[i] == new_pl then table.remove(lists(hero.g).act, i) end end
check(not TR.persistent(new_key), "reused engine key: release frees its single registry slot")
-- A released unloaded recruit remains registered until it loads, but no longer occupies the recruit pool.
TP.nat_recruit_max = 1
local pending = MKPL({ key = "pending_recruit", template = "pending_template" })
pending.loaded = false
lists(hero.g).unl[#lists(hero.g).unl + 1] = pending
local pending_key = TR.claim(pending, hero.g, "recruit", "recruit")
local pending_used, pending_cap = TR.pool_free("recruit")
local pending_released = TR.release(pending_key)
local released_used, released_cap = TR.pool_free("recruit")
check(pending_key == "pending_recruit" and pending_released and pending_used == 1 and pending_cap == 1
      and released_used == 1 and released_cap == 1 and TR.persistent(pending_key) and pending.pers == true,
      "T-015 L2: a pending unloaded release keeps its pool slot (the squad is still persistent in the engine)")
-- the squad loads: the next step (due_pass, every released entry each step) finishes the release and the slot is free
for i = #lists(hero.g).unl, 1, -1 do if lists(hero.g).unl[i] == pending then table.remove(lists(hero.g).unl, i) end end
pending.loaded = true; lists(hero.g).act[#lists(hero.g).act + 1] = pending
TR._native_step()
local freed_used = TR.pool_free("recruit")
check(pending.pers == false and not TR.persistent(pending_key) and freed_used == 0, "T-015 L2: loaded -> persistence off and the slot freed in one step")
lists(hero.g).act[#lists(hero.g).act] = nil
-- an entry that stays unloaded is given up after due_days: last setPersistentSquad(false), slot freed (not blocked for ever)
local stuck = MKPL({ key = "stuck_ext", template = "stuck_template" })
stuck.loaded = false
lists(hero.g).unl[#lists(hero.g).unl + 1] = stuck
local stuck_key = TR.claim(stuck, hero.g, "ext:outlaw", "outlaws")
check(TR.release(stuck_key) == true and TR.persistent(stuck_key) and stuck.pers == true, "T-015 L2: a released unloaded entry waits (due)")
TR._native_step()
check(TR.persistent(stuck_key) and stuck.pers == true, "T-015 L2: still within due_days: kept")
C.state().last_day = (C.state().last_day or 0) + 25
TR._native_step()
check(not TR.persistent(stuck_key) and stuck.pers == false, "T-015 L2: due_days passed: given up, persistence off, slot freed")
lists(hero.g).unl[#lists(hero.g).unl] = nil
TP.nat_recruit_max = nil
check(not M.off and not NN.off, "modules still on")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
L.lua_getfield(st, -10002, b"RESULT")
res = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
print(res)
sys.exit(0 if res.startswith("OK") else 1)
